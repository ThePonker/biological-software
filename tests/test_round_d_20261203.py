"""Round D (3 Dec 2026): one rule each -- grid refs through shared/osgb (tetrads read), one sex
reading, the sort key in shared/."""
import pytest


def test_parse_grid_ref_reads_tetrads_like_osgb():
    from shared.osgb import gridref_to_en
    from src.services.vc_lookup_service import VCLookupService as VC
    for ref in ("SP58A", "sp 58 z", "SP580207", "TQ5070", "HU4039"):
        assert VC.parse_grid_ref(ref) == gridref_to_en(ref)
    assert VC.parse_grid_ref("SP58A") == (450000, 280000, 2000)
    assert VC.parse_grid_ref("TQ") is None and VC.parse_grid_ref("") is None
    assert VC.parse_grid_ref(580207) is None
    assert VC.get_1km_square("SP58A") is not None


@pytest.mark.parametrize("typed,want", [("Male", "Male"), ("m", "Male"), ("\u2642", "Male"),
                                        ("female", "Female"), ("F", "Female"), ("Mixed", None),
                                        ("Not recorded", None), ("", None), (None, None)])
def test_specimen_sex_is_the_one_reading(typed, want):
    from shared.specimen_vocab import specimen_sex
    assert specimen_sex(typed) == want


def test_sort_key_one_home():
    from shared import taxonomic_sort as ts
    from src.utils import constants
    assert constants.compute_taxonomic_sort_key is ts.compute_taxonomic_sort_key
    assert constants.INSECT_ORDER_POSITION is ts.INSECT_ORDER_POSITION
    assert ts.compute_taxonomic_sort_key("Coleoptera", 123) == 19000123
    assert ts.compute_taxonomic_sort_key("Araneae", 5) == 99000005
