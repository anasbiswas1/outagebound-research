"""The moved model reproduces the pilot's own numbers on its first three development windows."""
import numpy as np

import world_twin as wt
from attribution import placement_counts

import pytest  # noqa: E402

pytestmark = pytest.mark.pilot_menu

# N, total lost users summed over the 288 settings (truth), the same summed over a 16-placement bank
PILOT = [(3827, 124219, 2013517), (3417, 72581, 1136039), (1808, 2120, 33830)]


def test_truth_matches_the_pilot():
    seqs = wt.window_seeds("pilot_development", 60)[:3]
    for seq, (N, total, _) in zip(seqs, PILOT):
        w = wt.draw_window(seq, K=0)
        assert w.N == N == w.truth.N
        assert int(placement_counts(w.truth).L.sum()) == total


def test_bank_matches_the_pilot():
    seq = wt.window_seeds("pilot_development", 60)[2]
    w = wt.draw_window(seq, K=16)
    assert sum(int(placement_counts(p).L.sum()) for p in w.bank) == PILOT[2][2]
    assert all(p.N == w.N for p in w.bank)                 # the bank fits the telemetry: same counts


def test_bitset_round_trip():
    rng = np.random.default_rng(0)
    v = rng.random(203) < 0.4
    b = wt.bitset(v, 4)
    assert np.array_equal(wt.unpack(b[None, :], 203)[0], v)


def test_baseline_serves_more_than_any_restore_loses():
    seq = wt.window_seeds("pilot_development", 60)[2]
    cn = placement_counts(wt.draw_window(seq, K=0).truth)
    assert cn.L[wt.BASE] == 0 and np.all(cn.L <= cn.N)
