"""
Build a NEW, EMPTY Observatum database (new install, or a practice copy).

Never touches an existing database: --out is required, must not exist, and must not be
inside the suite's data folder or be any of the suite's database paths. Nothing is deleted
or overwritten. (The old reset behaviour was retired on 24 Oct 2026; the reset scripts are
in _archive\\reset_scripts_20261024.)

Usage:
    py -3.14 scripts\\reset_database.py --out C:\\Temp\\practice\\observatum.db

This will:
1. Create all tables with the current schema (the same one the live database has: see
   scripts\\check_fresh_schema.py, which compares the two)
2. Create all indexes
3. Insert default settings only (NO test data)

The schema pieces that the app itself maintains (photo links, Data Entry staging, hidden
records, sync conflicts, iRecord exported, family notes, species aliases) are created by the
app's own ensure_schema code, not copied here.
"""

import sqlite3
import argparse
import sys; sys.path.insert(0, str(__import__("pathlib").Path(__file__).resolve().parent.parent))
import paths
from pathlib import Path
import sys
from shared import photo_links as _photo_links


# =============================================================================
# CONFIGURATION
# =============================================================================



# =============================================================================
# TABLE CREATION SQL
# =============================================================================

CREATE_OBSERVATIONS = """
CREATE TABLE IF NOT EXISTS observations (
    -- Primary key
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    
    -- External identity (iRecord/NBN)
    irecord_id INTEGER UNIQUE,
    record_key TEXT,
    external_key TEXT,
    event_id TEXT,
    collection_code TEXT,
    dataset_name TEXT,
    institution_code TEXT,
    source TEXT,
    
    -- Species identification
    species_name TEXT NOT NULL,
    species_tvk TEXT,
    common_name TEXT,
    order_name TEXT,
    family TEXT,
    kingdom TEXT,
    taxon_group TEXT,
    taxon_rank TEXT,
    identification_qualifier TEXT,
    identification_remarks TEXT,
    recorder_certainty TEXT,
    
    -- Date
    date TEXT NOT NULL,
    date_type TEXT DEFAULT 'D',
    
    -- Location - grid reference
    grid_ref TEXT,
    grid_precision INTEGER,
    vice_county TEXT,
    vc_number INTEGER,
    site_name TEXT,
    site_name_local TEXT,
    
    -- Location - coordinates
    latitude REAL,
    longitude REAL,
    geodetic_datum TEXT,
    location_id TEXT,
    location_remarks TEXT,
    georeference_verification_status TEXT,
    
    -- People
    recorder TEXT,
    determiner TEXT,
    verifier TEXT,
    verified_on TEXT,
    
    -- Occurrence details
    sex TEXT,
    stage TEXT,
    quantity INTEGER DEFAULT 1,
    individual_count INTEGER,
    organism_quantity TEXT,
    organism_quantity_type TEXT,
    zero_abundance INTEGER DEFAULT 0,
    method TEXT,
    observation_type TEXT,
    basis_of_record TEXT DEFAULT 'HumanObservation',
    occurrence_status TEXT DEFAULT 'present',
    
    -- Notes and comments
    comment TEXT,
    internal_notes TEXT,
    sample_comment TEXT,
    -- Sub-location / sampling context (internal; excluded from iRecord export)
    sub_location TEXT,
    trap_number TEXT,
    visit_number TEXT,
    biotope TEXT,
    
    -- Verification
    verification_status TEXT,
    verification_status_2 TEXT,
    automated_checks TEXT,
    
    -- Record management
    record_type TEXT DEFAULT 'Personal',
    project_name TEXT,
    client TEXT,
    embargo_status TEXT,
    embargo_until TEXT,
    
    -- Metadata
    licence TEXT,
    rights_holder TEXT,
    images TEXT,
    sensitive INTEGER DEFAULT 0,
    sensitive_site TEXT,
    sensitive_output_map_ref TEXT,
    input_on_date TEXT,
    last_edited_date TEXT,
    
    -- Import tracking

    import_notes TEXT,
    -- Sync management
    sync_status TEXT DEFAULT 'active',
    never_upload_to_irecord INTEGER DEFAULT 0,

    superfamily TEXT,
                subfamily TEXT,
    taxonomic_sort_key INTEGER,
    -- iRecord sync keys (NEW)
    observatum_key TEXT,
    irecord_key TEXT,
    last_synced TEXT,
    
    -- Timestamps
    created_at TEXT DEFAULT CURRENT_TIMESTAMP,
    updated_at TEXT DEFAULT CURRENT_TIMESTAMP,
    -- Removed here but still in iRecord (F72, shared/hidden_records.py): hidden, not deleted
    hidden_at TEXT
);
"""

