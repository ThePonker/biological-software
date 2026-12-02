"""2 Dec 2026: "Pre-adult" and "Mine" on the stage list; trap names in the short form (FIT n,
Pitfall n) as Data Entry writes them; project and client names without stray spaces. Purpose-made
databases only."""
import sqlite3

import pytest

from shared import vocab
from shared.vocab import tidy_trap


def test_pre_adult_and_mine_are_on_the_stage_list_beside_leaf_mine():
    assert "Pre-adult" in vocab.STAGE_OPTIONS and "Mine" in vocab.STAGE_OPTIONS
    assert "Leaf-mine" in vocab.STAGE_OPTIONS
    assert not vocab.off_list("stage", "Pre-adult") and not vocab.off_list("stage", "Mine")
    assert len(vocab.STAGE_OPTIONS) == len(set(vocab.STAGE_OPTIONS))


@pytest.mark.parametrize("typed, stored", [
    ("Fit 3", "FIT 3"), ("fit3", "FIT 3"), (" Fit 4 ", "FIT 4"), ("FIT 12", "FIT 12"), ("Fit 2a", "FIT 2a"),
    ("Pit 1", "Pitfall 1"), ("pitfall 2", "Pitfall 2"), ("Pitfall 7", "Pitfall 7"),
    ("P4 Pit 3", "P4 Pit 3"), ("Malaise 1", "Malaise 1"), ("Parcel 4", "Parcel 4"), ("", ""), (None, None),
])
def test_tidy_trap(typed, stored):
    assert tidy_trap(typed) == stored


@pytest.fixture
def conn(tmp_path):
    from DataEntry import staging_repo as repo
    c = sqlite3.connect(tmp_path / "observatum.db")
    c.row_factory = sqlite3.Row
    repo.ensure_schema(c)
    yield c
    c.close()


def test_a_job_keeps_its_project_and_client_trimmed(conn):
    from DataEntry import staging_repo as repo
    jid = repo.create_job(conn, " Derby 2025 ", "Commercial", client=" Andy Jukes ", project="Derby ")
    job = repo.get_job(conn, jid)
    assert (job["name"], job["client"], job["project"]) == ("Derby 2025", "Andy Jukes", "Derby")
    repo.update_job(conn, jid, project="Tilbury  ", client="   ")
    job = repo.get_job(conn, jid)
    assert job["project"] == "Tilbury" and job["client"] is None


def test_staged_rows_take_the_short_trap_name(conn):
    from DataEntry import staging_repo as repo
    jid = repo.create_job(conn, "Hook", "Commercial", "Ethos", "Hook")
    rid = repo.insert_row(conn, jid, {"species_name": "Amara aenea", "trap_number": "Fit 3"})
    assert repo.fetch_rows(conn, jid)[0]["trap_number"] == "FIT 3"
    repo.update_row(conn, rid, {"trap_number": "pit 2"})
    assert repo.fetch_rows(conn, jid)[0]["trap_number"] == "Pitfall 2"
    repo.update_row(conn, rid, {"trap_number": "P4 Pit 3"})
    assert repo.fetch_rows(conn, jid)[0]["trap_number"] == "P4 Pit 3"


def test_commit_writes_project_and_client_trimmed():
    from DataEntry.commit_service import build_kwargs_from_row
    row = {"species_name": "Amara aenea", "date": "2025-06-05", "grid_ref": "SK3535", "vc_number": "57",
           "quantity": "1", "recorder": "Heeney, W.J."}
    job = {"mode": "Commercial", "project": "Derby ", "client": " Andy Jukes", "name": "Derby"}
    kw = build_kwargs_from_row(row, job)
    assert kw["project_name"] == "Derby" and kw["client"] == "Andy Jukes"


def test_import_wizard_trims_project_and_client():
    from Observatum.src.views.dialogs.observation_import_wizard.wizard_import_mixin import WizardImportMixin
    from Observatum.src.views.dialogs.observation_import_wizard.validation_worker import ImportMode

    class W(WizardImportMixin):
        pass
    w = W.__new__(W)
    assert w._get_commercial_field(ImportMode.COMMERCIAL_UPLOAD, None, "project_name", "Derby ") == "Derby"
    assert w._get_commercial_field(ImportMode.COMMERCIAL_UPLOAD, None, "client", " Andy Jukes ") == "Andy Jukes"
