"""Weather and times for each survey visit of a project (Round A, Nov 2026; start/end Dec 2026).

One row per project + client + date in observatum.db visit_weather (made by
scripts/add_report_tables.py). Text is stored as typed ("30-32 C", "Beaufort 1-2", "1-3 oktas").
temperature / wind / cloud are the START of the visit; temperature_end / wind_end / cloud_end the
END; start_time / end_time are "hh:mm". Reading is read-only; saving is refused on an away machine
or when the table is missing. A database not yet upgraded has no end/time columns: reading gives
"" for them and saving a value for one is refused.
"""
from __future__ import annotations

import re
import sqlite3
from datetime import datetime
from typing import Dict, Iterable, List, Optional

import paths

FIELDS = ("temperature", "wind", "cloud", "temperature_end", "wind_end", "cloud_end",
          "start_time", "end_time", "notes")
NEW_FIELDS = ("temperature_end", "wind_end", "cloud_end", "start_time", "end_time")
KIND_OF = {"temperature": "temperature", "temperature_end": "temperature",
           "wind": "wind", "wind_end": "wind", "cloud": "cloud", "cloud_end": "cloud",
           "start_time": "time", "end_time": "time", "notes": "notes"}
HINTS = {"temperature": "e.g. 16 °C", "temperature_end": "e.g. 19 °C",
         "wind": "e.g. Beaufort 2", "wind_end": "e.g. Beaufort 3",
         "cloud": "e.g. 3 oktas", "cloud_end": "e.g. 6 oktas",
         "start_time": "e.g. 09:30", "end_time": "e.g. 14:15", "notes": ""}
NEW_COLUMNS_MSG = ("visit_weather has no end-of-visit / time columns: "
                   "run scripts\\add_report_tables.py --apply.")
ARROW = "→"


def _ro():
    return sqlite3.connect(f"file:{paths.OBSERVATUM_DB}?mode=ro", uri=True)


def _columns(conn) -> set:
    return {r[1] for r in conn.execute("PRAGMA table_info(visit_weather)")}


def _has_table(conn) -> bool:
    return conn.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='visit_weather'"
                        ).fetchone() is not None


def table_ready() -> bool:
    """True when visit_weather exists in observatum.db."""
    try:
        conn = _ro()
        try:
            return _has_table(conn)
        finally:
            conn.close()
    except sqlite3.Error:
        return False


def new_columns_ready() -> bool:
    """True when visit_weather has the end-of-visit and time columns."""
    try:
        conn = _ro()
        try:
            return set(NEW_FIELDS) <= _columns(conn)
        finally:
            conn.close()
    except sqlite3.Error:
        return False


def weather_for(project_name: str, client: str, dates: Optional[Iterable[str]] = None) -> Dict[str, Dict]:
    """date (ISO) -> {every field in FIELDS}; {} if the table is missing. Columns the table
    does not have yet read as ""."""
    try:
        conn = _ro()
    except sqlite3.Error:
        return {}
    try:
        if not _has_table(conn):
            return {}
        have = _columns(conn)
        cols = [f for f in FIELDS if f in have]
        rows = conn.execute(
            f"SELECT date, {', '.join(cols)} FROM visit_weather WHERE project_name=? AND client=?",
            (project_name or "", client or "")).fetchall()
    except sqlite3.Error:
        return {}
    finally:
        conn.close()
    want = set(dates) if dates is not None else None
    out = {}
    for r in rows:
        if want is None or r[0] in want:
            got = dict(zip(cols, r[1:]))
            out[r[0]] = {f: got.get(f) or "" for f in FIELDS}
    return out


def save_weather(project_name: str, client: str, rows: List[Dict]) -> int:
    """Upsert the rows (dicts: date + any of FIELDS) in one transaction. Only the fields a row
    carries are written: a field it leaves out keeps its stored value (a key given as "" clears
    it, as the dialog does), so a caller that passes only some readings never wipes the rest.
    A row with all nine text fields empty is skipped (an existing row is left alone).
    Raises RuntimeError, changing nothing, if the table is missing, this is an away machine, or a
    row has an end / time value but the table lacks those columns.
    Returns the number of rows written."""
    from shared.away_mode import away_active
    if away_active():
        raise RuntimeError("Away machine: weather cannot be saved here.")
    if not table_ready():
        raise RuntimeError("visit_weather table is missing: run scripts\\add_report_tables.py --apply.")
    new_ok = new_columns_ready()
    if not new_ok and any((r.get(f) or "").strip() for r in rows for f in NEW_FIELDS):
        raise RuntimeError(NEW_COLUMNS_MSG)
    todo = [r for r in rows if any((r.get(f) or "").strip() for f in FIELDS)]
    if not todo:
        return 0
    usable = list(FIELDS) if new_ok else [f for f in FIELDS if f not in NEW_FIELDS]
    now = datetime.now().isoformat(timespec="seconds")
    conn = sqlite3.connect(str(paths.OBSERVATUM_DB))
    try:
        with conn:
            for r in todo:
                given = [f for f in usable if f in r]          # only what this row carries
                sql = (f"INSERT INTO visit_weather (project_name, client, date, "
                       f"{''.join(c + ', ' for c in given)}updated_at) "
                       f"VALUES (?,?,?,{'?,' * len(given)}?) "
                       "ON CONFLICT(project_name, client, date) DO UPDATE SET "
                       + "".join(f"{c}=excluded.{c}, " for c in given) + "updated_at=excluded.updated_at")
                conn.execute(sql, (project_name or "", client or "", r["date"],
                                   *[(r.get(f) or "").strip() for f in given], now))
    finally:
        conn.close()
    return len(todo)


