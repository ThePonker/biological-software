"""Round A part 2 (3 Dec 2026): rename takes report data, one tidy_name, Edit Specimen VC,
one has_committed, blank sex in the double check, embargo saved to the job, weather saved where
it is read, blank client in Examen, duplicate survey keys. Purpose-made databases only."""
import inspect
import os
import sqlite3

import pytest

import paths
from DataEntry import staging_repo as repo
from shared import project_names, project_rename, visit_weather as vw

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")


@pytest.fixture(scope="module")
def qapp():
    from PySide6.QtWidgets import QApplication
    return QApplication.instance() or QApplication([])


# ---------------------------------------------------------------- 1. rename
def _obs_db(path, weather=((("Glory", "BAM", "2026-06-01")),)):
    c = sqlite3.connect(path)
    c.executescript("""
    CREATE TABLE observations (id INTEGER PRIMARY KEY, record_type TEXT, project_name TEXT, client TEXT);
    CREATE TABLE contributed_observations (id INTEGER PRIMARY KEY, project_name TEXT, client TEXT);
    CREATE TABLE entry_jobs (id INTEGER PRIMARY KEY, mode TEXT, project TEXT, client TEXT);
    CREATE TABLE visit_weather (id INTEGER PRIMARY KEY, project_name TEXT NOT NULL,
        client TEXT NOT NULL DEFAULT '', date TEXT NOT NULL, temperature TEXT DEFAULT '',
        UNIQUE(project_name, client, date));
    INSERT INTO observations (record_type, project_name, client) VALUES ('Commercial','Glory','BAM');
    INSERT INTO contributed_observations (project_name, client) VALUES ('Glory','BAM');
    INSERT INTO entry_jobs (mode, project, client) VALUES ('Commercial','Glory','BAM');
    """)
    c.executemany("INSERT INTO visit_weather (project_name, client, date) VALUES (?,?,?)", list(weather))
    c.commit()
    return c


def _ex_db(path, extra=()):
    c = sqlite3.connect(path)
    c.executescript("""
    CREATE TABLE benchmark_choices (project_name TEXT NOT NULL, client TEXT NOT NULL DEFAULT '',
        survey_year TEXT NOT NULL DEFAULT '', included INTEGER NOT NULL,
        PRIMARY KEY(project_name, client, survey_year));
    CREATE TABLE status_downgrade_overrides (project_name TEXT NOT NULL, client TEXT NOT NULL DEFAULT '',
        survey_year TEXT NOT NULL DEFAULT '', tvk TEXT NOT NULL, bracket INTEGER NOT NULL,
        PRIMARY KEY(project_name, client, survey_year, tvk));
    INSERT INTO benchmark_choices VALUES ('Glory','BAM','2026',1);
    INSERT INTO status_downgrade_overrides VALUES ('Glory','BAM','2026','T1',2);
    """)
    for sql in extra:
        c.execute(sql)
    c.commit()
    return c


def test_rename_moves_weather_and_both_examen_tables(tmp_path):
    o, e = _obs_db(tmp_path / "o.db"), _ex_db(tmp_path / "e.db")
    done = project_rename.rename(o, ("Glory", "BAM"), (" Glory Park ", " "), examen_conn=e)
    assert done["observations"] == 1 and done["visit_weather"] == 1
    assert done["benchmark_choices"] == 1 and done["status_downgrade_overrides"] == 1
    assert o.execute("SELECT project_name, client FROM visit_weather").fetchall() == [("Glory Park", "")]
    assert o.execute("SELECT project_name, client FROM observations").fetchall() == [("Glory Park", None)]
    assert e.execute("SELECT project_name, client FROM benchmark_choices").fetchall() == [("Glory Park", "")]
    assert e.execute("SELECT project_name, client FROM status_downgrade_overrides").fetchall() == [("Glory Park", "")]


def test_rename_refuses_on_collision_and_changes_nothing(tmp_path):
    o = _obs_db(tmp_path / "o.db", weather=[("Glory", "BAM", "2026-06-01"), ("New", "X", "2026-06-01")])
    e = _ex_db(tmp_path / "e.db", ["INSERT INTO benchmark_choices VALUES ('New','X','2026',0)"])
    with pytest.raises(ValueError) as err:
        project_rename.rename(o, ("Glory", "BAM"), ("New", "X"), examen_conn=e)
    msg = str(err.value)
    assert "visit_weather" in msg and "2026-06-01" in msg and "benchmark_choices" in msg
    assert o.execute("SELECT COUNT(*) FROM observations WHERE project_name='Glory'").fetchone()[0] == 1
    assert o.execute("SELECT COUNT(*) FROM visit_weather WHERE project_name='Glory'").fetchone()[0] == 1
    assert e.execute("SELECT COUNT(*) FROM benchmark_choices WHERE project_name='Glory'").fetchone()[0] == 1


