"""vocab -- the suite's shared controlled lists (R13, 24 Oct 2026; stage and method 30 Nov 2026).

One sex list for every entry point (Add Specimen, Quick Entry, Data Entry, the observation
import check). A blank choice is added where a drop-down needs one: SEX_CHOICES.

Stage and method moved here from Observatum's constants on 30 Nov 2026: Data Entry had its own
fallback method list with other spellings ("Pitfall trap", "Sweep net"), which is how 742
records came to say "Pitfall trap" beside Observatum's "Pitfall Trap". One list now.
"""
from __future__ import annotations

import re

SEX_OPTIONS = ["Female", "Male", "Mixed", "Not recorded"]
SEX_CHOICES = [""] + SEX_OPTIONS        # for drop-downs that allow leaving it blank

# iRecord Stage/Life stage termlist ('Pre-adult' and 'Mine', both used in iRecord's own records,
# added 2 Dec 2026, Wil; 'Mine' sits beside 'Leaf-mine', both kept)
STAGE_OPTIONS = [
    '', 'Adult', 'Teneral', 'Pupa', 'Larva', 'Immature', 'Pre-adult', 'Nymph',
    'Larval web', 'Larval case', 'Leaf-mine', 'Mine', 'Egg', 'Other',
    'Exuvia', 'Flowering', 'Fruiting', 'Gall', 'Not recorded',
    'Spawn', 'Vegetative', 'Juvenile', 'Tadpole', 'Nest',
    'Mature', 'Seedling'
]

# iRecord Sample Method termlist (from https://irecord.org.uk), plus Wil's own methods (Flight
# Interception Trap to Direct Search, from Data Entry's old private list; added 30 Nov 2026)
SAMPLE_METHOD_OPTIONS = [
    '', 'Unknown', 'Field Observation', 'Quadrat', 'Transect', 'Net',
    'Pitfall Trap', 'Flight Interception Trap', 'Malaise Trap', 'Water Trap', 'Yellow Pan Trap',
    'Suction Sample', 'Hand Search', 'Sieving', 'Grubbing', 'Direct Search', 'Light Trap', 'Transect Section', 'Parent sample',
    'Child sample', 'Timed Count', 'Timed Count Count', 'TreeInitialRegistration',
    'TreeVisit', 'Garden Bird Survey count', 'Visit', 'Seasearch buddy pair',
    'Seasearch habitat', 'Grid square', 'MV Light', 'Actinic Light',
    'Daytime observation', 'Dusking', 'Attracted to a lighted window',
    'Sugaring', 'Wine Roping', 'Beating tray', 'Pheromone trap',
    'Other method (add comment)'
]

# iRecord's recorder-certainty choices; uploads and Data Entry store "Certain" when none is given
CERTAINTY_OPTIONS = ["Certain", "Likely", "Uncertain"]
DEFAULT_CERTAINTY = "Certain"

_LISTS = {"stage": STAGE_OPTIONS, "method": SAMPLE_METHOD_OPTIONS, "sex": SEX_OPTIONS,
          "certainty": CERTAINTY_OPTIONS}


def _fold(v) -> str:
    return " ".join(str(v).split()).casefold()


def standard(field: str, value) -> str:
    """The list's own spelling of a stage / method / sex / certainty typed in any case or
    spacing ('adult' -> 'Adult', 'pitfall  trap' -> 'Pitfall Trap'); a value not on the list
    comes back trimmed as typed (off_list then flags it); blank or None -> ''. (3 Dec 2026)"""
    v = "" if value is None else " ".join(str(value).split())
    if not v:
        return ""
    for item in _LISTS[field]:
        if item and _fold(item) == _fold(v):
            return item
    return v


def off_list(field: str, value) -> bool:
    """True when a stage / method / sex value is filled in but not on its list (exact spelling;
    F121, 30 Nov 2026). Blank is never off the list."""
    v = "" if value is None else str(value)
    return bool(v.strip()) and v not in _LISTS[field]


# Trap names: the short forms are "FIT n" and "Pitfall n" (Wil, 1 Dec 2026). Older entries say
# "Fit 3" and "Pit 1"; Data Entry writes them the standard way as they are typed or pasted.
_TRAP_SHORT = {"fit": "FIT", "pit": "Pitfall", "pitfall": "Pitfall"}
_TRAP_RE = re.compile(r"^\s*(fit|pit|pitfall)\s*(\d+[a-z]?)\s*$", re.IGNORECASE)


def tidy_trap(value):
    """'Fit 3' / 'fit3' -> 'FIT 3'; 'Pit 1' / 'pitfall 1' -> 'Pitfall 1'. Anything else (an own
    name such as 'P4 Pit 3', blank, None) comes back as it was given."""
    if value is None:
        return None
    m = _TRAP_RE.match(str(value))
    if not m:
        return value
    return f"{_TRAP_SHORT[m.group(1).lower()]} {m.group(2)}"


__all__ = ["SEX_OPTIONS", "SEX_CHOICES", "STAGE_OPTIONS", "SAMPLE_METHOD_OPTIONS", "CERTAINTY_OPTIONS",
           "DEFAULT_CERTAINTY", "off_list", "standard", "tidy_trap"]