CREATE_HIDDEN_IRECORD_IDS = """
CREATE TABLE IF NOT EXISTS hidden_irecord_ids (
    irecord_id TEXT PRIMARY KEY,
    hidden_at TEXT,
    species_name TEXT,
    returned_at TEXT
);
"""

CREATE_ENTRY_JOBS = """
CREATE TABLE IF NOT EXISTS entry_jobs (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL,
    mode TEXT DEFAULT 'Personal',        -- Personal | Commercial
    client TEXT,
    project TEXT,
    embargo_until TEXT,                  -- intended embargo, applied at commit
    status TEXT DEFAULT 'active',        -- active | committed | exported | discarded
    notes TEXT,
    created_at TEXT DEFAULT CURRENT_TIMESTAMP,
    updated_at TEXT DEFAULT CURRENT_TIMESTAMP
);
"""

CREATE_ENTRY_STAGING = """
CREATE TABLE IF NOT EXISTS entry_staging (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    job_id INTEGER NOT NULL,
    row_order INTEGER,

    -- Species (permissive: rows may be in-progress / half-typed)
    species_name TEXT,
    species_tvk TEXT,
    common_name TEXT,
    order_name TEXT,
    family TEXT,
    taxon_rank TEXT,

    -- Per-record
    stage TEXT,
    sex TEXT,
    quantity INTEGER,

    -- Carry / context fields
    determiner TEXT,
    sub_location TEXT,
    trap_number TEXT,
    visit_number TEXT,
    date TEXT,
    site_name TEXT,
    grid_ref TEXT,
    vice_county TEXT,
    vc_number INTEGER,
    recorder TEXT,
    method TEXT,
    certainty TEXT,
    comment TEXT,

    -- Commercial
    project_name TEXT,
    client TEXT,
    embargo_until TEXT,

    -- Timestamps
    created_at TEXT DEFAULT CURRENT_TIMESTAMP,
    updated_at TEXT DEFAULT CURRENT_TIMESTAMP,

    FOREIGN KEY (job_id) REFERENCES entry_jobs(id)
);
"""

CREATE_COMMERCIAL_RECORDS = """
CREATE TABLE IF NOT EXISTS commercial_records (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    project_name TEXT NOT NULL,
    client TEXT,
    species_name TEXT NOT NULL,
    species_tvk TEXT,
    common_name TEXT,
    order_name TEXT,
    family TEXT,
    date TEXT NOT NULL,
    grid_ref TEXT,
    vice_county TEXT,
    vc_number INTEGER,
    site_name TEXT,
    recorder TEXT,
    determiner TEXT,
    sex TEXT,
    stage TEXT,
    quantity INTEGER DEFAULT 1,
    comment TEXT,
    embargo_status TEXT DEFAULT 'Active',
    embargo_until TEXT,
    created_at TEXT DEFAULT CURRENT_TIMESTAMP,
    updated_at TEXT DEFAULT CURRENT_TIMESTAMP
);
"""

