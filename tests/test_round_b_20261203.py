"""Round B (3 Dec 2026): sub-location means the area within a site, compartments by site +
sub-location, survey columns shown and searched, the Edit dialog's sample fields, the upload
wizard on the shared lists, weather per site and Table 4.1 from visits. Purpose-made databases."""
import importlib.util
import os
import sqlite3

import pytest

import paths
from shared import visit_weather as vw
from shared import vocab

HERE = os.path.dirname(__file__)


def _load(name):
    path = os.path.join(HERE, "..", "scripts", "_oneoff", name)
    spec = importlib.util.spec_from_file_location(name[:-3], path)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


@pytest.fixture
def qapp():
    from PySide6.QtWidgets import QApplication
    return QApplication.instance() or QApplication([])


@pytest.fixture(autouse=True)
def not_away(monkeypatch):
    monkeypatch.setattr("shared.away_mode.away_active", lambda: False)


# ---- 1. the sub-location tidy --------------------------------------------------------------------
TIDY = _load("tidy_sub_locations_20261203.py")


@pytest.mark.parametrize("before,after", [
    (("Fleetmoss", "Fleetmoss", "Pitfall Trap", None), ("Fleet Moss", None, "Pitfall Trap", None)),
    (("Kingsdale", "Kingsdale", "Sieving", "x"), ("Kingsdale", None, "Sieving", "x")),
    (("Fleet Moss", "Fleet Moss", "Net", None), ("Fleet Moss", None, "Net", None)),
    (("Hook", "Parcel 3 - Wood North", "Net", None), ("Hook", "Parcel 3", "Net", "Wood North")),
    (("Hook", "Parcel 3 - Wood MV", "Field Observation", None), ("Hook", "Parcel 3", "MV Light", "Wood")),
    (("Hook", "Parcel 4 - Pond MV", "MV Light", "Wing Case"), ("Hook", "Parcel 4", "MV Light", "Pond; Wing Case")),
    (("Coedely", "Comp 6 Pond 10", None, None), ("Coedely", "Comp 6", None, "Pond 10")),
    (("Hook", "Parcel 4", "Net", None), ("Hook", "Parcel 4", "Net", None)),         # already right
    (("Scunthorpe", "App Site", "Net", None), ("Scunthorpe", "App Site", "Net", None)),
    (("Hook", "Parcel 3 - Pond", "Net", "Pond; seen"), ("Hook", "Parcel 3", "Net", "Pond; seen")),
    (("Hook", "Parcel 10", "Net", None), ("Hook", "Parcel 10", "Net", None)),          # review 3 Dec
    (("Hook", "Parcel 42", "Net", None), ("Hook", "Parcel 42", "Net", None)),
    (("Hook", "Field Gate", "Net", None), ("Hook", "Field Gate", "Net", None)),
    (("Hook", "Parcel 10 - Wood", "Net", "Woodland edge"), ("Hook", "Parcel 10", "Net", "Wood; Woodland edge")),
])
def test_tidy_rules(before, after):
    assert TIDY.tidy(*before) == after
    assert TIDY.tidy(*after) == after                    # a second pass changes nothing


def _staging_db(tmp_path):
    db = str(tmp_path / "o.db")
    c = sqlite3.connect(db)
    c.executescript("""
        CREATE TABLE entry_jobs (id INTEGER PRIMARY KEY, project TEXT, status TEXT);
        CREATE TABLE entry_staging (id INTEGER PRIMARY KEY, job_id INT, site_name TEXT,
            sub_location TEXT, method TEXT, comment TEXT, updated_at TEXT);
        CREATE TABLE observations (id INTEGER PRIMARY KEY, project_name TEXT, site_name TEXT,
            sub_location TEXT, method TEXT, comment TEXT, updated_at TEXT);
        INSERT INTO entry_jobs VALUES (1, 'Hook', 'active'), (2, 'Old', 'committed');
        INSERT INTO entry_staging (job_id, site_name, sub_location, method, comment) VALUES
            (1, 'Hook', 'Parcel 3 - Wood MV', 'Field Observation', NULL),
            (1, 'Fleetmoss', 'Fleetmoss', 'Pitfall Trap', 'kept'),
            (1, 'Hook', 'Parcel 4', 'Net', NULL),
            (2, 'Hook', 'Parcel 3 - Pond', 'Net', NULL);
        INSERT INTO observations (project_name, site_name, sub_location, method, comment) VALUES
            ('Coedely Park', 'Coedely', 'Comp 6 Pond 7', 'Net', NULL);
    """)
    c.commit()
    c.close()
    return db


