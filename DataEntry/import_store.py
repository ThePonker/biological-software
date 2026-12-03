"""import_store -- the tables the Excursio import keeps its bookkeeping in (Round C, 3 Dec 2026).

Made by scripts/upgrade_db_20261203.py (dry run, backup); nothing here creates them. Pure sqlite,
no Qt. The import screen itself is built later, against current sample files from the Excursio
chat; these are its foundations (deep dive M6, doc 85 section 4, doc 92).

  entry_imports          one row per export file taken in: its file name, SHA-256 (the same
                         zip is never taken twice), format and version, phone, when, counts.
  entry_sources          the phone's ids (doc 85: "Phone IDs are kept in a new, separate
                         table"): kind (record / visit / trap / emptying / sample) + uuid ->
                         the staging row it became, the phone's updated_at, and deleted_at
                         when the phone deleted it (shown to Wil, never acted on silently).
  entry_traps            each trap set: job, sub-location, trap label and type, grid ref, set
                         date, taken-up date, cups. A Data Entry row typed with Trap +
                         Sub-location can take the trap's grid ref (doc 92 section 6.4).
  entry_trap_emptyings   each emptying: date, period start, condition, cups recovered, label.
  entry_jobs.folder      the job's folder (kept zips, the pot-list sheet, sample and trap
                         photos), chosen in Edit details.
"""
from __future__ import annotations

import sqlite3
from typing import Dict, List, Optional

KINDS = ("record", "visit", "trap", "emptying", "sample")

TABLES = {
    "entry_imports": """CREATE TABLE entry_imports (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        job_id INTEGER,
        file_name TEXT NOT NULL,
        file_sha256 TEXT NOT NULL UNIQUE,
        format TEXT NOT NULL DEFAULT '',
        format_version TEXT NOT NULL DEFAULT '',
        device TEXT NOT NULL DEFAULT '',
        exported_at TEXT NOT NULL DEFAULT '',
        imported_at TEXT NOT NULL,
        counts TEXT NOT NULL DEFAULT '',
        note TEXT NOT NULL DEFAULT '')""",
    "entry_sources": """CREATE TABLE entry_sources (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        kind TEXT NOT NULL,
        uuid TEXT NOT NULL,
        job_id INTEGER,
        import_id INTEGER,
        staging_id INTEGER,
        source_updated_at TEXT NOT NULL DEFAULT '',
        deleted_at TEXT,
        UNIQUE(kind, uuid))""",
    "entry_traps": """CREATE TABLE entry_traps (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        job_id INTEGER NOT NULL,
        uuid TEXT UNIQUE,
        sub_location TEXT NOT NULL DEFAULT '',
        trap_label TEXT NOT NULL,
        trap_type TEXT NOT NULL DEFAULT '',
        grid_ref TEXT NOT NULL DEFAULT '',
        set_date TEXT NOT NULL DEFAULT '',
        taken_up_date TEXT NOT NULL DEFAULT '',
        cups INTEGER,
        notes TEXT NOT NULL DEFAULT '',
        updated_at TEXT)""",
    "entry_trap_emptyings": """CREATE TABLE entry_trap_emptyings (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        trap_id INTEGER NOT NULL,
        uuid TEXT UNIQUE,
        date TEXT NOT NULL,
        period_start TEXT NOT NULL DEFAULT '',
        condition TEXT NOT NULL DEFAULT '',
        cups_recovered INTEGER,
        label TEXT NOT NULL DEFAULT '',
        notes TEXT NOT NULL DEFAULT '',
        FOREIGN KEY (trap_id) REFERENCES entry_traps(id))""",
}
INDEXES = (
    "CREATE INDEX IF NOT EXISTS idx_entry_sources_staging ON entry_sources(staging_id)",
    "CREATE INDEX IF NOT EXISTS idx_entry_traps_job ON entry_traps(job_id, sub_location, trap_label)",
)
FOLDER_COLUMN = ("entry_jobs", "folder", "TEXT")


def _tables(conn) -> set:
    return {r[0] for r in conn.execute("SELECT name FROM sqlite_master WHERE type='table'")}


def missing_tables(conn) -> List[str]:
    return [t for t in TABLES if t not in _tables(conn)]


def folder_column_ready(conn) -> bool:
    try:
        return FOLDER_COLUMN[1] in {r[1] for r in conn.execute("PRAGMA table_info(entry_jobs)")}
    except sqlite3.Error:
        return False


def ready(conn) -> bool:
    """True when every import table and the job folder column exist."""
    return not missing_tables(conn) and folder_column_ready(conn)


