"""add_people_tables.py -- add and fill the People list (stage 1, 2 Dec 2026).

    py -3.14 scripts\\add_people_tables.py            # dry run: says what it would add
    py -3.14 scripts\\add_people_tables.py --apply    # backup, then add and fill them

observatum.db gets two new tables, people (one row per person, with the standard name such as
"Heeney, W.J.") and people_spellings (every spelling of a name, pointing at its person). They are
filled from the names already in the data (observations, specimens, contributed records, staged
rows), grouped by surname + first initial. Wil's standards: Heeney W. -> "Heeney, W.J.",
Lamin J. -> "Lamin, J.L.", Luff M. -> "Luff, M.L.". Groups with two different first names
("Smith, Mark" / "Smith, Mike") are listed for checking first.

Nothing stored in observations, specimens or any other table is changed: iRecord's spellings stay
as iRecord wrote them. Safe to run twice: if the tables already hold people it says "already set
up" and changes nothing. --apply refuses on an away laptop, backs up first (conn.backup), writes
in one transaction and reads the counts back. Close Observatum and Data Entry first.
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
from shared import people as pp  # noqa: E402

try:
    from scripts import report_common as rc
except ImportError:                       # run as py scripts\<name>.py
    import report_common as rc


def _already(conn) -> int:
    """How many people are there already (0 when the tables are missing or empty)."""
    return conn.execute("SELECT COUNT(*) FROM people").fetchone()[0] if pp.tables_ready(conn) else 0


def _report(rows, problems, left):
    n_sp = sum(len(r["spellings"]) for r in rows)
    print(f"  Would add {len(rows):,} people with {n_sp:,} spellings.")
    print("\n  The 25 largest (standard name, spellings, uses):")
    for r in sorted(rows, key=lambda r: -r["uses"])[:25]:
        print(f"    {r['standard_name']:<32} {len(r['spellings']):>4} spellings {r['uses']:>9,} uses")
    print(f"\n  Groups to check first ({len(problems)}):")
    for pr in problems:
        print(f"    {pr['standard_name']}  [{pr['reason']}]")
        for sp in pr["spellings"]:
            print(f"        {sp}")
    print(f"\n  Names left unmatched: {len(left):,}. The 20 most used:")
    for part, n in left[:20]:
        print(f"    {n:>9,}  {part}")


def _write(db, rows):
    conn = sqlite3.connect(db, isolation_level=None)   # explicit BEGIN: all of it or none of it
    try:
        conn.execute("BEGIN IMMEDIATE")
        try:
            conn.execute(pp.CREATE_PEOPLE)
            conn.execute(pp.CREATE_SPELLINGS)
            for r in rows:
                pid = conn.execute("INSERT INTO people (standard_name, updated_at) VALUES (?, CURRENT_TIMESTAMP)",
                                   (r["standard_name"],)).lastrowid
                conn.executemany("INSERT INTO people_spellings (spelling, spelling_key, person_id) VALUES (?,?,?)",
                                 [(s, pp.spelling_key(s), pid) for s in r["spellings"]])
            conn.execute("COMMIT")
        except Exception:
            conn.execute("ROLLBACK")
            print("  Failed -- nothing was changed (the backup is above).")
            raise
        return (conn.execute("SELECT COUNT(*) FROM people").fetchone()[0],
                conn.execute("SELECT COUNT(*) FROM people_spellings").fetchone()[0])
    finally:
        conn.close()


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--apply", action="store_true")
    ap.add_argument("--db", default=str(paths.OBSERVATUM_DB))
    ap.add_argument("--backup-dir", default=rc.BACKUP_DIR, help=argparse.SUPPRESS)
    a = ap.parse_args(argv)
    print("\nPeople list (people, people_spellings)")
    print("=" * 40)
    if not os.path.exists(a.db):
        print(f"  Not found: {a.db}. Nothing has been changed.")
        return 1
    if a.apply:
        from shared.away_mode import away_active
        if away_active():
            print("  Refused: this is an away laptop (a read-only copy). Nothing has been changed.")
            return 1
    ro = rc.connect_ro(a.db)
    try:
        if _already(ro):
            print("  The People list is already set up. Nothing has been changed.")
            return 0
        rows, problems = pp.seed(ro)
        left = pp.unmatched(ro, _seeded(rows))
    finally:
        ro.close()
    _report(rows, problems, left)
    if not a.apply:
        print("\nDRY RUN. Run with --apply to add them. Nothing has been changed.")
        return 0
    print(f"\n  Backed up to {rc.backup(a.db, 'add_people_tables', a.backup_dir)}")
    n_people, n_sp = _write(a.db, rows)
    ok = n_people == len(rows) and n_sp == sum(len(r["spellings"]) for r in rows)
    print(f"  Read back: {n_people:,} people, {n_sp:,} spellings" + ("" if ok else " -- NOT as expected"))
    print("\nDone." if ok else "\nNot as expected -- check the database.")
    return 0 if ok else 1


def _seeded(rows):
    """A People holding the rows about to be written (to count what stays unmatched)."""
    me = pp.People()
    for i, r in enumerate(rows):
        me.names[i] = r["standard_name"]
        for s in r["spellings"]:
            me.by_key[pp.spelling_key(s)] = i
    return me


if __name__ == "__main__":
    sys.exit(main())