def test_rename_skips_missing_tables_and_reports_a_partial(tmp_path):
    o = sqlite3.connect(tmp_path / "o.db")
    o.executescript("CREATE TABLE observations (id INTEGER PRIMARY KEY, record_type TEXT, "
                    "project_name TEXT, client TEXT); "
                    "INSERT INTO observations (record_type, project_name, client) VALUES ('Commercial','A','B');")
    e = sqlite3.connect(tmp_path / "e.db")             # no examen tables at all
    done = project_rename.rename(o, ("A", "B"), ("A2", "B"), examen_conn=e)
    assert done == {"observations": 1}

    o2, e2 = _obs_db(tmp_path / "o2.db"), _ex_db(tmp_path / "e2.db")

    class Boom:                                        # examen write fails after the main one
        def __getattr__(self, n):
            return getattr(e2, n)

        def execute(self, sql, *a):
            if sql.lstrip().upper().startswith("UPDATE"):
                raise sqlite3.OperationalError("disk full")
            return e2.execute(sql, *a)

        def __enter__(self):
            return self

        def __exit__(self, *a):
            return False
    # examen.db is written first now: a failure there stops the rename with NOTHING changed
    with pytest.raises(ValueError, match="Nothing was changed"):
        project_rename.rename(o2, ("Glory", "BAM"), ("G2", "BAM"), examen_conn=Boom())
    assert o2.execute("SELECT project_name FROM observations").fetchone()[0] == "Glory"
    assert e2.execute("SELECT project_name FROM benchmark_choices").fetchone()[0] == "Glory"


# ---------------------------------------------------------------- tidy_name
def test_tidy_name_strips_ends_only():
    assert project_names.tidy_name(" Derby  Park ") == "Derby  Park"
    assert project_names.tidy_name("   ") is None and project_names.tidy_name(None) is None


def test_the_callers_use_the_shared_tidy_name():
    from DataEntry import commit_service
    from Observatum.src.views.dialogs import mark_commercial_dialog
    from Observatum.src.views.dialogs.observation_import_wizard import wizard_import_mixin
    assert repo.tidy_name is project_names.tidy_name
    assert commit_service.tidy_name is project_names.tidy_name
    assert "tidy_name" in inspect.getsource(project_rename)
    assert "tidy_name" in inspect.getsource(wizard_import_mixin.WizardImportMixin._get_commercial_field)
    assert "tidy_name" in inspect.getsource(mark_commercial_dialog.MarkCommercialDialog.get_commercial_data)
    assert not hasattr(repo, "_trimmed")


# ---------------------------------------------------------------- 2. Edit Specimen VC
def test_edit_specimen_clears_a_stale_vc(qapp):
    from src.views.dialogs.add_specimen_dialog import AddSpecimenDialog

    class VC:
        def validate_grid_ref(self, g):
            return True, ""

        def get_vc_from_grid_ref(self, g):
            return (12, "North Hampshire") if g.startswith("SU") else None

        def get_vice_county(self, g):
            got = self.get_vc_from_grid_ref(g)
            return {"number": got[0], "name": got[1]} if got else None

    spec = {"id": 9, "species_name": "Carabus violaceus", "grid_ref": "SU752543",
            "vice_county": "North Hampshire", "vc_number": 12}
    d = AddSpecimenDialog(None, None, VC(), existing_specimen=spec)
    assert d.get_specimen_data()["vc_number"] == 12
    d.gridref_edit.setText("")                         # cleared
    got = d.get_specimen_data()
    assert got["vc_number"] is None and got["vice_county"] is None
    d.gridref_edit.setText("TQ123456")                 # unplaceable
    got = d.get_specimen_data()
    assert got["vc_number"] is None and got["vice_county"] is None


# ---------------------------------------------------------------- 3/4. commit_service
@pytest.fixture
def conn(tmp_path):
    c = sqlite3.connect(tmp_path / "observatum.db")
    c.row_factory = sqlite3.Row
    repo.ensure_schema(c)
    c.execute("CREATE TABLE observations (id INTEGER PRIMARY KEY, record_type TEXT, "
              "project_name TEXT, client TEXT, import_notes TEXT)")
    yield c
    c.close()


