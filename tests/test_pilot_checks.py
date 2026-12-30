"""The checks of Section 4 on the pilot's first three development windows (the full runs are in notebook 00's
Stage 5). The three-window totals were recorded with the pilot's own code before the move into src/."""
import pilot_checks as pc

import pytest  # noqa: E402

pytestmark = pytest.mark.pilot_menu


def test_checks23_three_windows_match_the_pilot_code():
    r = pc.checks23(3, "pilot_development", with_ledger=True)["totals"]
    assert r["lossy"] == 473 and r["ok_one"] == 19 and r["ok_v2"] == 22 and r["ok_new"] == 22
    assert r["v2_single_ok_group_bad"] == 0 and r["new_vs_v2"] == 0 and r["near_v2"] == 23
    assert r["ledger_v2_ok"] == 22 and r["ledger_v2_vs_v2"] == 0
    assert r["ledger_new_looser"] == 0


def test_check1_three_windows_rules_agree():
    r = pc.check1(3)
    assert r["states"] == 473
    assert r["pilot_vs_closure"] == 0 and r["closure_vs_ledger"] == 0 and r["closure_vs_single"] == 0
    assert r["near_equal"] == r["near_n"]


def test_review_random_cases_reproduce():
    r = pc.review_random_cases()
    assert r["single_rescue_group_agree"] == 300 and r["harder_ledger_looser"] == 0 and r["harder_ledger_stricter"] == 1
