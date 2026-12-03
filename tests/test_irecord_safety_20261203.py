"""iRecord safety (2 Dec 2026): embargo no longer sets never-upload, sensitive species list,
every iRecord route holds them back, upgrade script, one-off clear script. tmp databases only."""
import csv
import importlib.util
import sqlite3
from types import SimpleNamespace

import pytest

from shared import sensitive_species as ss
from tests.test_dataentry_r3 import qapp  # noqa: F401

OBS = """CREATE TABLE observations (id INTEGER PRIMARY KEY, record_type TEXT, project_name TEXT, client TEXT,
 date TEXT, species_name TEXT, species_tvk TEXT, embargo_status TEXT, irecord_id TEXT,
 never_upload_to_irecord INTEGER DEFAULT 0)"""


def _db(tmp_path, with_table=False, name="o.db"):
    p = tmp_path / name
    c = sqlite3.connect(p)
    c.execute(OBS)
    if with_table:
        c.execute(ss.CREATE_TABLE)
    c.commit()
    c.close()
    return str(p)


def _load(path, name):
    spec = importlib.util.spec_from_file_location(name, path)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


# ---- wizard ------------------------------------------------------------------------------------
@pytest.mark.parametrize("mode", ["COMMERCIAL_UPLOAD", "IRECORD_SYNC"])
def test_wizard_embargo_does_not_set_never_upload(mode):
    from src.views.dialogs.observation_import_wizard.validation_worker import ImportMode
    from src.views.dialogs.observation_import_wizard.wizard_import_mixin import WizardImportMixin
    stub = SimpleNamespace(embargo_checkbox=SimpleNamespace(isChecked=lambda: True),
                           _is_commercial_import=lambda m: True, _is_new_irecord_record=lambda r: True)
    row = SimpleNamespace(never_upload_to_irecord=0)
    assert WizardImportMixin._get_never_upload(stub, getattr(ImportMode, mode), row) == 0
    row.never_upload_to_irecord = 1                       # an explicit tick is kept
    assert WizardImportMixin._get_never_upload(stub, getattr(ImportMode, mode), row) == 1


# ---- the list ----------------------------------------------------------------------------------
def test_missing_table_is_empty_list(tmp_path):
    c = sqlite3.connect(_db(tmp_path))
    assert not ss.tables_ready(c) and ss.active(c) == []
    assert not ss.SensitiveList.load(c).is_sensitive("X", "Anything")


def test_add_remove_duplicates_and_matching(tmp_path):
    c = sqlite3.connect(_db(tmp_path, True))
    a = ss.add(c, "Limoniscus violaceus", "TVK1", "click beetle")
    ss.add(c, "Rutpela maculata", None, None)
    with pytest.raises(ss.SensitiveError):
        ss.add(c, "limoniscus VIOLACEUS", "OTHER", None)       # same name
    with pytest.raises(ss.SensitiveError):
        ss.add(c, "Another name", "tvk1", None)                 # same TVK
    sl = ss.SensitiveList.load(c)
    assert sl.is_sensitive("TVK1", "Whatever")                  # by TVK
    assert sl.is_sensitive("", "  limoniscus violaceus ")      # no record TVK: by name
    assert sl.is_sensitive("TVK2", "Limoniscus violaceus")      # same name, different TVK: held back
    assert sl.is_sensitive("TVK1", "Some other name")           # same TVK, different name: held back
    assert not sl.is_sensitive("TVK2", "Some other name")
    assert sl.is_sensitive("TVKX", " RUTPELA MACULATA")         # entry has no TVK: by name
    assert ss.remove(c, a) and not ss.remove(c, a)
    assert c.execute("SELECT COUNT(*) FROM sensitive_species").fetchone()[0] == 2    # soft
    assert not ss.SensitiveList.load(c).is_sensitive("TVK1", "x")
    ss.add(c, "Limoniscus violaceus", "TVK1", None)             # a removed one can be added again


