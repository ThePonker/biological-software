"""survey_keys -- the reference check's survey key ("project year") and its duplicate guard.

scripts/reference_figures.json keys each survey as "<project> <year>", with no client. Two clients
with the same project and year would share a key and one would overwrite the other, so the checks
stop instead. The keys themselves are not changed. No Qt.
"""
from __future__ import annotations


def survey_key(project) -> str:
    """The key reference_figures.json uses: project name and survey year."""
    return f"{project.project_name} {project.survey_year}"


def duplicate_key_message(projects) -> str:
    """"" when every survey key is made by one client; otherwise one line per shared key:
    "two clients share 'X 2025' -- the reference check cannot tell them apart"."""
    clients = {}
    for p in projects:
        clients.setdefault(survey_key(p), set()).add((getattr(p, "client", "") or "").strip())
    return "\n".join(f"two clients share '{k}' -- the reference check cannot tell them apart"
                     for k, c in clients.items() if len(c) > 1)