def test_tidy_script_dry_run_apply_and_again(tmp_path, capsys):
    db = _staging_db(tmp_path)
    bk = str(tmp_path / "bk")
    assert TIDY.main(["--db", db, "--backup-dir", bk]) == 0
    out = capsys.readouterr().out
    assert "DRY RUN" in out and "entry_staging: 2 row(s)" in out
    assert "Not included: 1 committed record(s)" in out and "method Field Observation -> MV Light" in out
    assert TIDY.main(["--db", db, "--backup-dir", bk, "--apply"]) == 0
    c = sqlite3.connect(db)
    rows = c.execute("SELECT site_name, sub_location, method, comment FROM entry_staging ORDER BY id").fetchall()
    assert rows == [("Hook", "Parcel 3", "MV Light", "Wood"), ("Fleet Moss", None, "Pitfall Trap", "kept"),
                    ("Hook", "Parcel 4", "Net", None), ("Hook", "Parcel 3 - Pond", "Net", None)]  # committed job left
    assert c.execute("SELECT sub_location FROM observations").fetchone()[0] == "Comp 6 Pond 7"
    assert any(f.endswith("_changes.csv") for f in os.listdir(bk))
    assert TIDY.main(["--db", db, "--backup-dir", bk, "--include-records", "--apply"]) == 0
    assert c.execute("SELECT sub_location, comment FROM observations").fetchone() == ("Comp 6", "Pond 7")
    assert TIDY.main(["--db", db, "--backup-dir", bk, "--include-records"]) == 0
    assert "Nothing to tidy" in capsys.readouterr().out


# ---- 2. compartments by site + sub-location ----------------------------------------------------
def test_compartments_one_site_named_by_area():
    from Examen import compartments as cp
    split = cp.split_records([("Hook", "Parcel 1", "T1", "a", 2), ("hook ", "Parcel 2", "T2", "b", 1),
                              ("Hook", None, "T1", "a", 1)])
    assert set(split) == {"Parcel 1", "Parcel 2", cp.NO_COMPARTMENT}
    assert not any(c["several_sites"] for c in split.values())


def test_compartments_several_sites_never_merge():
    from Examen import compartments as cp
    split = cp.split_records([("Kingsdale", "Pitfall 1", "T1", "a", 2), ("Nethergill", "Pitfall 1", "T2", "b", 1),
                              ("Park Fell", "", "T3", "c", 1)])
    assert set(split) == {"Kingsdale - Pitfall 1", "Nethergill - Pitfall 1", "Park Fell"}

    class A:
        total_species, key_species_count, overall_sqi = 1, 0, None
    res = cp.analyse_compartments(split, lambda t, n: A(), combined=A())
    assert res.several_sites
    assert any("more than one site" in n for n in res.table()[2])


def test_compartments_old_four_column_rows_still_read():
    from Examen import compartments as cp
    split = cp.split_records([("Parcel 1", "T1", "a", 2), (None, "T2", "b", 1)])
    assert set(split) == {"Parcel 1", cp.NO_COMPARTMENT}


# ---- 3. the shared lists -------------------------------------------------------------------------
@pytest.mark.parametrize("field,typed,want", [
    ("stage", "adult", "Adult"), ("stage", " LARVA ", "Larva"), ("method", "pitfall  trap", "Pitfall Trap"),
    ("sex", "female", "Female"), ("certainty", "likely", "Likely"), ("stage", "Fit 3", "Fit 3"),
    ("stage", "", ""), ("method", None, ""),
])
def test_standard(field, typed, want):
    assert vocab.standard(field, typed) == want


