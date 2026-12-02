"""People list, stage 1 (2 Dec 2026): splitting names, the list, seeding, edits, the script, the
recorder filter and the Settings page. Purpose-made databases in tmp_path; no live figure pinned."""
import sqlite3

import pytest

from shared import people as pp
from tests.test_dataentry_r3 import qapp  # noqa: F401


def _db(tmp_path, name="obs.db", data=True):
    path = tmp_path / name
    c = sqlite3.connect(path)
    c.execute("CREATE TABLE observations (id INTEGER PRIMARY KEY, irecord_id INTEGER, recorder TEXT, "
              "determiner TEXT, date TEXT, species_name TEXT)")
    c.execute("CREATE TABLE specimens (id INTEGER PRIMARY KEY, collector TEXT, determiner TEXT)")
    if data:
        rows = ([(None, "Heeney, Wil", "Heeney, Wil", "2025-01-01")] * 5
                + [(1, "Wil Heeney", "", "2025-01-02")] * 3
                + [(2, "Heeney, Wil. Lamin, John", "", "2025-01-03")] * 2
                + [(None, "Heeney, W.J.", "", "2025-01-04")]
                + [(None, "Luff, Martin", "", "2025-01-05"), (None, "Smith, Mark", "", "2025-01-06"),
                   (None, "Smith, Mike", "", "2025-01-07"), (None, "Keith Lugg", "", "2025-01-08"),
                   (None, "Natural England", "", "2025-01-09"), (None, "David M Green", "", "2025-01-10")])
        c.executemany("INSERT INTO observations (irecord_id, recorder, determiner, date, species_name) "
                      "VALUES (?,?,?,?,'X')", rows)
        c.execute("INSERT INTO specimens (collector, determiner) VALUES ('Heeney, W.J.; Lamin, J.L.', 'Heeney, W.J.')")
    c.commit()
    c.close()
    return path


def _rw(path):
    return sqlite3.connect(path)


def _set_up(path):
    c = _rw(path)
    rows, _problems = pp.seed(c)
    c.execute(pp.CREATE_PEOPLE)
    c.execute(pp.CREATE_SPELLINGS)
    for r in rows:
        pid = c.execute("INSERT INTO people (standard_name) VALUES (?)", (r["standard_name"],)).lastrowid
        c.executemany("INSERT INTO people_spellings VALUES (?,?,?)", [(s, pp.spelling_key(s), pid) for s in r["spellings"]])
    c.commit()
    return c


# ---------------------------------------------------------------- splitting and keys
@pytest.mark.parametrize("text,want", [
    ("Heeney, W.J.; Lamin, J.L.", ["Heeney, W.J.", "Lamin, J.L."]),
    ("Wil Heeney & John Lamin", ["Wil Heeney", "John Lamin"]),
    ("Natural England", ["Natural England"]),
    ("Heeney, W.J.", ["Heeney, W.J."]),
    ("Heeney, W.J., Lamin, J.", ["Heeney, W.J.", "Lamin, J."]),
    ("Heeney, Wil. Lamin, John", ["Heeney, Wil", "Lamin, John"]),
    ("Heeney, Wil. Pridmore, Tim.", ["Heeney, Wil", "Pridmore, Tim"]),
    ("Heeney, Wil. Lamin. J", ["Heeney, Wil", "Lamin. J"]),
    ("W J Heeney", ["W J Heeney"]),
    ("Heeney, Wil", ["Heeney, Wil"]),
    ("Wil Heeney, John Lamin, Katy Potts", ["Wil Heeney", "John Lamin", "Katy Potts"]),
    ("Le Brun, Jane", ["Le Brun, Jane"]),
    ("", []), (None, []),
])
def test_split_people(text, want):
    assert pp.split_people(text) == want


def test_spelling_key_ignores_case_spaces_and_punctuation():
    assert pp.spelling_key("Heeney, W.J.") == pp.spelling_key("heeney,  w j") == pp.spelling_key("Heeney, W.J")
    assert pp.spelling_key("Heeney, W.J.") != pp.spelling_key("Heeney W.J")    # the comma marks the surname
    assert pp.spelling_key("Heeney, Wil") != pp.spelling_key("Heeney, W.J.")