def test_has_committed_from_records_without_a_stamp_and_export_keeps_it(conn, tmp_path):
    from DataEntry import commit_service as cs
    jid = repo.create_job(conn, "Glory", "Commercial", "BAM", "Glory Park")
    job = repo.get_job(conn, jid)
    assert not cs.has_committed(conn, job)
    conn.execute("INSERT INTO observations (record_type, project_name, client) "
                 "VALUES ('Commercial','Glory Park','BAM')")
    assert not cs.has_committed(conn, job)             # someone else's records (e.g. the wizard)
    conn.execute("INSERT INTO observations (record_type, project_name, client, import_notes) "
                 "VALUES ('Commercial','Glory Park','BAM',?)", (f"DataEntry batch 2026-12-03T10:00:00 job {jid}",))
    assert cs.has_committed(conn, job)                 # this job's own batch, no stamp
    repo.insert_row(conn, jid, {"species_name": "Amara aenea", "date": "2026-06-05"})
    cs.export_and_discard(conn, job, str(tmp_path / "x.csv"), [("species_name", "Species", 0, 0)])
    assert repo.get_job(conn, jid)["status"] == "committed"
    # a job with nothing committed is still "exported"
    j2 = repo.create_job(conn, "Other", "Commercial", "BAM", "Other")
    cs.export_and_discard(conn, repo.get_job(conn, j2), str(tmp_path / "y.csv"), [("species_name", "S", 0, 0)])
    assert repo.get_job(conn, j2)["status"] == "exported"
    # a stamp alone is enough
    j3 = repo.create_job(conn, "Third", "Commercial", "BAM", "Third")
    cs._note_on_job(conn, repo.get_job(conn, j3), "Committed 3 on 01/12/2026")
    assert cs.has_committed(conn, repo.get_job(conn, j3))


def test_widget_and_discard_use_the_one_rule():
    from DataEntry import data_entry_widget
    src = inspect.getsource(data_entry_widget.DataEntryWidget._has_committed)
    assert "has_committed" in src and "SELECT" not in src


def test_blank_sex_is_not_recorded_in_the_double_check():
    from DataEntry import commit_service as cs
    base = {"species_name": "Amara aenea", "date": "2026-06-05", "grid_ref": "TQ1", "method": "Net",
            "trap_number": "", "stage": "Adult"}
    assert cs.double_key({**base, "sex": ""}) == cs.double_key({**base, "sex": "Not recorded"})
    assert cs.double_key({**base, "sex": None}) == cs.double_key({**base, "sex": "not recorded"})
    assert cs.double_key({**base, "sex": "Male"}) != cs.double_key({**base, "sex": ""})
    row = {**base, "sex": ""}
    issues = cs.precommit_issues([{**row, "species_tvk": "T1"}, {**base, "sex": "Not recorded",
                                                                "species_tvk": "T1"}])
    assert issues.get("double")


# ---------------------------------------------------------------- 5. embargo on the job
def test_embargo_default_comes_from_the_job_and_edit_details_has_it(qapp):
    from PySide6.QtCore import QDate
    from DataEntry.grid_dialogs import EmbargoDialog
    from DataEntry.jobs_list_page import NewJobDialog
    future = QDate.currentDate().addYears(1).toString("yyyy-MM-dd")
    assert EmbargoDialog(None, future).value() == future
    # no embargo yet: the dialog starts embargoed for two years (5 Dec 2026); "No embargo" is a choice
    two_years = QDate.currentDate().addYears(2).toString("yyyy-MM-dd")
    dlg0 = EmbargoDialog(None, None)
    assert dlg0.value() == two_years and dlg0.date.isEnabled()
    dlg0.rb_none.setChecked(True)
    assert dlg0.value() is None and not dlg0.date.isEnabled()
    job = {"id": 1, "name": "J", "mode": "Commercial", "project": "P", "client": "C",
           "embargo_until": future}
    dlg = NewJobDialog(None, [], job=job)
    assert dlg.values()["embargo_until"] == future
    dlg.chk_embargo.setChecked(False)
    assert dlg.values()["embargo_until"] is None
    assert "embargo_until" not in NewJobDialog(None, []).values()