def test_wizard_personal_fields_use_lists_and_certain(qapp):
    from src.views.dialogs.observation_import_wizard.validation_worker import ImportMode
    from src.views.dialogs.observation_import_wizard.validation_worker import ObservationValidationWorker as ValidationWorker
    mapping = {"species_name": "Species", "date": "Date", "stage": "Stage", "method": "Method",
               "certainty": "Cert", "sub_location": "Area", "trap_number": "Trap", "visit_number": "Visit"}
    w = ValidationWorker([], mapping, ImportMode.COMMERCIAL_UPLOAD)
    got = w._extract_personal_fields({"Species": "Rutpela maculata", "Date": "01/06/2024", "Stage": "adult",
                                      "Method": "pitfall trap", "Cert": "", "Area": "Parcel 4",
                                      "Trap": "fit 3", "Visit": "2"})
    assert (got["stage"], got["method"], got["recorder_certainty"]) == ("Adult", "Pitfall Trap", "Certain")
    assert (got["sub_location"], got["trap_number"], got["visit_number"]) == ("Parcel 4", "FIT 3", "2")


def test_wizard_maps_survey_headings():
    from shared.import_core import auto_map_columns
    from src.views.dialogs.observation_import_wizard.wizard_file_mixin import PERSONAL_COLUMN_PATTERNS
    m = auto_map_columns(["Species", "Date", "Site name", "Sub-location", "Trap", "Visit"],
                         PERSONAL_COLUMN_PATTERNS)
    assert m["sub_location"] == "Sub-location" and m["trap_number"] == "Trap" and m["visit_number"] == "Visit"
    assert m["site_name"] == "Site name"


# ---- 4. the Edit dialog's sample fields --------------------------------------------------------
def test_sample_fields_keep_off_list_and_blank_is_none(qapp):
    from src.views.dialogs.sample_fields import OFF_LIST, SampleFields
    f = SampleFields()
    stored = {"sex": "female", "stage": "adult-ish", "method": "Net", "quantity": 3,
              "sub_location": " Parcel  4 ", "trap_number": "pit 1"}
    f.set_values(stored)
    assert f.widget("sex").currentText() == "Female"            # another case: the list entry
    assert f.widget("stage").currentText() == "adult-ish" + OFF_LIST
    assert f.values() == stored                                   # untouched: saved as stored
    f.widget("sub_location").setText(" Parcel  5 ")
    f.widget("trap_number").setText("pit 2")
    f.widget("sex").setCurrentIndex(0)
    f.widget("quantity").setText("  ")
    v = f.values()
    assert (v["sub_location"], v["trap_number"], v["sex"], v["quantity"]) == (
        "Parcel 5", "Pitfall 2", None, None)
    assert v["stage"] == "adult-ish" and v["method"] == "Net"
    f.widget("quantity").setText("c.5")
    assert "whole number" in f.problem() and f.values()["quantity"] == "c.5"
    f.widget("quantity").setText("0")
    assert f.problem()


def test_edit_dialog_returns_sample_fields(qapp):
    from src.views.dialogs.edit_observation_dialog import EditObservationDialog
    d = EditObservationDialog(observation={"species_name": "Rutpela maculata", "species_tvk": "T",
                                           "date": "2024-06-01", "grid_ref": "SP58", "stage": "Larva",
                                           "trap_number": "FIT 2"})
    data = d.get_observation_data()
    assert data["stage"] == "Larva" and data["trap_number"] == "FIT 2" and data["sex"] is None


# ---- 5. survey columns in the table and the Location search ------------------------------------
def test_table_lists_survey_columns(qapp):
    from src.views.observations.observation_table_model import SURVEY_COLUMNS, ObservationTableModel
    keys = [c[0] for c in ObservationTableModel.ALL_COLUMNS]
    assert all(c in keys for c in SURVEY_COLUMNS)