# ---- export split ------------------------------------------------------------------------------
def test_export_split():
    from src.views.observations.observation_export_mixin import ObservationExportMixin as M
    sens = ss.SensitiveList([{"id": 1, "species_name": "Limoniscus violaceus", "species_tvk": "TVK1"},
                             {"id": 2, "species_name": "Rutpela maculata", "species_tvk": None}])
    base = {"species_name": "Other", "species_tvk": "T0"}
    obs = [dict(base, id=1, species_tvk="TVK1", species_name="Renamed"),
           dict(base, id=2, species_name="rutpela maculata", species_tvk=""),
           dict(base, id=3, never_upload_to_irecord=1),
           dict(base, id=4, embargo_status="Active", embargo_until="2999-01-01"),
           dict(base, id=5, embargo_status="Released", embargo_until="2999-01-01"),
           dict(base, id=6)]
    keep, counts = M._irecord_export_filter(obs, sens)
    assert [o["id"] for o in keep] == [5, 6]
    assert counts == {"from_irecord": 0, "embargo": 1, "never_upload": 1, "sensitive": 2}
    keep, counts = M._irecord_export_filter(obs)               # no list: as before
    assert counts["sensitive"] == 0 and len(keep) == 4


def test_load_sensitive_via_execute(tmp_path):
    c = sqlite3.connect(_db(tmp_path, True))
    ss.add(c, "Limoniscus violaceus", "TVK1", None)
    sl = ss.SensitiveList.load_via(lambda sql, p=(): c.execute(sql, p).fetchall())
    assert sl.is_sensitive("TVK1", "")
    c2 = sqlite3.connect(_db(tmp_path, False, "n.db"))
    assert not ss.SensitiveList.load_via(lambda sql, p=(): c2.execute(sql, p).fetchall())


# ---- Data Entry routes -------------------------------------------------------------------------
def _de_row(name, tvk, **kw):
    r = {"species_name": name, "species_tvk": tvk, "date": "05/06/2026", "quantity": "1",
         "grid_ref": "SU1234", "site_name": "S", "recorder": "R"}
    r.update(kw)
    return r


def test_data_entry_routes_hold_back(tmp_path):
    from DataEntry import irecord_export as ie
    sens = ss.SensitiveList([{"id": 1, "species_name": "Limoniscus violaceus", "species_tvk": "TVK1"}])
    rows = [_de_row("Limoniscus violaceus", "TVK1"), _de_row("Rutpela maculata", "T2")]
    out = tmp_path / "a.csv"
    assert ie.write_irecord_csv(rows, str(out), None, sens) == 1
    assert "Limoniscus" not in out.read_text(encoding="utf-8-sig")
    # committed route reads the list through db.execute_main
    c = sqlite3.connect(_db(tmp_path, True))
    ss.add(c, "Limoniscus violaceus", "TVK1", None)
    c.execute("INSERT INTO observations (id) VALUES (1)")
    c.execute("INSERT INTO observations (id) VALUES (2)")
    c.execute("ALTER TABLE observations ADD COLUMN observatum_key TEXT")
    c.execute("UPDATE observations SET observatum_key = 'K' || id")
    c.commit()

    class Db:
        def execute_main(self, sql, params=()):
            return c.execute(sql, params).fetchall()
    out2 = tmp_path / "b.csv"
    assert ie.write_committed_csv(Db(), [(rows[0], 1), (rows[1], 2)], str(out2)) == 1
    with open(out2, encoding="utf-8-sig") as f:
        got = list(csv.DictReader(f))
    assert [g["External key"] for g in got] == ["K2"]