CREATE_SPECIMENS = """
CREATE TABLE IF NOT EXISTS specimens (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    specimen_code TEXT UNIQUE,
    species_name TEXT NOT NULL,
    species_tvk TEXT,
    common_name TEXT,
    order_name TEXT,
    family TEXT,
    subfamily TEXT,
    date_collected TEXT NOT NULL,
    grid_ref TEXT,
    vice_county TEXT,
    vc_number INTEGER,
    site_name TEXT,
    site_name_local TEXT,
    collector TEXT,
    determiner TEXT,
    sex TEXT,
    preparation_type TEXT,
    storage_location TEXT,
    drawer_number TEXT,
    condition TEXT,
    label_data TEXT,
    notes TEXT,
    import_notes TEXT,
    observation_id INTEGER,
    created_at TEXT DEFAULT CURRENT_TIMESTAMP,
    updated_at TEXT DEFAULT CURRENT_TIMESTAMP,
    superfamily TEXT,
    taxonomic_sort_key INTEGER,
    taxon_group TEXT,
    no_field_record_checked TEXT,  -- when "Checked: no field record exists" was ticked
    FOREIGN KEY (observation_id) REFERENCES observations(id)
);
"""

CREATE_RECORDING_SCHEME = """
CREATE TABLE IF NOT EXISTS recording_scheme (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    
    -- External identity (for future iRecord sync)
    irecord_id INTEGER UNIQUE,
    record_key TEXT,
    external_key TEXT,
    event_id TEXT,
    collection_code TEXT,
    dataset_name TEXT,
    institution_code TEXT,
    source TEXT,
    
    -- Species identification
    species_name TEXT NOT NULL,
    species_tvk TEXT,
    common_name TEXT,
    order_name TEXT,
    family TEXT,
    subfamily TEXT,
    
    -- NBN Atlas / Darwin Core extensions
    nbn_atlas_id TEXT,
    occurrence_id TEXT,
    taxon_author TEXT,
    phylum TEXT,
    class_name TEXT,
    genus TEXT,
    country TEXT,
    state_province TEXT,
    
    kingdom TEXT,
    taxon_group TEXT,
    taxon_rank TEXT,
    identification_qualifier TEXT,
    identification_remarks TEXT,
    recorder_certainty TEXT,
    
    -- Date
    date TEXT NOT NULL,
    date_type TEXT DEFAULT 'D',
    
    -- Location - grid reference
    grid_ref TEXT,
    grid_precision INTEGER,
    vice_county TEXT,
    vc_number INTEGER,
    site_name TEXT,
    site_name_local TEXT,
    
    -- Location - coordinates
    latitude REAL,
    longitude REAL,
    geodetic_datum TEXT,
    location_id TEXT,
    location_remarks TEXT,
    georeference_verification_status TEXT,
    
    -- People
    recorder TEXT,
    determiner TEXT,
    verifier TEXT,
    verified_on TEXT,
    
    -- Occurrence details
    sex TEXT,
    stage TEXT,
    quantity INTEGER DEFAULT 1,
    individual_count INTEGER,
    organism_quantity TEXT,
    organism_quantity_type TEXT,
    zero_abundance INTEGER DEFAULT 0,
    method TEXT,
    basis_of_record TEXT DEFAULT 'HumanObservation',
    occurrence_status TEXT DEFAULT 'present',
    
    -- Notes and comments
    comment TEXT,
    internal_notes TEXT,
    sample_comment TEXT,
    biotope TEXT,
    
    -- Verification
    verification_status TEXT,
    verification_status_2 TEXT,
    automated_checks TEXT,
    
    -- Record management
    record_type TEXT DEFAULT 'Recording Scheme',
    project_name TEXT,
    client TEXT,
    embargo_status TEXT,
    embargo_until TEXT,
    
    -- Metadata
    licence TEXT,
    rights_holder TEXT,
    images TEXT,
    sensitive INTEGER DEFAULT 0,
    sensitive_site TEXT,
    sensitive_output_map_ref TEXT,
    input_on_date TEXT,
    last_edited_date TEXT,
    
    -- Sync management
    sync_status TEXT DEFAULT 'active',
    never_upload_to_irecord INTEGER DEFAULT 0,
    
    -- Timestamps
    created_at TEXT DEFAULT CURRENT_TIMESTAMP,
    updated_at TEXT DEFAULT CURRENT_TIMESTAMP,
                superfamily TEXT,
                taxonomic_sort_key INTEGER,
                import_notes TEXT
);
"""

