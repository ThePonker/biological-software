"""specimen_redet -- a record re-determined after commit, and the specimens linked to it (F129).

Specimens take a record's species only when they are made. When the record's species is changed
later (Observation Data > Edit), Observatum asks whether its linked specimens should follow
(Wil, 30 Nov 2026). These are the two database steps; the question itself is asked by
Observatum/src/views/observations/specimen_redet_prompt.py. No Qt here.
"""
from __future__ import annotations

from typing import Iterable, List, Tuple

# The taxonomy a specimen copies from its record (the same columns Add Specimen sets).
TAXON_FIELDS = ("species_name", "species_tvk", "common_name", "order_name", "family",
                "subfamily", "superfamily", "taxonomic_sort_key", "taxon_group")


def linked_to_update(conn, observation_id: int) -> List[Tuple[int, str]]:
    """[(specimen id, its species name)] for specimens linked to this record whose species is
    not the record's: a different name, or a different TVK where both have one."""
    rec = conn.execute("SELECT species_name, species_tvk FROM observations WHERE id = ?",
                       (observation_id,)).fetchone()
    if not rec:
        return []
    name, tvk = (rec[0] or "").strip(), (rec[1] or "").strip()
    out = []
    for sid, sname, stvk in conn.execute(
            "SELECT id, species_name, species_tvk FROM specimens WHERE observation_id = ? ORDER BY id",
            (observation_id,)):
        other_tvk = bool(tvk and (stvk or "").strip() and (stvk or "").strip() != tvk)
        if other_tvk or (sname or "").strip() != name:
            out.append((sid, sname or ""))
    return out


def follow_record(conn, observation_id: int, specimen_ids: Iterable[int],
                  with_determiner: bool = False) -> int:
    """Give these specimens (only those linked to this record) the record's species and
    taxonomy, and its determiner when with_determiner. Commits. Returns how many changed."""
    ids = [int(i) for i in specimen_ids]
    if not ids:
        return 0
    fields = TAXON_FIELDS + (("determiner",) if with_determiner else ())
    rec = conn.execute(f"SELECT {', '.join(fields)} FROM observations WHERE id = ?",
                       (observation_id,)).fetchone()
    if not rec:
        return 0
    sets = ", ".join(f"{f} = ?" for f in fields)
    marks = ",".join("?" * len(ids))
    cur = conn.execute(
        f"UPDATE specimens SET {sets}, updated_at = datetime('now') "
        f"WHERE observation_id = ? AND id IN ({marks})", (*rec, observation_id, *ids))
    conn.commit()
    return cur.rowcount


__all__ = ["TAXON_FIELDS", "linked_to_update", "follow_record"]
