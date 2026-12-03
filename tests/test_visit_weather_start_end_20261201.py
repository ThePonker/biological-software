"""Start and end weather plus visit times (Dec 2026): the upgrade script, the shared module, the
dialog and Table 4.1. Purpose-made temporary databases only."""
import sqlite3

import pytest

import paths
from shared import visit_weather as vw

OLD_DDL = """CREATE TABLE visit_weather (
    id INTEGER PRIMARY KEY AUTOINCREMENT, project_name TEXT NOT NULL, client TEXT NOT NULL DEFAULT '',
    date TEXT NOT NULL, temperature TEXT NOT NULL DEFAULT '', wind TEXT NOT NULL DEFAULT '',
    cloud TEXT NOT NULL DEFAULT '', notes TEXT NOT NULL DEFAULT '', updated_at TEXT,
    UNIQUE(project_name, client, date))"""
NEW = ("temperature_end", "wind_end", "cloud_end", "start_time", "end_time")
OLD_ROWS = [("P", "C", "2026-06-01", "16–19 °C", "Beaufort 2", "3 oktas", "dry", "2026-06-02T10:00:00"),
            ("P", "C", "2026-06-02", "18C", "light", "", "", None)]
INS = ("INSERT INTO visit_weather (project_name, client, date, temperature, wind, cloud, notes, "
       "updated_at) VALUES (?,?,?,?,?,?,?,?)")


def _make(path, new=False):
    c = sqlite3.connect(path)
    c.execute(OLD_DDL)
    if new:
        for col in NEW:
            c.execute(f"ALTER TABLE visit_weather ADD COLUMN {col} TEXT NOT NULL DEFAULT ''")
    c.executemany(INS, OLD_ROWS)
    c.commit()
    c.close()


def _dump(path):
    c = sqlite3.connect(path)
    try:
        return c.execute("SELECT id, project_name, client, date, temperature, wind, cloud, notes, "
                         "updated_at FROM visit_weather ORDER BY id").fetchall()
    finally:
        c.close()


def _cols(path):
    c = sqlite3.connect(path)
    try:
        return [r[1] for r in c.execute("PRAGMA table_info(visit_weather)")]
    finally:
        c.close()


@pytest.fixture
def old_db(tmp_path, monkeypatch):
    p = tmp_path / "observatum.db"
    _make(p)
    monkeypatch.setattr(paths, "OBSERVATUM_DB", p)
    monkeypatch.setattr("shared.away_mode.away_active", lambda: False)
    return p


@pytest.fixture
def new_db(tmp_path, monkeypatch):
    p = tmp_path / "observatum.db"
    _make(p, new=True)
    monkeypatch.setattr(paths, "OBSERVATUM_DB", p)
    monkeypatch.setattr("shared.away_mode.away_active", lambda: False)
    return p


# (a) the upgrade script -----------------------------------------------------------------------

def test_script_dry_run_then_apply_then_nothing_to_add(tmp_path, monkeypatch, capsys):
    from scripts import add_report_tables as art
    monkeypatch.setattr("shared.away_mode.away_active", lambda: False)
    obs, exa, bak = tmp_path / "observatum.db", tmp_path / "examen.db", tmp_path / "backups"
    _make(obs)
    sqlite3.connect(exa).close()
    before = _dump(obs)
    argv = ["--observatum-db", str(obs), "--examen-db", str(exa), "--backup-dir", str(bak)]

    assert art.main(argv) == 0
    out = capsys.readouterr().out
    assert all(f"would add column {c} to visit_weather" in out for c in NEW)
    assert "DRY RUN" in out and _cols(obs) == _cols_old() and _dump(obs) == before
    assert not bak.exists()

    assert art.main(argv + ["--apply"]) == 0
    capsys.readouterr()
    assert any(p.name.startswith("observatum_pre_add_report_tables") for p in bak.iterdir())
    assert set(NEW) <= set(_cols(obs))
    assert _dump(obs) == before                      # existing values byte-identical
    c = sqlite3.connect(obs)
    assert c.execute("SELECT COUNT(*) FROM visit_weather WHERE " + " AND ".join(
        f"{col}=''" for col in NEW)).fetchone()[0] == 2
    c.close()

    n_backups = len(list(bak.iterdir()))
    assert art.main(argv) == 0
    out = capsys.readouterr().out
    assert "would add column" not in out and "Nothing to add" in out
    assert len(list(bak.iterdir())) == n_backups