CREATE_SPECIES_PROFILES = """
CREATE TABLE IF NOT EXISTS species_profiles (
    -- Wil's own species accounts. Review accounts live in
    -- codex.db.species_profiles, one per species per review.
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    species_name TEXT NOT NULL,
    species_tvk TEXT UNIQUE NOT NULL,
    common_name TEXT,
    order_name TEXT,
    family TEXT,
    conservation_status TEXT,
    uk_status TEXT,
    flight_period TEXT,
    habitat TEXT,
    notes TEXT,
    profile_text TEXT,
    image_path TEXT,
    created_at TEXT DEFAULT CURRENT_TIMESTAMP,
    updated_at TEXT DEFAULT CURRENT_TIMESTAMP
);
"""

CREATE_CONSERVATION_OVERRIDES = """
CREATE TABLE IF NOT EXISTS conservation_overrides (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    species_name TEXT NOT NULL,
    species_tvk TEXT,
    conservation_status TEXT NOT NULL,
    reason TEXT,
    source TEXT,
    created_at TEXT DEFAULT CURRENT_TIMESTAMP,
    UNIQUE(species_name, conservation_status)
);
"""

CREATE_SAVED_FILTERS = """
CREATE TABLE IF NOT EXISTS saved_filters (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL,
    tab TEXT NOT NULL,
    filter_data TEXT NOT NULL,
    is_presaved INTEGER DEFAULT 0,
    created_at TEXT DEFAULT CURRENT_TIMESTAMP,
    updated_at TEXT DEFAULT CURRENT_TIMESTAMP,
    UNIQUE(name, tab)
);
"""

CREATE_SETTINGS = """
CREATE TABLE IF NOT EXISTS settings (
    key TEXT PRIMARY KEY,
    value TEXT
);
"""

CREATE_SPECIMEN_NOTIFICATIONS = """
CREATE TABLE IF NOT EXISTS specimen_notifications (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    observation_id INTEGER NOT NULL,
    species_name TEXT NOT NULL,
    date TEXT NOT NULL,
    site_name TEXT,
    status TEXT DEFAULT 'pending',
    created_at TEXT DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (observation_id) REFERENCES observations(id)
);
"""



CREATE_CONTRIBUTED_OBSERVATIONS = """
-- Records other people collected. Never read by stats, mapping or the
-- iRecord export, which all read `observations`. Examen reads the
-- assessment_records view, which combines the two.
CREATE TABLE IF NOT EXISTS contributed_observations (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    -- the record
    species_name TEXT NOT NULL,
    species_tvk TEXT,
    common_name TEXT,
    order_name TEXT,
    family TEXT,
    taxon_rank TEXT,
    date TEXT NOT NULL,
    date_type TEXT DEFAULT 'D',
    grid_ref TEXT,
    grid_precision INTEGER,
    vice_county TEXT,
    vc_number INTEGER,
    site_name TEXT,
    sub_location TEXT,
    trap_number TEXT,
    visit_number TEXT,
    recorder TEXT,
    determiner TEXT,
    sex TEXT,
    stage TEXT,
    quantity INTEGER DEFAULT 1,
    method TEXT,
    comment TEXT,
    record_type TEXT DEFAULT 'Commercial',
    project_name TEXT,
    client TEXT,
    -- whose it is and on what terms
    contributor TEXT NOT NULL,
    source_file TEXT,
    received_date TEXT,
    permission TEXT,
    import_batch TEXT,
    import_notes TEXT,
    created_at TEXT DEFAULT CURRENT_TIMESTAMP,
    updated_at TEXT DEFAULT CURRENT_TIMESTAMP
);
"""

