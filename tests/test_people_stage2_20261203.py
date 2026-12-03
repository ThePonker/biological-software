"""People list, stage 2 (3 Dec 2026): specimen and Filter Wizard Who filters, the surname-only guard,
backup before People-page edits, the standard-name columns and the phone-pack export.
Purpose-made databases in tmp_path."""
import json
import sqlite3

from shared import people as pp
from tests.test_dataentry_r3 import qapp  # noqa: F401


def _db(tmp_path, tables=True):
    path = tmp_path / "obs.db"
    c = sqlite3.connect(path)
    c.execute("CREATE TABLE observations (id INTEGER PRIMARY KEY, recorder TEXT, determiner TEXT)")
    c.execute("CREATE TABLE specimens (id INTEGER PRIMARY KEY, species_name TEXT, collector TEXT, determiner TEXT, "
              "date_collected TEXT, species_tvk TEXT, common_name TEXT, order_name TEXT, family TEXT, site_name TEXT, "
              "grid_ref TEXT, vc_number INTEGER, storage_location TEXT, preparation_type TEXT)")
    c.executemany("INSERT INTO specimens (collector, determiner) VALUES (?,?)", [
        ("Heeney, Wil", "Luff, Martin"), ("Wil Heeney", ""), ("Heeney, W.J.; Lamin, J.L.", ""),
        ("Luff, M.L.", "Heeney, W.J."), ("Smith", ""), ("Smith, Mark; Jones, P.", ""), ("Smithson", ""),
        ("Smith, Mark", ""), ("S m i t h", "")])
    c.executemany("INSERT INTO observations (recorder, determiner) VALUES (?,?)",
                  [("Heeney, Wil; Lamin, John", ""), ("Nobody Known", "")])
    if tables:
        c.execute(pp.CREATE_PEOPLE)
        c.execute(pp.CREATE_SPELLINGS)
        for std, sps in (("Heeney, W.J.", ["Heeney, Wil", "Wil Heeney"]), ("Luff, M.L.", ["Luff, Martin"]),
                         ("Smith, M.", ["Smith, Mark", "Smith"]), ("Lamin, J.L.", ["Lamin, John"])):
            pid = c.execute("INSERT INTO people (standard_name) VALUES (?)", (std,)).lastrowid
            for s in [std, *sps]:
                c.execute("INSERT INTO people_spellings VALUES (?,?,?)", (s, pp.spelling_key(s), pid))
    c.commit()
    return path, c


# ---- 3: surname-only guard
def test_surname_only_spelling_matches_whole_value_only(tmp_path):
    path, c = _db(tmp_path)
    people = pp.People.load(c)
    assert pp.is_surname_only("Smith") and not pp.is_surname_only("Smith, M.") and not pp.is_surname_only("M Smith")
    sql, params = people.recorder_sql("collector", "Smith, Mark")
    got = {r[0] for r in c.execute(f"SELECT collector FROM specimens WHERE {sql}", params)}
    assert got == {"Smith, Mark", "Smith, Mark; Jones, P.", "Smith", "S m i t h"}     # not "Smithson"
    match = people.recorder_filter("Smith, Mark")
    assert match("smith") and match("S MITH") and not match("Smithson") and not match("Smith, Paul; Jones, P.")
    assert match("Smith, Mark; Jones, P.")


def test_typed_surname_stays_a_contains_search(tmp_path):
    _p, c = _db(tmp_path)
    sql, params = pp.People.load(c).recorder_sql("collector", "Smith")
    got = {r[0] for r in c.execute(f"SELECT collector FROM specimens WHERE {sql}", params)}
    assert "Smithson" in got and "Smith, Mark" in got


def test_no_list_is_plain_contains():
    sql, params = pp.People().recorder_sql("c", "Smith")
    assert params == ["%Smith%"] and "LIKE" in sql


# ---- 1: specimens
def test_specimen_collector_and_determiner_use_the_list(tmp_path):
    from src.repositories.specimen_repository import SpecimenRepository
    path, c = _db(tmp_path)
    repo = SpecimenRepository(str(path))
    got = repo.search(collector="Heeney, W.J.", limit=100)
    assert {r["collector"] for r in got} == {"Heeney, Wil", "Wil Heeney", "Heeney, W.J.; Lamin, J.L."}
    got = repo.search(determiner="Heeney, W.J.", limit=100)
    assert [r["collector"] for r in got] == ["Luff, M.L."]
    assert {r["collector"] for r in repo.search(determiner="Luff, M.L.", limit=100)} == {"Heeney, Wil"}
    c.execute("DROP TABLE people_spellings")
    c.commit()
    assert len(repo.search(collector="Heeney, W.J.", limit=100)) == 1     # no list: as before


# ---- 2: Filter Wizard Who
def _wizard(c, path, flt, pick="collector"):
    from src.services.filter_builder import build_where
    sql, params = build_where("specimens", flt, str(path))
    return {r[0] for r in c.execute(f"SELECT {pick} FROM specimens WHERE {sql}", params)}