def _cols_old():
    return ["id", "project_name", "client", "date", "temperature", "wind", "cloud", "notes",
            "updated_at"]


def test_script_create_text_has_the_new_columns():
    from scripts import add_report_tables as art
    ddl = art.OBSERVATUM_TABLES["visit_weather"]
    assert all(c in ddl for c in NEW)


# (b) weather_for ------------------------------------------------------------------------------

def test_weather_for_new_shape(new_db):
    got = vw.weather_for("P", "C")
    assert set(got["2026-06-01"]) == set(vw.FIELDS) and got["2026-06-01"]["end_time"] == ""
    assert got["2026-06-01"]["temperature"] == "16–19 °C"


def test_weather_for_old_shape(old_db):
    assert not vw.new_columns_ready()
    got = vw.weather_for("P", "C")
    assert got["2026-06-01"] == {**{f: "" for f in vw.FIELDS}, "temperature": "16–19 °C",
                                 "wind": "Beaufort 2", "cloud": "3 oktas", "notes": "dry"}


# (c) save_weather -----------------------------------------------------------------------------

def _row(d, **kw):
    return {"date": d, **kw}


def test_save_new_value_on_old_shape_refused(old_db):
    before = _dump(old_db)
    with pytest.raises(RuntimeError, match="add_report_tables"):
        vw.save_weather("P", "C", [_row("2026-06-03", temperature="1 °C"),
                                   _row("2026-06-04", end_time="17:00")])
    assert _dump(old_db) == before and _cols(old_db) == _cols_old()


def test_save_start_only_on_old_shape(old_db):
    assert vw.save_weather("P", "C", [_row("2026-06-03", temperature="12 °C", notes="n")]) == 1
    assert vw.weather_for("P", "C")["2026-06-03"]["temperature"] == "12 °C"


def test_save_all_nine_fields_round_trip(new_db):
    vals = {"temperature": "14 °C", "wind": "Beaufort 1", "cloud": "1 okta",
            "temperature_end": "17 °C", "wind_end": "Beaufort 2", "cloud_end": "3 oktas",
            "start_time": "09:30", "end_time": "14:15", "notes": "dry"}
    assert vw.new_columns_ready()
    vw.save_weather("P", "C", [_row("2026-06-03", **vals)])
    assert vw.weather_for("P", "C")["2026-06-03"] == vals
    vw.save_weather("P", "C", [_row("2026-06-03", **{**vals, "end_time": "15:00"})])
    assert vw.weather_for("P", "C")["2026-06-03"]["end_time"] == "15:00"
    assert vw.save_weather("P", "C", [_row("2026-06-09", end_time=" ")]) == 0


# (d) start_end_text ---------------------------------------------------------------------------

@pytest.mark.parametrize("start,end,want", [
    ("", "", ""), ("14 °C", "", "14 °C"), ("14 °C", "14 °C", "14 °C"), ("", "17 °C", "17 °C"),
    ("14 °C", "17 °C", "14 → 17 °C"),
    ("Beaufort 1", "Beaufort 2", "Beaufort 1 → 2"),
    ("3 oktas", "5 oktas", "3 → 5 oktas"), ("1 okta", "3 oktas", "1 → 3 oktas"),
    ("6 oktas", "1 okta", "6 → 1 okta"),
    ("16–19 °C", "20 °C", "16–19 → 20 °C"),
    ("drizzle", "3 oktas", "drizzle → 3 oktas"),
    ("  14 °C ", " 17 °C", "14 → 17 °C"), ("14 °C", " 14 °C ", "14 °C"),
    ("14 °C", "Beaufort 2", "14 °C → Beaufort 2"),
])
def test_start_end_text(start, end, want):
    assert vw.start_end_text(start, end) == want


