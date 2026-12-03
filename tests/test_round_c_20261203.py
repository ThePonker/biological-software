"""Round C (3 Dec 2026): the Excursio import's foundations -- one storing rule for staged rows,
the bookkeeping tables, the job matcher (open jobs only) and the job folder. Purpose-made
databases only."""
import sqlite3

import pytest

from DataEntry import import_store as ist
from DataEntry import staging_repo as repo
from DataEntry.job_matcher import match_job
from DataEntry.row_cleaning import clean_row, clean_value, with_vc


@pytest.fixture(autouse=True)
def not_away(monkeypatch):
    monkeypatch.setattr("shared.away_mode.away_active", lambda: False)


def _conn():
    c = sqlite3.connect(":memory:")
    c.row_factory = sqlite3.Row
    repo.ensure_schema(c)
    return c


# ---- 1. one storing rule ------------------------------------------------------------------------
@pytest.mark.parametrize("key,typed,stored", [
    ("date", " 6.vi.2021 ", "2021-06-06"), ("date", "", None), ("date", "sometime", "sometime"),
    ("quantity", "4", 4), ("quantity", 4, 4), ("quantity", "c.20", "c.20"), ("quantity", "", None),
    ("vc_number", "74", 74), ("vc_number", 74, 74), ("vc_number", "41a", "41a"), ("vc_number", " ", None),
    ("trap_number", "fit3", "FIT 3"), ("trap_number", "P4 Pit 3", "P4 Pit 3"),
    ("comment", "  a note ", "a note"), ("comment", "   ", None), ("site_name", None, None),
    ("check_flag", 1, 1), ("keep_flag", None, None),
])
def test_clean_value(key, typed, stored):
    assert clean_value(key, typed) == stored
    assert clean_value(key, stored) == stored                  # cleaning twice changes nothing


def test_repository_writes_clean_rows():
    c = _conn()
    jid = repo.create_job(c, "J", "Personal")
    rid = repo.insert_row(c, jid, {"species_name": " Rutpela maculata ", "date": "01/06/2024",
                                   "quantity": "3", "trap_number": "pit 2", "comment": " "})
    row = repo.fetch_rows(c, jid)[0]
    assert (row["species_name"], row["date"], row["quantity"], row["trap_number"], row["comment"]) == (
        "Rutpela maculata", "2024-06-01", 3, "Pitfall 2", None)
    repo.update_row(c, rid, {"date": "June 2024", "vc_number": "23"})
    row = repo.fetch_rows(c, jid)[0]
    assert row["date"] != "June 2024" and row["vc_number"] == 23


class _VC:
    def get_vc_from_grid_ref(self, ref):
        return (23, "Oxfordshire") if ref.startswith("SP") else None


def test_with_vc_one_rule():
    assert with_vc({"grid_ref": "SP5820", "vc_number": 99}, _VC())["vc_number"] == 23
    assert with_vc({"grid_ref": "XX1", "vc_number": 99}, _VC())["vc_number"] is None
    assert with_vc({"grid_ref": "", "vc_number": 99}, None)["vc_number"] is None   # cleared: no VC
    assert with_vc({"grid_ref": "SP5820", "vc_number": 99}, None)["vc_number"] == 99  # can't check
    assert with_vc({"vc_number": 99}, _VC()) == {"vc_number": 99}
    assert clean_row({"date": "1/6/2024"}) == {"date": "2024-06-01"}


# ---- 2. the job matcher -------------------------------------------------------------------------
def _jobs(c):
    a = repo.create_job(c, "Hook", "Commercial", "TBC", "Hook")
    b = repo.create_job(c, "Hook 2025", "Commercial", "TBC", "Hook")
    repo.update_job(c, b, status="committed")
    d = repo.create_job(c, "Warwick", "Commercial", "Watermans", "Warwick")
    e = repo.create_job(c, "Warwick again", "Commercial", "Watermans", "Warwick")
    p = repo.ensure_personal_job(c)
    g = repo.create_job(c, "Garden moths", "Personal")
    t1 = repo.create_job(c, "test", "Personal")
    repo.update_job(c, t1, status="discarded")
    return dict(a=a, b=b, d=d, e=e, p=p, g=g, t1=t1)


def test_match_by_id_open_only():
    c = _conn()
    j = _jobs(c)
    assert match_job(c, job_id=j["a"]).how == "id"
    m = match_job(c, job_id=j["b"], mode="Commercial", project="Hook", client="TBC")
    assert m.how == "project" and m.job["id"] == j["a"]        # a committed id falls back, open only


def test_match_project_client_ignoring_case_and_spaces():
    c = _conn()
    j = _jobs(c)
    assert match_job(c, mode="Commercial", project=" hook ", client="tbc").job["id"] == j["a"]
    m = match_job(c, mode="Commercial", project="Warwick", client="Watermans")
    assert m.how == "ambiguous" and {x["id"] for x in m.choices} == {j["d"], j["e"]}
    assert match_job(c, mode="Commercial", project="Nowhere", client="X").how == "none"
    assert match_job(c, mode="Commercial", project="", client="").how == "none"


def test_match_personal():
    c = _conn()
    j = _jobs(c)
    assert match_job(c, mode="Personal", job_name="").job["id"] == j["p"]
    assert match_job(c, mode="Personal", job_name=" GARDEN MOTHS").job["id"] == j["g"]
    assert match_job(c, mode="Personal", job_name="test").how == "none"     # discarded: never matched
    assert match_job(c).how == "none"


