# ruff: noqa: F811  (the Round A `world` fixture is imported, then used by name)
"""Round E: report pack -- Tier column, Rare Key sentence, Appendix A, SPI section, surveyors.
Purpose-made databases only (the Round A `world` pattern)."""
import sqlite3

import pytest
from test_roundA_report_pack import JOB, _pack, _text, world  # noqa: F401  (world is a fixture)

pytest.importorskip("docx")

import paths  # noqa: E402
from Examen import examen_data as ed  # noqa: E402
from Examen import report_pack  # noqa: E402
from Examen import report_pack_tables as T  # noqa: E402
from Examen.report_model import KEY_TABLE  # noqa: E402

IDX = {c: KEY_TABLE.index(c) for c in KEY_TABLE}


def _row(species, status, common="x"):
    r = [""] * len(KEY_TABLE)
    r[IDX["Species"]], r[IDX["Common name"]], r[IDX["Conservation status"]] = species, common, status
    return r


def _paragraph_after(doc, heading):
    ps = doc.paragraphs
    k = next(n for n, p in enumerate(ps) if p.text == heading)
    return ps[k + 1].text


# ---- 1. Tier -------------------------------------------------------------------------------
def test_key_table_has_tier_column(world):
    doc, _ = _pack(world)
    t = doc.tables[2]
    assert [c.text for c in t.rows[0].cells] == ["Species", "Common name", "Tier", "Order / family",
                                                 "Conservation status", "SQS"]
    tiers = {r.cells[0].text: r.cells[2].text for r in t.rows[1:]}
    assert tiers == {"Rarus beetle": "Rare Key", "Vulnus bug": "Rare Key",
                     "Scarcus beetle": "Scarce Key"}


# ---- 2. Rare Key count in the sentence -------------------------------------------------------
def test_sentence_rare_key_count(world):
    doc, _ = _pack(world)
    assert "of which 2 are Rare Key Species." in _text(doc)


def _rep(rare, extra=()):
    return {"figures": [("Key Species", 4, ""), ("% Key Species", "40%", ""),
                        ("Rare Key Species", rare, ""), *extra], "basis": [], "attribution": []}


def test_sentence_singular_plural_and_none():
    assert T.key_sentence(_rep(1)).endswith("Key Species (40% of the species recorded), "
                                            "of which 1 is a Rare Key Species.")
    assert "of which 3 are Rare Key Species." in T.key_sentence(_rep(3))
    assert "Rare Key" not in T.key_sentence(_rep(0))
    rep = _rep(2)
    rep["figures"] = [f for f in rep["figures"] if f[0] != "Rare Key Species"]
    assert "Rare Key" not in T.key_sentence(rep)


# ---- 3. Appendix A ---------------------------------------------------------------------------
def test_appendix_a_lists_only_codes_in_table(world):
    doc, _ = _pack(world)
    heads = [p.text for p in doc.paragraphs if p.style.name.startswith("Heading 1")]
    assert heads[-1] == "Appendix A Conservation status definitions"
    assert heads.index("Appendix C Species list") < len(heads) - 1
    rows = {r.cells[0].text: r.cells[1].text for r in doc.tables[-1].rows[1:]}
    assert rows == {"VU": "Vulnerable", "NR": "Nationally Rare", "NS": "Nationally Scarce"}


def test_status_definition_rows_unit():
    rows = [_row("a", [("[NR]", True), (", ", True), ("Zork", True)]), _row("b", "NR, S41")]
    assert T.status_definition_rows(rows, IDX["Conservation status"]) == [
        ["NR", "Nationally Rare"], ["Zork", ""], ["S41", "Section 41"]]
    assert T.status_definition_rows([], 5) == []


def test_no_appendix_a_without_key_species(world):
    c = sqlite3.connect(str(paths.OBSERVATUM_DB))
    c.execute("UPDATE assessment_records SET species_tvk='T_COMMON', species_name='Communis beetle'")
    c.commit()
    c.close()
    doc, _ = _pack(world, "none.docx")
    assert "Appendix A" not in _text(doc)


# ---- 4. SPI ----------------------------------------------------------------------------------
def test_spi_none_recorded_line(world):
    doc, _ = _pack(world)
    heads = [p.text for p in doc.paragraphs if p.style.name.startswith("Heading 1")]
    # the fixture's records are in VC74 (Scotland): the Scottish Biodiversity List (3 Dec 2026)
    assert heads[heads.index("Species accounts") + 1] == "Scottish Biodiversity List species"
    assert _paragraph_after(doc, "Scottish Biodiversity List species") == \
        "No Scottish Biodiversity List species were recorded."