def test_data_entry_export_job_holds_back(tmp_path):
    from DataEntry import irecord_export as ie
    from DataEntry import staging_repo as repo
    conn = sqlite3.connect(tmp_path / "s.db")
    conn.row_factory = sqlite3.Row
    repo.ensure_schema(conn)
    conn.execute(ss.CREATE_TABLE)
    ss.add(conn, "Limoniscus violaceus", "TVK1", None)
    jid = repo.create_job(conn, "Job", "Personal", None, None)
    repo.insert_row(conn, jid, _de_row("Limoniscus violaceus", "TVK1", method="x"))
    repo.insert_row(conn, jid, _de_row("Rutpela maculata", "T2", method="x"))
    out = tmp_path / "j.csv"
    res = ie.export_job(conn, repo.get_job(conn, jid), str(out), uksi_path=str(tmp_path / "none.db"))
    assert res["written"] == 1 and res["sensitive_held"] == 1
    assert "Limoniscus" not in out.read_text(encoding="utf-8-sig")
    job = repo.get_job(conn, jid)                       # the note records which row was held back
    lim = [r["id"] for r in repo.fetch_rows(conn, jid) if r["species_name"].startswith("Limoniscus")]
    assert ie.held_back_ids(job) == set(lim)


# ---- upgrade script ----------------------------------------------------------------------------
def test_upgrade_script(tmp_path, capsys):
    from scripts import upgrade_db_20261203 as up
    db = _db(tmp_path)
    bk = str(tmp_path / "bk")
    assert up.main(["--db", db, "--backup-dir", bk]) == 0
    assert "NEEDED" in capsys.readouterr().out
    assert not ss.tables_ready(sqlite3.connect(db))
    assert up.main(["--db", db, "--backup-dir", bk, "--apply"]) == 0
    out = capsys.readouterr().out
    assert "Done." in out
    assert ss.tables_ready(sqlite3.connect(db))
    assert up.main(["--db", db, "--backup-dir", bk, "--apply"]) == 0      # nothing to do
    assert "Nothing to do" in capsys.readouterr().out


def test_upgrade_dry_run_message(tmp_path, capsys):
    from scripts import upgrade_db_20261203 as up
    up.main(["--db", _db(tmp_path)])
    assert "DRY RUN." in capsys.readouterr().out


# ---- panel -------------------------------------------------------------------------------------
def test_panel_without_and_with_table(tmp_path, qapp, monkeypatch):  # noqa: F811
    from src.views.settings.sensitive_panel import NOT_SET_UP, SensitivePanel
    p = SensitivePanel(_db(tmp_path))
    assert p.message.text() == NOT_SET_UP and not p.message.isHidden()
    SensitivePanel(None)
    db = _db(tmp_path, True, "t.db")
    p = SensitivePanel(db)
    assert p.body.isHidden() is False
    monkeypatch.setattr(p, "backup", lambda label: True)
    monkeypatch.setattr(p, "ask_species", lambda: ("Limoniscus violaceus", "TVK1", "note"))
    p.add_species()
    assert p.table.rowCount() == 1 and p.table.item(0, 1).text() == "TVK1"
    p.add_species()                                       # duplicate: refused, message shown
    assert p.table.rowCount() == 1 and "already" in p.message.text()
    p.table.selectRow(0)
    monkeypatch.setattr(p, "confirm", lambda t: False)
    p.remove_selected()
    assert p.table.rowCount() == 1
    monkeypatch.setattr(p, "confirm", lambda t: True)
    p.remove_selected()
    assert p.table.rowCount() == 0
    c = sqlite3.connect(db)
    assert c.execute("SELECT COUNT(*) FROM sensitive_species WHERE removed_at IS NOT NULL").fetchone()[0] == 1
    monkeypatch.setattr(p, "backup", lambda label: False)   # no backup, no edit
    p.add_species()
    assert p.table.rowCount() == 0


