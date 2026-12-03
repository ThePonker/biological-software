"""upgrade_db_20261203.py -- bring observatum.db up to date (3 Dec 2026). Safe to run again.

    py -3.14 scripts\\upgrade_db_20261203.py            # dry run: lists each step and whether it is needed
    py -3.14 scripts\\upgrade_db_20261203.py --apply    # backup, then do every step that is needed

A general upgrade script: each STEP has a short description, needed(conn) and apply(conn). Later
rounds add steps to the list. --apply refuses on an away laptop, backs up first (conn.backup), does
all the needed steps in one transaction (all of it or none of it) and reads back that none is
needed any more. Close Observatum and Data Entry first.

Steps now:
  1. make the sensitive_species table (species never sent to iRecord);
  2. visit_weather gets a site_name column in its key, so a job covering several sites on one
     day keeps one weather row for each. The table is rebuilt: the old one is renamed
     visit_weather_before_site_20261203 and kept (never dropped), and every row is copied with
     site '' (it stands for the whole day, as before);
  3. the Excursio import's bookkeeping tables (DataEntry/import_store.py): entry_imports,
     entry_sources (the phone's ids), entry_traps, entry_trap_emptyings -- new, empty;
  4. entry_jobs gets a folder column (each job's folder: kept exports, pot list, photos).
"""
import argparse
import os
import sqlite3
import sys

_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
for _p in (_ROOT, os.path.join(_ROOT, "Observatum")):
    if _p not in sys.path:
        sys.path.insert(0, _p)

import paths  # noqa: E402
from shared import sensitive_species as ss  # noqa: E402
from shared import visit_weather as vw  # noqa: E402
from DataEntry import import_store as ist  # noqa: E402

try:
    from scripts import report_common as rc
except ImportError:                       # run as py scripts\<name>.py
    import report_common as rc


def _sensitive_needed(conn) -> bool:
    return not ss.tables_ready(conn)


def _sensitive_apply(conn) -> None:
    conn.execute(ss.CREATE_TABLE)


def _weather_site_apply(conn) -> None:
    n = vw.add_site_column(conn)
    print(f"    visit_weather: {n} row(s) copied; the old table is kept as {vw.OLD_TABLE}")


def _has_jobs(conn) -> bool:
    return conn.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='entry_jobs'"
                        ).fetchone() is not None


def _import_tables_needed(conn) -> bool:
    return _has_jobs(conn) and bool(ist.missing_tables(conn))


def _import_tables_apply(conn) -> None:
    print(f"    made: {', '.join(ist.create_missing(conn))}")


def _folder_needed(conn) -> bool:
    return _has_jobs(conn) and not ist.folder_column_ready(conn)


# (description, needed(conn) -> bool, apply(conn))
STEPS = [
    ("Make the sensitive_species table (species that are never sent to iRecord)",
     _sensitive_needed, _sensitive_apply),
    ("Give visit_weather a site column (weather for each site of a day)",
     vw.site_column_needed, _weather_site_apply),
    ("Make the Excursio import tables (imports, phone ids, traps, trap emptyings)",
     _import_tables_needed, _import_tables_apply),
    ("Give Data Entry jobs a folder column", _folder_needed, ist.add_folder_column),
]


def pending(conn) -> list:
    """The steps (description, needed, apply) that still need doing."""
    return [s for s in STEPS if s[1](conn)]


def _write(db) -> None:
    conn = sqlite3.connect(db, isolation_level=None)   # explicit BEGIN: all of it or none of it
    try:
        conn.execute("BEGIN IMMEDIATE")
        try:
            for desc, needed, apply in STEPS:
                if needed(conn):
                    print(f"  Doing: {desc}")
                    apply(conn)
            conn.execute("COMMIT")
        except Exception:
            conn.execute("ROLLBACK")
            print("  Failed -- nothing was changed (the backup is above).")
            raise
    finally:
        conn.close()


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--apply", action="store_true")
    ap.add_argument("--db", default=str(paths.OBSERVATUM_DB))
    ap.add_argument("--backup-dir", default=rc.BACKUP_DIR, help=argparse.SUPPRESS)
    a = ap.parse_args(argv)
    print("\nDatabase upgrade, 3 Dec 2026")
    print("=" * 30)
    if not os.path.exists(a.db):
        print(f"  Not found: {a.db}. Nothing has been changed.")
        return 1
    if a.apply:
        from shared.away_mode import refuse_if_away
        refuse_if_away("upgrade_db_20261203")
    ro = rc.connect_ro(a.db)
    try:
        todo = [desc for desc, needed, _a in STEPS if needed(ro)]
        for desc, needed, _a in STEPS:
            print(f"  [{'NEEDED' if desc in todo else 'done  '}] {desc}")
    finally:
        ro.close()
    if not a.apply:
        print("\nDRY RUN. Run with --apply to do them. Nothing has been changed.")
        return 0
    if not todo:
        print("\n  Nothing to do. Nothing has been changed.")
        return 0
    print(f"\n  Backed up to {rc.backup(a.db, 'upgrade_db_20261203', a.backup_dir)}")
    _write(a.db)
    ro = rc.connect_ro(a.db)
    try:
        left = pending(ro)
    finally:
        ro.close()
    print("  Read back: " + ("every step is done." if not left else f"{len(left)} step(s) still needed -- NOT as expected"))
    print("\nDone." if not left else "\nNot as expected -- check the database.")
    return 0 if not left else 1


if __name__ == "__main__":
    sys.exit(main())
