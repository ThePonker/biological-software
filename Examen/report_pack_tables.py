"""
Examen -- the data behind the report pack's tables (see report_pack).

Figures come from the report model (the workbook read back); this module only picks and shapes
them. The record lines for the species accounts and the visit dates come from the same records
the workbook's occurrence sentences use: the survey's WHERE clause is workbook_export's own
(_survey_where), and a Data Entry preview reads the job's staged rows.
"""
import re
import sqlite3
from datetime import date

import paths
from Examen.report_model import plain
from Examen.taxonomic_summary import SAPROXYLIC_LABEL, TOTAL_LABEL
from Examen.workbook_export import UNCHECKED_NOTE, _survey_where
from shared.visit_weather import start_end_text

_ISO = re.compile(r"^(\d{4})-(\d{2})-(\d{2})")
MONTHS = ["January", "February", "March", "April", "May", "June", "July", "August",
          "September", "October", "November", "December"]


def long_date(iso) -> str:
    """'2026-06-26' -> '26 June 2026'; anything else as it is."""
    m = _ISO.match(str(iso or ""))
    if not m:
        return str(iso or "")
    try:
        d = date(int(m.group(1)), int(m.group(2)), int(m.group(3)))
    except ValueError:
        return str(iso)
    return f"{d.day} {MONTHS[d.month - 1]} {d.year}"


def survey_scope(detail, project, pooled_years):
    """(project_name, client, survey_year or None, preview_rows or None) as the workbook uses."""
    site = getattr(detail, "site", None)
    name = getattr(project, "project_name", "") or getattr(site, "site_name", "")
    client = getattr(project, "client", "") or getattr(site, "client", "")
    year = getattr(site, "survey_year", "") or None
    preview = getattr(detail, "preview_rows", None) if getattr(site, "preview_job", "") else None
    return name, client, (None if pooled_years else year), preview


def _query(sql_tail, cols, scope):
    name, client, year, _ = scope
    where, params = _survey_where(name, client, year)
    try:
        c = sqlite3.connect(f"file:{paths.OBSERVATUM_DB}?mode=ro", uri=True)
        try:
            return c.execute(f"SELECT {cols} FROM assessment_records WHERE {where} {sql_tail}",
                             params).fetchall()
        finally:
            c.close()
    except sqlite3.Error:
        return []


def _weather_keyed(weather) -> dict:
    """{(date, site): fields} from visit_weather.weather_rows, or from the older
    {date: fields} (site '')."""
    out = {}
    for k, v in (weather or {}).items():
        out[k if isinstance(k, tuple) else (k, "")] = v
    return out


def _site(v) -> str:
    return " ".join(str(v or "").split())


def _visits(scope, weather=None):
    """([(iso date, site, visit number text)], several). One row per day the survey's own
    records were made (a collaborator's contributed records are not visits) or that has
    weather saved for it in the survey year (a trap-setting day with no records still counts;
    3 Dec 2026). Sites are compared ignoring case and spacing; site is the day's real site
    (for the weather), or '' when there is none. several: some day has more than one site
    (doc 92 section 4.1), so the table shows a Site column and a row per day and site."""
    name, client, year, preview = scope
    if preview is not None:          # the job's rows and the survey's own (not contributed)
        triples = [(r[2], r[3], r[10]) for r in preview
                   if r[2] and not (len(r) > 11 and r[11])]
    else:
        triples = _query("AND date IS NOT NULL AND date != '' AND origin = 'own'",
                         "date, site_name, visit_number", scope)
    days, shown = {}, {}
    for d, site, v in triples:
        k = (d, _site(site).casefold())
        shown.setdefault(k[1], _site(site))
        nums = days.setdefault(k, [])
        v = str(v or "").strip()
        if v and v not in nums:
            nums.append(v)
    for (d, site) in _weather_keyed(weather):
        if d and (not year or str(d).startswith(str(year))):
            k = (d, _site(site).casefold())
            shown.setdefault(k[1], _site(site))
            days.setdefault(k, [])
    per_day = {}
    for d, s in days:
        if s:
            per_day.setdefault(d, set()).add(s)
    several = any(len(v) > 1 for v in per_day.values())
    if not several:                                   # one site a day: one row per day
        merged = {}
        for (d, _s), nums in days.items():
            have = merged.setdefault(d, [])
            have += [n for n in nums if n not in have]
        one = {d: next(iter(per_day.get(d, {""}))) for d in merged}
        return [(d, shown.get(one[d], ""), ", ".join(sorted(n))) for d, n in sorted(merged.items())], False
    # several sites: a weather row with no site stands for the day, not for a site of its own
    keep = {k: n for k, n in days.items() if k[1] or k[0] not in per_day}
    return [(d, shown.get(s, ""), ", ".join(sorted(n))) for (d, s), n in sorted(keep.items())], True