# ---- 3. the bookkeeping tables and the upgrade ---------------------------------------------------
def _upgraded(tmp_path):
    from scripts import upgrade_db_20261203 as up
    db = str(tmp_path / "o.db")
    c = sqlite3.connect(db)
    repo.ensure_schema(c)
    c.close()
    assert up.main(["--db", db, "--backup-dir", str(tmp_path / "bk"), "--apply"]) == 0
    c = sqlite3.connect(db)
    c.row_factory = sqlite3.Row
    return c


def test_upgrade_makes_import_tables_and_folder(tmp_path):
    c = _upgraded(tmp_path)
    assert ist.ready(c)
    jid = repo.create_job(c, "Hook", "Commercial", "TBC", "Hook")
    repo.update_job(c, jid, folder=r"C:\Jobs\Hook")
    assert repo.get_job(c, jid)["folder"] == r"C:\Jobs\Hook"


def test_upgrade_skips_import_steps_without_data_entry(tmp_path):
    from scripts import upgrade_db_20261203 as up
    db = str(tmp_path / "bare.db")
    sqlite3.connect(db).close()
    ro = sqlite3.connect(db)
    assert [d for d, need, _a in up.STEPS if need(ro) and "Excursio" in d] == []


def test_imports_sources_and_deletions(tmp_path):
    c = _upgraded(tmp_path)
    jid = repo.create_job(c, "Hook", "Commercial", "TBC", "Hook")
    iid = ist.record_import(c, job_id=jid, file_name="x.zip", sha256="abc", imported_at="2026-12-03")
    assert ist.already_imported(c, "abc")["id"] == iid and ist.already_imported(c, "zzz") is None
    with pytest.raises(sqlite3.IntegrityError):
        ist.record_import(c, job_id=jid, file_name="y.zip", sha256="abc", imported_at="2026-12-04")
    rid = repo.insert_row(c, jid, {"species_name": "a"})
    ist.link_source(c, "record", "u1", job_id=jid, import_id=iid, staging_id=rid, source_updated_at="t1")
    ist.link_source(c, "record", "u1", import_id=iid, staging_id=None, source_updated_at="t2")
    s = ist.source(c, "record", "u1")
    assert s["staging_id"] == rid and s["source_updated_at"] == "t2"
    assert ist.mark_deleted(c, "record", "u1", "2026-12-05") and not ist.mark_deleted(c, "record", "u1", "x")
    with pytest.raises(ValueError):
        ist.source(c, "photo", "u1")


def test_trap_grid_ref_by_sub_location_label_and_date(tmp_path):
    c = _upgraded(tmp_path)
    jid = repo.create_job(c, "Hook", "Commercial", "TBC", "Hook")
    c.executemany("INSERT INTO entry_traps (job_id, sub_location, trap_label, grid_ref, set_date, "
                  "taken_up_date) VALUES (?,?,?,?,?,?)",
                  [(jid, "Parcel 1", "Pitfall 1", "SU7553", "2026-05-01", "2026-07-01"),
                   (jid, "Parcel 3", "Pitfall 1", "SU7660", "2026-05-01", ""),
                   (jid, "Parcel 4", "FIT 1", "SU7700", "2026-05-01", ""),
                   (jid, "Parcel 4", "FIT 1", "SU7701", "2026-05-01", "")])
    assert ist.trap_grid_ref(c, jid, "parcel 1", "pitfall 1", "2026-06-01") == "SU7553"
    assert ist.trap_grid_ref(c, jid, "Parcel 3", "Pitfall 1", "2026-06-01") == "SU7660"
    assert ist.trap_grid_ref(c, jid, "Parcel 1", "Pitfall 1", "2026-08-01") is None    # taken up
    assert ist.trap_grid_ref(c, jid, "Parcel 1", "Pitfall 1", "2026-04-01") is None    # not set yet
    assert ist.trap_grid_ref(c, jid, "Parcel 4", "FIT 1", "2026-06-01") is None        # two: no guess


# ---- 4. the job folder in Edit details ----------------------------------------------------------
@pytest.fixture
def qapp():
    from PySide6.QtWidgets import QApplication
    return QApplication.instance() or QApplication([])


def test_edit_details_folder_field(qapp):
    from DataEntry.jobs_list_page import NewJobDialog
    d = NewJobDialog(job={"name": "Hook", "mode": "Commercial", "project": "Hook", "client": "TBC",
                          "folder": None})
    d.txt_folder.setText(r"  C:\Jobs\Hook ")
    assert d.values()["folder"] == r"C:\Jobs\Hook"
    old = NewJobDialog(job={"name": "Hook", "mode": "Commercial", "project": "Hook", "client": "TBC"})
    assert old.txt_folder is None and "folder" not in old.values()


def test_edit_details_moves_weather_of_a_never_committed_job(tmp_path, qapp, monkeypatch):
    from PySide6.QtWidgets import QMessageBox
    from DataEntry.jobs_list_page import JobsListPage
    from shared import visit_weather as vw
    c = _upgraded(tmp_path)
    c.execute(vw.CREATE_WITH_SITE.format(name="visit_weather"))
    jid = repo.create_job(c, "Hook", "Commercial", "TBC", "Hook")
    c.execute("INSERT INTO visit_weather (project_name, client, date, temperature) "
              "VALUES ('Hook','TBC','2026-05-29','12 °C')")
    c.commit()
    page = JobsListPage(c)
    monkeypatch.setattr(QMessageBox, "question", lambda *a, **k: QMessageBox.StandardButton.Yes)
    monkeypatch.setattr("shared.backup_service.backup_main_only", lambda label: True)
    job = repo.get_job(c, jid)
    assert page._move_weather_with(job, {"mode": "Commercial", "project": "Hook", "client": "Acme"})
    assert c.execute("SELECT client FROM visit_weather").fetchone()[0] == "Acme"