def test_spi_rows_unit():
    rows = [_row("Aa a", "NR, S41", "Alpha"),
            _row("Bb b", "NS, S41 (research only)"),
            _row("Cc c", [("S41", False)]),                 # greyed: not England's
            _row("Dd d", "NS")]
    assert T.spi_rows(rows, IDX) == [["Aa a", "Alpha", "NR, S41"]]


def test_spi_table_rendered(world, monkeypatch):
    monkeypatch.setattr(T, "spi_rows", lambda rows, i, *a: [["Rarus beetle", "Rare", "NR, S41"]])
    doc, _ = _pack(world, "spi.docx")
    t = next(t for t in doc.tables if [c.text for c in t.rows[0].cells] == ["Species", "Common name", "Status"])
    assert [c.text for c in t.rows[1].cells] == ["Rarus beetle", "Rare", "NR, S41"]
    assert t.rows[1].cells[0].paragraphs[0].runs[0].italic
    assert "No Species of Principal Importance" not in _text(doc)


# ---- 5. Surveyors ----------------------------------------------------------------------------
def _recorders(world, values):
    c = sqlite3.connect(str(paths.OBSERVATUM_DB))
    c.execute("ALTER TABLE assessment_records ADD COLUMN recorder TEXT")
    for (d, site), v in values.items():
        c.execute("UPDATE assessment_records SET recorder=? WHERE date=? AND site_name=?", (v, d, site))
    c.commit()
    c.close()


def test_surveyors_line_sorted_deduplicated(world):
    _recorders(world, {("2026-05-10", "North"): "J. Bones & A. Smith", ("2026-05-10", "South"): "A. Smith",
                       ("2026-06-11", "North"): "B. Jones"})
    doc, _ = _pack(world)
    assert doc.paragraphs[1].text == "Surveyors: A. Smith, B. Jones, J. Bones"


def test_surveyors_through_people_list(world):
    _recorders(world, {("2026-05-10", "North"): "Smith, A.", ("2026-05-10", "South"): "A Smith"})
    c = sqlite3.connect(str(paths.OBSERVATUM_DB))
    c.executescript("CREATE TABLE people (id INTEGER PRIMARY KEY, standard_name TEXT, note TEXT, "
                    "created_at TEXT, updated_at TEXT);"
                    "CREATE TABLE people_spellings (spelling TEXT, spelling_key TEXT, person_id INTEGER);"
                    "INSERT INTO people (id, standard_name) VALUES (1, 'Alan Smith');")
    from shared.people import spelling_key
    c.executemany("INSERT INTO people_spellings VALUES (?,?,1)",
                  [(s, spelling_key(s)) for s in ("Smith, A.", "A Smith")])
    c.commit()
    c.close()
    doc, _ = _pack(world)
    assert doc.paragraphs[1].text == "Surveyors: Alan Smith"


def test_no_surveyors_line_without_recorders_or_for_preview(world):
    doc, _ = _pack(world)                               # no recorder column / values at all
    assert "Surveyors" not in _text(doc)
    _recorders(world, {("2026-05-10", "North"): "A. Smith"})
    from _round_a_fixture import add_job
    detail = ed.load_entry_job_detail(add_job(world, name="Notts job"))
    doc, _ = _pack(world, "pv.docx", detail=detail)
    assert "Surveyors" not in _text(doc)
    scope = T.survey_scope(ed.load_project_detail(*JOB[:2], survey_year=JOB[2]), None, False)
    assert T.surveyors(scope) == ["A. Smith"]


def test_new_code_stays_small():
    assert len(open(report_pack.__file__).read().splitlines()) < 420


def test_priority_list_by_country():
    from Examen import report_pack_tables as T
    rows = [["Aa a", "Alpha", "", "", "NR, Wales S7", ""], ["Bb b", "Beta", "", "", "S41", ""]]
    idx = {"Species": 0, "Common name": 1, "Conservation status": 4}
    assert [r[0] for r in T.spi_rows(rows, idx, "Wales")] == ["Aa a"]
    assert [r[0] for r in T.spi_rows(rows, idx, "England")] == ["Bb b"]
    assert "Environment (Wales) Act" in T.priority_list("Wales")[1]