def visit_dates(scope, weather=None) -> list:
    """[(iso date, site, visit number text)] in date order (see _visits)."""
    return _visits(scope, weather)[0]


def visit_table(scope, weather) -> list:
    """Rows for Table 4.1: date, (site, when a day has several,) visit number,
    temperature, wind, cloud ('' where none); each weather cell is "start -> end" when an end
    reading is held. Times are not shown. `weather` is visit_weather.weather_rows (or the
    older {date: fields}). Each row's weather is its own site's, else the day's row with no
    site (shared.visit_weather.for_visit)."""
    from shared.visit_weather import for_visit
    keyed = _weather_keyed(weather)
    visits, many = _visits(scope, keyed)
    out = []
    for d, site, v in visits:
        w = for_visit(keyed, d, site)
        out.append([long_date(d)] + ([site] if many else []) + [
            v,
            start_end_text(w.get("temperature", ""), w.get("temperature_end", "")),
            start_end_text(w.get("wind", ""), w.get("wind_end", "")),
            start_end_text(w.get("cloud", ""), w.get("cloud_end", ""))])
    return out


def visit_heads(rows) -> tuple:
    """(headings, column widths in cm) for Table 4.1 rows from visit_table."""
    if rows and len(rows[0]) == 6:
        return (["Date", "Site", "Visit", "Temperature", "Wind", "Cloud"],
                [3.4, 3.0, 1.4, 3.0, 3.0, 2.6])
    return ["Date", "Visit", "Temperature", "Wind", "Cloud"], [4, 1.8, 3.4, 3.4, 3.4]


_WORDS = ["zero", "one", "two", "three", "four", "five", "six", "seven", "eight", "nine", "ten"]


def count_text(qty) -> str:
    """1 -> 'one' ... 10 -> 'ten'; larger as figures; anything held that is not a number as typed."""
    s = str(qty if qty is not None else "").strip()
    if not s:
        return ""
    try:
        f = float(s)
    except ValueError:
        return s
    if f == int(f):
        n = int(f)
        return _WORDS[n] if 1 <= n <= 10 else str(n)
    return s


_NO_METHOD = {"unknown", "not recorded", "other method (add comment)", "other method", "other"}


def method_text(method) -> str:
    """Lower case, keeping all-capital words (UV, MV) as they are; a placeholder such as
    'Unknown' or 'Other method (add comment)' says nothing to a reader and is left out."""
    if str(method or "").strip().lower() in _NO_METHOD:
        return ""
    words = str(method or "").strip().split()
    return " ".join(w if (len(w) > 1 and w.isupper()) else w.lower() for w in words)


def determiner_text(det) -> str:
    """'Falk, S.J.' -> 'S.J. Falk'; a name without a comma as typed; several names separated by
    ';' each turned round and joined with 'and'."""
    names = [n.strip() for n in str(det or "").split(";") if n.strip()]
    if len(names) > 1:
        return " and ".join(determiner_text(n) for n in names)
    s = names[0] if names else ""
    last, comma, first = s.partition(",")
    if comma and last.strip() and first.strip():
        return f"{first.strip()} {last.strip()}"
    return s


