"""Amendment 6: the twin's counts corrected per line, kind of setting and kind of window."""
import numpy as np

import calibrate as cb
import twin_correct as tc
import world_twin as wt
from attribution import placement_counts
from gate import BankStats


def _window(i=1, K=4):
    return wt.draw_window(wt.window_seeds("pilot_development", 60)[i], K=K)


def test_slopes_are_one_when_truth_equals_the_bank_mean():
    w = _window(2)
    stats = BankStats.from_bank(w.bank)
    acc = tc.new_accumulator()

    class Fake:            # truth exactly equal to the bank mean
        L, E, O = stats.mL, stats.mE, stats.mO
    tc.accumulate(acc, stats, Fake, crowded=False)
    s = tc.fit(acc)
    for (k, sh, c), v in s.items():
        if acc[(k, sh, c)][1] > 0:
            assert abs(v - 1.0) < 1e-9
        else:
            assert v == 1.0


def test_apply_scales_mean_and_spread_and_keeps_zero_lines():
    w = _window(3)
    stats = BankStats.from_bank(w.bank)
    slopes = {key: 2.0 for key in tc.new_accumulator()}
    mE, sE, mL = stats.mE.copy(), stats.sE.copy(), stats.mL.copy()
    tc.apply(stats, slopes, crowded=True)
    assert np.allclose(stats.mE, 2 * mE) and np.allclose(stats.sE, 2 * sE) and np.allclose(stats.mL, 2 * mL)
    assert stats.mL[wt.BASE] == 0


def test_reduce_window_with_identity_correction_is_unchanged():
    w = _window(1)
    c = placement_counts(w.truth)
    a = cb.reduce_window(0, c, w.bank, w.truth.rho, w.hot)
    ones = tc.corrector({key: 1.0 for key in tc.new_accumulator()})
    b = cb.reduce_window(0, c, w.bank, w.truth.rho, w.hot, correct=ones)
    assert a.score_two == b.score_two and a.score_one == b.score_one
    assert np.array_equal(a.reached_two, b.reached_two) and np.array_equal(a.reached_one, b.reached_one)