# ---------------------------------------------------------------- seed
def test_seed_groups_and_standard_names(tmp_path):
    c = _rw(_db(tmp_path))
    rows, problems = pp.seed(c)
    by = {r["standard_name"]: r for r in rows}
    assert {"Heeney, W.J.", "Lamin, J.L.", "Luff, M.L.", "Lugg, K.", "Green, D.M."} <= set(by)
    assert {"Heeney, Wil", "Wil Heeney", "Heeney, W.J."} <= set(by["Heeney, W.J."]["spellings"])
    assert "Natural England" not in {s for r in rows for s in r["spellings"]}
    assert by["Heeney, W.J."]["uses"] >= 11
    reasons = [p for p in problems if "Smith" in p["standard_name"]]
    assert len(reasons) == 1 and {"Smith, Mark", "Smith, Mike"} <= set(reasons[0]["spellings"])
    assert not [p for p in problems if "Heeney" in p["standard_name"]]
    names = [r["standard_name"] for r in rows]
    assert len(names) == len(set(names))


def test_seed_prefers_a_part_already_in_standard_form(tmp_path):
    p = _db(tmp_path, data=False)
    c = _rw(p)
    c.executemany("INSERT INTO observations (recorder) VALUES (?)",
                  [("Moore, Jon",)] * 5 + [("Moore, J.",)] * 2)
    assert pp.seed(c)[0][0]["standard_name"] == "Moore, J."


def test_seed_never_writes(tmp_path):
    c = _rw(_db(tmp_path))
    pp.seed(c)
    assert not pp.tables_ready(c)


# ---------------------------------------------------------------- the list
def test_people_standard_and_matching(tmp_path):
    c = _set_up(_db(tmp_path))
    people = pp.People.load(c)
    assert people.standard("Heeney, Wil. Lamin, John") == "Heeney, W.J.; Lamin, J.L."
    assert people.standard("Natural England") == "Natural England"
    assert people.standard("Wil Heeney & Somebody Else") == "Heeney, W.J.; Somebody Else"
    assert people.standard("") == "" and people.standard(None) == ""
    assert people.is_known("heeney,  wil") and not people.is_known("Natural England")
    m = people.spellings_matching("  heeney, w.j. ")
    assert {"Heeney, Wil", "Wil Heeney", "Heeney, W.J."} <= m
    assert people.spellings_matching("") == set()
    assert "Heeney, Wil" in people.spellings_matching("wil heeney")
    assert pp.People.load(_rw(_db(tmp_path, "empty.db"))).standard("Wil Heeney") == "Wil Heeney"


# ---------------------------------------------------------------- edits
def _ids(c):
    return {n: i for i, n in c.execute("SELECT id, standard_name FROM people")}


def test_rename_refuses_a_name_another_person_has(tmp_path):
    c = _set_up(_db(tmp_path))
    ids = _ids(c)
    with pytest.raises(pp.PeopleError):
        pp.rename(c, ids["Luff, M.L."], "Lugg, K.")
    pp.rename(c, ids["Luff, M.L."], "Luff, M.L. (BMS)")
    assert "Luff, M.L. (BMS)" in _ids(c)
    assert pp.People.load(c).standard("Luff, Martin") == "Luff, M.L. (BMS)"


def test_move_attach_new_person(tmp_path):
    c = _set_up(_db(tmp_path))
    ids = _ids(c)
    pp.move_spelling(c, pp.spelling_key("Keith Lugg"), ids["Luff, M.L."])
    assert pp.People.load(c).standard("Keith Lugg") == "Luff, M.L."
    with pytest.raises(pp.PeopleError):
        pp.move_spelling(c, "nosuchkey", ids["Luff, M.L."])
    pp.attach(c, "Martin L Luff", ids["Luff, M.L."])
    assert pp.People.load(c).standard("martin l. luff") == "Luff, M.L."
    with pytest.raises(pp.PeopleError):
        pp.attach(c, "Martin L. Luff", ids["Lugg, K."])
    pid = pp.new_person(c, "Wilson, R.", ["Richard Wilson"])
    assert pp.People.load(c).standard("Richard Wilson") == "Wilson, R."
    with pytest.raises(pp.PeopleError):
        pp.new_person(c, "Wilson, R.", [])
    assert c.execute("SELECT COUNT(*) FROM people_spellings WHERE person_id=?", (pid,)).fetchone()[0] == 2


