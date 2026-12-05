# ==========================================================
# PERMANENT FILE - DO NOT DELETE
# Every project in Biological Software depends on this file.
# Deleting it will break Observatum, Examen, Curator, etc.
# ==========================================================

from pathlib import Path
import os


def _resolve_root():
    # An explicit BIOSOFT_ROOT wins (10 Nov 2026): tests run scripts in a child process against a
    # temporary root, and until now a code folder that has its own data\ (Wil's) was used instead,
    # so those children read the live data. Nothing in the suite sets it for normal use.
    env_root = os.environ.get('BIOSOFT_ROOT')
    if env_root:
        p = Path(env_root)
        if (p / 'data').is_dir():
            return p
    candidate = Path(__file__).resolve().parent
    if (candidate / 'data').is_dir():
        return candidate
    home = Path.home()
    for name in ['Biological Software', 'Biological_Software']:
        for base in [home / 'OneDrive', home / 'Documents', home]:
            p = base / name
            if (p / 'data').is_dir():
                return p
    raise FileNotFoundError('Cannot find Biological Software root.')


ROOT = _resolve_root()


# Away machine (18 Oct 2026): a laptop that only reads. The marker file is local, never in
# OneDrive. On such a machine DATA_DIR is a local copy (shared/away_mode.py builds it), never
# ROOT/data, so nothing can write to the live, synced data folder.
def _away_base():
    base = os.environ.get('LOCALAPPDATA')
    return (Path(base) if base else Path.home() / 'AppData' / 'Local') / 'Flauna'


AWAY_MARKER     = _away_base() / 'away_machine.json'
AWAY_DATA_DIR   = _away_base() / 'away_data'
try:
    AWAY_MODE = AWAY_MARKER.is_file()
except OSError:
    AWAY_MODE = False
AWAY_MANIFEST   = AWAY_DATA_DIR / 'manifest.json'

DATA_DIR        = AWAY_DATA_DIR if AWAY_MODE else ROOT / 'data'
MAPS_DIR        = DATA_DIR / 'maps'
OBSERVATUM_DB   = DATA_DIR / 'observatum.db'
UKSI_DB         = DATA_DIR / 'uksi.db'
PANTHEON_DB     = DATA_DIR / 'pantheon.db'
CODEX_DB        = DATA_DIR / 'codex.db'
VC_LOOKUP_DB    = DATA_DIR / 'vc_lookup.db'
EXAMEN_DB       = DATA_DIR / 'examen.db'
MUNIA_DB = DATA_DIR / "munia.db"
GAMIFICATION_DB = DATA_DIR / 'gamification.db'
LECTOR_DB       = DATA_DIR / 'lector.db'       # Lector's BHL store (INF4, 10 Oct 2026)
VC_SPLITS_DB    = DATA_DIR / 'vc_splits.db'    # built by scripts/build_vc_splits.py (INF4)
VC_GEOJSON      = MAPS_DIR / 'vc_brc_wgs84.geojson'
SAVED_FILTERS   = DATA_DIR / 'saved_filters.json'
JNCC_DIR        = DATA_DIR / 'conservation-designations-20260609'
OBSERVATUM_DIR  = ROOT / 'Observatum'
EXAMEN_DIR      = ROOT / 'Examen'
CURATOR_DIR     = ROOT / 'Curator'
TABELLA_DIR     = ROOT / 'Tabella'
MUNIA_DIR       = ROOT / 'Munia'
SCRIPTS_DIR     = ROOT / 'scripts'
LAUNCHERS_DIR   = ROOT / 'launchers'
DOCS_DIR        = ROOT / 'docs'


def db_path(filename):
    return DATA_DIR / filename


# Photo library (13 Oct 2026, photos B2/B3). Paths inside it are stored relative to MEDIA_ROOT
# with '/' separators. BIOSOFT_MEDIA_ROOT overrides it (tests, another PC).
MEDIA_ROOT      = Path(os.environ.get('BIOSOFT_MEDIA_ROOT')
                       or (Path.home() / 'OneDrive' / 'Documents' / 'Media'))
PHOTOS_LIFE     = MEDIA_ROOT / 'Photos' / 'Life'
# Flauna's job folders: Jobs\<financial year>\<job>, each with Data, Site Photos, Report...
# (Wil, 3 Dec 2026). Data Entry's Edit details starts its folder picker here.
FLAUNA_JOBS_DIR = Path(os.environ.get('BIOSOFT_JOBS_DIR')
                       or (Path.home() / 'OneDrive' / 'Documents' / 'FLAUNA' / 'Jobs'))
PHOTO_MOVES_DIR = DATA_DIR / 'photo_moves'   # one log per re-det move (apps), reversible
