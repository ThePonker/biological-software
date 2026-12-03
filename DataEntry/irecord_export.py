"""irecord_export -- Personal jobs and iRecord.

A3 (14 Oct 2026): a Personal job is COMMITTED like a Commercial one -- each row becomes an
Observatum record with its own Observatum key -- and the same step writes the CSV for iRecord's
import with that key in an "External key" column (write_committed_csv). iRecord keeps the key
(tested 13-14 Oct 2026: all 46 came back), so the next sync matches each record by it and
fills in the iRecord ID. Nothing is held twice and nothing waits to be paired.

The older route, below, is kept for jobs already exported that way (DE7, 9 Oct 2026):

Personal records are iRecord-first: spreadsheet -> iRecord -> Observatum by the sync. A
Personal job committed straight into Observatum would be held twice once iRecord sent it
back (faults F38/F39). So a Personal job has no Commit; it has:

  1. Export for iRecord -- a CSV laid out for iRecord's bulk import. The job's status
     becomes awaiting_irecord ("exported - awaiting iRecord"); its rows are kept.
  2. Check iRecord return (Jobs page) -- after the next iRecord sync, each row is matched
     to an observation that now carries an iRecord ID: same TVK (or name), date, grid ref
     and recorder. When every row is back the job can be closed (irecord_returned).

No Qt here: the dialogs are in irecord_return_dialog.py.

Column headings follow iRecord's import (Indicia) field names and the heading Observatum's
own iRecord export uses for the method; the import wizard lets each be re-mapped, and
remembers it. Dates are written as iRecord's import reads them: 05/06/2026, Jun 2026, 2026.
"""
from __future__ import annotations

import csv
import re
from datetime import date
from typing import Dict, Iterable, List, Optional, Set

from DataEntry import date_utils
from DataEntry import staging_repo as repo

IRECORD_COLUMNS = (
    "Species", "TVK", "Date", "Grid reference", "Location name", "Recorder(s)",
    "Determiner", "Abundance", "Stage", "Sex", "Sample method", "Comment",
)


def _has_species(row: Dict) -> bool:
    return bool((row.get("species_name") or "").strip())


def blocking_rows(rows: List[Dict]) -> List[int]:
    """Grid row numbers that iRecord could not take: a species with no or an unreadable
    date, or an unreadable No. (DE9: it used to be sent as 1)."""
    from DataEntry.commit_service import read_qty
    return [n for n, r in enumerate(rows, start=1)
            if _has_species(r) and (not date_utils.is_readable(r.get("date"))
                                    or read_qty(r.get("quantity")) is None)]


def accepted_tvks(tvks: Iterable[str], uksi_path=None) -> Set[str]:
    """The TVKs that are current UKSI taxa (others are written blank: iRecord then matches
    on the name). Raises if UKSI cannot be read."""
    from shared.db_open import connect_ro
    if uksi_path is None:
        import paths
        uksi_path = paths.UKSI_DB
    tvks = [t for t in dict.fromkeys(tvks) if t]
    out: Set[str] = set()
    if not tvks:
        return out
    conn = connect_ro(uksi_path)
    try:
        for i in range(0, len(tvks), 900):
            part = tvks[i:i + 900]
            out.update(t for (t,) in conn.execute(
                f"SELECT tvk FROM taxa WHERE tvk IN ({','.join('?' * len(part))})", part))
    finally:
        conn.close()
    return out


def irecord_row(row: Dict, accepted: Optional[Set[str]] = None) -> List[str]:
    """One staging row as a line of the iRecord CSV (pure)."""
    tvk = (row.get("species_tvk") or "").strip()
    if accepted is not None and tvk not in accepted:
        tvk = ""
    from DataEntry.commit_service import read_qty
    qty = read_qty(row.get("quantity")) or 1     # blocking_rows refuses an unreadable one
    t = lambda k: str(row.get(k) or "").strip()  # noqa: E731
    sex = "" if t("sex").casefold() == "not recorded" else t("sex")   # the grid's 'nothing'
    return [t("species_name"), tvk, date_utils.to_irecord(row.get("date")), t("grid_ref"),
            t("site_name"), t("recorder"), t("determiner"), str(qty), t("stage"), sex,
            t("method"), t("comment")]


def write_irecord_csv(rows: List[Dict], filepath: str, accepted: Optional[Set[str]] = None,
                      sensitive=None) -> int:
    """Write the rows that carry a species to an iRecord bulk-import CSV; return how many.
    Rows of a sensitive species (shared/sensitive_species.SensitiveList) are never written."""
    from shared.sensitive_species import hold_back
    recs, _held = hold_back([r for r in rows if _has_species(r)], sensitive)
    with open(filepath, "w", newline="", encoding="utf-8-sig") as f:   # BOM: Excel-safe
        w = csv.writer(f)
        w.writerow(IRECORD_COLUMNS)
        for r in recs:
            w.writerow(irecord_row(r, accepted))
    return len(recs)


KEY_COLUMN = "External key"