def _join(parts, last_word="and"):
    return parts[0] if len(parts) == 1 else ", ".join(parts[:-1]) + f" {last_word} " + parts[-1]


def record_sentence(records) -> str:
    """One sentence for a species' records, [(date, place, method, qty, determiner)] in date order:
    grouped by date and place, with method and count (and the determiner) per group; one
    determiner at the end when all the groups share it. '' when there are no records."""
    raw = {}                                      # (date, place) -> [(item, determiner)]
    for d, place, method, qty, det in records:
        key = (str(d or "").strip(), str(place or "").strip())
        item = ", ".join(b for b in (count_text(qty), method_text(method)) if b)
        raw.setdefault(key, []).append((item, determiner_text(det)))
    if not raw:
        return ""
    groups = {}                                   # (date, place) -> ([item], [determiner])
    for key, recs in raw.items():
        dets = {dt for _, dt in recs}
        if len(dets) == 1:                        # one determiner (or none) for the whole group
            groups[key] = ([i for i, _ in recs if i], [dt for dt in dets if dt])
        else:                                     # differing: each record keeps its own
            groups[key] = ([", ".join(b for b in (i, f"det. {dt}" if dt else "") if b)
                            for i, dt in recs if i or dt], [])
    all_dets = {tuple(v[1]) for v in groups.values()}
    shared = len(groups) > 1 and len(all_dets) == 1 and next(iter(all_dets)) != ()
    by_date = {}
    for (d, place), (items, dets) in groups.items():
        inner = list(items)
        if dets and not shared:
            inner.append("det. " + " and ".join(dets))
        by_date.setdefault(d, []).append(
            (place, f" ({'; '.join(inner)})" if inner else ""))
    clauses = []
    for d, places in by_date.items():
        bits = [((f"at {pl}" if pl else "") + extra).strip() for pl, extra in places]
        bits = [b for b in bits if b]
        clauses.append(" ".join(x for x in (f"on {long_date(d)}" if d else "",
                                            _join(bits) if bits else "") if x))
    clauses = [c for c in clauses if c]
    if not clauses:                    # records exist, but with no date, place, count or method
        return "Recorded (no date, place or method held)."
    if len(clauses) == 1:
        body = clauses[0]
    else:
        body = "; ".join(clauses[:-1]) + "; and " + clauses[-1]
    if shared:
        body += "; det. " + " and ".join(next(iter(all_dets)))
    return f"Recorded {body}."


def records_by_tvk(tvks, scope, merged=None) -> dict:
    """{tvk: one sentence} in date order (see record_sentence), from the same records as before.
    merged: {s.l. / aggregate TVK: species TVK}: records under the broad name join the
    species they are counted as (review 2 Dec 2026)."""
    merged = merged or {}
    _, _, _, preview = scope
    if preview is not None:
        rows = [(r[1], r[2], r[7], r[8], r[5], r[9]) for r in preview if r[1]]
    else:
        rows = _query("AND species_tvk IS NOT NULL",
                      "species_tvk, date, grid_ref, method, quantity, determiner", scope)
    by = {}
    for tvk, d, grid, method, qty, det in sorted(rows, key=lambda r: (r[1] or "", r[0] or "")):
        tvk = merged.get(tvk, tvk)
        if tvk in tvks:
            by.setdefault(tvk, []).append((d, grid, method, qty, det))
    return {tvk: record_sentence(recs) for tvk, recs in by.items()}


def group_table(rep) -> list:
    """Table 5.1 rows: [group, 'species (key species)']; totals row last (bold by label)."""
    table = dict(rep["tables"]).get("Taxonomic summary")
    rows = []
    if table:
        heads = table["heads"]
        g, t, k = heads.index("Group"), heads.index("Taxa"), heads.index("Spp. with status")
        for r in table["rows"]:
            if plain(r[g]) == SAPROXYLIC_LABEL:
                continue
            rows.append([plain(r[g]), f"{plain(r[t])} ({plain(r[k])})"])
        rows.sort(key=lambda r: r[0] == TOTAL_LABEL)
    return rows


