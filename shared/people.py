"""people -- the People list: every spelling of a name mapped to one person's standard name (2 Dec 2026).

Names are spelled many ways ("Heeney, Wil", "Wil Heeney", "W J Heeney"). iRecord's records must keep
iRecord's spelling (a sync would write them back), so nothing stored in observations, specimens and so
on is ever changed. The list maps each spelling to a standard name ("Heeney, W.J.") for display,
filtering and suggestions. Two tables in observatum.db: people and people_spellings (CREATE_* below;
scripts/add_people_tables.py makes and fills them). No Qt.

    people = People.load(conn)          # empty when the tables are missing
    people.standard("Heeney, Wil. Lamin, John")      -> "Heeney, W.J.; Lamin, J.L."
    people.spellings_matching("Heeney, W.J.")        -> every spelling of that person

The edit helpers (rename, move_spelling, merge, attach, new_person) each run in one transaction,
raise PeopleError (a ValueError) when they refuse, and never delete a row.
"""
from __future__ import annotations

import re
from collections import Counter, defaultdict
from datetime import date

from shared import recorder_names as rn
from shared.people_split import SURNAME as _SURNAME, pair_forename_first, split_people  # noqa: F401  (split_people re-exported)

CREATE_PEOPLE = """CREATE TABLE IF NOT EXISTS people (
    id INTEGER PRIMARY KEY,
    standard_name TEXT NOT NULL UNIQUE,
    note TEXT,
    created_at TEXT DEFAULT CURRENT_TIMESTAMP,
    updated_at TEXT)"""
CREATE_SPELLINGS = """CREATE TABLE IF NOT EXISTS people_spellings (
    spelling TEXT NOT NULL,
    spelling_key TEXT NOT NULL UNIQUE,
    person_id INTEGER NOT NULL REFERENCES people(id))"""

# where names are kept (recording_scheme is out of stage 1: ~8,700 spellings)
PLACES = [("observations", "recorder"), ("observations", "determiner"),
          ("specimens", "collector"), ("specimens", "determiner"),
          ("contributed_observations", "recorder"), ("contributed_observations", "determiner"),
          ("entry_staging", "recorder"), ("entry_staging", "determiner")]

STD = re.compile(r"^[A-Z][A-Za-z'\-]+(?: [A-Z][A-Za-z'\-]+)*, (?:[A-Z]\.)+$")
# Wil's standards (2 Dec 2026): (surname, first initial) -> standard name
FIXED = {("heeney", "w"): "Heeney, W.J.", ("lamin", "j"): "Lamin, J.L.", ("luff", "m"): "Luff, M.L."}
_MAX_VARIANTS = 500       # a search matching more spellings than this falls back to the plain search


class PeopleError(ValueError):
    """An edit was refused; the message says why."""


def spelling_key(spelling) -> str:
    """The spelling lower-cased with whitespace and full stops removed. The comma is kept: it
    says which word is the surname ("Thomas, James" is not "Thomas James"; review 2 Dec 2026)."""
    return re.sub(r"[\s.]+", "", str(spelling or "").lower()).strip(",")


def tables_ready(conn) -> bool:
    have = {r[0] for r in conn.execute("SELECT name FROM sqlite_master WHERE type='table'")}
    return "people" in have and "people_spellings" in have