# (e) with_unit in its new home ----------------------------------------------------------------

@pytest.mark.parametrize("kind,typed,want", [
    ("temperature", "30 - 32", "30–32 °C"), ("wind", "1 - 2", "Beaufort 1–2"),
    ("cloud", "1", "1 okta"), ("cloud", "2 - 6 Oktas", "2–6 oktas"), ("notes", "  as typed 1-2 ", "as typed 1-2"),
    ("time", "930", "09:30"), ("time", "9.30", "09:30"), ("time", "09:30", "09:30"),
    ("time", "9:30", "09:30"), ("time", "1415", "14:15"), ("time", "2460", "2460"),
    ("time", "25:00", "25:00"), ("time", " late ", "late"), ("time", "", ""),
])
def test_with_unit_by_kind(kind, typed, want):
    assert vw.with_unit(kind, typed) == want


def test_is_time_ok_and_no_copy_in_dialog():
    assert vw.is_time_ok("") and vw.is_time_ok("9.30") and not vw.is_time_ok("25:00")
    assert not vw.is_time_ok("late")
    import DataEntry.visit_weather_dialog as dlg
    assert not hasattr(dlg, "with_unit") and not hasattr(dlg, "HINTS")


# (f) the dialog -------------------------------------------------------------------------------

@pytest.fixture
def qapp():
    from PySide6.QtWidgets import QApplication
    return QApplication.instance() or QApplication([])


def _conn():
    c = sqlite3.connect(":memory:")
    c.execute("CREATE TABLE entry_staging (id INTEGER PRIMARY KEY, job_id INT, species_name TEXT, date TEXT)")
    c.executemany("INSERT INTO entry_staging (job_id, species_name, date) VALUES (?,?,?)",
                  [(1, "a", "2026-06-01"), (1, "b", "2026-06-02")])
    return c


JOB = {"id": 1, "name": "J", "project": "P", "client": "C"}


def test_dialog_ten_headers_units_and_times(new_db, qapp):
    from DataEntry.visit_weather_dialog import VisitWeatherDialog
    d = VisitWeatherDialog(_conn(), JOB)
    heads = [d.table.horizontalHeaderItem(c).text() for c in range(d.table.columnCount())]
    assert heads == ["Date", "Site", "Start time", "End time", "Temp start", "Temp end", "Wind start",
                     "Wind end", "Cloud start", "Cloud end", "Notes"]
    d.table.item(0, 5).setText("20 - 22")
    d.table.item(0, 7).setText("3")
    d.table.item(0, 9).setText("6")
    d.table.item(0, 2).setText("930")
    d.table.item(0, 3).setText("late")
    assert [d.table.item(0, c).text() for c in (5, 7, 9, 2, 3)] == [
        "20–22 °C", "Beaufort 3", "6 oktas", "09:30", "late"]
    assert "01/06/2026" in d.note.text() and "02/06/2026" not in d.note.text()
    assert d.save_btn.isEnabled()
    d.table.item(0, 3).setText("14.15")
    assert d.table.item(0, 3).text() == "14:15" and "not hh:mm" not in d.note.text()
    row = d.rows()[0]
    assert row["temperature_end"] == "20–22 °C" and row["start_time"] == "09:30"
    d._save()
    assert vw.weather_for("P", "C")["2026-06-01"]["end_time"] == "14:15"


def test_dialog_old_shape_new_cells_read_only(old_db, qapp):
    from PySide6.QtCore import Qt
    from DataEntry.visit_weather_dialog import OLD_SHAPE_MSG, VisitWeatherDialog
    d = VisitWeatherDialog(_conn(), JOB)
    editable = lambda r, c: bool(d.table.item(r, c).flags() & Qt.ItemFlag.ItemIsEditable)  # noqa: E731
    assert [editable(0, c) for c in range(1, 11)] == [False, False, False, True, False, True, False,
                                                       True, False, True]
    assert d.note.text() == OLD_SHAPE_MSG and "add_report_tables.py --apply" in OLD_SHAPE_MSG
    assert d.save_btn.isEnabled()