# ---- one-off script ----------------------------------------------------------------------------
def test_oneoff_clear(tmp_path, capsys):
    import os
    m = _load(os.path.join(os.path.dirname(__file__), "..", "scripts", "_oneoff",
                           "clear_wizard_never_upload_20261203.py"), "clr")
    db = _db(tmp_path, True)
    c = sqlite3.connect(db)
    ss.add(c, "Limoniscus violaceus", "TVK1", None)
    rows = [("Commercial", "P1", "C1", "2024-05-01", "Limoniscus violaceus", "TVK1", "Released", None, 1),
            ("Commercial", "P1", "C1", "2024-05-02", "Rutpela maculata", "T2", "Active", None, 1),
            ("Commercial", "P1", "C1", "2024-05-02", "Rutpela maculata", "T2", "Active", "99", 1),   # has iRecord id
            ("Personal", "P2", None, "2024-05-02", "Rutpela maculata", "T2", None, None, 1),         # by hand
            ("Commercial", "P1", "C1", "2024-05-02", "Rutpela maculata", "T2", "Active", None, 0)]
    c.executemany("INSERT INTO observations (record_type, project_name, client, date, species_name, "
                  "species_tvk, embargo_status, irecord_id, never_upload_to_irecord) VALUES (?,?,?,?,?,?,?,?,?)", rows)
    c.commit()
    c.close()
    bk = str(tmp_path / "bk")
    assert m.main(["--db", db, "--backup-dir", bk]) == 0
    out = capsys.readouterr().out
    assert "DRY RUN" in out and "Nothing has been changed" in out
    assert "Left marked: 1 record(s) of sensitive species" in out and "P1 | C1 | 2024" in out
    assert sqlite3.connect(db).execute("SELECT COUNT(*) FROM observations WHERE never_upload_to_irecord=1").fetchone()[0] == 4
    assert m.main(["--db", db, "--backup-dir", bk, "--apply"]) == 0
    c = sqlite3.connect(db)
    assert c.execute("SELECT COUNT(*) FROM observations WHERE never_upload_to_irecord=1").fetchone()[0] == 3
    assert sorted(f for f in __import__("os").listdir(bk) if f.endswith(".csv"))
    assert m.main(["--db", db, "--backup-dir", bk, "--apply"]) == 0
    assert "Nothing to clear" in capsys.readouterr().out


# ---- Personal job: sensitive rows kept here, committed on close --------------------------------
def _personal_job(tmp_path):
    from DataEntry import staging_repo as repo
    conn = sqlite3.connect(tmp_path / "p.db")
    conn.row_factory = sqlite3.Row
    repo.ensure_schema(conn)
    conn.execute(ss.CREATE_TABLE)
    ss.add(conn, "Limoniscus violaceus", "TVK1", None)
    jid = repo.create_job(conn, "Job", "Personal", None, None)
    a = repo.insert_row(conn, jid, _de_row("Limoniscus violaceus", "TVK1", method="x"))
    b = repo.insert_row(conn, jid, _de_row("Rutpela maculata", "T2", method="x"))
    return conn, jid, a, b


def test_commit_job_only_ids(tmp_path):
    from DataEntry import staging_repo as repo
    from DataEntry.commit_service import commit_job
    conn, jid, a, b = _personal_job(tmp_path)
    made = []

    class Model:
        def create(self, o, extra=None):
            made.append(o.kw["species_name"])
            return len(made)

    class Obs:
        def __init__(self, **kw):
            self.kw = kw
    s = commit_job(SimpleNamespace(), Model(), conn, repo.get_job(conn, jid),
                   observation_cls=Obs, taxonomy={}, only_ids=[a])
    assert s["committed"] == 1 and made == ["Limoniscus violaceus"]
    assert [r["id"] for r in repo.fetch_rows(conn, jid)] == [b]       # the other row untouched