# ---- text helpers --------------------------------------------------------------------------

_RANGE = re.compile(r"(?<=\d)\s*[-–]\s*(?=\d)")
_TIME = re.compile(r"^(\d{1,2})\s*[:.]\s*(\d{2})$|^(\d{1,2})(\d{2})$")


def _time(text: str) -> Optional[str]:
    """'930' / '9.30' / '9:30' / '09:30' -> '09:30'; None if not a valid 24-hour time."""
    m = _TIME.match((text or "").strip())
    if not m:
        return None
    h, mi = int(m.group(1) or m.group(3)), int(m.group(2) or m.group(4))
    return f"{h:02d}:{mi:02d}" if h < 24 and mi < 60 else None


def is_time_ok(text: str) -> bool:
    """True for a blank or a valid 24-hour time."""
    return not (text or "").strip() or _time(text) is not None


def with_unit(kind: str, text: str) -> str:
    """The cell as typed, with its unit added: temperature 30 - 32 -> "30–32 °C", wind 1 - 2 ->
    "Beaufort 1–2", cloud 1 - 3 -> "1–3 oktas". Number ranges take an en dash. A unit already
    there is not added again; a blank cell stays blank. kind "time" gives hh:mm (anything that is
    not a valid time stays as typed); "notes" (or any other kind) is left as typed."""
    s = (text or "").strip()
    if not s:
        return s
    if kind == "time":
        return _time(s) or s
    if kind not in ("temperature", "wind", "cloud"):
        return s
    s = _RANGE.sub("–", s)
    if kind == "temperature":
        s = re.sub(r"\s*°?\s*C$", "", s, flags=re.I) if re.search(r"\d\s*°?\s*C$", s, re.I) else s
        return f"{s} °C"
    if kind == "wind":
        s = re.sub(r"^beaufort\s*", "", s, flags=re.I)
        return f"Beaufort {s}"
    s = re.sub(r"\s*oktas?$", "", s, flags=re.I)
    return f"{s} okta" if s in ("0", "1") else f"{s} oktas"


# the number part must be a number or a number range ("16", "16.5", "16–19", "-2"), so typed
# text such as "Beaufort 2 gusting 5" or "light, 3 oktas" is never cut up (review 1 Dec)
_NUM = r"(-?\d+(?:\.\d+)?(?:\s*[–-]\s*-?\d+(?:\.\d+)?)?)"
_UNITS = (("temp", re.compile(rf"^{_NUM}\s*°\s*C$", re.I)),
          ("wind", re.compile(rf"^beaufort\s+{_NUM}$", re.I)),
          ("cloud", re.compile(rf"^{_NUM}\s*(oktas?)$", re.I)))


def _split(text: str):
    """(unit kind, number part, unit word) for a value ending in a known unit, else None."""
    for kind, rx in _UNITS:
        m = rx.match(text)
        if m:
            return kind, m.group(1).strip(), (m.group(2) if kind == "cloud" else "")
    return None


def start_end_text(start: str, end: str) -> str:
    """One cell for start and end: "14 °C" + "17 °C" -> "14 → 17 °C"; "Beaufort 1" + "Beaufort 2" ->
    "Beaufort 1 → 2"; "3 oktas" + "5 oktas" -> "3 → 5 oktas" (the unit word follows the end value).
    Blank end, or end equal to start: the start as typed. Blank start: the end as typed.
    Values that do not share a unit: "start → end" as typed."""
    s, e = (start or "").strip(), (end or "").strip()
    if not e or e == s:
        return s
    if not s:
        return e
    a, b = _split(s), _split(e)
    if a and b and a[0] == b[0]:
        if a[0] == "temp":
            return f"{a[1]} {ARROW} {b[1]} °C"
        if a[0] == "wind":
            return f"Beaufort {a[1]} {ARROW} {b[1]}"
        return f"{a[1]} {ARROW} {b[1]} {b[2]}"
    return f"{s} {ARROW} {e}"
