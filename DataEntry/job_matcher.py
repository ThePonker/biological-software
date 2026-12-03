"""job_matcher -- which Data Entry job an export belongs to (Round C, 3 Dec 2026; doc 92 section 3).

    m = match_job(conn, job_id=12)                                   # the phone's job_id
    m = match_job(conn, mode="Commercial", project="Hook", client="TBC")
    m = match_job(conn, mode="Personal", job_name="garden moths")
    m.job      -> the job (dict) or None
    m.how      -> 'id' | 'project' | 'personal_name' | 'standing_personal' | 'none' | 'ambiguous'
    m.choices  -> the open jobs that matched when there was more than one

Only OPEN jobs are ever matched (status active, or awaiting iRecord): never a committed or
discarded job (doc 92 section 3.2; staging_repo.find_project_job also returns finished jobs,
for Commercial Reports' "Add records", and is not used here). No match is never a guess: the
import asks Wil before creating a job. Pure sqlite, no Qt.
"""
from __future__ import annotations

import sqlite3
from dataclasses import dataclass, field
from typing import Dict, List, Optional

from DataEntry.staging_repo import PENDING_STATUSES, PERSONAL_JOB_NAME


@dataclass
class JobMatch:
    job: Optional[Dict]
    how: str
    choices: List[Dict] = field(default_factory=list)


def _key(v) -> str:
    return " ".join(str(v or "").split()).casefold()


def open_jobs(conn: sqlite3.Connection) -> List[Dict]:
    conn_rf = conn.row_factory
    conn.row_factory = sqlite3.Row
    try:
        rows = conn.execute(
            f"SELECT * FROM entry_jobs WHERE status IN ({','.join('?' * len(PENDING_STATUSES))}) "
            "ORDER BY id", PENDING_STATUSES).fetchall()
    finally:
        conn.row_factory = conn_rf
    return [dict(r) for r in rows]


def match_job(conn: sqlite3.Connection, job_id=None, mode: str = "", project: str = "",
              client: str = "", job_name: str = "") -> JobMatch:
    jobs = open_jobs(conn)
    if job_id not in (None, ""):
        try:
            jid = int(job_id)
        except (TypeError, ValueError):
            jid = None
        hit = [j for j in jobs if j["id"] == jid]
        if hit:
            return JobMatch(hit[0], "id")
        # an id the pack gave that is no longer open: fall back on the names below
    mode = (mode or "").strip()
    if mode == "Commercial":
        hits = [j for j in jobs if j.get("mode") == "Commercial"
                and _key(j.get("project")) == _key(project) and _key(j.get("client")) == _key(client)
                and _key(project)]
    elif mode == "Personal":
        if not _key(job_name):
            hits = [j for j in jobs if j.get("mode") == "Personal" and j.get("name") == PERSONAL_JOB_NAME]
            if hits:
                return JobMatch(hits[0], "standing_personal")
            return JobMatch(None, "none")
        hits = [j for j in jobs if j.get("mode") == "Personal" and _key(j.get("name")) == _key(job_name)]
    else:
        return JobMatch(None, "none")
    if len(hits) == 1:
        return JobMatch(hits[0], "project" if mode == "Commercial" else "personal_name")
    if hits:
        return JobMatch(None, "ambiguous", hits)
    return JobMatch(None, "none")


__all__ = ["JobMatch", "match_job", "open_jobs"]