def test_merge_keeps_the_row_and_notes_it(tmp_path):
    c = _set_up(_db(tmp_path))
    ids = _ids(c)
    before = c.execute("SELECT COUNT(*) FROM people").fetchone()[0]
    with pytest.raises(pp.PeopleError):
        pp.merge(c, ids["Luff, M.L."], ids["Luff, M.L."])
    pp.merge(c, ids["Lugg, K."], ids["Luff, M.L."])
    assert c.execute("SELECT COUNT(*) FROM people").fetchone()[0] == before
    note = c.execute("SELECT note FROM people WHERE id=?", (ids["Lugg, K."],)).fetchone()[0]
    assert note.startswith("merged into Luff, M.L. on ")
    assert c.execute("SELECT COUNT(*) FROM people_spellings WHERE person_id=?", (ids["Lugg, K."],)).fetchone()[0] == 0
    assert pp.People.load(c).standard("Keith Lugg") == "Luff, M.L."


def test_edits_refuse_when_tables_missing(tmp_path):
    c = _rw(_db(tmp_path))
    with pytest.raises(pp.PeopleError):
        pp.rename(c, 1, "X, Y.")


def test_unmatched_lists_unknown_parts_most_used_first(tmp_path):
    p = _db(tmp_path)
    c = _set_up(p)
    c.executemany("INSERT INTO observations (recorder) VALUES (?)", [("Brown, Ann",)] * 3 + [("Black, Bo; Brown, Ann",)])
    c.commit()
    left = pp.unmatched(c, pp.People.load(c))
    assert left[0] == ("Brown, Ann", 4) and ("Black, Bo", 1) in left
    assert all(not pp.People.load(c).is_known(part) for part, _n in left)


# ---------------------------------------------------------------- the script
def test_script_dry_run_apply_and_second_run(tmp_path, capsys):
    from scripts import add_people_tables as s
    p = _db(tmp_path)
    bdir = str(tmp_path / "bk")
    assert s.main(["--db", str(p), "--backup-dir", bdir]) == 0
    out = capsys.readouterr().out
    assert "DRY RUN. Nothing has been changed." in out.replace("Run with --apply to add them. ", "")
    assert not pp.tables_ready(_rw(p))
    assert s.main(["--db", str(p), "--apply", "--backup-dir", bdir]) == 0
    out = capsys.readouterr().out
    assert "Done." in out
    c = _rw(p)
    assert c.execute("SELECT COUNT(*) FROM people").fetchone()[0] >= 5
    assert c.execute("SELECT COUNT(*) FROM people_spellings").fetchone()[0] >= 10
    n = c.execute("SELECT COUNT(*) FROM people").fetchone()[0]
    assert s.main(["--db", str(p), "--apply", "--backup-dir", bdir]) == 0
    assert "already set up" in capsys.readouterr().out
    assert _rw(p).execute("SELECT COUNT(*) FROM people").fetchone()[0] == n
    assert _rw(p).execute("SELECT recorder FROM observations WHERE id=1").fetchone()[0] == "Heeney, Wil"


# ---------------------------------------------------------------- the recorder filter
def _repo(path):
    from src.models.database import DatabaseManager
    from src.repositories.observation_repository import ObservationRepository
    db = DatabaseManager()
    db.set_main_path(str(path))
    return ObservationRepository(db), db


