"""30 Nov 2026: spiders default to alcohol; Check before commit lists stage / method / sex values
not on their lists (F121); Discard keeps a part-committed job "committed" (F128); a re-determined
record's linked specimens follow it when asked (F129). Purpose-made databases only."""
import sqlite3

import pytest

import paths
from shared import photo_files as pf
from shared import photo_links as pl


@pytest.fixture
def lib(tmp_path, monkeypatch):
    monkeypatch.setattr(paths, "MEDIA_ROOT", tmp_path / "Media")
    monkeypatch.setattr(paths, "PHOTO_MOVES_DIR", tmp_path / "logs")
    (tmp_path / "Media" / "Photos" / "_Bench").mkdir(parents=True)
    pf.refresh()
    from DataEntry import staging_repo as repo
    conn = sqlite3.connect(tmp_path / "observatum.db")
    conn.row_factory = sqlite3.Row
    repo.ensure_schema(conn)
    pl.ensure_schema(conn)
    yield tmp_path, conn, repo
    pf.refresh()


def _row(conn, repo, jid, **kw):
    data = {"species_name": "Amara aenea", "species_tvk": "NBNSYS0000010000", "date": "2026-06-05",
            "quantity": "2", "recorder": "Heeney, W.J.", "site_name": "Hook", "grid_ref": "SU7454",
            "vc_number": "12", "stage": "Adult", "method": "Pitfall Trap", "sex": "Male", **kw}
    return repo.insert_row(conn, jid, data)


class Obs:
    def __init__(self, **kw):
        pass


class Model:
    def __init__(self):
        self.n = 0

    def create(self, o, extra=None):
        self.n += 1
        return 100 + self.n


class Db:
    def execute_main_write(self, sql, params):
        return 1


# ---------------------------------------------------------------- spiders

def test_spiders_default_to_alcohol():
    from shared.specimen_vocab import PREPARATION_TYPES, default_prep_for_order
    assert default_prep_for_order("Araneae") == "In alcohol"
    assert "In alcohol" in PREPARATION_TYPES
    assert default_prep_for_order("Coleoptera") == "Carded"


# ---------------------------------------------------------------- F121

def test_off_list_is_exact_and_blank_is_fine():
    from shared.vocab import off_list
    assert not off_list("method", "Pitfall Trap") and off_list("method", "Pitfall trap")
    assert off_list("method", "Netting") and not off_list("method", "Net")
    assert off_list("sex", "not recorded") and not off_list("sex", "Not recorded")
    assert off_list("stage", "Male") and not off_list("stage", "Adult")
    assert not off_list("stage", "") and not off_list("sex", None) and not off_list("method", "  ")


def test_precommit_lists_values_not_on_their_lists(lib):
    _tmp, conn, repo = lib
    from DataEntry import commit_service as cs
    jid = repo.create_job(conn, "Scunthorpe", "Commercial", "Futures", "Scunthorpe")
    _row(conn, repo, jid)                                             # 1: all on the lists
    _row(conn, repo, jid, species_name="Andrena haemorrhoa", method="Netting")      # 2
    _row(conn, repo, jid, species_name="Exomias pellucidus", sex="not recorded")    # 3
    _row(conn, repo, jid, species_name="Poecilus versicolor", stage="Male", sex="")  # 4
    found = cs.precommit_issues(repo.fetch_rows(conn, jid))
    assert found["method not on its list"] == [2]
    assert found["sex not on its list"] == [3]
    assert found["stage not on its list"] == [4]


def test_precommit_says_nothing_when_all_on_the_lists(lib):
    _tmp, conn, repo = lib
    from DataEntry import commit_service as cs
    jid = repo.create_job(conn, "Hook", "Commercial", "Ethos", "Hook")
    _row(conn, repo, jid)
    _row(conn, repo, jid, species_name="Carabus nemoralis", method="Hand Search", sex="Not recorded")
    found = cs.precommit_issues(repo.fetch_rows(conn, jid))
    assert not any(k.endswith("not on its list") for k in found)


# ---------------------------------------------------------------- F128

def test_discard_after_a_part_commit_keeps_the_job_committed(lib):
    _tmp, conn, repo = lib
    from DataEntry import commit_service as cs
    jid = repo.create_job(conn, "Jukes Brum", "Commercial", "Jukes", "Birmingham")
    _row(conn, repo, jid)
    _row(conn, repo, jid, species_name="Badister sodalis", check_flag=1)     # held back
    s = cs.commit_job(Db(), Model(), conn, repo.get_job(conn, jid), observation_cls=Obs, taxonomy={})
    assert s["committed"] == 1 and s["remaining"] == 1
    job = repo.get_job(conn, jid)
    assert job["status"] == "active" and cs.has_committed(conn, job)
    assert cs.discard_job(conn, job) == 1
    job = repo.get_job(conn, jid)
    assert job["status"] == "committed"
    assert "Committed 1 on " in job["notes"] and "Discarded 1 staged row(s) on " in job["notes"]


def test_discard_of_a_job_never_committed_still_marks_it_discarded(lib):
    _tmp, conn, repo = lib
    from DataEntry import commit_service as cs
    jid = repo.create_job(conn, "Notts", "Commercial", "Nicholsons", "Notts")
    _row(conn, repo, jid)
    job = repo.get_job(conn, jid)
    assert not cs.has_committed(conn, job)
    cs.discard_job(conn, job)
    assert repo.get_job(conn, jid)["status"] == "discarded"