# ---- the loaded list -----------------------------------------------------------------------------
class People:
    """The list, loaded once. Empty (everything unknown) when the tables are missing."""

    def __init__(self):
        self.names = {}                    # person id -> standard name
        self.spellings = defaultdict(list)  # person id -> [spelling]
        self.by_key = {}                   # spelling_key -> person id

    @classmethod
    def load(cls, conn) -> "People":
        return cls.load_with(lambda q, p=(): conn.execute(q, p).fetchall())

    @classmethod
    def load_with(cls, execute) -> "People":
        """execute(sql, params) -> rows: lets a repository load it through its own reader."""
        me = cls()
        try:
            have = {r[0] for r in execute("SELECT name FROM sqlite_master WHERE type='table'", ())}
            if "people" not in have or "people_spellings" not in have:
                return me
            for pid, name in execute("SELECT id, standard_name FROM people", ()):
                me.names[pid] = name
            for sp, key, pid in execute("SELECT spelling, spelling_key, person_id FROM people_spellings", ()):
                me.spellings[pid].append(sp)
                me.by_key[key] = pid
        except Exception:
            return cls()
        return me

    def __bool__(self) -> bool:
        return bool(self.by_key)

    def is_known(self, part) -> bool:
        return spelling_key(part) in self.by_key

    def standard(self, text) -> str:
        """Each person in the field shown by standard name when known, else as written; joined '; '.
        When no part is known (or the list is not set up) the text comes back exactly as stored."""
        if text is None:
            return ""
        out, known = [], False
        for part in self._parts(text):
            pid = self.by_key.get(spelling_key(part))
            known = known or pid in self.names
            out.append(self.names[pid] if pid in self.names else part)
        return "; ".join(out) if known else str(text)

    def _parts(self, text) -> list:
        """split_people, plus 'Wil Heeney, John Lamin' cut in two when the whole is not a known
        spelling and one of the two is (see people_split.pair_forename_first)."""
        out = []
        for part in split_people(text):
            pair = None if spelling_key(part) in self.by_key else pair_forename_first(part)
            if pair and any(spelling_key(x) in self.by_key for x in pair):
                out += pair
            else:
                out.append(part)
        return out

    def spellings_matching(self, search) -> set[str]:
        """Every spelling and standard name of each person whose standard name or any spelling
        contains the search (case-insensitive)."""
        s = str(search or "").strip().lower()
        found = set()
        if not s:
            return found
        for pid, name in self.names.items():
            sps = self.spellings.get(pid, [])
            if s in name.lower() or any(s in x.lower() for x in sps):
                found.add(name)
                found.update(sps)
        return found

    def variants(self, search) -> list[str]:
        """The search itself, then the other spellings it stands for (no duplicates, any case)."""
        s = str(search or "")
        out, seen = [s], {s.lower()}
        extra = self.spellings_matching(s) if self else set()
        if len(extra) > _MAX_VARIANTS:
            return out
        for v in sorted(extra):
            if v.lower() not in seen:
                seen.add(v.lower())
                out.append(v)
        return out

    def match_terms(self, search) -> tuple[list[str], list[str]]:
        """(contains, whole) for a search: spellings matched as part of a value, and surname-only
        spellings ("Smith") that match only a value equal to them. What the user typed stays a
        contains search; a surname-only spelling that came from the list never over-matches
        ("Smith" must not find "Smith, Mark; Jones, P." or "Smithson")."""
        vs = self.variants(search)
        contains, whole = vs[:1], []
        for v in vs[1:]:
            (whole if is_surname_only(v) else contains).append(v)
        return contains, whole

    def recorder_sql(self, column: str, search) -> tuple[str, list]:
        """('(col LIKE ? OR ... OR lower(replace(col,' ','')) = ?)', params): the search or any other
        spelling; a surname-only spelling matches only the whole value (ignoring case and spacing)."""
        contains, whole = self.match_terms(search)
        parts = [f"{column} LIKE ?" for _ in contains] + [f"LOWER(REPLACE({column}, ' ', '')) = ?" for _ in whole]
        return "(" + " OR ".join(parts) + ")", [f"%{v}%" for v in contains] + [_squash(v) for v in whole]

    def recorder_filter(self, search):
        """A function(recorder) -> bool, the same match as recorder_sql, worked out once."""
        contains, whole = self.match_terms(search)
        contains, whole = [v.lower() for v in contains], {_squash(v) for v in whole}
        return lambda recorder: (any(v in str(recorder or "").lower() for v in contains)
                                 or _squash(recorder) in whole)

    def exact_spellings(self, text) -> list[str]:
        """text, plus every other spelling of the person when text is a spelling in the list
        (the Filter Wizard's whole-value chips)."""
        pid = self.by_key.get(spelling_key(text))
        out = [str(text)]
        if pid in self.names:
            seen = {out[0].lower()}
            for v in [self.names[pid], *self.spellings.get(pid, [])]:
                if v.lower() not in seen:
                    seen.add(v.lower())
                    out.append(v)
        return out