CREATE_INDEXES = """
-- contributed records, and the view Examen reads (see CREATE_CONTRIBUTED_OBSERVATIONS)
CREATE INDEX IF NOT EXISTS idx_contrib_project ON contributed_observations(project_name);
CREATE INDEX IF NOT EXISTS idx_contrib_tvk ON contributed_observations(species_tvk);
CREATE INDEX IF NOT EXISTS idx_contrib_contributor ON contributed_observations(contributor);
CREATE INDEX IF NOT EXISTS idx_contrib_batch ON contributed_observations(import_batch);
CREATE VIEW IF NOT EXISTS assessment_records AS
    SELECT 'own' AS origin, NULL AS contributor, id, record_type, project_name, client, site_name, sub_location, trap_number, visit_number, date, species_name, species_tvk, common_name, order_name, family, quantity, sex, stage, method, recorder, determiner, grid_ref, vice_county, vc_number
    FROM observations WHERE hidden_at IS NULL
    UNION ALL
    SELECT 'contributed' AS origin, contributor, id, record_type, project_name, client, site_name, sub_location, trap_number, visit_number, date, species_name, species_tvk, common_name, order_name, family, quantity, sex, stage, method, recorder, determiner, grid_ref, vice_county, vc_number
    FROM contributed_observations;
-- Observations indexes
CREATE INDEX IF NOT EXISTS idx_obs_species ON observations(species_name);
CREATE INDEX IF NOT EXISTS idx_obs_tvk ON observations(species_tvk);
CREATE INDEX IF NOT EXISTS idx_obs_date ON observations(date);
CREATE INDEX IF NOT EXISTS idx_obs_vc ON observations(vc_number);
CREATE INDEX IF NOT EXISTS idx_obs_grid ON observations(grid_ref);
CREATE INDEX IF NOT EXISTS idx_obs_irecord ON observations(irecord_id);
CREATE INDEX IF NOT EXISTS idx_obs_order ON observations(order_name);
CREATE INDEX IF NOT EXISTS idx_obs_family ON observations(family);
CREATE INDEX IF NOT EXISTS idx_obs_record_type ON observations(record_type);
CREATE INDEX IF NOT EXISTS idx_obs_method ON observations(method);
CREATE INDEX IF NOT EXISTS idx_obs_obstype ON observations(observation_type);
CREATE INDEX IF NOT EXISTS idx_obs_project ON observations(project_name);
CREATE INDEX IF NOT EXISTS idx_obs_verification ON observations(verification_status);
CREATE INDEX IF NOT EXISTS idx_obs_record_key ON observations(record_key);
CREATE INDEX IF NOT EXISTS idx_obs_kingdom ON observations(kingdom);
CREATE INDEX IF NOT EXISTS idx_obs_taxon_group ON observations(taxon_group);
CREATE INDEX IF NOT EXISTS idx_obs_sync_status ON observations(sync_status);
CREATE INDEX IF NOT EXISTS idx_obs_never_upload ON observations(never_upload_to_irecord);
CREATE INDEX IF NOT EXISTS idx_obs_observatum_key ON observations(observatum_key);
CREATE INDEX IF NOT EXISTS idx_obs_irecord_key ON observations(irecord_key);

-- Specimens indexes
CREATE INDEX IF NOT EXISTS idx_spec_species ON specimens(species_name);
CREATE INDEX IF NOT EXISTS idx_spec_tvk ON specimens(species_tvk);
CREATE INDEX IF NOT EXISTS idx_spec_code ON specimens(specimen_code);
CREATE INDEX IF NOT EXISTS idx_spec_date ON specimens(date_collected);
CREATE INDEX IF NOT EXISTS idx_spec_location ON specimens(storage_location);
CREATE INDEX IF NOT EXISTS idx_spec_family ON specimens(family);
CREATE INDEX IF NOT EXISTS idx_spec_order ON specimens(order_name);
CREATE INDEX IF NOT EXISTS idx_spec_subfamily ON specimens(subfamily);

-- Recording scheme indexes
CREATE INDEX IF NOT EXISTS idx_scheme_species ON recording_scheme(species_name);
CREATE INDEX IF NOT EXISTS idx_scheme_tvk ON recording_scheme(species_tvk);
CREATE INDEX IF NOT EXISTS idx_scheme_date ON recording_scheme(date);
CREATE INDEX IF NOT EXISTS idx_scheme_vc ON recording_scheme(vc_number);
CREATE INDEX IF NOT EXISTS idx_scheme_grid ON recording_scheme(grid_ref);
CREATE INDEX IF NOT EXISTS idx_scheme_family ON recording_scheme(family);
CREATE INDEX IF NOT EXISTS idx_scheme_irecord ON recording_scheme(irecord_id);
CREATE INDEX IF NOT EXISTS idx_scheme_record_key ON recording_scheme(record_key);

-- Species profiles index
CREATE INDEX IF NOT EXISTS idx_profile_species ON species_profiles(species_name);
CREATE INDEX IF NOT EXISTS idx_profile_tvk ON species_profiles(species_tvk);

-- Conservation overrides index
CREATE INDEX IF NOT EXISTS idx_cons_species ON conservation_overrides(species_name);
CREATE INDEX IF NOT EXISTS idx_cons_tvk ON conservation_overrides(species_tvk);

-- Data entry staging indexes
CREATE INDEX IF NOT EXISTS idx_entry_staging_job ON entry_staging(job_id);
CREATE INDEX IF NOT EXISTS idx_entry_jobs_status ON entry_jobs(status);

"""