def test_location_search_finds_area_and_trap(tmp_path):
    from src.repositories.observation_repository import ObservationRepository
    db = str(tmp_path / "s.db")
    c = sqlite3.connect(db)
    c.execute("CREATE TABLE observations (id INTEGER PRIMARY KEY, species_name TEXT, date TEXT, "
              "site_name TEXT, sub_location TEXT, trap_number TEXT, hidden_at TEXT)")
    c.executemany("INSERT INTO observations (species_name, date, site_name, sub_location, trap_number) "
                  "VALUES (?,?,?,?,?)", [("a", "2024", "Hook", "Parcel 4", "FIT 2"),
                                         ("b", "2024", "Hook", "Parcel 3", "Pitfall 1"),
                                         ("c", "2024", "Elsewhere", None, None)])
    c.commit()
    c.row_factory = sqlite3.Row
    repo = ObservationRepository.__new__(ObservationRepository)
    repo._execute = lambda q, p=(): c.execute(q, p).fetchall()
    repo._hidden = lambda: ""
    names = lambda text: sorted(o.species_name for o in repo.search(site_name=text))  # noqa: E731
    assert names("Parcel 4") == ["a"] and names("pitfall") == ["b"] and names("Hook") == ["a", "b"]


# ---- 6. weather per site -------------------------------------------------------------------------
OLD_WEATHER = """CREATE TABLE visit_weather (id INTEGER PRIMARY KEY AUTOINCREMENT,
    project_name TEXT NOT NULL, client TEXT NOT NULL DEFAULT '', date TEXT NOT NULL,
    temperature TEXT NOT NULL DEFAULT '', wind TEXT NOT NULL DEFAULT '', cloud TEXT NOT NULL DEFAULT '',
    notes TEXT NOT NULL DEFAULT '', updated_at TEXT, temperature_end TEXT NOT NULL DEFAULT '',
    wind_end TEXT NOT NULL DEFAULT '', cloud_end TEXT NOT NULL DEFAULT '',
    start_time TEXT NOT NULL DEFAULT '', end_time TEXT NOT NULL DEFAULT '',
    UNIQUE(project_name, client, date))"""


@pytest.fixture
def wdb(tmp_path, monkeypatch):
    db = tmp_path / "w.db"
    c = sqlite3.connect(db)
    c.execute(OLD_WEATHER)
    c.execute("INSERT INTO visit_weather (project_name, client, date, temperature) "
              "VALUES ('P','C','2026-06-01','14 °C')")
    c.commit()
    c.close()
    monkeypatch.setattr(paths, "OBSERVATUM_DB", db)
    return db


def test_upgrade_step_keeps_old_table_and_rows(wdb, tmp_path):
    from scripts import upgrade_db_20261203 as up
    assert vw.site_column_needed(sqlite3.connect(wdb))
    assert up.main(["--db", str(wdb), "--backup-dir", str(tmp_path / "bk"), "--apply"]) == 0
    c = sqlite3.connect(wdb)
    assert not vw.site_column_needed(c) and vw.site_ready(str(wdb))
    assert c.execute(f"SELECT COUNT(*) FROM {vw.OLD_TABLE}").fetchone()[0] == 1
    assert c.execute("SELECT date, site_name, temperature FROM visit_weather").fetchall() == [
        ("2026-06-01", "", "14 °C")]


def test_weather_saved_per_site_and_day_row_stands_for_all(wdb, tmp_path):
    from scripts import upgrade_db_20261203 as up
    up.main(["--db", str(wdb), "--backup-dir", str(tmp_path / "bk"), "--apply"])
    vw.save_weather("P", "C", [{"date": "2026-06-02", "site_name": "Kingsdale", "temperature": "10 °C"},
                               {"date": "2026-06-02", "site_name": "Nethergill", "temperature": "12 °C"}])
    rows = vw.weather_rows("P", "C")
    assert rows[("2026-06-02", "Kingsdale")]["temperature"] == "10 °C"
    assert vw.for_visit(rows, "2026-06-02", "Nethergill")["temperature"] == "12 °C"
    assert vw.for_visit(rows, "2026-06-01", "Kingsdale")["temperature"] == "14 °C"     # the day's row
    assert vw.weather_for("P", "C")["2026-06-02"]["temperature"] == "10 °C"


