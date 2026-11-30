"""Session header model + helpers for DataEntry -- pure Python, NO Qt import.

Controlled-vocab sourcing (methods/stage/sex), kept Qt-free so it can be unit-tested
without a GUI.
"""
from __future__ import annotations


# ---- controlled-vocabulary sourcing -----------------------------------------

# The fallbacks are the suite's own lists (shared\vocab.py), not a second copy: a private
# list here once wrote "Pitfall trap" and "Sweep net" beside Observatum's spellings (30 Nov 2026).
from shared.vocab import SAMPLE_METHOD_OPTIONS as FALLBACK_METHODS  # noqa: E402
from shared.vocab import STAGE_OPTIONS as FALLBACK_STAGES  # noqa: E402
from shared.vocab import SEX_OPTIONS as FALLBACK_SEXES  # noqa: E402  (one sex list, R13)


def load_vocab(attr: str, fallback):
    """Return (values, source). Try Observatum's src.utils.constants.<attr>; else fallback."""
    for modpath in ("src.utils.constants", "Observatum.src.utils.constants"):
        try:
            mod = __import__(modpath, fromlist=[attr])
            vals = getattr(mod, attr, None)
            if vals:
                return list(vals), f"{modpath}.{attr}"
        except Exception:
            continue
    return list(fallback), f"fallback ({attr} not found)"


def load_methods():
    return load_vocab("SAMPLE_METHOD_OPTIONS", FALLBACK_METHODS)


def load_stages():
    return load_vocab("STAGE_OPTIONS", FALLBACK_STAGES)


def load_sexes():
    return load_vocab("SEX_OPTIONS", FALLBACK_SEXES)
