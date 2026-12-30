"""The menu margin on a grid, the rank rule, ties, the floor exemption, and the online margin's bound."""
import itertools

import numpy as np

import config as cf
import world_twin as wt
from gate import truth_breaks
from helpers import small_stats, small_window, synthetic_stats
from margin import OnlineMargin, chosen_step, margin_of, rank, window_score


def test_no_smallest_refusing_margin_hence_a_grid():
    """Upper value 1 + m against a limit of 2 passes at m = 1 and fails at every larger m."""
    st = synthetic_stats(N=100)
    y = wt.set_level(wt.BASE, 2, wt.OFF)
    st.mL[y], st.sL[y], st.eps = 1.0, 0.5, 0.5             # upper value 1 + m, cap 2 users
    assert st.passes(y, 1.0) and not st.passes(y, 1.0 + 1e-6)
    breaking = np.zeros(wt.C, bool)
    breaking[y] = True
    j = window_score(st, breaking, grid=(0.0, 0.5, 1.0, 1.5, 2.0))
    assert j == 3                                           # the first step strictly above 1
    assert window_score(st, np.zeros(wt.C, bool), grid=(0.0, 0.5)) == 0


def test_ranks():
    assert [rank(n, 0.05) for n in (240, 400, 10)] == [229, 381, 11]
    assert chosen_step([0] * 10, 0.05, n_steps=7) == 7      # r > n: baseline only
    assert margin_of(len(cf.MARGIN_GRID)) == (float("inf"), True)


def test_leave_one_out_with_ties():
    """Every array of five scores in 0..2: with level 1/5 and four calibration scores, the held-out score exceeds
    the chosen step at most once."""
    for scores in itertools.product(range(3), repeat=5):
        misses = 0
        for j, s in enumerate(scores):
            cal = list(scores[:j] + scores[j + 1:])
            misses += s > chosen_step(cal, 0.2, n_steps=3)
        assert misses <= 1


def test_score_agrees_with_the_gate():
    """At the window's score, no limit-breaking setting passes; one step below, one does (when the score > 0)."""
    w, st = small_window(), small_stats()
    from attribution import placement_counts
    breaking = truth_breaks(placement_counts(w.truth))
    j = window_score(st, breaking)
    if j < len(cf.MARGIN_GRID):
        assert not any(st.passes(int(y), cf.MARGIN_GRID[j]) for y in np.flatnonzero(breaking))
    if 0 < j <= len(cf.MARGIN_GRID) - 1:
        assert any(st.passes(int(y), cf.MARGIN_GRID[j - 1]) for y in np.flatnonzero(breaking))


def test_nested_by_construction():
    st = small_stats()
    for y in range(0, wt.C, 7):
        passes = [st.passes(y, mm) for mm in cf.MARGIN_GRID]
        assert all(a >= b for a, b in zip(passes, passes[1:]))   # a higher step only removes admissions


def test_zero_by_construction_is_exempt_from_the_floor():
    """The review's case: a nominal zero plus m times the floor would exceed a small limit."""
    st = synthetic_stats(N=10000, Nt=[5000, 2000, 1000, 1000, 996, 4])
    y = wt.set_level(wt.BASE, 2, wt.OFF)                    # only T1 has a change
    mm = 3.17
    assert mm * st.eps > cf.OWN_SHARE * 4                   # 0 + m * eps would break T5's own limit of 0.2 users
    assert st.passes(y, mm)                                  # T5 has no change: its count is zero, upper value zero
    assert st.passes(wt.BASE, 1e9)


def test_online_bound_value():
    assert abs(OnlineMargin.bound() - 0.06) < 1e-12


def run_online(fails, om):
    errors = 0
    for i, f in enumerate(fails, 1):
        e = bool(f) and not om.baseline_only                # baseline only: no limit can break
        errors += e
        om.update(e)
        assert om.m <= om.ceiling + om.eta
        assert errors <= om.delta * i + (om.ceiling + om.eta) / om.eta + 1e-9
    return errors


def test_online_bound_holds_for_every_short_sequence_and_a_persistent_attacker():
    for seq in itertools.product([0, 1], repeat=12):
        run_online(seq, OnlineMargin())
    T = cf.ONLINE_WINDOWS
    assert run_online([1] * T, OnlineMargin()) / T <= OnlineMargin.bound(T=T) + 1e-12
    assert run_online([0] * T, OnlineMargin()) == 0
