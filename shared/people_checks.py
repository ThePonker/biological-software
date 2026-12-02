"""people_checks -- near-duplicate people in a seed, to be checked by hand (People list, 2 Dec 2026).

Two seeded people with the same first initial whose surnames differ by at most 2 letters, or whose
surname words are the same set in another order ("Toller Van" / "Van Toller" / "Toller"), are listed
for Wil to merge on the People page. Nothing is merged here. No Qt, no database.
"""
from __future__ import annotations

import re
from collections import defaultdict
from itertools import combinations

_PARTICLES = frozenset(("van", "von", "de", "der", "den", "le", "la", "du", "di", "da", "st", "mac", "mc"))


def _words(text: str) -> list[str]:
    return [w for w in (re.sub(r"[^a-z]", "", w.lower()) for w in re.split(r"[ \-]+", text)) if w]


def surname_words(spelling: str, reading=None) -> list[str]:
    """The surname words of a spelling: the part before the comma, or the last word of 'Forename Surname'."""
    sp = reading(spelling) if reading else spelling
    if "," in sp:
        return _words(sp.partition(",")[0])
    ws = _words(sp)
    return ws[-1:]


def edits(a: str, b: str, limit: int = 2) -> int:
    """Edit distance between a and b, or limit + 1 once it is certainly more."""
    if abs(len(a) - len(b)) > limit:
        return limit + 1
    prev = list(range(len(b) + 1))
    for i, ca in enumerate(a, 1):
        cur = [i]
        for j, cb in enumerate(b, 1):
            cur.append(min(prev[j] + 1, cur[j - 1] + 1, prev[j - 1] + (ca != cb)))
        if min(cur) > limit:
            return limit + 1
        prev = cur
    return prev[-1]


def near_duplicates(people, reading=None) -> list[dict]:
    """people: [{"standard_name", "spellings", "key": (surname, initial)}]. Returns problem entries."""
    by_initial = defaultdict(list)
    for p in people:
        sets = {tuple(sorted(surname_words(s, reading))) for s in p["spellings"]}
        sets.add(tuple(sorted(_words(p["key"][0]))))
        by_initial[p["key"][1]].append((p, {s for s in sets if s}))
    out = []
    for group in by_initial.values():
        for (a, sa), (b, sb) in combinations(group, 2):
            ka, kb = a["key"][0], b["key"][0]
            same_words = any(x == y or [w for w in x if w not in _PARTICLES] == [w for w in y if w not in _PARTICLES] != []
                             for x in sa for y in sb)
            if ka != kb and edits(ka, kb) <= 2:
                why = "surnames differ by 2 letters or fewer"
            elif same_words:
                why = "same surname words in another order"
            else:
                continue
            out.append({"reason": f"possible duplicate: {why}", "standard_name": f"{a['standard_name']}  /  {b['standard_name']}",
                        "spellings": list(a["spellings"]) + list(b["spellings"])})
    return out