def test_repository_recorder_search_uses_the_list(tmp_path, qapp):  # noqa: F811
    p = _db(tmp_path)
    repo, db = _repo(p)
    try:
        assert len(repo.search(recorder="Heeney, W.J.", limit=100)) == 1     # no tables: as before
        before = {o.recorder for o in repo.search(recorder="heeney")}
        _set_up(p).close()
        db.close_connections()
        got = repo.search(recorder="Heeney, W.J.", limit=100)
        assert {"Heeney, Wil", "Wil Heeney", "Heeney, W.J."} <= {o.recorder for o in got}
        assert len(got) >= 11
        assert len(before) == 4
    finally:
        db.close_connections()


def test_client_side_filter_uses_the_list(tmp_path):
    c = _set_up(_db(tmp_path))
    people = pp.People.load(c)
    match = people.recorder_filter("Heeney, W.J.")
    assert match("Heeney, Wil") and match("Wil Heeney") and not match("Luff, Martin")
    plain = pp.People().recorder_filter("Heeney, W.J.")
    assert plain("Heeney, W.J.") and not plain("Heeney, Wil")


# ---------------------------------------------------------------- the page
def test_panel_without_tables(tmp_path, qapp):  # noqa: F811
    from src.views.settings.people_panel import NOT_SET_UP, PeoplePanel
    panel = PeoplePanel(_db(tmp_path))
    assert panel.message.text() == NOT_SET_UP and not panel.message.isHidden()
    assert panel.body.isHidden()
    PeoplePanel(None)
    PeoplePanel(tmp_path / "missing.db")


def test_panel_with_tables_and_edits(tmp_path, qapp, monkeypatch):  # noqa: F811
    from src.views.settings.people_panel import PeoplePanel
    p = _db(tmp_path)
    _set_up(p).close()
    panel = PeoplePanel(p)
    assert panel.people_table.rowCount() >= 5 and panel.body.isHidden() is False
    panel.people_table.selectRow(0)
    assert panel.spellings_table.rowCount() >= 1
    panel.search.setText("luff")
    assert panel.people_table.rowCount() == 1
    panel.people_table.selectRow(0)
    monkeypatch.setattr(panel, "confirm", lambda text: True)
    monkeypatch.setattr(panel, "ask_text", lambda *a, **k: "Luff, M.L. (BMS)")
    panel.rename_selected()
    assert _rw(p).execute("SELECT COUNT(*) FROM people WHERE standard_name='Luff, M.L. (BMS)'").fetchone()[0] == 1
    # an unmatched name: add a new person
    c = _rw(p)
    c.execute("INSERT INTO observations (recorder) VALUES ('Brown, Ann')")
    c.commit()
    panel.refresh()
    assert panel.unmatched_table.rowCount() >= 1
    panel.unmatched_table.selectRow(0)
    monkeypatch.setattr(panel, "ask_text", lambda *a, **k: "Brown, A.")
    panel.new_from_selected()
    assert _rw(p).execute("SELECT COUNT(*) FROM people WHERE standard_name='Brown, A.'").fetchone()[0] == 1
    # the records themselves were never touched
    assert _rw(p).execute("SELECT COUNT(*) FROM observations WHERE recorder='Heeney, Wil'").fetchone()[0] == 5


# ---------------------------------------------------------------- the coordinator's three fixes (2 Dec)
@pytest.mark.parametrize("text,want", [
    ("and Lamin, J.", ["Lamin, J."]),
    ("Heeney, W.J., and Lamin, J.", ["Heeney, W.J.", "Lamin, J."]),
    ("Heeney, Wil. and Lamin, J.", ["Heeney, Wil.", "Lamin, J."]),
    ("& Lamin, J.", ["Lamin, J."]),
    ("AND Lamin, J.", ["Lamin, J."]),
    ("Meg Skinner. Keith Lugg", ["Meg Skinner", "Keith Lugg"]),
    ("Wil J. Heeney. John Lamin", ["Wil J. Heeney", "John Lamin"]),
    ("Wil J. Heeney", ["Wil J. Heeney"]),
    ("Dr. Keith Lugg", ["Dr. Keith Lugg"]),
])
def test_split_leading_and_and_dot_between_forename_surname(text, want):
    assert pp.split_people(text) == want