def biotope_rows(rep) -> list:
    """Table 5.3 rows from the Habitats sheet: the broad-biotope lines only."""
    table = dict(rep["tables"]).get("Habitats")
    if not table:
        return []
    h = table["heads"]
    keep = [h.index(c) for c in ("Broad biotope", "Species", "Scoring", "SQI", "% national pool")]
    return [[r[i] if i < len(r) else "" for i in keep] for r in table["rows"]
            if r and plain(r[0])]


def sat_rows(rep):
    table = dict(rep["tables"]).get("Specific assemblage types")
    return (table["heads"], table["rows"]) if table else ([], [])


def figure(rep, label, default=""):
    for lab, value, _ in rep["figures"]:
        if lab == label:
            return value
    return default


def key_sentence(rep) -> str:
    """One sentence: Key Species total, with the status-only and revised figures where they
    differ (all read from the Summary rows)."""
    n, pct = figure(rep, "Key Species", 0), figure(rep, "% Key Species")
    so, so_pct = figure(rep, "Key Species (status only)", n), figure(rep, "% Key Species (status only)")
    rev, rev_pct = (figure(rep, "Key Species (status only, revised)", so),
                    figure(rep, "% Key Species (status only, revised)"))
    s = f"The survey recorded {n} Key Species ({pct} of the species recorded)"
    if so != n:
        s += (f", of which {so} ({so_pct}) are Key Species on rarity and threat status alone")
    if rev != so:
        s += (f"; {rev} ({rev_pct}) when species whose status is likely to be downgraded "
              "(shown in square brackets) are left out")
    rare = figure(rep, "Rare Key Species", 0)       # the Summary's own figure (telfer_tier)
    if isinstance(rare, (int, float)) and rare >= 1:
        s += (f", of which {rare} {'is a Rare Key Species' if rare == 1 else 'are Rare Key Species'}")
    s += "."
    texts = [plain(x[0]) for x in rep["figures"]] + [plain(b[0]) for b in rep["basis"]] + \
        [plain(a) for a in rep["attribution"]]
    if UNCHECKED_NOTE in texts:       # the workbook could not check the marks against Codex
        s += " " + UNCHECKED_NOTE
    return s


def _status_parts(cell) -> list:
    """[(code, applies)] of a Key Species status cell (plain text or the workbook's rich parts);
    square brackets (a status marked as likely to be downgraded) are dropped."""
    if isinstance(cell, list):
        pieces = [(t, a) for t, a in cell if t.strip(" ,")]
    else:
        pieces = [(t, True) for t in str(cell or "").split(",")]
    out = []
    for t, a in pieces:
        code = " ".join(t.strip(" ,").strip("[]").split())
        if code:
            out.append((code, a))
    return out


# Meanings Appendix A gives where presentation.status_name has none of its own (it returns the
# code itself for these). Report pack only (5 Dec 2026), so other screens keep their short labels.
APPENDIX_MEANINGS = {
    "Notable": "Nationally Notable (Notable A and B not distinguished)",
    "NE": "Not Evaluated",
    "UK BAP (research only)": "UK BAP priority species, for research only",
    "pRDB1": "Provisional Red Data Book 1",
    "pRDB2": "Provisional Red Data Book 2",
    "pRDB3": "Provisional Red Data Book 3",
    "pRDBK": "Provisional Red Data Book K",
    "pRDBI": "Provisional Red Data Book I",
}


def _meaning(code) -> str:
    from Examen.presentation import status_name
    name = status_name(code)
    return APPENDIX_MEANINGS.get(code, "") if name == code else name


def _codes(key_rows, col, applying: bool) -> list:
    """[code, meaning] for the codes of the status column `col`, in order of first appearance:
    applying=True those that apply in the survey's country (shown plain in Table 5.2), False
    those that appear only greyed (they apply in another part of the UK)."""
    order, applies = [], {}
    for r in key_rows:
        for code, a in _status_parts(r[col] if col < len(r) else ""):
            if code.lower().startswith("status held"):    # a note on the cell, not a code
                continue
            if code not in applies:
                order.append(code)
                applies[code] = False
            applies[code] = applies[code] or a
    return [[c, _meaning(c)] for c in order if applies[c] == applying]