def _squash(text) -> str:
    """Lower case with spaces removed: how a whole-value match ignores case and spacing."""
    return str(text or "").replace(" ", "").lower()


def is_surname_only(spelling) -> bool:
    """One word, no initials or full stops ("Smith"); not "Smith, M.", "M Smith" or "WJH"."""
    w = str(spelling or "").split()
    return len(w) == 1 and w[0].isalpha() and not (w[0].isupper() and len(w[0]) <= 3)


def phone_pack_names(conn) -> list[dict]:
    """[{"standard": ..., "spellings": [...]}] sorted by standard name, for the phone app.
    Empty when the list is not set up; people with no spellings are left out."""
    people = People.load(conn)
    rows = [{"standard": name, "spellings": sorted(people.spellings[pid], key=str.lower)}
            for pid, name in people.names.items() if people.spellings.get(pid)]
    return sorted(rows, key=lambda r: (r["standard"].lower(), r["standard"]))


# ---- the names in the data -----------------------------------------------------------------------
def part_counts(conn) -> Counter:
    """part -> uses, over every name field in PLACES (a field with three people counts each once)."""
    counts = Counter()
    for table, col in PLACES:
        cols = {r[1] for r in conn.execute(f"PRAGMA table_info({table})")}
        if col not in cols:
            continue
        for value, n in conn.execute(
                f"SELECT {col}, COUNT(*) FROM {table} WHERE {col} IS NOT NULL AND {col} <> '' GROUP BY {col}"):
            for part in split_people(value):
                counts[part] += n
    return counts


def resolve_pairs(counts: Counter, known) -> Counter:
    """counts with each 'Forename Surname, Forename Surname' part cut in two when one of the two
    is known (known(part) -> bool); the rest unchanged."""
    out = Counter()
    for part, n in counts.items():
        pair = pair_forename_first(part)
        if pair and not known(part) and any(known(x) for x in pair):
            for x in pair:
                out[x] += n
        else:
            out[part] += n
    return out


def unmatched(conn, people, counts=None) -> list[tuple[str, int]]:
    """[(part, uses)] with no spelling_key in the list, most used first."""
    counts = part_counts(conn) if counts is None else counts
    counts = resolve_pairs(counts, lambda x: spelling_key(x) in people.by_key)
    rows = [(p, n) for p, n in counts.items() if spelling_key(p) and spelling_key(p) not in people.by_key]
    return sorted(rows, key=lambda r: (-r[1], r[0]))


def _initials(rest: str) -> str:
    out = ""
    for w in rest.replace(".", ". ").split():
        w = w.strip(".")
        if w and w[0].isalpha():
            out += "".join(f"{c.upper()}." for c in (w if w.isupper() and len(w) <= 3 else w[0]))
    return out


def build_standard(part: str) -> str:
    """'Luff, Martin' -> 'Luff, M.'; 'Keith Lugg' -> 'Lugg, K.'; 'David M Green' -> 'Green, D.M.'"""
    part = " ".join(part.split())
    if "," in part:
        sur, _c, rest = part.partition(",")
    else:
        words = part.split()
        sur, rest = words[-1], " ".join(words[:-1])
    sur = sur.strip()
    if sur.isupper() or sur.islower():
        sur = sur.title()
    return f"{sur}, {_initials(rest)}"


def _first_name(part: str) -> str:
    """The spelled-out first name in a part ('' for initials)."""
    part = _reading(part)
    rest = part.partition(",")[2].split() if "," in part else part.split()[:-1]
    w = rest[0].strip(".") if rest else ""
    return w.lower() if len(w) > 1 and not w.isupper() else ""


_SURNAME_DOT = re.compile(rf"^({_SURNAME})\.\s+((?:[A-Z]\.?\s?)+)$")


def _reading(part: str) -> str:
    """The part as 'Surname, Initials' for grouping when it is written 'Lamin. J.'."""
    m = _SURNAME_DOT.match(part)
    return f"{m.group(1)}, {m.group(2).strip()}" if m else part