def test_joined_people_do_not_become_one_person(tmp_path):
    p = _db(tmp_path, data=False)
    c = _rw(p)
    c.executemany("INSERT INTO observations (recorder) VALUES (?)", [("Meg Skinner. Keith Lugg",), ("and Lamin, J.",)])
    rows, _pr = pp.seed(c)
    names = {r["standard_name"] for r in rows}
    assert {"Skinner, M.", "Lugg, K.", "Lamin, J.L."} <= names
    assert not [n for n in names if n.count(".") >= 3 and n != "Heeney, W.J."]
    assert not [r for r in rows if r["standard_name"].startswith("and ")]


def test_seed_lists_near_duplicates_but_does_not_merge(tmp_path):
    p = _db(tmp_path, data=False)
    c = _rw(p)
    names = ["Lamin, J.", "Lammin, J.", "Heeney, W.J.", "Heeey, W.J.", "Parsons, D.", "Parson, D.",
             "Washington, T.", "Washinton, T.", "Toller Van, Simon", "Van Toller, S.", "Toller, S.V.",
             "Brown, Ann", "Green, Ann"]
    c.executemany("INSERT INTO observations (recorder) VALUES (?)", [(n,) for n in names])
    rows, problems = pp.seed(c)
    flagged = [pr["standard_name"] for pr in problems if pr["reason"].startswith("possible duplicate")]
    joined = "\n".join(flagged)
    for a, b in [("Lamin", "Lammin"), ("Heeney", "Heeey"), ("Parson", "Parsons"), ("Washington", "Washinton")]:
        assert any(a in f and b in f for f in flagged), (a, b)
    assert joined.count("Toller") >= 2 and "Van Toller" in "".join(
        s for pr in problems for s in pr["spellings"])
    assert "Brown" not in joined and "Green" not in joined
    assert len(rows) >= 12            # listed only: nobody merged


# ---------------------------------------------------------------- initials + surname, and " + " (2 Dec)
@pytest.mark.parametrize("text,want", [
    ("Heeney, Wil. J. Lamin", ["Heeney, Wil", "J. Lamin"]),
    ("Heeney, Wil. J.L. Lamin", ["Heeney, Wil", "J.L. Lamin"]),
    ("Heeney, Wil. J Lamin", ["Heeney, Wil", "J Lamin"]),
    ("Heeney, Wil + K", ["Heeney, Wil", "K"]),
    ("Heeney, Wil. Lamin. J", ["Heeney, Wil", "Lamin. J"]),
    ("Heeney, W. J. Lamin", ["Heeney, W. J. Lamin"]),
    ("W Heeney, J Lamin,", ["W Heeney, J Lamin"]),     # a pair: cut only when one is known (People)
])
def test_split_initials_surname_and_plus(text, want):
    assert pp.split_people(text) == want


def test_no_seeded_spelling_holds_two_people(tmp_path):
    p = _db(tmp_path, data=False)
    c = _rw(p)
    strings = ["Heeney, Wil. J. Lamin", "Heeney, Wil + K", "Heeney, Wil. Lamin. J", "Meg Skinner. Keith Lugg",
               "and Lamin, J.", "Heeney, W.J., Lamin, J.", "Heeney, Wil. Pridmore, Tim.", "Wil Heeney & John Lamin",
               "Wil Heeney, John Lamin, Katy Potts", "Heeney, W.J.; Lamin, J.L.", "W Heeney, J Lamin,"]
    c.executemany("INSERT INTO observations (recorder) VALUES (?)", [(s,) for s in strings])
    rows, _problems = pp.seed(c)
    assert rows
    for r in rows:
        for sp in r["spellings"]:
            assert len(pp.split_people(sp)) == 1 and not pp.pair_forename_first(sp), (r["standard_name"], sp)


# ---- review fixes, 2 Dec 2026 02:15 ---------------------------------------------------------------

def test_the_comma_says_which_word_is_the_surname():
    from shared.people import spelling_key
    assert spelling_key("Thomas, James") != spelling_key("Thomas James")
    assert spelling_key("Heeney, W.J.") == spelling_key("heeney,  w j")
    assert spelling_key("J. Lamin") == spelling_key("J Lamin")