def test_check_return_keeps_sensitive_rows_here(tmp_path):
    from DataEntry import irecord_export as ie
    from DataEntry import staging_repo as repo
    conn, jid, a, b = _personal_job(tmp_path)
    conn.execute("CREATE TABLE observations (id INTEGER PRIMARY KEY, species_tvk TEXT, species_name TEXT,"
                 " date TEXT, grid_ref TEXT, recorder TEXT, irecord_id TEXT)")
    # nothing held back at export (e.g. exported before the species was listed): both expected back
    res = ie.check_return(conn, repo.get_job(conn, jid))
    assert res["kept_here"] == [] and res["total"] == 2
    # the export note says which rows were held back -- that, not today's list, decides
    repo.update_job(conn, jid, notes=f"Exported for iRecord 2026-12-03: 1 record(s) to x.csv; {ie.HELD_MARK} {a}")
    res = ie.check_return(conn, repo.get_job(conn, jid))
    assert [r["id"] for r in res["kept_here"]] == [a]
    assert res["total"] == 1 and len(res["missing"]) == 1            # only the Rutpela row is expected


def test_oneoff_refuses_until_the_list_is_set_up(tmp_path, capsys):
    import os
    m = _load(os.path.join(os.path.dirname(__file__), "..", "scripts", "_oneoff",
                           "clear_wizard_never_upload_20261203.py"), "clr2")
    db = _db(tmp_path, False)
    assert m.main(["--db", db, "--backup-dir", str(tmp_path / "bk"), "--apply"]) == 1
    assert "not set up yet" in capsys.readouterr().out


def test_names_match_without_a_subgenus_and_a_read_error_is_raised(tmp_path):
    sens = ss.SensitiveList([{"id": 1, "species_name": "Berytinus signoreti", "species_tvk": None}])
    assert sens.is_sensitive(None, "Berytinus (Berytinus) signoreti")

    def broken(sql, params):
        if "sqlite_master" in sql:
            return [(1,)]
        raise sqlite3.OperationalError("database is locked")
    with pytest.raises(sqlite3.OperationalError):
        ss.SensitiveList.load_via(broken)


def _dialog_setup(tmp_path, monkeypatch):
    from PySide6.QtWidgets import QMessageBox
    from DataEntry import irecord_export as ie
    from DataEntry import irecord_return_dialog as dlg
    conn, jid, a, b = _personal_job(tmp_path)
    shown = []
    res = {"matched": [1], "matched_loose": [], "missing": [], "total": 1,
           "kept_here": [{"id": a}]}
    monkeypatch.setattr(ie, "check_return", lambda c, j: res)
    closed = []
    monkeypatch.setattr(ie, "close_job", lambda c, j: closed.append(j["id"]))
    for n in ("information", "warning"):
        monkeypatch.setattr(QMessageBox, n, staticmethod(lambda *x, _n=n: shown.append((_n, x[2]))))
    return dlg, conn, jid, a, closed, shown, QMessageBox


def test_dialog_closes_after_commit_and_refuses_without(tmp_path, qapp, monkeypatch):  # noqa: F811
    dlg, conn, jid, a, closed, shown, QMessageBox = _dialog_setup(tmp_path, monkeypatch)
    # no callback: refuses, explains
    assert dlg.check_return(None, conn, jid) is False and not closed and shown
    # accept "Close job": exec runs, then the clicked button is the accept button
    monkeypatch.setattr(QMessageBox, "exec", lambda self: self.setProperty("x", 1) or 0)
    monkeypatch.setattr(QMessageBox, "clickedButton",
                        lambda self: next(b for b in self.buttons() if b.text() == "Close job"))
    calls = []
    assert dlg.check_return(None, conn, jid, lambda j, ids: calls.append((j, ids)) or
                            {"committed": 1, "error": None}) is True
    assert calls == [(jid, [a])] and closed == [jid]
    closed.clear()
    # commit fails or commits too few: not closed, problem shown
    for bad in (None, {"committed": 0, "error": "boom"}, {"committed": 0, "error": None}):
        assert dlg.check_return(None, conn, jid, lambda j, ids, b=bad: b) is False
    assert not closed and shown[-1][0] == "warning"
