"""Weather and times for each survey visit of a project (Round A, Nov 2026; start/end Dec 2026).

One row per project + client + date + site in observatum.db visit_weather (made by
scripts/add_report_tables.py; site_name added by scripts/upgrade_db_20261203.py, 3 Dec 2026:
a job that covers several sites on one day keeps one weather row for each). Rows saved before
the site was kept have site_name '' and stand for every site of that day. Text is stored as typed ("30-32 C", "Beaufort 1-2", "1-3 oktas").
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


def _ro(db=None):
    return sqlite3.connect(f"file:{db or paths.OBSERVATUM_DB}?mode=ro", uri=True)


def db_path_of(conn) -> Optional[str]:
    """The file a connection is open on (None for an in-memory or unreadable one), so a dialog
    that reads through its own connection saves to the same database."""
    try:
        for _seq, name, file in conn.execute("PRAGMA database_list"):
            if name == "main":
                return file or None
    except sqlite3.Error:
        pass
    return None


def _columns(conn) -> set:
    return {r[1] for r in conn.execute("PRAGMA table_info(visit_weather)")}


def _has_table(conn) -> bool:
    return conn.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='visit_weather'"
                        ).fetchone() is not None


def table_ready(db=None) -> bool:
    """True when visit_weather exists in observatum.db (or in `db`, a database path)."""
    try:
        conn = _ro(db)
        try:
            return _has_table(conn)
        finally:
            conn.close()
    except sqlite3.Error:
        return False


def new_columns_ready(db=None) -> bool:
    """True when visit_weather has the end-of-visit and time columns."""
    try:
        conn = _ro(db)
        try:
            return set(NEW_FIELDS) <= _columns(conn)
        finally:
            conn.close()
    except sqlite3.Error:
        return False


# ---- the site column (3 Dec 2026) ----------------------------------------------------------

SITE_COLUMN = "site_name"
CREATE_WITH_SITE = """CREATE TABLE {name} (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        project_name TEXT NOT NULL,
        client TEXT NOT NULL DEFAULT '',
        date TEXT NOT NULL,
        site_name TEXT NOT NULL DEFAULT '',
        temperature TEXT NOT NULL DEFAULT '',
        wind TEXT NOT NULL DEFAULT '',
        cloud TEXT NOT NULL DEFAULT '',
        notes TEXT NOT NULL DEFAULT '',
        updated_at TEXT,
        temperature_end TEXT NOT NULL DEFAULT '',
        wind_end TEXT NOT NULL DEFAULT '',
        cloud_end TEXT NOT NULL DEFAULT '',
        start_time TEXT NOT NULL DEFAULT '',
        end_time TEXT NOT NULL DEFAULT '',
        UNIQUE(project_name, client, date, site_name))"""
OLD_TABLE = "visit_weather_before_site_20261203"     # the old table is kept, renamed, never dropped


def site_column_needed(conn) -> bool:
    """True when visit_weather exists without site_name (scripts/upgrade_db_20261203.py)."""
    return _has_table(conn) and SITE_COLUMN not in _columns(conn)


def add_site_column(conn) -> int:
    """Rebuild visit_weather with site_name in its key. The old table is renamed to OLD_TABLE
    and kept; every row is copied with site_name ''. The caller owns the transaction and the
    backup. Returns the rows copied."""
    have = _columns(conn)
    conn.execute(f"ALTER TABLE visit_weather RENAME TO {OLD_TABLE}")
    conn.execute(CREATE_WITH_SITE.format(name="visit_weather"))
    cols = ["id", "project_name", "client", "date", "notes", "updated_at"] + \
        [f for f in FIELDS if f != "notes" and f in have]
    n = conn.execute(f"INSERT INTO visit_weather ({', '.join(cols)}) "
                     f"SELECT {', '.join(cols)} FROM {OLD_TABLE}").rowcount
    old = conn.execute(f"SELECT COUNT(*) FROM {OLD_TABLE}").fetchone()[0]
    if n != old:
        raise RuntimeError(f"visit_weather: copied {n} of {old} rows")
    return n


def site_ready(conn_or_db=None) -> bool:
    try:
        conn = conn_or_db if isinstance(conn_or_db, sqlite3.Connection) else _ro(conn_or_db)
    except sqlite3.Error:
        return False
    try:
        return _has_table(conn) and SITE_COLUMN in _columns(conn)
    except sqlite3.Error:
        return False
    finally:
        if conn is not conn_or_db:
            conn.close()


def _norm_site(site) -> str:
    return " ".join(str(site or "").split())


def weather_rows(project_name: str, client: str, db=None) -> Dict[tuple, Dict]:
    """(date, site) -> {every field in FIELDS}; site '' for a row that stands for the whole day
    (saved before sites were kept, or with no site). {} if the table is missing."""
    try:
        conn = _ro(db)
    except sqlite3.Error:
        return {}
    try:
        if not _has_table(conn):
            return {}
        have = _columns(conn)
        cols = [f for f in FIELDS if f in have]
        site = SITE_COLUMN if SITE_COLUMN in have else "''"
        rows = conn.execute(
            f"SELECT date, {site}, {', '.join(cols)} FROM visit_weather "
            "WHERE project_name=? AND client=?", (project_name or "", client or "")).fetchall()
    except sqlite3.Error:
        return {}
    finally:
        conn.close()
    out = {}
    for r in rows:
        got = dict(zip(cols, r[2:]))
        out[(r[0], _norm_site(r[1]))] = {f: got.get(f) or "" for f in FIELDS}
    return out


def for_visit(rows: Dict[tuple, Dict], date: str, site: str = "") -> Dict:
    """The weather for one visit: its own site's row (site compared ignoring case and spacing),
    else the day's row with no site, else {}."""
    want = _norm_site(site).casefold()
    if want:
        for (d, s), fields in rows.items():
            if d == date and _norm_site(s).casefold() == want:
                return fields
    return rows.get((date, "")) or {}