def test_site_refused_before_upgrade(wdb):
    with pytest.raises(RuntimeError, match="upgrade_db_20261203"):
        vw.save_weather("P", "C", [{"date": "2026-06-02", "site_name": "X", "temperature": "1"}])
    assert vw.save_weather("P", "C", [{"date": "2026-06-03", "temperature": "1"}]) == 1


def _job_conn(rows):
    c = sqlite3.connect(":memory:")
    c.execute("CREATE TABLE entry_staging (id INTEGER PRIMARY KEY, job_id INT, date TEXT, site_name TEXT)")
    c.executemany("INSERT INTO entry_staging (job_id, date, site_name) VALUES (1,?,?)", rows)
    return c


def test_dialog_one_row_per_site_and_saves_site(wdb, tmp_path, qapp):
    from scripts import upgrade_db_20261203 as up
    up.main(["--db", str(wdb), "--backup-dir", str(tmp_path / "bk"), "--apply"])
    from DataEntry.visit_weather_dialog import VisitWeatherDialog
    k = _job_conn([("2026-06-01", "Hook"), ("2026-06-02", "Kingsdale"), ("2026-06-02", "Nethergill")])
    d = VisitWeatherDialog(k, {"id": 1, "name": "J", "project": "P", "client": "C", "mode": "Commercial"})
    d._db = str(wdb)
    assert d.visits == [("2026-06-01", "Hook"), ("2026-06-02", "Kingsdale"), ("2026-06-02", "Nethergill")]
    assert d.table.item(0, 4).text() == "14 °C"            # the old day row shows for Hook
    d.table.item(2, 4).setText("9")
    d._save()
    assert vw.weather_rows("P", "C")[("2026-06-02", "Nethergill")]["temperature"] == "9 °C"


def test_dialog_two_sites_needs_upgrade(wdb, qapp):
    from DataEntry.visit_weather_dialog import SITE_MSG, VisitWeatherDialog
    k = _job_conn([("2026-06-02", "Kingsdale"), ("2026-06-02", "Nethergill")])
    d = VisitWeatherDialog(k, {"id": 1, "name": "J", "project": "P", "client": "C", "mode": "Commercial"})
    assert not d.save_btn.isEnabled() and d.note.text() == SITE_MSG


def test_dialog_personal_saves_nothing(wdb, qapp):
    from DataEntry.visit_weather_dialog import PERSONAL_MSG, VisitWeatherDialog
    d = VisitWeatherDialog(_job_conn([("2026-06-01", "Garden")]),
                           {"id": 1, "name": "Personal", "project": "", "client": "", "mode": "Personal"})
    assert not d.save_btn.isEnabled() and d.note.text() == PERSONAL_MSG


def test_rename_collision_includes_site(wdb, tmp_path):
    from scripts import upgrade_db_20261203 as up
    from shared import project_rename as pr
    up.main(["--db", str(wdb), "--backup-dir", str(tmp_path / "bk"), "--apply"])
    vw.save_weather("Q", "C", [{"date": "2026-06-01", "site_name": "Hook", "temperature": "1"}])
    c = sqlite3.connect(wdb)
    assert pr.collisions(c, "main", ("P", "C"), ("Q", "C")) == []        # different site: no clash
    vw.save_weather("Q", "C", [{"date": "2026-06-01", "temperature": "2"}])
    assert pr.collisions(c, "main", ("P", "C"), ("Q", "C"))


# ---- 7. Table 4.1 from visits --------------------------------------------------------------------
def _prev(*rows):        # (date, site, visit)
    return [[None, None, d, s, *([""] * 6), v] for d, s, v in rows]


def test_visits_include_weather_only_days_in_the_year():
    from Examen.report_pack_tables import visit_dates, visit_heads, visit_table
    scope = ("P", "C", "2026", _prev(("2026-06-01", "Hook", "1")))
    weather = {("2026-05-20", ""): {"temperature": "8 °C"}, ("2025-05-20", ""): {"temperature": "1"}}
    assert visit_dates(scope, weather) == [("2026-05-20", "", ""), ("2026-06-01", "Hook", "1")]
    rows = visit_table(scope, weather)
    assert rows[0][0] == "20 May 2026" and rows[0][2] == "8 °C"
    assert visit_heads(rows)[0][1] == "Visit"