def status_definition_rows(key_rows, col) -> list:
    """Appendix A rows [code, meaning] for the codes in the Key Species table's status column
    `col` that apply in the survey's country, in order of first appearance; meaning '' where the
    suite holds no name for the code. Codes Table 5.2 shows greyed (another country's list or
    law) are left to other_country_codes (5 Dec 2026)."""
    return _codes(key_rows, col, True)


def other_country_codes(key_rows, col) -> list:
    """[code, meaning] of the codes Table 5.2 shows only greyed: lists and laws of another part of
    the UK. Appendix A names them in one note, not as definitions for this site."""
    return _codes(key_rows, col, False)


def other_country_note(codes) -> str:
    """The note under Appendix A for the greyed codes; '' when there are none."""
    if not codes:
        return ""
    named = "; ".join(f"{c} ({m})" if m else c for c, m in codes)
    return ("Codes in grey italics in Table 5.2 apply in another part of the UK, not where this "
            f"survey was made, and are shown for information only: {named}.")


# The priority list that applies in each country (codex_repository's labels): its code in the
# status cell, and the heading the report pack gives it (review 3 Dec 2026: Wales has S7).
PRIORITY_LISTS = {
    "England": ("S41", "Species of Principal Importance (Section 41, NERC Act 2006)"),
    "Wales": ("Wales S7", "Species of Principal Importance (Section 7, Environment (Wales) Act 2016)"),
    "Scotland": ("SBL", "Scottish Biodiversity List species"),
    "Northern Ireland": ("NI Priority", "Northern Ireland Priority Species"),
}


def priority_list(jurisdiction) -> tuple:
    """(status code, caption) of the survey country's priority list; England's by default."""
    return PRIORITY_LISTS.get(jurisdiction or "England", PRIORITY_LISTS["England"])


def spi_rows(key_rows, i, jurisdiction="England") -> list:
    """Table rows [species, common name, status] of Key Species on the survey country's priority
    list, where it applies ('S41' in England, 'Wales S7' in Wales...; 'S41 (research only)' is
    not one). i: column index of each KEY_TABLE name."""
    code = priority_list(jurisdiction)[0]
    out = []
    for r in key_rows:
        parts = _status_parts(r[i["Conservation status"]])
        if any(c == code and a for c, a in parts):
            out.append([plain(r[i["Species"]]), plain(r[i["Common name"]]),
                        plain(r[i["Conservation status"]])])
    return out


def surveyors(scope) -> list:
    """The survey's own recorders, one name each by the People list's standard name (as written
    when the list is absent or does not know them), sorted and without repeats. A preview's rows
    carry no recorder, so it gives []."""
    if scope[3] is not None:
        return []
    rows = _query("AND origin = 'own' AND recorder IS NOT NULL AND recorder != ''",
                  "recorder", scope)
    from shared import people
    from shared.people_split import split_people
    known = people.People()
    try:
        c = sqlite3.connect(f"file:{paths.OBSERVATUM_DB}?mode=ro", uri=True)
        try:
            known = people.People.load(c)
        finally:
            c.close()
    except sqlite3.Error:
        pass
    names = set()
    for (text,) in rows:
        for part in split_people(text):
            pid = known.by_key.get(people.spelling_key(part))
            names.add(known.names[pid] if pid in known.names else part)
    return sorted(names)


def benchmark_sentence(summary, site_pct) -> str:
    """The benchmark sentence, or '' when no survey is included."""
    if not summary["n"]:
        return ""
    return (f"Across the {summary['n']} comparable surveys, the proportion of status-only Key "
            f"Species ranged from {summary['min']:.1f}% to {summary['max']:.1f}% (median "
            f"{summary['median']:.1f}%, interquartile range {summary['q1']:.1f}–"
            f"{summary['q3']:.1f}%); this site's figure is {site_pct}.")
