"""The pilot's rules kept as comparators."""
import numpy as np

import world_twin as wt
from gate import Request
from helpers import small_stats, synthetic_stats
from rules import r0_no_gate, r1_cap_only, r3_worst_case, worst_case_charge


def test_r0_applies_everything_and_r1_admits_a_superset_of_the_gate_on_loss():
    reqs = [Request(1, 2, wt.OFF), Request(5, 6, wt.OFF), Request(0, 0, wt.SHED)]
    x = r0_no_gate(reqs)
    assert wt.LEVELS[x, 2] == wt.OFF and wt.LEVELS[x, 6] == wt.OFF and wt.LEVELS[x, 0] == wt.SHED
    st = small_stats()
    x1 = r1_cap_only(reqs, st, 1.0)
    assert st.upper(x1, 1.0)[0] <= st.lim_L + 1e-9


def test_worst_case_charge_is_the_largest_joint_increase():
    """Plan v1's review case 7: a change that adds 10 lost users in either of two contexts, different users in each,
    is charged 10 by the joint total, not 20 as a sum of per-user maxima."""
    u = np.zeros(wt.C)
    for x in range(wt.C):
        if wt.LEVELS[x, 2] == wt.OFF:
            u[x] = 10.0
    assert worst_case_charge(u, 2, wt.OFF) == 10.0


def test_r3_charges_in_advance():
    """A sleep that adds 5 lost users in some context is charged 5 everywhere: over T2's budget of 2 users, inside
    T1's budget of 5."""
    st = synthetic_stats(N=1000)
    for x in range(wt.C):
        st.mL[x] = 5.0 * (wt.LEVELS[x, 3] == wt.OFF) + 4.0 * (wt.LEVELS[x, 2] == wt.OFF)
    x = r3_worst_case([Request(2, 3, wt.OFF), Request(1, 2, wt.OFF)], st, 0.0)
    assert wt.LEVELS[x, 2] == wt.OFF and wt.LEVELS[x, 3] == wt.ON
