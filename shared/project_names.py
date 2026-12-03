"""project_names -- THE rule for tidying a project or client name before it is stored.

Leading and trailing spaces are removed ("Derby " and "Derby" were two surveys in Examen; Wil,
2 Dec 2026). Spaces inside the name are left alone. Blank is None. Used by Data Entry's jobs, the
commit, the import wizard, Mark as Commercial and the project rename. No Qt.
"""
from __future__ import annotations

from typing import Optional


def tidy_name(value) -> Optional[str]:
    """Strip the ends only (not inner spaces). None or blank gives None."""
    return (str(value).strip() or None) if value is not None else None