def create_missing(conn) -> List[str]:
    """Make the missing tables and indexes (the caller owns the transaction and the backup)."""
    made = missing_tables(conn)
    for t in made:
        conn.execute(TABLES[t])
    for i in INDEXES:
        conn.execute(i)
    return made


def add_folder_column(conn) -> None:
    t, c, kind = FOLDER_COLUMN
    conn.execute(f"ALTER TABLE {t} ADD COLUMN {c} {kind}")


# ---- the bookkeeping ---------------------------------------------------------------------------

def already_imported(conn, sha256: str) -> Optional[Dict]:
    """The earlier import of this exact file, or None."""
    r = conn.execute("SELECT id, job_id, file_name, imported_at FROM entry_imports "
                     "WHERE file_sha256 = ?", (sha256,)).fetchone()
    return dict(zip(("id", "job_id", "file_name", "imported_at"), r)) if r else None


def record_import(conn, *, job_id, file_name, sha256, imported_at, fmt="", version="", device="",
                  exported_at="", counts="", note="") -> int:
    """One row for a file taken in. The caller commits."""
    return conn.execute(
        "INSERT INTO entry_imports (job_id, file_name, file_sha256, format, format_version, device, "
        "exported_at, imported_at, counts, note) VALUES (?,?,?,?,?,?,?,?,?,?)",
        (job_id, file_name, sha256, fmt, version, device, exported_at, imported_at, counts, note)
    ).lastrowid


def source(conn, kind: str, uuid: str) -> Optional[Dict]:
    """What the phone's id became: {id, staging_id, job_id, source_updated_at, deleted_at}."""
    if kind not in KINDS:
        raise ValueError(f"unknown kind {kind!r}")
    r = conn.execute("SELECT id, staging_id, job_id, source_updated_at, deleted_at FROM entry_sources "
                     "WHERE kind = ? AND uuid = ?", (kind, uuid)).fetchone()
    return dict(zip(("id", "staging_id", "job_id", "source_updated_at", "deleted_at"), r)) if r else None


def link_source(conn, kind: str, uuid: str, *, job_id=None, import_id=None, staging_id=None,
                source_updated_at: str = "") -> int:
    """Remember the phone's id (first time) or its newer state (later imports). The caller
    commits. Never clears a staging link that is already there."""
    if kind not in KINDS:
        raise ValueError(f"unknown kind {kind!r}")
    have = source(conn, kind, uuid)
    if have is None:
        return conn.execute(
            "INSERT INTO entry_sources (kind, uuid, job_id, import_id, staging_id, source_updated_at) "
            "VALUES (?,?,?,?,?,?)", (kind, uuid, job_id, import_id, staging_id, source_updated_at or "")
        ).lastrowid
    conn.execute("UPDATE entry_sources SET import_id = COALESCE(?, import_id), "
                 "staging_id = COALESCE(staging_id, ?), source_updated_at = ? WHERE id = ?",
                 (import_id, staging_id, source_updated_at or have["source_updated_at"], have["id"]))
    return have["id"]


def mark_deleted(conn, kind: str, uuid: str, when: str) -> bool:
    """The phone deleted it: noted only (Wil confirms anything done about it)."""
    return conn.execute("UPDATE entry_sources SET deleted_at = ? WHERE kind = ? AND uuid = ? "
                        "AND deleted_at IS NULL", (when, kind, uuid)).rowcount > 0


def _key(v) -> str:
    return " ".join(str(v or "").split()).casefold()


def trap_grid_ref(conn, job_id: int, sub_location, trap_label, date: str) -> Optional[str]:
    """The grid ref of the job's trap with this sub-location and label that was out on `date`
    (set on or before it, not taken up before it); sub-location and label compared ignoring
    case and spacing. None when there is none, or when two traps match (never a guess)."""
    rows = conn.execute("SELECT sub_location, trap_label, grid_ref, set_date, taken_up_date "
                        "FROM entry_traps WHERE job_id = ?", (job_id,)).fetchall()
    d = str(date or "")[:10]
    hits = {r[2] for r in rows
            if _key(r[0]) == _key(sub_location) and _key(r[1]) == _key(trap_label) and r[2]
            and (not r[3] or r[3][:10] <= d) and (not r[4] or d <= r[4][:10])}
    return hits.pop() if len(hits) == 1 else None


__all__ = ["KINDS", "TABLES", "ready", "missing_tables", "folder_column_ready", "create_missing",
           "add_folder_column", "already_imported", "record_import", "source", "link_source",
           "mark_deleted", "trap_grid_ref"]