def test_commit_saves_the_chosen_embargo_to_the_job(tmp_path, monkeypatch, qapp):
    from PySide6.QtWidgets import QDialog, QMessageBox
    from DataEntry import grid_exits_mixin as gx
    c = sqlite3.connect(tmp_path / "o.db")
    c.row_factory = sqlite3.Row
    repo.ensure_schema(c)
    jid = repo.create_job(c, "J", "Commercial", "C", "P")
    chosen = []

    class Emb:
        def __init__(self, parent, current=None):
            chosen.append(current)

        def exec(self):
            return QDialog.DialogCode.Accepted

        def value(self):
            return "2031-01-02"
    monkeypatch.setattr(gx, "EmbargoDialog", Emb)
    monkeypatch.setattr(QMessageBox, "question", lambda *a, **k: QMessageBox.StandardButton.Yes)
    monkeypatch.setattr(QMessageBox, "warning", lambda *a, **k: None)
    monkeypatch.setattr(QMessageBox, "information", lambda *a, **k: None)
    monkeypatch.setattr(gx.GridExitsMixin, "_confirm_precommit_issues", lambda self, cs: True)
    import shared.observatum_keys as ok
    monkeypatch.setattr(ok, "user_initials", lambda settings=None: "TST")
    from DataEntry import grid_specimens
    monkeypatch.setattr(grid_specimens, "confirm_keeps_before_commit", lambda w: True)

    class G(gx.GridExitsMixin):
        _conn = c
        _job_id = jid
        _job = repo.get_job(c, jid)
        _commit_cb = staticmethod(lambda job_id, emb: {"error": "stop", "committed": 0})
        _model = type("M", (), {"real_count": lambda self: 3})()

        finished = committed = type("S", (), {"emit": lambda self, *a: None})()

        def __getattr__(self, n):
            return lambda *a, **k: None

        def __init__(self):
            pass
    g = G.__new__(G)
    g._job = dict(G._job)
    g._do_commit()
    assert repo.get_job(c, jid)["embargo_until"] == "2031-01-02"
    g._do_commit()                                     # now the job's saved embargo is offered
    assert chosen[-1] == "2031-01-02"


# ---------------------------------------------------------------- 6. weather where it is read
def test_save_weather_writes_the_database_it_is_given(tmp_path, monkeypatch):
    ddl = ("CREATE TABLE visit_weather (id INTEGER PRIMARY KEY, project_name TEXT NOT NULL, "
           "client TEXT NOT NULL DEFAULT '', date TEXT NOT NULL, temperature TEXT NOT NULL DEFAULT '', "
           "wind TEXT NOT NULL DEFAULT '', cloud TEXT NOT NULL DEFAULT '', notes TEXT NOT NULL DEFAULT '', "
           "updated_at TEXT, UNIQUE(project_name, client, date))")
    live, other = tmp_path / "live.db", tmp_path / "standalone.db"
    for p in (live, other):
        k = sqlite3.connect(p)
        k.execute(ddl)
        k.commit()
        k.close()
    monkeypatch.setattr(paths, "OBSERVATUM_DB", live)
    monkeypatch.setattr("shared.away_mode.away_active", lambda: False)
    row = {"date": "2026-06-01", "temperature": "16 °C"}
    assert vw.save_weather("P", "C", [row], db=other) == 1
    assert vw.weather_for("P", "C", db=other)["2026-06-01"]["temperature"] == "16 °C"
    assert vw.weather_for("P", "C") == {}              # the default database was not touched
    # writes only the keys given
    vw.save_weather("P", "C", [{"date": "2026-06-01", "notes": "dry"}], db=other)
    got = vw.weather_for("P", "C", db=other)["2026-06-01"]
    assert got["temperature"] == "16 °C" and got["notes"] == "dry"
    k = sqlite3.connect(other)
    assert vw.db_path_of(k) == str(other) and vw.db_path_of(sqlite3.connect(":memory:")) is None


