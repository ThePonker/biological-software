"""vocab -- the suite's shared controlled lists (R13, 24 Oct 2026; stage and method 30 Nov 2026).

One sex list for every entry point (Add Specimen, Quick Entry, Data Entry, the observation
import check). A blank choice is added where a drop-down needs one: SEX_CHOICES.

Stage and method moved here from Observatum's constants on 30 Nov 2026: Data Entry had its own
fallback method list with other spellings ("Pitfall trap", "Sweep net"), which is how 742
records came to say "Pitfall trap" beside Observatum's "Pitfall Trap". One list now.
"""
from __future__ import annotations

SEX_OPTIONS = ["Female", "Male", "Mixed", "Not recorded"]
SEX_CHOICES = [""] + SEX_OPTIONS        # for drop-downs that allow leaving it blank

# iRecord Stage/Life stage termlist
STAGE_OPTIONS = [
    '', 'Adult', 'Teneral', 'Pupa', 'Larva', 'Immature', 'Nymph',
    'Larval web', 'Larval case', 'Leaf-mine', 'Egg', 'Other',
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

_LISTS = {"stage": STAGE_OPTIONS, "method": SAMPLE_METHOD_OPTIONS, "sex": SEX_OPTIONS}


def off_list(field: str, value) -> bool:
    """True when a stage / method / sex value is filled in but not on its list (exact spelling;
    F121, 30 Nov 2026). Blank is never off the list."""
    v = "" if value is None else str(value)
    return bool(v.strip()) and v not in _LISTS[field]


__all__ = ["SEX_OPTIONS", "SEX_CHOICES", "STAGE_OPTIONS", "SAMPLE_METHOD_OPTIONS", "off_list"]
