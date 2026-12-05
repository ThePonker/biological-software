# ruff: noqa: F811  (the `lib` fixture is imported, then used by name)
"""5 Dec 2026 (project docs 92 section 9, 97, 101): a row with no grid ref and no VC stays in
Data Entry; the double check ignores spaces in grid refs and counts sub-location.
Purpose-made databases only."""
from test_small_builds_20261130 import Db, Model, Obs, _row, lib  # noqa: F401  (lib is a fixture)

from DataEntry import commit_service as cs


def test_double_key_ignores_spaces_and_counts_sub_location():
    a = {"species_name": "Amara aenea", "date": "2026-06-05", "grid_ref": "SU 74288 54296",
         "method": "Net", "sex": "", "stage": "Adult", "sub_location": "Parcel 3"}
    b = dict(a, grid_ref="SU7428854296", sex="Not recorded")
    assert cs.double_key(a) == cs.double_key(b)                 # same entry twice
    assert cs.double_key(a) != cs.double_key(dict(b, sub_location="Parcel 4"))
    assert "sub_location" in cs.DOUBLE_KEY


def test_no_grid_ref_and_no_vc_is_refused():
    base = {"species_name": "Amara aenea", "date": "2026-06-05", "quantity": "1"}
    assert cs._eligibility(dict(base)) == "no_location"
    assert cs._eligibility(dict(base, grid_ref="SU7454")) is None
    assert cs._eligibility(dict(base, vc_number="12")) is None
    assert cs._eligibility(dict(base, vice_county="North Hampshire")) is None


def test_precommit_and_commit_leave_it_in_data_entry(lib):
    _tmp, conn, repo = lib
    jid = repo.create_job(conn, "Hook", "Commercial", "TBC", "Hook")
    _row(conn, repo, jid)
    _row(conn, repo, jid, species_name="Badister sodalis", grid_ref="", vc_number="")
    issues = cs.precommit_issues(repo.fetch_rows(conn, jid))
    assert issues["no grid ref and no VC (stays in Data Entry)"] == [2]
    assert "no grid ref" not in issues and "no VC" not in issues
    s = cs.commit_job(Db(), Model(), conn, repo.get_job(conn, jid), observation_cls=Obs, taxonomy={})
    assert s["committed"] == 1 and s["skipped_no_location"] == 1 and s["no_location_rows"] == [1]
    assert s["remaining"] == 1 and repo.get_job(conn, jid)["status"] == "active"


def test_precommit_pairs_spaced_and_unspaced_refs(lib):
    _tmp, conn, repo = lib
    jid = repo.create_job(conn, "Hook", "Commercial", "TBC", "Hook")
    _row(conn, repo, jid, grid_ref="SU 7454", sub_location="Parcel 3")
    _row(conn, repo, jid, grid_ref="SU7454", sub_location="Parcel 3")
    _row(conn, repo, jid, grid_ref="SU7454", sub_location="Parcel 4")
    assert cs.precommit_issues(repo.fetch_rows(conn, jid))["double"] == [(2, 1)]