# (g) Table 4.1 --------------------------------------------------------------------------------

def _scope():
    prev = [[None, None, "2026-06-01", *([""] * 7), "1"], [None, None, "2026-06-02", *([""] * 7), "2"]]
    return ("P", "C", None, prev)


def test_visit_table_end_blank_and_start_end():
    from Examen.report_pack_tables import visit_table
    base = {f: "" for f in vw.FIELDS}
    old = {"2026-06-01": {**base, "temperature": "14 °C", "wind": "Beaufort 1", "cloud": "3 oktas",
                          "start_time": "09:00"}}
    assert visit_table(_scope(), old)[0] == ["1 June 2026", "1", "14 °C", "Beaufort 1", "3 oktas"]
    both = {"2026-06-02": {**base, "temperature": "14 °C", "temperature_end": "17 °C",
                           "wind": "Beaufort 1", "wind_end": "Beaufort 2",
                           "cloud": "1 okta", "cloud_end": "3 oktas", "end_time": "17:00"}}
    assert visit_table(_scope(), both)[1] == ["2 June 2026", "2", "14 → 17 °C", "Beaufort 1 → 2",
                                              "1 → 3 oktas"]
    assert visit_table(_scope(), {})[0][2:] == ["", "", ""]


# review fixes, 1 Dec ---------------------------------------------------------------------------

def test_save_keeps_fields_a_row_leaves_out(new_db):
    vw.save_weather("P", "C", [{"date": "2026-06-01", "temperature": "14 °C", "wind": "Beaufort 1",
                                "notes": "sunny", "start_time": "09:30"}])
    vw.save_weather("P", "C", [{"date": "2026-06-01", "temperature_end": "17 °C", "end_time": "14:15"}])
    got = vw.weather_for("P", "C")["2026-06-01"]
    assert (got["temperature"], got["wind"], got["notes"], got["start_time"]) == (
        "14 °C", "Beaufort 1", "sunny", "09:30")
    assert (got["temperature_end"], got["end_time"]) == ("17 °C", "14:15")
    vw.save_weather("P", "C", [{"date": "2026-06-01", "notes": "", "wind": "Beaufort 2"}])
    got = vw.weather_for("P", "C")["2026-06-01"]
    assert got["notes"] == "" and got["wind"] == "Beaufort 2" and got["temperature"] == "14 °C"


def test_free_text_is_never_cut_up():
    t = vw.start_end_text
    assert t("Beaufort 2 gusting 5", "Beaufort 3") == "Beaufort 2 gusting 5 → Beaufort 3"
    assert t("light, 3 oktas", "5 oktas") == "light, 3 oktas → 5 oktas"
    assert t("-2 °C", "3 °C") == "-2 → 3 °C"
    assert t("16.5 °C", "18 °C") == "16.5 → 18 °C"
    assert t("Beaufort 1–2", "Beaufort 3") == "Beaufort 1–2 → 3"


def test_apply_is_all_or_nothing(tmp_path, monkeypatch):
    import sqlite3 as sq
    from scripts import add_report_tables as art
    db = tmp_path / "observatum.db"
    c = sq.connect(db)
    c.execute("CREATE TABLE visit_weather (id INTEGER PRIMARY KEY, project_name TEXT, client TEXT, "
              "date TEXT, temperature TEXT, wind TEXT, cloud TEXT, notes TEXT, updated_at TEXT, "
              "UNIQUE(project_name, client, date))")
    c.commit()
    c.close()
    cols = dict(art.OBSERVATUM_COLUMNS["visit_weather"])
    cols["cloud_end"] = "NOT A TYPE ((("                      # the 3rd ALTER fails
    bk = tmp_path / "bk"
    bk.mkdir()
    with pytest.raises(sq.OperationalError):
        art._apply(str(db), {}, [("visit_weather", k) for k in cols], "observatum.db", str(bk),
                   {"visit_weather": cols})
    names = [r[1] for r in sq.connect(db).execute("PRAGMA table_info(visit_weather)")]
    assert "temperature_end" not in names and "wind_end" not in names