def test_the_dialog_saves_to_its_own_connection(tmp_path, monkeypatch, qapp):
    live = tmp_path / "live.db"
    k = sqlite3.connect(live)
    k.execute("CREATE TABLE entry_staging (id INTEGER PRIMARY KEY, job_id INT, species_name TEXT, date TEXT)")
    k.execute("INSERT INTO entry_staging (job_id, species_name, date) VALUES (1,'a','2026-06-01')")
    k.execute("CREATE TABLE visit_weather (id INTEGER PRIMARY KEY, project_name TEXT NOT NULL, "
              "client TEXT NOT NULL DEFAULT '', date TEXT NOT NULL, temperature TEXT NOT NULL DEFAULT '', "
              "wind TEXT NOT NULL DEFAULT '', cloud TEXT NOT NULL DEFAULT '', notes TEXT NOT NULL DEFAULT '', "
              "updated_at TEXT, UNIQUE(project_name, client, date))")
    k.commit()
    elsewhere = tmp_path / "elsewhere.db"
    sqlite3.connect(elsewhere).close()
    monkeypatch.setattr(paths, "OBSERVATUM_DB", elsewhere)     # the default is NOT the dialog's db
    monkeypatch.setattr("shared.away_mode.away_active", lambda: False)
    from DataEntry.visit_weather_dialog import VisitWeatherDialog
    d = VisitWeatherDialog(k, {"id": 1, "name": "J", "project": "P", "client": "C"})
    assert d.save_btn.isEnabled()
    d.table.item(0, 4).setText("16")
    d._save()
    assert vw.weather_for("P", "C", db=live)["2026-06-01"]["temperature"] == "16 °C"


# ---------------------------------------------------------------- 7. blank client in Examen
def _assess_db(tmp_path, monkeypatch):
    from Examen import examen_data as ed
    p = tmp_path / "observatum.db"
    c = sqlite3.connect(p)
    c.executescript("""
    CREATE TABLE observations (id INTEGER PRIMARY KEY, record_type TEXT);
    CREATE TABLE assessment_records (id INTEGER PRIMARY KEY, record_type TEXT, project_name TEXT,
        client TEXT, site_name TEXT, date TEXT, species_name TEXT, species_tvk TEXT, vc_number INTEGER);
    """)
    rows = [("Hook", None, "2025-06-01", "A", 74), ("Hook", "", "2025-06-02", "B", 74),
            ("Hook", "ACME", "2025-06-03", "C", 22), ("Hook", "ACME", "2025-06-04", "D", 22),
            ("Hook", "ACME", "2025-06-05", "E", 22)]
    c.executemany("INSERT INTO assessment_records (record_type, project_name, client, date, species_name, "
                  "vc_number) VALUES ('Commercial',?,?,?,?,?)", rows)
    c.commit()
    c.close()
    monkeypatch.setattr(ed, "DB_PATH", p)
    return ed, p


def test_blank_client_does_not_take_in_another_clients_rows(tmp_path, monkeypatch):
    ed, p = _assess_db(tmp_path, monkeypatch)
    c = sqlite3.connect(p)
    where, params = ed.survey_records_where("Hook", "", survey_year="2025")
    assert c.execute(f"SELECT COUNT(*) FROM assessment_records WHERE {where}", params).fetchone()[0] == 2
    where, params = ed.survey_records_where("Hook", None, survey_year="2025")
    assert c.execute(f"SELECT COUNT(*) FROM assessment_records WHERE {where}", params).fetchone()[0] == 2
    where, params = ed.survey_records_where("Hook", "ACME", survey_year="2025")
    assert c.execute(f"SELECT COUNT(*) FROM assessment_records WHERE {where}", params).fetchone()[0] == 3
    from Examen import workbook_export as we
    w, prm = we._survey_where("Hook", "", 2025)
    assert c.execute(f"SELECT COUNT(*) FROM assessment_records WHERE {w}", prm).fetchone()[0] == 2
    assert ed.derive_jurisdiction("Hook", "", survey_year="2025") != ed.derive_jurisdiction(
        "Hook", "ACME", survey_year="2025")


def test_load_all_projects_groups_null_and_blank_client_together(tmp_path, monkeypatch):
    ed, _ = _assess_db(tmp_path, monkeypatch)
    monkeypatch.setattr(ed, "_enrich_projects", lambda *a, **k: None)
    got = sorted((p.client, p.record_count) for p in ed.load_all_projects(by_year=True))
    assert got == [("", 2), ("ACME", 3)]


def test_enrich_uses_blank_client_exactly(tmp_path, monkeypatch):
    src = inspect.getsource(__import__("Examen.examen_data", fromlist=["x"])._enrich_projects)
    assert "COALESCE(client,'') = ?" in src and "if proj.client" not in src


