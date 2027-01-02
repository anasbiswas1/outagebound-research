"""Tests of the decoding-noise check (notebook 14, amendment 32)."""
import numpy as np

import gate as gt
import noise_check as nc
import world_twin as wt
from attribution import placement_counts
from helpers import small_window


def _truth():
    return small_window(K=0).truth


def test_the_family_of_a_setting_holds_the_setting_the_baseline_and_every_restore():
    x = int(np.flatnonzero(wt.CHANGED == (1 << wt.NT) - 1)[0])     # a setting with a change for every tenant
    f = nc.family(x)
    assert x in f and wt.BASE in f
    assert set(int(v) for v in wt.RESTORE[x]) <= set(f)
    assert nc.family(wt.BASE) == [wt.BASE]
    assert nc.needed([x, wt.BASE]) == f


def test_putting_back_the_stored_rows_returns_the_stored_counts():
    p = _truth()
    U = p.home.shape[0]
    rows = {x: wt.unpack(p.bits[x:x + 1], U)[0] for x in nc.family(37)}
    a, b = placement_counts(p), nc.hybrid_counts(p.bits, p.home, rows)
    assert np.array_equal(a.L, b.L) and np.array_equal(a.E, b.E) and np.array_equal(a.O, b.O)


def test_the_verdict_and_the_worst_ratio_agree_with_the_gate_s_truth():
    c = placement_counts(_truth())
    tb = gt.truth_breaks(c)
    for x in range(wt.C):
        assert nc.breaks(c, x) == bool(tb[x])
        assert (nc.worst_ratio(c, x) > 1 + 1e-9) == bool(tb[x]) or abs(nc.worst_ratio(c, x) - 1) < 1e-6


def test_a_fresh_row_changes_only_the_settings_that_read_it():
    p = _truth()
    U = p.home.shape[0]
    x = int(np.flatnonzero(wt.CHANGED == 1)[0])                    # a change for tenant 0 only
    served = wt.unpack(p.bits[x:x + 1], U)[0].copy()
    served[:] = False                                             # everyone lost at x in the new draw
    c = nc.hybrid_counts(p.bits, p.home, {x: served})
    base = wt.unpack(p.bits[wt.BASE:wt.BASE + 1], U)[0]
    assert c.L[x] == int(base.sum())
    y = int(np.flatnonzero(wt.CHANGED == 2)[0])                    # a change for tenant 1 only reads other rows
    assert c.L[y] == placement_counts(p).L[y]


def test_flips_counts_both_ways():
    f = nc.flips(np.array([1, 1, 0, 0], bool), np.array([1, 0, 1, 0], bool))
    assert f == {"lost": 1, "gained": 1, "users": 4}


def test_draw_rows_keeps_the_order_and_the_seed_of_each_batch():
    seen = []

    def fake(gain, levels, link, seed):
        seen.append((len(levels), seed))
        return np.ones((len(levels), 3), bool), None, None, None

    rows = nc.draw_rows(fake, None, None, 100, [5, 1, 9], batch=2)
    assert list(rows) == [5, 1, 9] and seen == [(2, 100), (1, 102)]