# =============================================================================
# DEFAULT SETTINGS
# =============================================================================

DEFAULT_SETTINGS = [
    ('default_recorder', 'Heeney, W'),
    ('default_determiner', 'Heeney, W'),
    ('date_format', 'dd/mm/yyyy'),
    ('grid_ref_format', '6-figure'),
    ('auto_calculate_vc', '1'),
    ('font_size', 'medium'),
    ('irecord_sync_frequency', 'manual'),
    ('irecord_last_sync', ''),
]


# =============================================================================
# DATABASE FUNCTIONS
# =============================================================================

def create_tables(cursor):
    """Create all tables."""
    print("\n[2/4] Creating tables...")
    
    tables = [
        ('observations', CREATE_OBSERVATIONS),
        ('commercial_records', CREATE_COMMERCIAL_RECORDS),
        ('specimens', CREATE_SPECIMENS),
        ('recording_scheme', CREATE_RECORDING_SCHEME),
        ('species_profiles', CREATE_SPECIES_PROFILES),
        ('conservation_overrides', CREATE_CONSERVATION_OVERRIDES),
        ('saved_filters', CREATE_SAVED_FILTERS),
        ('settings', CREATE_SETTINGS),
        ('specimen_notifications', CREATE_SPECIMEN_NOTIFICATIONS),
        ('entry_jobs', CREATE_ENTRY_JOBS),
        ('entry_staging', CREATE_ENTRY_STAGING),
        ('contributed_observations', CREATE_CONTRIBUTED_OBSERVATIONS),
        ('hidden_irecord_ids', CREATE_HIDDEN_IRECORD_IDS),
        # photos B2 (13 Oct 2026): the table's one definition lives in shared/photo_links.py
        ('photo_links', _photo_links.CREATE_SQL),
    ]
    
    for name, sql in tables:
        cursor.execute(sql)
        print(f"  ✓ {name}")
    for sql in _photo_links.INDEX_SQL:
        cursor.execute(sql)
    # A2 (14 Oct 2026): observations.local_edited_at -- defined once in shared/sync_conflicts.py
    from shared import sync_conflicts as _sync_conflicts
    _sync_conflicts.ensure_schema(cursor.connection)
    _ensure_app_schema(cursor.connection)