# ---------------------------------------------------------------- 8. reference check keys
def test_two_clients_sharing_a_survey_key_stop_the_check():
    from types import SimpleNamespace as P
    from shared.survey_keys import duplicate_key_message, survey_key
    a = P(project_name="Hook", survey_year="2025", client="A")
    b = P(project_name="Hook", survey_year="2025", client="B")
    c = P(project_name="Hook", survey_year="2026", client="B")
    assert survey_key(a) == "Hook 2025"
    msg = duplicate_key_message([a, b, c])
    assert msg == "two clients share 'Hook 2025' -- the reference check cannot tell them apart"
    assert duplicate_key_message([a, c]) == ""
    assert duplicate_key_message([a, P(project_name="Hook", survey_year="2025", client=" A ")]) == ""
    for script in ("check_sqi_table.py", "check_reference_figures.py"):
        text = open(os.path.join(os.path.dirname(__file__), "..", "scripts", script), encoding="utf-8").read()
        assert "duplicate_key_message" in text and "sys.exit(1)" in text


# ---- review fixes, 3 Dec 2026 -----------------------------------------------------------------

def test_rename_stops_before_any_change_when_examen_is_locked(tmp_path):
    from shared import project_rename as pr
    obs = sqlite3.connect(tmp_path / "o.db")
    obs.execute("CREATE TABLE observations (id INTEGER PRIMARY KEY, record_type TEXT, project_name TEXT, client TEXT)")
    obs.execute("INSERT INTO observations (record_type, project_name, client) VALUES ('Commercial','Old','C')")
    obs.commit()
    ex = sqlite3.connect(tmp_path / "e.db")
    ex.execute("CREATE TABLE benchmark_choices (project_name TEXT, client TEXT, survey_year TEXT, included INTEGER)")
    ex.execute("INSERT INTO benchmark_choices VALUES ('Old','C','2025',0)")
    ex.commit()
    other = sqlite3.connect(tmp_path / "e.db", timeout=0.1)     # Examen holding the database
    other.execute("BEGIN IMMEDIATE")
    ex2 = sqlite3.connect(tmp_path / "e.db", timeout=0.1)
    with pytest.raises(ValueError, match="Nothing was changed"):
        pr.rename(obs, ("Old", "C"), ("New", "C"), examen_conn=ex2)
    assert obs.execute("SELECT project_name FROM observations").fetchone()[0] == "Old"
    other.rollback()
    pr.rename(obs, ("Old", "C"), ("New", "C"), examen_conn=ex2)
    assert obs.execute("SELECT project_name FROM observations").fetchone()[0] == "New"
    assert ex.execute("SELECT project_name FROM benchmark_choices").fetchone()[0] == "New"


def test_has_committed_counts_only_this_jobs_records(tmp_path):
    from DataEntry import commit_service as cs
    from DataEntry import staging_repo as repo
    conn = sqlite3.connect(tmp_path / "s.db")
    conn.row_factory = sqlite3.Row
    repo.ensure_schema(conn)
    conn.execute("CREATE TABLE observations (id INTEGER PRIMARY KEY, record_type TEXT, project_name TEXT,"
                 " client TEXT, import_notes TEXT)")
    old_job = repo.create_job(conn, "Old", "Commercial", "C", "Survey")
    conn.execute("UPDATE entry_jobs SET created_at = '2026-10-01 09:00:00' WHERE id = ?", (old_job,))
    # an earlier job's commit (no job id in the stamp) and a wizard import for the same survey
    conn.execute("INSERT INTO observations (record_type, project_name, client, import_notes) VALUES "
                 "('Commercial','Survey','C','DataEntry batch 2026-10-05T10:00:00')")
    conn.execute("INSERT INTO observations (record_type, project_name, client, import_notes) VALUES "
                 "('Commercial','Survey','C','Wizard import 2026-11-01')")
    new_job = repo.create_job(conn, "New", "Commercial", "C", "Survey")
    conn.execute("UPDATE entry_jobs SET created_at = '2026-12-03 09:00:00' WHERE id = ?", (new_job,))
    conn.commit()
    assert cs.has_committed(conn, repo.get_job(conn, old_job))       # its older, unstamped commit
    assert not cs.has_committed(conn, repo.get_job(conn, new_job))   # others' records don't count
    conn.execute("INSERT INTO observations (record_type, project_name, client, import_notes) VALUES "
                 "('Commercial','Survey','C',?)", (f"DataEntry batch 2026-12-03T10:00:00 job {new_job}",))
    assert cs.has_committed(conn, repo.get_job(conn, new_job))