def test_commit_stamp_keeps_the_start_of_the_notes(lib):
    """Other code reads how the notes start ("Exported for iRecord", the test-copy note)."""
    _tmp, conn, repo = lib
    from DataEntry import commit_service as cs
    jid = repo.create_job(conn, "Warwick", "Commercial", "C", "Warwick")
    repo.update_job(conn, jid, notes="Exported for iRecord 01/11/2026: 3 record(s)")
    _row(conn, repo, jid)
    cs.commit_job(Db(), Model(), conn, repo.get_job(conn, jid), observation_cls=Obs, taxonomy={})
    notes = repo.get_job(conn, jid)["notes"]
    assert notes.startswith("Exported for iRecord 01/11/2026") and " | Committed 1 on " in notes
    assert repo.get_job(conn, jid)["status"] == "committed"


def test_a_note_mentioning_commit_in_passing_is_not_a_stamp(lib):
    _tmp, conn, repo = lib
    from DataEntry import commit_service as cs
    jid = repo.create_job(conn, "X", "Commercial", "C", "X")
    repo.update_job(conn, jid, notes="Committed to send by Friday")
    assert not cs.has_committed(conn, repo.get_job(conn, jid))


# ---------------------------------------------------------------- F129

def _redet_db():
    conn = sqlite3.connect(":memory:")
    cols = "species_name, species_tvk, common_name, order_name, family, subfamily, superfamily, " \
           "taxonomic_sort_key, taxon_group, determiner"
    conn.execute(f"CREATE TABLE observations (id INTEGER PRIMARY KEY, {cols})")
    conn.execute(f"CREATE TABLE specimens (id INTEGER PRIMARY KEY, observation_id INTEGER, {cols}, "
                 "sex TEXT, drawer_number TEXT, updated_at TEXT)")
    conn.execute("INSERT INTO observations VALUES (1, 'Andrena wilkella', 'TVK_W', 'Wilke''s Mining Bee', "
                 "'Hymenoptera', 'Andrenidae', 'Andreninae', 'Apoidea', 'K2', 'insect - hymenopteran', "
                 "'Falk, S.J.')")
    for sid, obs, name, tvk in ((10, 1, "Andrena bicolor", "TVK_B"), (11, 1, "Andrena wilkella", "TVK_W"),
                                (12, 2, "Andrena bicolor", "TVK_B")):
        conn.execute("INSERT INTO specimens (id, observation_id, species_name, species_tvk, determiner, sex, "
                     "drawer_number) VALUES (?,?,?,?,?,?,?)", (sid, obs, name, tvk, "Heeney, W.J.", "Male", "D7"))
    conn.commit()
    return conn


def test_only_linked_specimens_with_another_species_are_offered():
    from shared.specimen_redet import linked_to_update
    conn = _redet_db()
    assert linked_to_update(conn, 1) == [(10, "Andrena bicolor")]     # 11 already right, 12 not linked
    assert linked_to_update(conn, 99) == []


def test_follow_record_copies_the_taxonomy_and_nothing_else():
    from shared.specimen_redet import follow_record
    conn = _redet_db()
    assert follow_record(conn, 1, [10, 12]) == 1                          # 12 belongs to another record
    r = conn.execute("SELECT species_name, species_tvk, family, taxonomic_sort_key, determiner, sex, "
                     "drawer_number, updated_at FROM specimens WHERE id = 10").fetchone()
    assert r[:4] == ("Andrena wilkella", "TVK_W", "Andrenidae", "K2")
    assert r[4] == "Heeney, W.J." and r[5] == "Male" and r[6] == "D7" and r[7]   # kept; stamped
    assert conn.execute("SELECT species_name FROM specimens WHERE id = 12").fetchone()[0] == "Andrena bicolor"


def test_follow_record_with_determiner():
    from shared.specimen_redet import follow_record
    conn = _redet_db()
    follow_record(conn, 1, [10], with_determiner=True)
    assert conn.execute("SELECT determiner FROM specimens WHERE id = 10").fetchone()[0] == "Falk, S.J."


def test_prompt_updates_only_when_accepted(monkeypatch):
    from PySide6.QtWidgets import QApplication, QMessageBox
    QApplication.instance() or QApplication([])
    from Observatum.src.views.observations import specimen_redet_prompt as sp
    conn = _redet_db()
    monkeypatch.setattr(QMessageBox, "exec", lambda self: 0)
    monkeypatch.setattr(QMessageBox, "clickedButton", lambda self: None)       # "Leave as it is"
    assert sp.offer(None, conn, 1, "Andrena wilkella", False) == 0
    assert conn.execute("SELECT species_name FROM specimens WHERE id = 10").fetchone()[0] == "Andrena bicolor"
    monkeypatch.setattr(QMessageBox, "clickedButton", lambda self: self.defaultButton())   # Update
    assert sp.offer(None, conn, 1, "Andrena wilkella", False) == 1
    assert conn.execute("SELECT species_name FROM specimens WHERE id = 10").fetchone()[0] == "Andrena wilkella"


def test_a_name_change_with_the_same_tvk_is_still_offered():
    from shared.specimen_redet import linked_to_update
    conn = _redet_db()
    conn.execute("UPDATE specimens SET species_tvk = 'TVK_W' WHERE id = 10")   # stale TVK, old name
    assert linked_to_update(conn, 1) == [(10, "Andrena bicolor")]


def test_irecord_export_keeps_earlier_notes_after_its_own(lib, tmp_path):
    _tmp, conn, repo = lib
    from DataEntry import commit_service as cs
    from DataEntry import irecord_export as ie
    jid = repo.create_job(conn, "Y", "Commercial", "C", "Y")
    repo.update_job(conn, jid, notes="Committed 3 on 30/11/2026 19:00")
    _row(conn, repo, jid)
    ie.export_job(conn, repo.get_job(conn, jid), str(tmp_path / "ir.csv"), uksi_path=tmp_path / "none.db")
    job = repo.get_job(conn, jid)
    assert job["notes"].startswith("Exported for iRecord ") and cs.has_committed(conn, job)