def test_two_word_surname_stays_whole_and_runs_split_only_when_one_is_known(tmp_path):
    import sqlite3 as sq
    from shared import people as pp
    from shared.people_split import split_people
    assert split_people("Lloyd Jones, Mary Ann") == ["Lloyd Jones, Mary Ann"]
    c = sq.connect(tmp_path / "o.db")
    c.execute("CREATE TABLE observations (id INTEGER PRIMARY KEY, irecord_id INTEGER, recorder TEXT, determiner TEXT)")
    c.executemany("INSERT INTO observations (recorder) VALUES (?)",
                  [("Heeney, Wil",)] * 4 + [("Wil Heeney",)] + [("Wil Heeney, John Lamin",)] * 3
                  + [("Lloyd Jones, Mary Ann",)])
    c.commit()
    rows, _probs = pp.seed(c)
    spellings = {s for r in rows for s in r["spellings"]}
    assert "Wil Heeney" in spellings and "John Lamin" in spellings          # "Wil Heeney" stands alone
    assert "Wil Heeney, John Lamin" not in spellings
    assert not any("Mary Ann" in s and "Lloyd" not in s for s in spellings)  # not cut in two


def test_standard_leaves_text_alone_when_nobody_in_it_is_known(tmp_path):
    from shared.people import People
    p = People()
    for t in ("Fox, H. & Smith, J.", "Heeney, Wil.", "Natural England"):
        assert p.standard(t) == t
    assert p.standard(None) == ""


def test_seed_reports_a_spelling_two_people_would_share(tmp_path):
    from shared import people as pp
    c = sqlite3.connect(tmp_path / "o.db")
    c.execute("CREATE TABLE observations (id INTEGER PRIMARY KEY, irecord_id INTEGER, recorder TEXT, determiner TEXT)")
    c.executemany("INSERT INTO observations (recorder) VALUES (?)",
                  [("Thomas, James",)] * 3 + [("Thomas James",)] * 2)
    c.commit()
    rows, _probs = pp.seed(c)
    keys = [pp.spelling_key(s) for r in rows for s in r["spellings"]]
    assert len(keys) == len(set(keys))                    # nothing given to two people
    assert {r["standard_name"] for r in rows} >= {"Thomas, J.", "James, T."}


def test_detail_dialog_shows_stored_text_without_the_list(monkeypatch):
    from Observatum.src.views.dialogs import person_row
    import shared.people as sp
    monkeypatch.setattr(sp.People, "load_with", classmethod(lambda cls, ex: cls()))
    assert person_row.shown_name("Fox, H. & Smith, J.") == "Fox, H. & Smith, J."


def test_a_lookalike_does_not_cut_a_two_word_surname(tmp_path):
    from shared import people as pp
    c = sqlite3.connect(tmp_path / "o.db")
    c.execute("CREATE TABLE observations (id INTEGER PRIMARY KEY, irecord_id INTEGER, recorder TEXT, determiner TEXT)")
    c.executemany("INSERT INTO observations (recorder) VALUES (?)",
                  [("Jones, Lee",)] * 3 + [("Lee Jones",)] + [("Lloyd Jones, Mary Ann",)])
    c.commit()
    rows, _probs = pp.seed(c)
    spellings = {s for r in rows for s in r["spellings"]}
    names = {r["standard_name"] for r in rows}
    assert "Lloyd Jones" not in spellings and "Ann, M." not in names