def _ensure_app_schema(conn):
    """The parts of the live schema that the app (or one of its add_* scripts) adds later,
    created by the app's own code where it has one."""
    import os
    here = os.path.dirname(os.path.abspath(__file__))
    root = os.path.dirname(here)
    for p in (root, os.path.join(root, "Observatum"), here):
        if p not in sys.path:
            sys.path.insert(0, p)
    from shared import data_reference, hidden_records, irecord_exported, scheme_duplicates, specimen_staging
    hidden_records.ensure_schema(conn)
    irecord_exported.ensure_schema(conn)
    data_reference.ensure_schema(conn)            # data_reference + index on the three record tables
    specimen_staging.ensure_schema(conn)          # staging_specimens + its index
    _photo_links.ensure_schema(conn)              # photo_links.staging_id + its index
    # recording_scheme.duplicate_of (scripts/mark_scheme_irecord_duplicates.py adds it live)
    if scheme_duplicates.COLUMN not in {r[1] for r in conn.execute(
            f"PRAGMA table_info({scheme_duplicates.TABLE})")}:
        conn.execute(f"ALTER TABLE {scheme_duplicates.TABLE} "
                     f"ADD COLUMN {scheme_duplicates.COLUMN} INTEGER")
    # entry_staging.check_flag / check_note (scripts/add_staging_check_columns.py)
    import add_staging_check_columns as _chk
    for name, typ in _chk.missing_columns(conn):
        conn.execute(f"ALTER TABLE entry_staging ADD COLUMN {name} {typ}")
    # entry_staging.keep_flag (Make specimens, 25 Nov 2026): added by the app's own ensure_schema
    from DataEntry import staging_repo as _staging_repo
    _staging_repo.ensure_schema(conn)
    # People list, Sensitive species, visit weather (site in its key), the Excursio import's
    # tables and entry_jobs.folder: today's live schema (review 3 Dec 2026: the fresh database
    # had fallen behind again)
    from shared import people as _people, sensitive_species as _ss, visit_weather as _vw
    from DataEntry import import_store as _ist
    conn.execute(_people.CREATE_PEOPLE)
    conn.execute(_people.CREATE_SPELLINGS)
    if not _ss.tables_ready(conn):
        conn.execute(_ss.CREATE_TABLE)
    if not _vw._has_table(conn):
        conn.execute(_vw.CREATE_WITH_SITE.format(name="visit_weather"))
    _ist.create_missing(conn)
    if not _ist.folder_column_ready(conn):
        _ist.add_folder_column(conn)
    # idx_scheme_tvk_vc_date (scripts/add_filter_indexes.py)
    import add_filter_indexes as _idx
    for name, table, cols, _why in _idx.INDEXES:
        conn.execute(_idx.create_sql(name, table, cols))
    # family_notes and species_aliases: created by the app's own repository / service, which
    # open the database file themselves, so commit first
    conn.commit()
    db_file = conn.execute("PRAGMA database_list").fetchone()[2]
    from src.repositories.family_notes_repository import FamilyNotesRepository
    from src.services.species_alias_service import SpeciesAliasService
    FamilyNotesRepository(db_file).ensure_table()
    SpeciesAliasService(db_path=db_file)


def create_indexes(cursor):
    """Create all indexes."""
    print("\n[3/4] Creating indexes...")
    cursor.executescript(CREATE_INDEXES)
    print("  ✓ All indexes created")


def insert_settings(cursor):
    """Insert default settings."""
    cursor.executemany(
        "INSERT INTO settings (key, value) VALUES (?, ?)",
        DEFAULT_SETTINGS
    )


