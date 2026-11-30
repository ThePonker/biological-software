"""One stage list and one method list for the suite (30 Nov 2026), and "Mixed" is not male (F130)."""
from shared import vocab
from shared.sex_summary import classify_sex, count_sexes


def test_stage_and_method_lists_are_one_object():
    from DataEntry import session_header
    from src.utils import constants
    assert constants.STAGE_OPTIONS is vocab.STAGE_OPTIONS
    assert constants.SAMPLE_METHOD_OPTIONS is vocab.SAMPLE_METHOD_OPTIONS
    assert session_header.FALLBACK_STAGES is vocab.STAGE_OPTIONS
    assert session_header.FALLBACK_METHODS is vocab.SAMPLE_METHOD_OPTIONS
    assert session_header.load_methods()[0] == vocab.SAMPLE_METHOD_OPTIONS
    assert session_header.load_stages()[0] == vocab.STAGE_OPTIONS


def test_the_lists_keep_observatums_spellings():
    assert "Pitfall Trap" in vocab.SAMPLE_METHOD_OPTIONS and "Net" in vocab.SAMPLE_METHOD_OPTIONS
    for m in ("Flight Interception Trap", "Malaise Trap", "Water Trap", "Yellow Pan Trap", "Suction Sample",
              "Hand Search", "Sieving", "Grubbing", "Direct Search"):
        assert m in vocab.SAMPLE_METHOD_OPTIONS
    assert len(set(vocab.SAMPLE_METHOD_OPTIONS)) == len(vocab.SAMPLE_METHOD_OPTIONS)
    assert "Pitfall trap" not in vocab.SAMPLE_METHOD_OPTIONS
    assert "Sweep net" not in vocab.SAMPLE_METHOD_OPTIONS
    assert vocab.STAGE_OPTIONS[:2] == ["", "Adult"]


def test_mixed_is_not_counted_as_male():
    assert classify_sex("Mixed") is None and classify_sex("mixed") is None
    assert classify_sex("Male") == "m" and classify_sex("m") == "m"
    assert classify_sex("Female") == "f"
    assert count_sexes(["Male", "Mixed", "Female", "Not recorded"]) == (1, 1, 2)
