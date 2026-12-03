"""project_rename -- change a commercial project's name or client everywhere, in one place.

A commercial survey is identified by its (project_name, client) pair in three tables:
observations, contributed_observations (a collaborator's records for the same survey)
and the Data Entry jobs (entry_jobs). The report data follows: observatum.db visit_weather and examen.db benchmark_choices and
status_downgrade_overrides (project + client), moved in their own transaction after the main one.
Examen and Commercial Reports group by the exact
pair, so a rename must change all three together or the project splits. Used by
Commercial Reports' "Edit project / client" (8 Oct 2026). Pure sqlite, no Qt.

    counts = plan(conn, "Glory Park", "BAM")            # what would change
    n = rename(conn, ("Glory Park", "BAM"), ("BAM Glory Park", "Nicholsons"))
"""
from __future__ import annotations

import sqlite3
from typing import Dict, List, Optional, Tuple

from shared.project_names import tidy_name

# table -> (project column, client column, extra condition)
TARGETS = {
    "observations": ("project_name", "client", "record_type = 'Commercial'"),
    "contributed_observations": ("project_name", "client", "1 = 1"),
    "entry_jobs": ("project", "client", "mode = 'Commercial'"),
}


def _tables(conn: sqlite3.Connection):
    have = {r[0] for r in conn.execute("SELECT name FROM sqlite_master WHERE type='table'")}
    return [t for t in TARGETS if t in have]


def _where(table):
    p, c, extra = TARGETS[table]
    return f"{extra} AND COALESCE(TRIM({p}),'') = ? AND COALESCE(TRIM({c}),'') = ?"


def plan(conn: sqlite3.Connection, project: str, client: str) -> Dict[str, int]:
    """{table: rows carrying this exact project + client}."""
    key = ((project or "").strip(), (client or "").strip())
    return {t: conn.execute(f"SELECT COUNT(*) FROM {t} WHERE {_where(t)}", key).fetchone()[0]
            for t in _tables(conn)}


# report tables: db ("main" or "examen") -> table -> (project col, client col, key columns that
# must stay unique together with project + client)
REPORT_TABLES = {
    "main": {"visit_weather": ("project_name", "client", ("date", "site_name"))},
    "examen": {"benchmark_choices": ("project_name", "client", ("survey_year",)),
               "status_downgrade_overrides": ("project_name", "client", ("survey_year", "tvk"))},
}


class PartialRename(RuntimeError):
    """observatum.db was renamed but examen.db was not (and was left as it was)."""


def _has(conn, table) -> bool:
    return conn.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name=?",
                        (table,)).fetchone() is not None


def _rwhere(p, c):
    return f"COALESCE(TRIM({p}),'') = ? AND COALESCE(TRIM({c}),'') = ?"


def collisions(conn, which: str, old: Tuple[str, str], new: Tuple[str, str]) -> List[str]:
    """Report rows under `old` whose key already exists under `new` (one text line each)."""
    ok = ((old[0] or "").strip(), (old[1] or "").strip())
    nk = ((new[0] or "").strip(), (new[1] or "").strip())
    if ok == nk:
        return []
    out = []
    for t, (p, c, keys) in REPORT_TABLES[which].items():
        if not _has(conn, t):
            continue
        have = {r[1] for r in conn.execute(f"PRAGMA table_info({t})")}
        keys = tuple(k for k in keys if k in have)       # site_name: from 3 Dec 2026
        kc = ", ".join(keys)
        on = " AND ".join(f"o.{k} IS n.{k}" for k in keys)
        rows = conn.execute(
            f"SELECT {', '.join('o.' + k for k in keys)} FROM {t} o JOIN {t} n ON {on} "
            f"WHERE COALESCE(TRIM(o.{p}),'') = ? AND COALESCE(TRIM(o.{c}),'') = ? "
            f"AND COALESCE(TRIM(n.{p}),'') = ? AND COALESCE(TRIM(n.{c}),'') = ?",
            (*ok, *nk)).fetchall()
        out += [f"{t}: {kc} = {', '.join(str(v) for v in r)}" for r in rows]
    return out


def _move(conn, which: str, old, new_p, new_c) -> Dict[str, int]:
    """The UPDATEs only: the caller owns the transaction."""
    done = {}
    for t, (p, c, _k) in REPORT_TABLES[which].items():
        if _has(conn, t):
            done[t] = conn.execute(f"UPDATE {t} SET {p} = ?, {c} = ? WHERE {_rwhere(p, c)}",
                                   (new_p, new_c or "", *old)).rowcount
    return done


def rename(conn: sqlite3.Connection, old: Tuple[str, str], new: Tuple[str, str],
           examen_conn: Optional[sqlite3.Connection] = None) -> Dict[str, int]:
    """Set project and client from `old` to `new` in every table, in one transaction.

    Blank client is stored as NULL (and as '' in the report tables). Returns {table: rows
    changed}. Raises ValueError for a blank new project, or when a report row already exists
    under the new name (listed in the message: nothing is changed, never merged silently). With
    `examen_conn`, examen.db is locked and written first and committed after observatum.db, so
    a locked examen.db stops the rename before anything changes; PartialRename only if that last
    commit fails. The caller backs up both databases first and confirms with the user.
    """
    new_p = tidy_name(new[0])
    new_c = tidy_name(new[1])
    if not new_p:
        raise ValueError("a commercial project needs a name")
    key = ((old[0] or "").strip(), (old[1] or "").strip())
    clash = collisions(conn, "main", key, (new_p, new_c or ""))
    if examen_conn is not None:
        clash += collisions(examen_conn, "examen", key, (new_p, new_c or ""))
    if clash:
        raise ValueError("Nothing was changed: these report entries already exist under the new "
                         "name, and renaming would merge them:\n  " + "\n  ".join(clash))
    done = {}
    if examen_conn is not None:
        # examen.db is locked and written FIRST but committed only after observatum.db: if Examen
        # has it open, the rename stops here with nothing changed (review 3 Dec 2026)
        try:
            if examen_conn.in_transaction:
                examen_conn.commit()
            examen_conn.execute("BEGIN IMMEDIATE")
            done.update(_move(examen_conn, "examen", key, new_p, new_c))
        except sqlite3.Error as e:
            if examen_conn.in_transaction:
                examen_conn.rollback()
            raise ValueError("Nothing was changed: examen.db could not be written (close Examen "
                             f"and try again): {e}") from e
    try:
        with conn:
            for t in _tables(conn):
                p, c, _ = TARGETS[t]
                done[t] = conn.execute(f"UPDATE {t} SET {p} = ?, {c} = ? WHERE {_where(t)}",
                                       (new_p, new_c, *key)).rowcount
            done.update(_move(conn, "main", key, new_p, new_c))
    except Exception:
        if examen_conn is not None and examen_conn.in_transaction:
            examen_conn.rollback()
        raise
    if examen_conn is not None:
        try:
            examen_conn.commit()
        except sqlite3.Error as e:      # the lock is held, so this should not happen
            raise PartialRename("observatum.db WAS renamed, but examen.db (benchmark and status "
                                f"choices) was NOT changed: {e}") from e
    return done
