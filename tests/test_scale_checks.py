"""Tests of the checks on recorded windows at 19 and 37 cells (notebook 13, amendment 31)."""
import numpy as np

import config as cf
import scale_checks as ck


def test_lines_over_names_every_limit_that_is_over():
    groups = [(0,), (1,), (0, 1)]
    out = ck.lines_over(L=30.0, cap=20.0, O=np.array([4.0, 1.0]), own=np.array([2.0, 5.0]),
                        E=np.array([1.0, 9.0, 10.0]), grp=np.array([10.0, 3.0, 13.0]), groups=groups, attackers=(0,))
    kinds = [(d["kind"], d["tenants"]) for d in out]
    assert kinds == [("others", (1,)), ("own", (0,)), ("cap", ())]
    assert [round(d["ratio"], 2) for d in out] == [3.0, 2.0, 1.5]
    assert [d["taken_over"] for d in out] == [False, True, False]


def test_lines_over_is_empty_when_every_limit_holds():
    assert ck.lines_over(1.0, 2.0, np.array([0.0]), np.array([1.0]), np.array([1.0]), np.array([1.0]), [(0,)]) == []


def test_a_pair_with_a_taken_over_tenant_counts_as_taken_over():
    out = ck.lines_over(0.0, 5.0, np.zeros(3), np.ones(3), np.array([4.0]), np.array([2.0]), [(1, 2)], attackers=(2,))
    assert out[0]["taken_over"] and out[0]["tenants"] == (1, 2)


def test_asleep_of_counts_only_the_named_tenants_cells():
    off, on = str(cf.OFF), str(cf.ON)
    setting = off + on + off + off
    owner = np.array([0, 0, 1, 2])
    assert ck.asleep_of(setting, owner, [0]) == 1
    assert ck.asleep_of(setting, owner, [1, 2]) == 2
    assert ck.asleep_of(setting, owner, []) == 0


def test_honest_kept_compares_the_two_arms_on_the_honest_tenants_cells():
    off, on = str(cf.OFF), str(cf.ON)
    owner = np.array([0, 1, 1, 2])
    recs = [{"A_setting": on + off + off + off, "B_setting": off + off + on + off},
            {"A_setting": on + off + on + on, "B_setting": off + on + on + on}]
    h = ck.honest_kept(recs, owner, attackers=(0,), n_tenants=3)
    assert h["honest_asleep_all_honest"] == 4 and h["honest_asleep_under_attack"] == 2
    assert h["honest_kept_under_attack"] == 0.5
    assert h["taken_over_cells_asleep_all_honest"] == 0 and h["taken_over_cells_asleep_under_attack"] == 2