def write_committed_csv(db, committed_rows, filepath: str, accepted: Optional[Set[str]] = None,
                        sensitive=None) -> int:
    """A3: the iRecord CSV for rows just committed: each staging row as irecord_row writes it,
    plus its new record's Observatum key as "External key". db: anything with execute_main.
    Returns how many were written. Raises if a committed record has no key. Rows of a sensitive
    species are left out (the list is read through db.execute_main unless one is passed)."""
    from shared.sensitive_species import SensitiveList
    if sensitive is None:
        sensitive = SensitiveList.load_via(db.execute_main)
    ids = [new_id for _row, new_id in committed_rows]
    keys = {}
    for i in range(0, len(ids), 900):
        part = ids[i:i + 900]
        for r in db.execute_main(f"SELECT id, observatum_key FROM observations WHERE id IN "
                                 f"({','.join('?' * len(part))})", tuple(part)):
            keys[r[0]] = r[1]
    missing = [i for i in ids if not keys.get(i)]
    if missing:
        raise ValueError(f"{len(missing)} committed record(s) have no Observatum key (ids "
                         f"{', '.join(map(str, missing[:10]))})")
    seen = [keys[i] for i in ids]
    if len(set(seen)) != len(seen):
        raise ValueError("the committed records do not all have different Observatum keys -- "
                         "iRecord could not match them back; nothing was written")
    with open(filepath, "w", newline="", encoding="utf-8-sig") as f:   # BOM: Excel-safe
        w = csv.writer(f)
        w.writerow(IRECORD_COLUMNS + (KEY_COLUMN,))
        n = 0
        for row, new_id in committed_rows:
            if sensitive.is_sensitive(row.get("species_tvk"), row.get("species_name")):
                continue
            w.writerow(irecord_row(row, accepted) + [keys[new_id]])
            n += 1
    return n


def export_job(conn, job: Dict, filepath: str, uksi_path=None) -> Dict:
    """Export a Personal job for iRecord and mark it awaiting_irecord. Rows are kept.

    Refuses (ValueError) while any row has a species without a readable date. The standing
    'Personal' job is renamed 'Personal - exported <date>' so a fresh standing job takes
    its place (ensure_personal_job). Refuses while any row is marked To check: the exported job
    would hold them where no later step reaches them (review 16 Oct 2026). Returns {written,
    tvk_check, name, left_out (always 0), sensitive_held (rows of sensitive species,
    never written)}."""
    from DataEntry.commit_service import is_flagged
    if repo.is_test_copy(job):
        raise ValueError("this is a test copy of a job: it cannot be exported for iRecord.")
    all_rows = repo.fetch_rows(conn, job["id"])
    rows = [r for r in all_rows if not is_flagged(r)]      # "To check" rows are not sent
    held = len(all_rows) - len(rows)
    if held:
        raise ValueError(f"{held} row(s) are marked to check. Settle them (or take the mark off) "
                         "before exporting this job for iRecord: an exported job would keep "
                         "them where nothing later picks them up.")
    bad = blocking_rows(rows)
    if bad:
        raise ValueError(f"{len(bad)} row(s) have no readable date or No. (rows "
                         f"{', '.join(str(n) for n in bad[:15])}) -- iRecord needs both.")
    if not any(_has_species(r) for r in rows):
        raise ValueError("there are no records to export.")
    tvk_check = "checked against UKSI"
    try:
        accepted = accepted_tvks((r.get("species_tvk") for r in rows), uksi_path)
    except Exception as e:
        accepted, tvk_check = set(), f"UKSI could not be read ({e}) -- TVKs left blank"
    from shared.sensitive_species import SensitiveList, hold_back
    sens = SensitiveList.load(conn)          # empty when the table is missing
    sent, sensitive_held = hold_back([r for r in rows if _has_species(r)], sens)
    if not sent:
        raise ValueError(f"all {sensitive_held} record(s) are of sensitive species, which are never "
                         "sent to iRecord: nothing to export.")
    n = write_irecord_csv(rows, filepath, accepted, sens)
    today = date.today().isoformat()
    # the export note goes first (entry_grid reads how the notes start); earlier notes, such as
    # a commit stamp (F128), are kept after it
    old_note = (job.get("notes") or "").strip()
    stamp = f"Exported for iRecord {today}: {n} record(s) to {filepath}"
    held_ids = [r["id"] for r in rows if _has_species(r) and r.get("id") is not None
                and sens.is_sensitive(r.get("species_tvk"), r.get("species_name"))]
    if held_ids:
        # which rows were NOT sent, decided now -- the return check reads this, never the list as
        # it stands later (a species added afterwards was sent; review 2 Dec 2026)
        stamp += f"; {HELD_MARK} {','.join(str(i) for i in held_ids)}"
    fields = {"status": repo.AWAITING_IRECORD,
              "notes": f"{stamp} | {old_note}" if old_note else stamp}
    name = job.get("name") or ""
    if repo.is_personal(job):
        name = f"{repo.PERSONAL_JOB_NAME} – exported {date_utils.to_display(today)}"
        fields["name"] = name
    repo.update_job(conn, job["id"], **fields)
    return {"written": n, "tvk_check": tvk_check, "name": name, "left_out": held,
            "sensitive_held": sensitive_held}


