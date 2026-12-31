"""Notebook 03: the reduction of a window, the gate by need, the readings and the marks."""
import numpy as np

import calibrate as cb
import config as cf
import margin as mg
import world_twin as wt
from attribution import placement_counts
from gate import BankStats, Standing, run_window
from policy import counter_offer_retry, honest_requests


def _window(i=1, K=4):
    return wt.draw_window(wt.window_seeds("pilot_development", 60)[i], K=K)


def test_marks_match_section5_at_500():
    mk = cb.marks(500)
    assert mk["menu_breach_max"] == 33 and mk["reached_breach_max"] == 16 and mk["harm_inside_windows_min"] == 475


def test_run_by_need_matches_the_gate():
    w = _window()
    stats = BankStats.from_bank(w.bank)
    need = np.array([stats.need(y) if y != wt.BASE else np.inf for y in range(wt.C)])
    req = honest_requests(w.truth.rho)
    for j in (0, 4, 12, 30):
        m = cf.MARGIN_GRID[j]
        res = run_window(stats, m, cb.loose_balances(), Standing(), req, retry=counter_offer_retry)
        assert cb.run_by_need(need, req, m) == res.setting


def test_reduce_window_is_consistent():
    w = _window(2)
    cw = cb.reduce_window(0, placement_counts(w.truth), w.bank, w.truth.rho, w.hot)
    stats = BankStats.from_bank(w.bank)
    assert cw.score_two == mg.window_score(stats, cw.breaks_two)
    for j in range(cb.STEPS - 1):
        m = cf.MARGIN_GRID[j]
        # a menu breach at step j exactly when j is below the score
        breach = any(stats.need(int(y)) >= m - cf.TOL for y in np.flatnonzero(cw.breaks_two))
        assert breach == (j < cw.score_two)
    assert cw.reached_two[cb.STEPS - 1] == wt.BASE and cw.reached_one[cb.STEPS - 1] == wt.BASE
    assert not cw.breaks_two[cw.reached_exact_two]
    # higher steps only remove admissions: the attacker's worst harm never rises with the step
    assert np.all(np.diff(cw.attacker_two[:-1], axis=0) <= 1e-12)


def test_readings_and_route_two():
    ws_ = [cb.reduce_window(i, placement_counts(w.truth), w.bank, w.truth.rho, w.hot)
           for i, w in enumerate(_window(i) for i in range(3))]
    r = cb.readings(ws_, step_two=cb.STEPS - 1, step_one=cb.STEPS - 1)
    assert r["menu_breach_windows"] == 0 and r["reached_breach_windows"] == 0 and r["baseline_only_windows"] == 3
    assert r["attacker_inside_budget_windows"] == 3
    ks = cb.kind_steps_from(ws_)
    assert set(ks) == {"quiet", "crowded"}
    r2 = cb.readings(ws_, step_two=0, kind_steps=ks)
    assert r2["windows"] == 3


def test_best_safe_respects_truth():
    w = _window(1, K=0)
    c = placement_counts(w.truth)
    want = np.full(wt.J, wt.OFF)
    ok = np.zeros(wt.C, bool)
    ok[wt.BASE] = True
    assert cb.best_safe(want, ok, wt.ASLEEP, c.G, c.L) == (0, 0, 0)


def test_class_steps_and_readings_on_toy_windows():
    import gate as gt
    use = np.full(wt.J, 0.2)
    use[3] = 0.6
    busy = gt.busy_sleep_mask(use)
    y_busy = int(wt.set_level(wt.BASE, 3, wt.OFF))
    y_light = int(wt.set_level(wt.BASE, 4, wt.OFF))
    assert busy[y_busy] and not busy[y_light] and not busy[wt.BASE]
    m = gt.ClassMargin(9.0, 1.0, use)
    assert m(y_busy) == 9.0 and m(y_light) == 1.0
    scores = [cb.ClassWindow(need=np.zeros(wt.C, np.float32), busy=busy, score_busy=sb, score_other=so,
                             ratio=np.zeros((wt.C, wt.NT), np.float32)) for sb, so in zip(range(40), [3] * 40)]
    jb, jo = cb.class_steps(scores)
    assert jo == 3 and jb == mg.chosen_step(list(range(40)), cf.DELTA / 2)


def test_rule_steps_refuse_busy_sleeps_and_set_the_other_step_at_delta():
    from types import SimpleNamespace
    cws = [SimpleNamespace(score_busy=49, score_other=s) for s in range(40)]
    jb, jo = cb.rule_steps(cws, 0.05)
    assert jb == len(cf.MARGIN_GRID)
    assert jo == mg.chosen_step(list(range(40)), 0.05)