def test_wizard_who_uses_the_list(tmp_path):
    from src.services.filter_builder import build_where
    path, c = _db(tmp_path)
    assert _wizard(c, path, {"recorder": ["~Heeney, W.J."]}) == {"Heeney, Wil", "Wil Heeney", "Heeney, W.J.; Lamin, J.L."}
    assert _wizard(c, path, {"recorder": ["Wil Heeney"]}) == {"Heeney, Wil", "Wil Heeney"}     # whole values
    assert _wizard(c, path, {"determiner": ["~Luff, M.L."]}, "determiner") == {"Luff, Martin"}
    assert _wizard(c, path, {"recorder": ["Smith, Mark"]}) == {"Smith, Mark", "Smith"}
    sql, params = build_where("specimens", {"recorder": ["Nobody"]}, str(path))
    assert "COLLATE NOCASE" in sql and params == ["Nobody"]            # unknown person: plain match
    sql, params = build_where("specimens", {"recorder": ["Wil Heeney"]}, None)
    assert params == ["Wil Heeney"]                                    # no database: plain match


# ---- 4: backup before People-page edits
def test_every_people_edit_backs_up_first_and_refuses_when_it_fails(tmp_path, qapp, monkeypatch):  # noqa: F811
    from src.views.settings.people_panel import PeoplePanel
    path, c = _db(tmp_path)
    c.close()
    panel = PeoplePanel(path)
    labels = []
    monkeypatch.setattr(panel, "backup", lambda label: labels.append(label) or True)
    assert panel._run("pre-x", pp.new_person, "Brown, A.", ["A Brown"]) is not None
    assert panel._run("pre-y", pp.rename, 1, "Heeney, W.J.X.") == "Renamed Heeney, W.J. to Heeney, W.J.X.."
    assert labels == ["pre-x", "pre-y"]
    monkeypatch.setattr(panel, "backup", lambda label: False)
    assert panel._run("pre-z", pp.new_person, "Green, B.") is None
    assert "backup failed" in panel.message.text()
    c = sqlite3.connect(path)
    assert c.execute("SELECT COUNT(*) FROM people WHERE standard_name='Green, B.'").fetchone()[0] == 0


def test_each_panel_edit_passes_a_label(tmp_path, qapp, monkeypatch):  # noqa: F811
    from src.views.settings.people_panel import PeoplePanel
    path, c = _db(tmp_path)
    c.close()
    panel = PeoplePanel(path)
    labels = []
    monkeypatch.setattr(panel, "backup", lambda label: labels.append(label) or True)
    monkeypatch.setattr(panel, "confirm", lambda text: True)
    monkeypatch.setattr(panel, "ask_text", lambda *a, **k: "Luff, M.L.X.")
    panel.people_table.selectRow(0)
    pid = panel.selected_person_id()
    panel.rename_selected()
    other = next(i for i in panel._people.names if i != pid)
    monkeypatch.setattr(panel, "ask_person", lambda *a, **k: other)
    panel.merge_selected()
    assert labels == ["pre-people-rename", "pre-people-merge"]


# ---- 5: standard-name columns
def test_standard_name_columns(tmp_path, qapp, monkeypatch):  # noqa: F811
    from src.views.observations.observation_table_model import ObservationTableModel
    path, c = _db(tmp_path)
    m = ObservationTableModel()
    keys = {col[0]: col for col in m.ALL_COLUMNS}
    assert keys["recorder_standard"][1] == "Recorder (standard)" and keys["determiner_standard"][1] == "Determiner (standard)"
    assert "recorder_standard" not in m.DEFAULT_VISIBLE and "determiner_standard" not in m.DEFAULT_VISIBLE
    loads = []
    monkeypatch.setattr(m, "_load_people", lambda: (loads.append(1), setattr(m, "_people", pp.People.load(c)),
                                                    setattr(m, "_standard_cache", {})))
    recs = [{"recorder": "Heeney, Wil; Lamin, John", "determiner": "Luff, Martin"},
            {"recorder": "Nobody Known", "determiner": ""}, {"recorder": "Wil Heeney; Nobody Known", "determiner": None}]
    m._columns = [m.ALL_COLUMNS[0]] + [keys["recorder_standard"], keys["determiner_standard"]]
    m.set_observations(recs)
    assert m._get_record_value(recs[0], "recorder_standard") == "Heeney, W.J.; Lamin, J.L."
    assert m._get_record_value(recs[0], "determiner_standard") == "Luff, M.L."
    assert m._get_record_value(recs[1], "recorder_standard") == "Nobody Known"
    assert m._get_record_value(recs[2], "recorder_standard") == "Heeney, W.J.; Nobody Known"
    assert m._get_record_value(recs[2], "determiner_standard") == ""
    for _ in range(5):
        m._get_record_value(recs[0], "recorder_standard")
    assert loads == [1]                                                 # loaded once per fill
    assert c.execute("SELECT recorder FROM observations ORDER BY id").fetchall()[0][0] == "Heeney, Wil; Lamin, John"


# ---- 6: phone pack
def test_phone_pack_names_and_script(tmp_path):
    from scripts import export_people_for_phone as ex
    path, c = _db(tmp_path)
    rows = pp.phone_pack_names(c)
    assert [r["standard"] for r in rows] == ["Heeney, W.J.", "Lamin, J.L.", "Luff, M.L.", "Smith, M."]
    assert "Wil Heeney" in rows[0]["spellings"] and "Heeney, W.J." in rows[0]["spellings"]
    c.close()
    out = tmp_path / "sub" / "p.json"
    before = path.read_bytes()
    assert ex.main(["--db", str(path), "--out", str(out)]) == 0
    assert json.loads(out.read_text(encoding="utf-8")) == rows
    assert path.read_bytes() == before
    c3 = sqlite3.connect(":memory:")
    assert pp.phone_pack_names(c3) == []
