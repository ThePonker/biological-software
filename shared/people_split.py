"""people_split -- cut one name field into the people in it (People list, 2 Dec 2026). No Qt.

Conservative: where a split is doubtful the piece is kept whole.
"""
from __future__ import annotations

import re

from shared import recorder_names as rn

SURNAME = r"[A-Z][A-Za-z'\-]+(?: [A-Z][A-Za-z'\-]+)*"
SURNAME_ONLY = re.compile(rf"^{SURNAME}$")
_RUN_ON = re.compile(rf"\.\s+(?=(?:{SURNAME}),\s|(?:{SURNAME})\.\s)")   # "Wil. Lamin, John", "Wil. Lamin. J"
_INITIALS = re.compile(r"^(?:[A-Za-z]\.)+$")


def _drop_dot(part: str) -> str:
    words = part.split()
    if part.endswith(".") and words and not _INITIALS.match(words[-1]):
        return part[:-1].rstrip()
    return part


def _split_pairs(piece: str) -> list[str]:
    """(a) 'Heeney, W.J., Lamin, J.' -> two names; whole when the pieces are not clean pairs."""
    toks = [t.strip() for t in piece.split(", ")]
    if len(toks) < 4 or len(toks) % 2:
        return [piece]
    pairs = [f"{toks[i]}, {toks[i + 1]}" for i in range(0, len(toks), 2)]
    if all(SURNAME_ONLY.match(toks[i]) for i in range(0, len(toks), 2)) and all(rn.parsed(p) for p in pairs):
        return pairs
    return [piece]


_PARTICLES = frozenset(("le", "la", "de", "van", "von", "der", "den", "du", "di", "da", "st", "mc", "mac"))


def _split_forename_first(piece: str) -> list[str]:
    """(c) 'Wil Heeney, John Lamin, Katy Potts' -> three names, only when every piece is two or
    three words that read as 'Forename Surname' and there are three or more of them: two pieces
    may be one person with a two-word surname ('Lloyd Jones, Mary Ann'; review 2 Dec 2026), so
    'Le Brun, Jane', 'Smith, John' and 'Lloyd Jones, Mary Ann' stay whole."""
    toks = [t.strip() for t in piece.split(", ")]
    if len(toks) < 3 or any(not 2 <= len(t.split()) <= 3 for t in toks):
        return [piece]
    if toks[0].split()[0].lower().strip(".") in _PARTICLES:
        return [piece]
    if all(rn.parsed(t) and t.split()[-1].isalpha() and len(t.split()[-1]) > 1 for t in toks):
        return toks
    return [piece]


def pair_forename_first(piece: str):
    """'Wil Heeney, John Lamin' -> ['Wil Heeney', 'John Lamin'] as a CANDIDATE only (None when it
    does not read that way). Two pieces may also be one person with a two-word surname ('Lloyd
    Jones, Mary Ann'), so callers split only when one of the two is already a known person
    (shared.people: seed, People.standard, unmatched)."""
    toks = [t.strip() for t in piece.split(", ")]
    if len(toks) != 2 or any(not 2 <= len(t.split()) <= 3 for t in toks):
        return None
    if toks[0].split()[0].lower().strip(".") in _PARTICLES:
        return None
    if all(rn.parsed(t) and t.split()[-1].isalpha() and len(t.split()[-1]) > 1 for t in toks):
        return toks
    return None


def _split_run_on(piece: str) -> list[str]:
    """(b) 'Heeney, Wil. Lamin, John' -> two names, cutting only after a 'Surname, Forename'."""
    parts, start = [], 0
    for m in _RUN_ON.finditer(piece):
        left = piece[start:m.start() + 1]
        if ", " in left and rn.parsed(_drop_dot(left.strip())):
            parts.append(left)
            start = m.end()
    if not parts:
        return [piece]
    parts.append(piece[start:])
    return parts


_FORENAME_SURNAME = re.compile(r"^[A-Z][a-z'\-]+(?: (?:[A-Z]\.?|[A-Z][a-z'\-]+)){1,2}$")
_INITIALS_SURNAME = re.compile(r"^(?:(?:[A-Z]\.){1,3}|[A-Z]{1,3})\s*[A-Z][a-z'\-]+$|^[A-Z]\.? [A-Z][a-z'\-]+$")
_INITIAL_COMMA_SURNAME = re.compile(r"^([A-Z])\.?, ([A-Z][a-z'\-]+)\.?$")     # "G, Legg" -> "Legg, G."
_BARE_INITIALS = re.compile(r"^(?:[A-Z]\.?){1,3}$")                         # "K", "K." -- no surname
_PLUS = re.compile(r"\s+\+\s+")
_LEADING_AND = re.compile(r"^(?:and|&)\s+", re.IGNORECASE)


def _split_dot_forename(piece: str) -> list[str]:
    """'Meg Skinner. Keith Lugg' -> two names: cut at '. ' when a whole name comes before it and
    'Forename Surname' (two or three capitalised words) after it."""
    for m in re.finditer(r"\.\s+", piece):
        left, right = piece[:m.start()].strip(), piece[m.end():].strip()
        words = left.split()
        if (words and len(words[-1].strip(".")) > 1 and rn.parsed(left)
                and (", " in left or 2 <= len(words) <= 3)
                and (_FORENAME_SURNAME.match(right) or _INITIALS_SURNAME.match(right)
                     or _INITIAL_COMMA_SURNAME.match(right))
                and len(right.split()[-1].strip(".")) > 1):
            return [left, right]
    return [piece]


def _tidy_short_forms(parts: list[str]) -> list[str]:
    """Two short forms iRecord holds (Wil, 2 Dec 2026):
    "G, Legg" is the initial before the surname -> "Legg, G.";
    "K & B Lugg" shares one surname -> "K Lugg" and "B Lugg" (a bare initial takes the surname of
    the "Initial Surname" straight after it)."""
    out = []
    for i, p in enumerate(parts):
        m = _INITIAL_COMMA_SURNAME.match(p)
        if m:
            p = f"{m.group(2)}, {m.group(1)}."
        elif _BARE_INITIALS.match(p) and i + 1 < len(parts) and _INITIALS_SURNAME.match(parts[i + 1]):
            p = f"{p.rstrip('.')} {parts[i + 1].split()[-1]}"
        out.append(p)
    return out


def split_people(text) -> list[str]:
    """The people in one name field (conservative: a doubtful split keeps the piece whole)."""
    out = []
    for piece in (q.strip(" ,") for p in rn.split_names(text) for q in _PLUS.split(p)):
        parts = [p for a in _split_pairs(piece) for b in _split_forename_first(a) for c in _split_run_on(b) for p in _split_dot_forename(c)]
        if len(parts) > 1:
            parts = [_drop_dot(" ".join(p.split())) for p in parts]
        parts = [_LEADING_AND.sub("", " ".join(p.split())).strip(" ,") for p in parts]
        out += [p for p in parts if p]
    return _tidy_short_forms(out)