def verify_schema(cursor):
    """Verify the observations table has the expected column count."""
    cursor.execute("PRAGMA table_info(observations)")
    columns = cursor.fetchall()
    count = len(columns)
    
    # Check for key sync columns
    column_names = [col[1] for col in columns]
    has_observatum_key = 'observatum_key' in column_names
    has_irecord_key = 'irecord_key' in column_names
    has_last_synced = 'last_synced' in column_names
    
    if count >= 76:
        print(f"  ✓ observations table: {count} columns")
    else:
        print(f"  ⚠ observations table: {count} columns (expected 76+)")
    
    if has_observatum_key and has_irecord_key and has_last_synced:
        print(f"  ✓ iRecord sync columns present")
    else:
        missing = []
        if not has_observatum_key:
            missing.append('observatum_key')
        if not has_irecord_key:
            missing.append('irecord_key')
        if not has_last_synced:
            missing.append('last_synced')
        print(f"  ⚠ Missing sync columns: {', '.join(missing)}")
    
    return count


# =============================================================================
# MAIN
# =============================================================================

def refusal_reason(out: Path) -> str:
    """Why `out` may not be used ('' if it may). Never touches the file."""
    out = Path(out)
    if out.exists():
        return f"{out} already exists -- this script never overwrites or deletes anything"
    resolved = out.resolve()
    try:
        resolved.relative_to(Path(paths.DATA_DIR).resolve())
        return f"{out} is inside the suite's data folder ({paths.DATA_DIR})"
    except ValueError:
        pass
    for name in dir(paths):
        if name.endswith("_DB"):
            val = getattr(paths, name, None)
            if isinstance(val, (str, Path)) and Path(val).resolve() == resolved:
                return f"{out} is the suite's own database (paths.{name})"
    return ""


def build_new_database(db_path: Path):
    """
    Create a NEW empty database at db_path (which must not exist: see refusal_reason).

    Args:
        db_path: Path of the new database file
    """
    print("\n" + "=" * 60)
    print("OBSERVATUM V2 - NEW EMPTY DATABASE")
    print("=" * 60)
    print(f"\nNew file: {db_path}")
    print("Mode: Empty database (no test data)")

    # Ensure the folder exists
    db_path.parent.mkdir(parents=True, exist_ok=True)

    # Connect and create new database
    conn = sqlite3.connect(db_path)
    cursor = conn.cursor()

    try:
        # Step 1: Create tables
        create_tables(cursor)

        # Step 2: Create indexes
        create_indexes(cursor)

        # Step 3: Insert default settings
        print("\n[4/4] Inserting default settings...")
        insert_settings(cursor)
        print(f"  ✓ {len(DEFAULT_SETTINGS)} settings")

        conn.commit()

        # Verify schema
        print("\n[Verification]")
        verify_schema(cursor)

        print("\n" + "=" * 60)
        print("NEW EMPTY DATABASE CREATED")
        print("=" * 60)
        print(f"\nDatabase: {db_path}")
        print(f"Size: {db_path.stat().st_size / 1024:.1f} KB")
        print("=" * 60 + "\n")

        return True

    except Exception as e:
        print(f"\n✗ Error: {e}")
        conn.rollback()
        print(f"The unfinished file has been left for inspection: {db_path}")
        raise
    finally:
        conn.close()


def main():
    parser = argparse.ArgumentParser(
        description='Build a NEW empty Observatum database (never changes an existing one)')
    parser.add_argument(
        '--out', required=True, type=str,
        help='Path of the new database file. Must not exist, and must not be in the data folder.')
    args = parser.parse_args()
    out = Path(args.out)
    why = refusal_reason(out)
    if why:
        print(f"Refused: {why}. Nothing has been changed.")
        sys.exit(1)
    from shared.away_mode import refuse_if_away  # noqa: E402
    refuse_if_away("reset_database")
    success = build_new_database(out)
    sys.exit(0 if success else 1)


if __name__ == '__main__':
    main()
