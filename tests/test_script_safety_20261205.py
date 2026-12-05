"""Script safety (5 Dec 2026): backups are named for their database, the four data scripts back up
through report_common.backup, dry runs open observatum.db read-only, and every script that
writes refuses on an away laptop. No live data is touched."""
import os
import sqlite3

import pytest

from scripts import report_common as rc

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SCRIPTS = os.path.join(ROOT, "scripts")

WRITERS = [
    "add_data_reference.py",
    "add_filter_indexes.py",
    "add_hidden_at_column.py",
    "add_irecord_exported_column.py",
    "add_local_edited_column.py",
    "add_people_tables.py",
    "add_photo_links_table.py",
    "add_report_tables.py",
    "add_specimen_link_check_column.py",
    "add_staging_check_columns.py",
    "apply_photo_review.py",
    "backfill_taxon_groups.py",
    "build_codex_db.py",
    "build_env_layers.py",
    "build_gb_basemap.py",
    "build_map_layers.py",
    "build_map_relief.py",
    "build_pantheon_db.py",
    "build_uksi_from_release.py",
    "build_vc_splits.py",
    "clear_legacy_detail.py",
    "clear_old_names.py",
    "clear_stale_legacy.py",
    "convert_vc_shapefile.py",
    "copy_job_for_test.py",
    "create_vc_lookup_db.py",
    "entry_batches.py",
    "fix_lector_name_choices.py",
    "fix_uksi_synonyms.py",
    "import_contributed.py",
    "import_own_profiles.py",
    "import_status_review.py",
    "link_specimen_photos.py",
    "link_specimens_to_observations.py",
    "load_atlases.py",
    "load_review.py",
    "load_workbook_to_staging.py",
    "mark_scheme_irecord_duplicates.py",
    "migrate_lector_v2.py",
    "move_photos.py",
    "organise_reviews.py",
    "prepare_ne_reviews.py",
    "prune_backups.py",
    "remap_record_tvks.py",
    "renumber_duplicate_keys.py",
    "reset_database.py",
    "restore_database.py",
    "restore_dropped_statuses.py",
    "seed_codex.py",
    "setup_nightly_backup.py",
    "stage_records_from_specimens.py",
    "standardise_specimen_names.py",
    "tidy_bench_links.py",
    "unlink_specimens_from_observations.py",
    "upgrade_db_20261203.py",
    "withdraw_statuses.py",
]

BACKUP_FOUR = ["import_contributed.py", "remap_record_tvks.py", "import_own_profiles.py",
               "fix_uksi_synonyms.py"]
DRY_RUN_RO = [("import_contributed.py", "rc.backup("), ("remap_record_tvks.py", "rc.backup("),
              ("import_own_profiles.py", "rc.backup(")]


def _text(name):
    with open(os.path.join(SCRIPTS, name), encoding="utf-8-sig") as f:
        return f.read()


def _tiny_db(path):
    c = sqlite3.connect(str(path))
    c.execute("CREATE TABLE t (a)")
    c.execute("INSERT INTO t VALUES (1)")
    c.commit()
    c.close()


@pytest.mark.parametrize("name", ["codex.db", "observatum.db"])
def test_backup_is_named_after_the_database(tmp_path, monkeypatch, name):
    monkeypatch.setattr("shared.away_mode.away_active", lambda: False)
    db = tmp_path / name
    _tiny_db(db)
    out = tmp_path / "bk"
    dest = rc.backup(db, "unit", backup_dir=str(out))
    base = os.path.basename(dest)
    assert base.startswith(name[:-3] + "_pre_unit_") and base.endswith(".db")
    chk = sqlite3.connect(dest)
    assert chk.execute("SELECT a FROM t").fetchone() == (1,)
    chk.close()


@pytest.mark.parametrize("name", WRITERS)
def test_every_writing_script_refuses_on_an_away_laptop(name):
    src = _text(name)
    assert "refuse_if_away" in src or "away_active" in src


@pytest.mark.parametrize("name", BACKUP_FOUR)
def test_the_four_scripts_back_up_through_report_common(name):
    src = _text(name)
    assert "report_common" in src and "rc.backup" in src
    assert "_backups" not in src
    assert "BACKUP_DIR" not in src
    assert "observatum_pre_" not in src and "src.backup(" not in src and ".backup(dst)" not in src


@pytest.mark.parametrize("name,marker", DRY_RUN_RO)
def test_dry_run_opens_observatum_read_only(name, marker):
    src = _text(name)
    before = src[:src.index(marker)]
    assert "sqlite3.connect(str(paths.OBSERVATUM_DB))" not in before
    assert "mode=ro" in before