def test_people_page_adds_up_spellings_that_read_the_same_and_counts_pairs(tmp_path):
    from PySide6.QtWidgets import QApplication
    QApplication.instance() or QApplication([])
    from Observatum.src.views.settings.people_panel import PeoplePanel
    path = tmp_path / "o.db"
    c = sqlite3.connect(path)
    c.execute("CREATE TABLE observations (id INTEGER PRIMARY KEY, irecord_id INTEGER, recorder TEXT, determiner TEXT)")
    c.executemany("INSERT INTO observations (recorder) VALUES (?)",
                  [("Heeney, Wil",)] * 5 + [("Heeney, Wil.",)] * 2 + [("Wil Heeney",)]
                  + [("Wil Heeney, John Lamin",)] * 3 + [("Lamin, John",)])
    c.commit()
    from scripts import add_people_tables as apt
    apt.main(["--db", str(path), "--apply", "--backup-dir", str(tmp_path / "bk")])
    panel = PeoplePanel(str(path))
    panel.load_settings()
    t = panel.people_table
    uses = {t.item(r, 0).text(): t.item(r, 2).text() for r in range(t.rowCount())}
    assert uses["Heeney, W.J."] == "11"        # 5 + 2 + 1 + 3: "Heeney, Wil." adds to "Heeney, Wil"
    assert uses["Lamin, J.L."] == "4"          # 1 + 3 from the pairs


def test_merge_box_starts_on_the_closest_person_never_the_first_in_the_list(tmp_path, monkeypatch):
    from PySide6.QtWidgets import QApplication
    QApplication.instance() or QApplication([])
    from Observatum.src.views.settings import people_panel as ppn
    names = ["Alder, R.", "Heeney, W.J.", "Lamin, J.L.", "Legg, G.", "Parsons, D.", "Washington, C."]
    assert ppn.closest_name("Heeey, W.", names) == "Heeney, W.J."
    assert ppn.closest_name("Lammin, J.", names) == "Lamin, J.L."
    assert ppn.closest_name("Legg, ", names) == "Legg, G."          # a surname alone
    assert ppn.closest_name("Smith, M.", names) is None
    path = tmp_path / "o.db"
    c = sqlite3.connect(path)
    c.execute("CREATE TABLE observations (id INTEGER PRIMARY KEY, irecord_id INTEGER, recorder TEXT, determiner TEXT)")
    c.executemany("INSERT INTO observations (recorder) VALUES (?)",
                  [("Alder, R.",)] * 2 + [("Heeney, Wil",)] * 3 + [("Wil Heeey",)])
    c.commit()
    from scripts import add_people_tables as apt
    apt.main(["--db", str(path), "--apply", "--backup-dir", str(tmp_path / "bk")])
    panel = ppn.PeoplePanel(str(path))
    panel.load_settings()
    seen = {}

    def fake_pick(title, label, names, start):
        seen["names"], seen["start"] = [n for _p, n, _c in names], start
        return start
    monkeypatch.setattr(panel, "pick_person", fake_pick)
    ids = {n: i for i, n in panel._people.names.items()}
    heeey = ids["Heeey, W."]
    assert panel.ask_person("Merge", "Merge into:", exclude=heeey, near="Heeey, W.") == ids["Heeney, W.J."]
    assert "Heeey, W." not in seen["names"]
    assert panel.ask_person("Merge", "Merge into:", exclude=heeey) is None     # nobody chosen to start


def test_person_picker_ok_only_when_a_person_is_chosen():
    from PySide6.QtWidgets import QApplication
    QApplication.instance() or QApplication([])
    from Observatum.src.views.settings.person_picker import PersonPicker
    names = [(1, "Alder, R.", 3), (2, "Heeney, W.J.", 9), (3, "Legg, G.", 2)]
    d = PersonPicker(None, "Attach", "Attach Legg to:", names, start=3)
    assert d.chosen() == 3 and d.ok.isEnabled()
    d = PersonPicker(None, "Attach", "Attach Legg to:", names, start=None)
    assert d.chosen() is None and not d.ok.isEnabled()                 # nothing picked: OK greyed
    d.search.setText("hee")                                            # one name left: it is chosen
    assert d.chosen() == 2 and d.ok.isEnabled()
    d.search.setText("zzz")
    assert d.chosen() is None and not d.ok.isEnabled()