def seed(conn) -> tuple[list[dict], list[dict]]:
    """(people rows, problems), computed only. A row: standard_name, spellings (most used first), uses."""
    counts = part_counts(conn)
    # a two-person run ('Wil Heeney, John Lamin') is cut in two only when one of the two is a
    # person found elsewhere on their own (review 2 Dec: 'Lloyd Jones, Mary Ann' is one person)
    # "found alone" means this exact spelling stands on its own somewhere (review 2 Dec: the looser
    # surname + initial would let "Lee Jones" cut "Lloyd Jones, Mary Ann" in two)
    alone = {spelling_key(p) for p in counts if not pair_forename_first(p)}
    counts = resolve_pairs(counts, lambda x: spelling_key(x) in alone and not pair_forename_first(x))
    groups = defaultdict(list)
    for part, n in counts.items():
        if rn.parsed(_reading(part)) and spelling_key(part):
            groups[rn.person_key(_reading(part))].append((part, n))
    order = sorted(groups.items(), key=lambda kv: (-sum(n for _p, n in kv[1]), kv[0]))
    rows, problems, used, taken, keys = [], [], set(), set(), []
    for key, parts in order:
        parts.sort(key=lambda pn: (-pn[1], pn[0]))
        std = FIXED.get(key) or next((p for p, _n in parts if STD.match(p)), None) or build_standard(parts[0][0])
        spellings = [p for p, _n in parts]
        names = {_first_name(p) for p in spellings} - {""}
        if std in used:
            problems.append({"reason": f"standard name {std} is already given to another group; not seeded",
                             "standard_name": std, "spellings": spellings})
            continue
        used.add(std)
        keep, seen = [], set()
        for sp in [*spellings, std]:
            k = spelling_key(sp)
            if k in taken and k not in seen:
                problems.append({"reason": f"spelling {sp!r} reads the same as one already given to "
                                 "another person; not added -- attach it on the People page",
                                 "standard_name": std, "spellings": [sp]})
                continue
            if k not in seen:
                seen.add(k)
                keep.append(sp)
        taken |= seen
        rows.append({"standard_name": std, "spellings": keep, "uses": sum(n for _p, n in parts)})
        keys.append(key)
        if len(names) > 1:
            problems.append({"reason": "two different first names: " + ", ".join(sorted(names)),
                             "standard_name": std, "spellings": spellings})
    from shared.people_checks import near_duplicates
    problems += near_duplicates([dict(r, key=k) for r, k in zip(rows, keys)], _reading)
    return rows, problems


# ---- edits (one transaction each; never delete a row) --------------------------------------------
def _guard(conn):
    if not tables_ready(conn):
        raise PeopleError("The People list is not set up yet.")


def _name_of(conn, pid) -> str:
    row = conn.execute("SELECT standard_name FROM people WHERE id=?", (pid,)).fetchone()
    if not row:
        raise PeopleError(f"No person with id {pid}.")
    return row[0]


def _name_taken(conn, name: str, person_id=None) -> bool:
    """True when a person who still has spellings is called `name`. A person emptied by a merge
    gives the name up: it is renamed "<name> (merged)" -- never deleted (Wil, 2 Dec: merging the
    Van Toller forms the wrong way round left "Van Toller, S." unusable)."""
    for oid, has in conn.execute(
            "SELECT p.id, EXISTS(SELECT 1 FROM people_spellings s WHERE s.person_id = p.id) FROM people p "
            "WHERE lower(p.standard_name) = lower(?) AND p.id IS NOT ?", (name, person_id)).fetchall():
        if has:
            return True
        conn.execute("UPDATE people SET standard_name = standard_name || ' (merged, ' || id || ')', "
                     "updated_at = CURRENT_TIMESTAMP WHERE id = ?", (oid,))
    return False


