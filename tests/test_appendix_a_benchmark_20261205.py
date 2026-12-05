"""5 Dec 2026: Appendix A defines only the codes that apply in the survey's country (the greyed
ones are named in one note), gives meanings for Notable / NE / pRDB; the benchmark rounds its
median and quartiles half up from exact values. Pure: no database."""
from Examen import benchmark as bm
from Examen import report_pack_tables as T
from Examen.report_model import KEY_TABLE

IDX = {c: KEY_TABLE.index(c) for c in KEY_TABLE}
COL = IDX["Conservation status"]


def _row(status):
    r = [""] * len(KEY_TABLE)
    r[COL] = status
    return r


def test_greyed_codes_leave_the_definitions_and_go_in_the_note():
    rows = [_row([("NS", True), (", ", True), ("SBL", False), (", ", True), ("Wales S7", False)]),
            _row([("S41", True), (", ", True), ("SBL", False)])]
    assert T.status_definition_rows(rows, COL) == [["NS", "Nationally Scarce"], ["S41", "Section 41"]]
    other = T.other_country_codes(rows, COL)
    assert other == [["SBL", "Scottish Biodiversity List"], ["Wales S7", "Wales Section 7"]]
    note = T.other_country_note(other)
    assert note.startswith("Codes in grey italics in Table 5.2 apply in another part of the UK")
    assert "SBL (Scottish Biodiversity List); Wales S7 (Wales Section 7)." in note
    assert T.other_country_note([]) == ""


def test_the_status_held_note_is_not_a_code():
    rows = [_row([("NS", True), (", ", True), ("status held at sensu lato", True)])]
    assert T.status_definition_rows(rows, COL) == [["NS", "Nationally Scarce"]]


def test_a_code_that_applies_in_any_row_is_defined():
    rows = [_row([("SBL", False)]), _row("SBL")]
    assert T.status_definition_rows(rows, COL) == [["SBL", "Scottish Biodiversity List"]]
    assert T.other_country_codes(rows, COL) == []


def test_meanings_for_notable_ne_and_prdb():
    rows = [_row("Notable, NE, pRDB3, UK BAP (research only), Zork")]
    assert T.status_definition_rows(rows, COL) == [
        ["Notable", "Nationally Notable (Notable A and B not distinguished)"],
        ["NE", "Not Evaluated"], ["pRDB3", "Provisional Red Data Book 3"],
        ["UK BAP (research only)", "UK BAP priority species, for research only"], ["Zork", ""]]


def test_benchmark_rounds_half_up_from_exact_values():
    rows = [{"included": True, "pct": p} for p in (5.2, 5.3)]
    s = bm.benchmark_summary(rows)
    assert s["median"] == 5.3                       # 5.25 exactly; float formatting gave 5.2
    assert f"{s['median']:.1f}" == "5.3"
    rows = [{"included": True, "pct": p} for p in (1.0, 1.1, 1.2, 1.3, 1.4, 1.5, 1.6, 1.7)]
    s = bm.benchmark_summary(rows)
    # inclusive quartiles: 1.175 and 1.525 exactly -> 1.2 and 1.5 half up; median 1.35 -> 1.4
    assert (s["q1"], s["median"], s["q3"]) == (1.2, 1.4, 1.5)
    assert (s["min"], s["max"], s["n"]) == (1.0, 1.7, 8)