def test_visits_by_site_when_several():
    from Examen.report_pack_tables import visit_heads, visit_table
    scope = ("P", "C", None, _prev(("2026-06-02", "Kingsdale", "1"), ("2026-06-02", "Nethergill", "1")))
    weather = {("2026-06-02", "Kingsdale"): {"temperature": "10 °C"}, ("2026-06-02", ""): {"temperature": "7 °C"}}
    rows = visit_table(scope, weather)
    assert [r[:2] for r in rows] == [["2 June 2026", "Kingsdale"], ["2 June 2026", "Nethergill"]]
    assert rows[0][3] == "10 °C" and rows[1][3] == "7 °C"
    assert visit_heads(rows)[0][1] == "Site"


def test_contributed_records_are_not_visits(tmp_path, monkeypatch):
    from Examen import report_pack_tables as T
    db = tmp_path / "a.db"
    c = sqlite3.connect(db)
    c.execute("CREATE TABLE assessment_records (origin TEXT, record_type TEXT, project_name TEXT, "
              "client TEXT, site_name TEXT, date TEXT, visit_number TEXT, species_tvk TEXT)")
    c.executemany("INSERT INTO assessment_records VALUES (?, 'Commercial', 'P', 'C', 'Hook', ?, '', 'T')",
                  [("own", "2026-06-01"), ("contributed", "2026-06-09")])
    c.commit()
    c.close()
    monkeypatch.setattr(paths, "OBSERVATUM_DB", db)
    assert [d for d, _s, _v in T.visit_dates(("P", "C", None, None))] == ["2026-06-01"]


def test_no_site_column_when_each_day_has_one_site():
    from Examen.report_pack_tables import visit_heads, visit_table
    scope = ("P", "C", None, _prev(("2026-06-01", "Bicester", "1"), ("2026-06-02", "Graven Hill", "2")))
    rows = visit_table(scope, {})
    assert [r[:2] for r in rows] == [["1 June 2026", "1"], ["2 June 2026", "2"]]
    assert visit_heads(rows)[0][1] == "Visit"


def test_one_site_weather_saved_under_its_site_is_found():          # review 3 Dec, finding 1
    from Examen.report_pack_tables import visit_table
    scope = ("P", "C", None, _prev(("2026-06-01", "Hook", "1")))
    rows = visit_table(scope, {("2026-06-01", "hook"): {"temperature": "15 °C"},
                               ("2026-06-01", ""): {"temperature": "stale"}})
    assert rows == [["1 June 2026", "1", "15 °C", "", ""]]


def test_preview_contributed_rows_are_not_visits():                   # review 3 Dec, finding 3
    from Examen.report_pack_tables import visit_dates
    prev = _prev(("2026-06-01", "Hook", "1"), ("2026-06-03", "Hook", ""))
    prev[0].append("")
    prev[1].append("Jon")
    assert [d for d, _s, _v in visit_dates(("P", "C", None, prev))] == ["2026-06-01"]


def test_save_keeps_the_held_site_spelling(wdb, tmp_path):            # review 3 Dec, finding 4
    from scripts import upgrade_db_20261203 as up
    up.main(["--db", str(wdb), "--backup-dir", str(tmp_path / "bk"), "--apply"])
    vw.save_weather("P", "C", [{"date": "2026-06-02", "site_name": "Fleet Moss", "temperature": "1"}])
    vw.save_weather("P", "C", [{"date": "2026-06-02", "site_name": "fleet  moss", "temperature": "2"}])
    rows = vw.weather_rows("P", "C")
    assert [k for k in rows if k[0] == "2026-06-02"] == [("2026-06-02", "Fleet Moss")]
    assert rows[("2026-06-02", "Fleet Moss")]["temperature"] == "2"