def test_rename_back_after_merging_the_wrong_way_round(tmp_path):
    """Wil, 2 Dec: Van Toller forms merged into "Toller Van, S."; renaming it "Van Toller, S."
    must work although the emptied "Van Toller, S." row is kept."""
    from shared import people as pp
    c = sqlite3.connect(tmp_path / "o.db")
    from scripts import add_people_tables as apt
    c.execute("CREATE TABLE observations (id INTEGER PRIMARY KEY, irecord_id INTEGER, recorder TEXT, determiner TEXT)")
    c.executemany("INSERT INTO observations (recorder) VALUES (?)",
                  [("Van Toller, Simon",)] * 2 + [("Toller Van, Simon",)] + [("Simon Van Toller",)])
    c.commit()
    c.close()
    apt.main(["--db", str(tmp_path / "o.db"), "--apply", "--backup-dir", str(tmp_path / "bk")])
    c = sqlite3.connect(tmp_path / "o.db")
    ids = {n: i for i, n in c.execute("SELECT id, standard_name FROM people")}
    keep = ids["Toller Van, S."]
    for pid in ids.values():
        if pid != keep:
            pp.merge(c, pid, keep)
    n_people = c.execute("SELECT COUNT(*) FROM people").fetchone()[0]
    pp.rename(c, keep, "Van Toller, S.")
    assert c.execute("SELECT standard_name FROM people WHERE id=?", (keep,)).fetchone()[0] == "Van Toller, S."
    assert c.execute("SELECT COUNT(*) FROM people").fetchone()[0] == n_people          # nothing deleted
    assert pp.People.load(c).standard("Simon Van Toller") == "Van Toller, S."
    with pytest.raises(pp.PeopleError):              # a person who still has spellings keeps their name
        other = pp.new_person(c, "Washington, C.", ["Clive Washington"])
        pp.rename(c, other, "Van Toller, S.")


def test_people_page_sorts_by_the_heading_clicked(tmp_path):
    from PySide6.QtCore import Qt
    from PySide6.QtWidgets import QApplication
    QApplication.instance() or QApplication([])
    from Observatum.src.views.settings.people_panel import PeoplePanel
    path = tmp_path / "o.db"
    c = sqlite3.connect(path)
    c.execute("CREATE TABLE observations (id INTEGER PRIMARY KEY, irecord_id INTEGER, recorder TEXT, determiner TEXT)")
    c.executemany("INSERT INTO observations (recorder) VALUES (?)",
                  [("Heeney, Wil",)] * 12 + [("Alder, R.",)] * 3 + [("Zeal, P.",)] * 120)
    c.commit()
    from scripts import add_people_tables as apt
    apt.main(["--db", str(path), "--apply", "--backup-dir", str(tmp_path / "bk")])
    panel = PeoplePanel(str(path))
    panel.load_settings()
    t = panel.people_table
    col = lambda i: [t.item(r, i).text() for r in range(t.rowCount())]   # noqa: E731
    assert col(0) == ["Zeal, P.", "Heeney, W.J.", "Alder, R."]          # most used first
    t.sortByColumn(0, Qt.SortOrder.AscendingOrder)
    assert col(0) == ["Alder, R.", "Heeney, W.J.", "Zeal, P."]
    t.sortByColumn(2, Qt.SortOrder.AscendingOrder)                       # 3, 12, 120: numbers, not text
    assert col(2) == ["3", "12", "120"]
    t.selectRow(1)
    assert panel._people.names[panel.selected_person_id()] == "Heeney, W.J."


@pytest.mark.parametrize("text, want", [
    ("Heeney, Wil. G, Legg", ["Heeney, Wil", "Legg, G."]),               # initial before the surname
    ("Heeney, Wil. M, Barclay.", ["Heeney, Wil", "Barclay, M."]),
    ("G, Legg", ["Legg, G."]),
    ("Heeney, Wil + K & B Lugg", ["Heeney, Wil", "K Lugg", "B Lugg"]),  # two people, one surname
    ("J & M Smith", ["J Smith", "M Smith"]),
    ("K", ["K"]),                                                        # alone: left as it is
    ("Lugg, K.", ["Lugg, K."]),
    ("Heeney, Wil. Stuart Roberts UK bees FB group", ["Heeney, Wil. Stuart Roberts UK bees FB group"]),
])
def test_short_forms_irecord_holds(text, want):
    assert pp.split_people(text) == want
