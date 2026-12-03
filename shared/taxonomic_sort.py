"""taxonomic_sort -- the suite's one taxonomic sort key (moved from Observatum's constants, Round D,
3 Dec 2026).

    taxonomic_sort_key = (insect order position * 1,000,000) + UKSI sort_code

Insect orders in the conventional British sequence (Bradley & Fletcher / Kloet & Hincks); any
other order (spiders, woodlice...) is position 99, so it follows the insects, still in UKSI
order. Observatum's src/utils/constants.py imports these names from here.
"""
from __future__ import annotations

INSECT_ORDER_POSITION = {
    "Archaeognatha":  1,   # Bristletails
    "Zygentoma":      2,   # Silverfish
    "Ephemeroptera":  3,   # Mayflies
    "Odonata":        4,   # Dragonflies & Damselflies
    "Plecoptera":     5,   # Stoneflies
    "Dermaptera":     6,   # Earwigs
    "Orthoptera":     7,   # Grasshoppers & Crickets
    "Dictyoptera":    8,   # Cockroaches
    "Mantodea":       9,   # Mantises
    "Phasmatodea":   10,   # Stick Insects
    "Embioptera":    11,   # Webspinners
    "Psocoptera":    12,   # Barklice
    "Phthiraptera":  13,   # Lice
    "Hemiptera":     14,   # True Bugs
    "Thysanoptera":  15,   # Thrips
    "Megaloptera":   16,   # Alderflies
    "Raphidioptera": 17,   # Snakeflies
    "Neuroptera":    18,   # Lacewings
    "Coleoptera":    19,   # Beetles
    "Strepsiptera":  20,   # Twisted-wing Parasites
    "Mecoptera":     21,   # Scorpionflies
    "Siphonaptera":  22,   # Fleas
    "Diptera":       23,   # True Flies
    "Trichoptera":   24,   # Caddisflies
    "Lepidoptera":   25,   # Moths & Butterflies
    "Hymenoptera":   26,   # Bees, Wasps & Ants
}


def compute_taxonomic_sort_key(order_name: str, sort_code: int) -> int:
    """Compute composite taxonomic sort key from order name and UKSI sort_code."""
    order_pos = INSECT_ORDER_POSITION.get(order_name, 99)
    return (order_pos * 1000000) + (sort_code or 0)


__all__ = ["INSECT_ORDER_POSITION", "compute_taxonomic_sort_key"]
