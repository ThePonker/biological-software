"""row_cleaning -- one rule for how a staged value is stored, whoever writes it (Round C, 3 Dec 2026).

The grid used to tidy each cell as it was typed (trim, ISO date, readable No. and VC, trap name)
while staging_repo.insert_row / update_row only tidied the trap, so rows written by anything
else -- the workbook loader, the specimen stager, the coming Excursio import -- skipped the rest
(deep dive M7). Now the grid and the repository both go through clean_value / clean_row.

    clean_value("date", "6.vi.2021")   -> "2021-06-06"
    clean_value("quantity", "c.20")    -> "c.20"   (kept as typed, flagged in the grid)
    clean_value("trap_number", "fit3") -> "FIT 3"
    clean_value("comment", "  ")       -> None

Pure Python, no Qt. VC from a grid ref needs the VC service: with_vc(row, vc_service).
"""
from __future__ import annotations

from typing import Dict, Optional

# flags are stored as given (0 / 1 / None); everything else is text or a number
UNTOUCHED = frozenset({"check_flag", "keep_flag"})


def clean_value(key: str, value):
    """The stored form of one staged value (see the module note)."""
    if key in UNTOUCHED or value is None:
        return value
    if key == "quantity":
        from DataEntry.commit_service import qty_as_typed
        return qty_as_typed(value)                     # whole number, else as typed; '' -> None
    sval = str(value).strip()
    if key == "vc_number":
        if not sval:
            return None
        from DataEntry.commit_service import read_vc
        ok, n = read_vc(sval)
        return n if ok else sval                       # unreadable: kept as typed, flagged
    if key == "date":
        from DataEntry import date_utils
        return date_utils.normalise(sval) or None
    if key == "trap_number":
        from shared.vocab import tidy_trap
        return tidy_trap(sval) or None
    return sval or None


def clean_row(data: Optional[Dict]) -> Dict:
    """Every value of a row through clean_value (keys are not checked here)."""
    return {k: clean_value(k, v) for k, v in (data or {}).items()}


def with_vc(data: Dict, vc_service) -> Dict:
    """The row with its VC worked out from its grid ref by the suite's one rule
    (shared/vc_rule.py): a cleared or unplaceable grid ref clears the VC. With no grid_ref key
    in the row, or a grid ref and no VC service to check it, the row comes back as it was."""
    if "grid_ref" not in data:
        return data
    from shared.vc_rule import vc_fields
    out = dict(data)
    out.update(vc_fields(vc_service, data.get("grid_ref")) or {})
    return out


__all__ = ["clean_value", "clean_row", "with_vc", "UNTOUCHED"]