def rename(conn, person_id: int, new_standard: str) -> str:
    new = " ".join(str(new_standard or "").split())
    if not new:
        raise PeopleError("The standard name cannot be empty.")
    _guard(conn)
    old = _name_of(conn, person_id)
    with conn:
        other = _name_taken(conn, new, person_id)
        owner = conn.execute("SELECT person_id FROM people_spellings WHERE spelling_key=?",
                             (spelling_key(new),)).fetchone()
        if other or (owner and owner[0] != person_id):
            raise PeopleError(f"Another person already has the name {new}.")
        conn.execute("UPDATE people SET standard_name=?, updated_at=CURRENT_TIMESTAMP WHERE id=?", (new, person_id))
        if not owner:
            conn.execute("INSERT INTO people_spellings (spelling, spelling_key, person_id) VALUES (?,?,?)",
                         (new, spelling_key(new), person_id))
    return f"Renamed {old} to {new}."


def move_spelling(conn, key: str, to_person_id: int) -> str:
    _guard(conn)
    to_name = _name_of(conn, to_person_id)
    with conn:
        row = conn.execute("SELECT spelling, person_id FROM people_spellings WHERE spelling_key=?", (key,)).fetchone()
        if not row:
            raise PeopleError("That spelling is not in the list.")
        if row[1] == to_person_id:
            return f"{row[0]} is already with {to_name}."
        conn.execute("UPDATE people_spellings SET person_id=? WHERE spelling_key=?", (to_person_id, key))
        conn.execute("UPDATE people SET updated_at=CURRENT_TIMESTAMP WHERE id IN (?,?)", (to_person_id, row[1]))
    return f"Moved {row[0]} to {to_name}."


def merge(conn, from_id: int, into_id: int) -> str:
    """Move every spelling of from_id to into_id. The from-person's row is kept, with a note."""
    _guard(conn)
    if from_id == into_id:
        raise PeopleError("Choose a different person to merge into.")
    from_name, into_name = _name_of(conn, from_id), _name_of(conn, into_id)
    with conn:
        n = conn.execute("UPDATE people_spellings SET person_id=? WHERE person_id=?", (into_id, from_id)).rowcount
        conn.execute("UPDATE people SET note=?, updated_at=CURRENT_TIMESTAMP WHERE id=?",
                     (f"merged into {into_name} on {date.today().isoformat()}", from_id))
        conn.execute("UPDATE people SET updated_at=CURRENT_TIMESTAMP WHERE id=?", (into_id,))
    return f"Merged {from_name} into {into_name} ({n} spellings moved)."


def attach(conn, spelling: str, person_id: int) -> str:
    text, key = " ".join(str(spelling or "").split()), spelling_key(spelling)
    if not key:
        raise PeopleError("That spelling is empty.")
    _guard(conn)
    name = _name_of(conn, person_id)
    with conn:
        if conn.execute("SELECT 1 FROM people_spellings WHERE spelling_key=?", (key,)).fetchone():
            raise PeopleError(f"{text} is already in the list.")
        conn.execute("INSERT INTO people_spellings (spelling, spelling_key, person_id) VALUES (?,?,?)",
                     (text, key, person_id))
        conn.execute("UPDATE people SET updated_at=CURRENT_TIMESTAMP WHERE id=?", (person_id,))
    return f"Attached {text} to {name}."


def new_person(conn, standard: str, spellings=()) -> int:
    """Add a person with these spellings (and the standard name itself); returns the new id."""
    std = " ".join(str(standard or "").split())
    if not std:
        raise PeopleError("The standard name cannot be empty.")
    _guard(conn)
    with conn:
        if _name_taken(conn, std):
            raise PeopleError(f"Another person already has the name {std}.")
        wanted = {}
        for sp in [std, *spellings]:
            k = spelling_key(sp)
            if k and k not in wanted:
                wanted[k] = " ".join(str(sp).split())
        for k, sp in wanted.items():
            if conn.execute("SELECT 1 FROM people_spellings WHERE spelling_key=?", (k,)).fetchone():
                raise PeopleError(f"{sp} already belongs to someone in the list.")
        pid = conn.execute("INSERT INTO people (standard_name, updated_at) VALUES (?, CURRENT_TIMESTAMP)",
                           (std,)).lastrowid
        conn.executemany("INSERT INTO people_spellings (spelling, spelling_key, person_id) VALUES (?,?,?)",
                         [(sp, k, pid) for k, sp in wanted.items()])
    return pid
