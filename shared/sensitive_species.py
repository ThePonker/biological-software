"""sensitive_species -- species whose records are never sent to iRecord (2 Dec 2026).

Wil's list of sensitive species (collectors: Violet Click Beetle, rare longhorns). Records of these
species are HELD BACK COMPLETELY from every iRecord upload file, whichever job they are in and
whether or not an embargo has been released. One table in observatum.db, made by
scripts/upgrade_db_20261203.py. No Qt.

    sens = SensitiveList.load(conn)             # empty (feature off) when the table is missing
    sens.is_sensitive(tvk, name)                # TVK or name matches an entry: either is enough
    kept, held = hold_back(rows, sens)          # the ONE check every iRecord export route uses

Entries are never deleted: remove() sets removed_at.
"""
from __future__ import annotations

import re

CREATE_TABLE = """CREATE TABLE IF NOT EXISTS sensitive_species (
    id INTEGER PRIMARY KEY,
    species_name TEXT NOT NULL,
    species_tvk TEXT,
    note TEXT,
    added_at TEXT DEFAULT CURRENT_TIMESTAMP,
    removed_at TEXT)"""

_ACTIVE_SQL = ("SELECT id, species_name, species_tvk, note, added_at FROM sensitive_species "
               "WHERE removed_at IS NULL ORDER BY species_name COLLATE NOCASE")


class SensitiveError(ValueError):
    """An edit was refused; the message says why."""


def _key(text) -> str:
    return str(text or "").strip().casefold()


def _name_key(text) -> str:
    """A species name for matching: case and spaces ignored, and a subgenus in brackets dropped
    ("Berytinus (Berytinus) signoreti" = "Berytinus signoreti"; review 2 Dec 2026)."""
    return " ".join(re.sub(r"\([^)]*\)", " ", str(text or "")).split()).casefold()


def tables_ready(conn) -> bool:
    return conn.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='sensitive_species'"
                        ).fetchone() is not None


def active(conn) -> list:
    """Active entries as dicts (id, species_name, species_tvk, note, added_at); [] only when the
    table does not exist. Any other database error is RAISED: an export must stop rather than
    send records with nothing held back (review 2 Dec 2026)."""
    if not tables_ready(conn):
        return []
    rows = conn.execute(_ACTIVE_SQL).fetchall()
    return [dict(zip(("id", "species_name", "species_tvk", "note", "added_at"), r)) for r in rows]


def add(conn, name, tvk=None, note=None) -> int:
    """Add a species; refuses a duplicate active entry (same TVK or same name, any case)."""
    name = str(name or "").strip()
    tvk = str(tvk or "").strip() or None
    if not name:
        raise SensitiveError("a species name is needed")
    if not tables_ready(conn):
        raise SensitiveError("the sensitive species table is not set up yet")
    for e in active(conn):
        if _name_key(e["species_name"]) == _name_key(name) or (tvk and _key(e["species_tvk"]) == _key(tvk)):
            raise SensitiveError(f"{e['species_name']} is already on the list")
    with conn:
        cur = conn.execute("INSERT INTO sensitive_species (species_name, species_tvk, note) VALUES (?,?,?)",
                           (name, tvk, (str(note).strip() or None) if note else None))
    return cur.lastrowid


def remove(conn, entry_id) -> bool:
    """Take an entry off the list (sets removed_at; the row stays). True when one was removed."""
    with conn:
        cur = conn.execute("UPDATE sensitive_species SET removed_at = CURRENT_TIMESTAMP "
                           "WHERE id = ? AND removed_at IS NULL", (entry_id,))
    return cur.rowcount == 1


class SensitiveList:
    """The active entries, ready to test a record against."""

    def __init__(self, entries=()):
        self.entries = list(entries)
        self._tvks = {_key(e["species_tvk"]) for e in self.entries if _key(e.get("species_tvk"))}
        self._names = {_name_key(e["species_name"]) for e in self.entries}

    @classmethod
    def load(cls, conn):
        return cls(active(conn))

    @classmethod
    def load_via(cls, execute):
        """Load through a callable execute(sql, params) -> rows (the app's execute_main)."""
        have = execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='sensitive_species'", ())
        if not have:
            return cls()
        rows = execute(_ACTIVE_SQL, ())        # an error here is raised: the export must stop
        return cls(dict(zip(("id", "species_name", "species_tvk", "note", "added_at"), tuple(r))) for r in rows)

    def __bool__(self):
        return bool(self.entries)

    def is_sensitive(self, tvk, name) -> bool:
        """True when the TVK matches an active entry's TVK OR the name matches an active entry's
        name (case and surrounding spaces ignored): either is enough. Over-protecting is right."""
        tvk, name = _key(tvk), _name_key(name)
        return bool((tvk and tvk in self._tvks) or (name and name in self._names))


def hold_back(rows, sensitive, tvk_key="species_tvk", name_key="species_name"):
    """(rows to send, how many were held back). Rows are dicts; the ONE check for every iRecord
    upload file. A None or empty list holds nothing back."""
    rows = list(rows)
    if not sensitive:
        return rows, 0
    kept = [r for r in rows if not sensitive.is_sensitive(r.get(tvk_key), r.get(name_key))]
    return kept, len(rows) - len(kept)