def weather_for(project_name: str, client: str, dates: Optional[Iterable[str]] = None,
                db=None) -> Dict[str, Dict]:
    """date (ISO) -> {every field in FIELDS}; {} if the table is missing. Columns the table
    does not have yet read as "". Where a day has rows for several sites, the day's row with
    no site is given, else the first site's in name order (weather_rows gives them all)."""
    want = set(dates) if dates is not None else None
    out: Dict[str, Dict] = {}
    for (d, site), fields in sorted(weather_rows(project_name, client, db).items()):
        if want is not None and d not in want:
            continue
        if d not in out or site == "":
            out[d] = fields
    return out


def save_weather(project_name: str, client: str, rows: List[Dict], db=None) -> int:
    """Upsert the rows (dicts: date + any of FIELDS) in one transaction. Only the fields a row
    carries are written: a field it leaves out keeps its stored value (a key given as "" clears
    it, as the dialog does), so a caller that passes only some readings never wipes the rest.
    A row with all nine text fields empty is skipped (an existing row is left alone).
    Raises RuntimeError, changing nothing, if the table is missing, this is an away machine, or a
    row has an end / time value but the table lacks those columns.
    `db` is the database path to write (default observatum.db): the dialog passes the one it reads
    from, so a standalone copy is never mixed with the live database.
    Returns the number of rows written."""
    from shared.away_mode import away_active
    if away_active():
        raise RuntimeError("Away machine: weather cannot be saved here.")
    if not table_ready(db):
        raise RuntimeError("visit_weather table is missing: run scripts\\add_report_tables.py --apply.")
    new_ok = new_columns_ready(db)
    if not new_ok and any((r.get(f) or "").strip() for r in rows for f in NEW_FIELDS):
        raise RuntimeError(NEW_COLUMNS_MSG)
    todo = [r for r in rows if any((r.get(f) or "").strip() for f in FIELDS)]
    if not todo:
        return 0
    with_site = site_ready(db)
    if not with_site and any(_norm_site(r.get(SITE_COLUMN)) for r in todo):
        raise RuntimeError("visit_weather has no site column: run scripts\\upgrade_db_20261203.py "
                           "--apply (close the apps first).")
    usable = list(FIELDS) if new_ok else [f for f in FIELDS if f not in NEW_FIELDS]
    key = ["project_name", "client", "date"] + ([SITE_COLUMN] if with_site else [])
    now = datetime.now().isoformat(timespec="seconds")
    conn = sqlite3.connect(str(db or paths.OBSERVATUM_DB))
    try:
        # a site already held under another case or spacing keeps its stored spelling, so one
        # site never gets two rows for a day ("Fleetmoss" / "fleetmoss")
        held = {}
        if with_site:
            for d, s_ in conn.execute("SELECT date, site_name FROM visit_weather WHERE project_name=? "
                                      "AND client=?", (project_name or "", client or "")):
                held.setdefault((d, _norm_site(s_).casefold()), s_)
        with conn:
            for r in todo:
                given = [f for f in usable if f in r]          # only what this row carries
                sql = (f"INSERT INTO visit_weather ({', '.join(key)}, "
                       f"{''.join(c + ', ' for c in given)}updated_at) "
                       f"VALUES ({'?,' * len(key)}{'?,' * len(given)}?) "
                       f"ON CONFLICT({', '.join(key)}) DO UPDATE SET "
                       + "".join(f"{c}=excluded.{c}, " for c in given) + "updated_at=excluded.updated_at")
                site = _norm_site(r.get(SITE_COLUMN))
                site = held.get((r["date"], site.casefold()), site)
                kv = [project_name or "", client or "", r["date"]] + ([site] if with_site else [])
                conn.execute(sql, (*kv, *[(r.get(f) or "").strip() for f in given], now))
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