# ---------------------------------------------------------------- the return check

HELD_MARK = "held back (sensitive):"
_HELD_RE = re.compile(re.escape(HELD_MARK) + r"\s*([\d,]+)")


def held_back_ids(job: Dict) -> Set[int]:
    """Staging row ids the iRecord export held back as sensitive, from the job's export note."""
    m = _HELD_RE.search(job.get("notes") or "")
    return {int(x) for x in m.group(1).split(",") if x.strip()} if m else set()

def _grid(v) -> str:
    return re.sub(r"\s+", "", str(v or "")).upper()


def _person(v) -> tuple:
    """'Heeney, W.J.' and 'W. J. Heeney' compare equal: the words, any order, any case."""
    return tuple(sorted(re.findall(r"[a-z0-9]+", str(v or "").casefold())))


def _same_taxon(row: Dict, obs: Dict) -> bool:
    rt, ot = (row.get("species_tvk") or "").strip(), (obs.get("species_tvk") or "").strip()
    if rt and ot and rt == ot:
        return True
    rn = " ".join(str(row.get("species_name") or "").split()).casefold()
    on = " ".join(str(obs.get("species_name") or "").split()).casefold()
    return bool(rn) and rn == on


def match_return(rows: List[Dict], observations: List[Dict]) -> Dict:
    """Pair each staging row (with a species) with one observation holding an iRecord ID.

    Same TVK or name, same date (the period's first day for a vague date) and grid ref
    (spaces and case ignored). A pass with the recorder too, then one without it for what
    is left, since iRecord may write a name differently ('matched_loose'). Each observation
    is used once. Returns {total, matched: [(row, obs)], matched_loose: [(row, obs)],
    missing: [(grid row number, row)]} (pure)."""
    recs = [(n, r) for n, r in enumerate(rows, start=1) if _has_species(r)]
    by_key: Dict[tuple, List[Dict]] = {}
    for o in observations:
        by_key.setdefault((str(o.get("date") or "")[:10], _grid(o.get("grid_ref"))), []).append(o)
    used: Set = set()
    matched, loose, left = [], [], []

    def find(row, strict):
        for o in by_key.get((date_utils.start_iso(row.get("date")) or "", _grid(row.get("grid_ref"))), []):
            if o["id"] in used or not _same_taxon(row, o):
                continue
            if strict and _person(o.get("recorder")) != _person(row.get("recorder")):
                continue
            return o
        return None

    for n, r in recs:
        o = find(r, True)
        if o is None:
            left.append((n, r))
            continue
        used.add(o["id"])
        matched.append((r, o))
    missing = []
    for n, r in left:
        o = find(r, False)
        if o is None:
            missing.append((n, r))
            continue
        used.add(o["id"])
        loose.append((r, o))
    return {"total": len(recs), "matched": matched, "matched_loose": loose, "missing": missing}


def check_return(conn, job: Dict) -> Dict:
    """match_return() for a job against observatum.db's records that carry an iRecord ID
    (read only). Rows the export held back as sensitive were never sent, so they are not expected
    back: they are returned as res["kept_here"] (row dicts) for the caller to commit to
    Observatum. Which rows those are is read from the export note (held_back_ids), as decided
    at export -- not from the list as it stands now, so a species added since (whose row WAS
    sent) is still expected back and is never committed twice."""
    held = held_back_ids(job)
    all_rows = repo.fetch_rows(conn, job["id"])
    kept_here = [r for r in all_rows if r["id"] in held]
    gone = {r["id"] for r in kept_here}
    rows = [r for r in all_rows if r["id"] not in gone]
    res = _check_rows(conn, rows)
    res["kept_here"] = kept_here
    return res


def _check_rows(conn, rows: List[Dict]) -> Dict:
    days = [d for d in (date_utils.start_iso(r.get("date")) for r in rows if _has_species(r)) if d]
    if not days:
        return match_return(rows, [])
    cur = conn.execute(
        "SELECT id, species_tvk, species_name, date, grid_ref, recorder FROM observations "
        "WHERE irecord_id IS NOT NULL AND TRIM(CAST(irecord_id AS TEXT)) <> '' "
        "AND substr(date, 1, 10) BETWEEN ? AND ?", (min(days), max(days)))
    cols = [d[0] for d in cur.description]
    obs = [dict(zip(cols, t)) for t in cur.fetchall()]
    return match_return(rows, obs)


def close_job(conn, job: Dict) -> None:
    """Close a job whose records are all back from iRecord. Its rows are kept (not counted
    as staged any more)."""
    note = (job.get("notes") or "").strip()
    stamp = f"Closed {date.today().isoformat()}: all records back from iRecord."
    repo.update_job(conn, job["id"], status=repo.RETURNED_IRECORD,
                    notes=(note + " | " + stamp) if note else stamp)
