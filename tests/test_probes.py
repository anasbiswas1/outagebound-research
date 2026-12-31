"""Amendment 4: restore probes."""
import numpy as np

import calibrate as cb
import config as cf
import probes as pr
import world_twin as wt
from attribution import placement_counts
from gate import BankStats
from policy import honest_requests


def _window(i=1, K=4):
    return wt.draw_window(wt.window_seeds("pilot_development", 60)[i], K=K)


def test_single_counts_match_the_kernel():
    w = _window(2, K=0)
    c = placement_counts(w.truth)
    S = wt.unpack(w.truth.bits, w.truth.N)
    for y in range(0, wt.C, 7):
        for t in pr.changed_tenants(y):
            L, E, O = pr.single_counts(S, w.truth.home, y, t)
            assert L == c.L[y] and E == c.E[y, wt.SINGLE[t]]
            assert O <= c.LH[y, t]


def test_no_zone_means_the_plain_gate():
    w = _window(1)
    stats = BankStats.from_bank(w.bank)
    need = pr.needs(stats)
    S = wt.unpack(w.truth.bits, w.truth.N)
    c = placement_counts(w.truth)
    req = honest_requests(w.truth.rho)
    allow = {k: 0.0 for k in pr.LINES}
    for m in (0.0, 3.0, 8.0):
        x, probes = pr.run_with_probes(stats, need, S, w.truth.home, req, m, allow, c.L)
        if m == 0.0:
            assert probes == []
            assert x == cb.run_by_need(need, req, m)
        for t, y, kept, expo in probes:
            assert expo >= 0
            if kept:
                L, E, O = pr.single_counts(S, w.truth.home, y, t)
                assert L <= cf.CAP_SHARE * stats.N + 1e-9 and E <= wt.SHARE[t] * stats.N + 1e-9


def test_zone_and_allowances():
    need = np.array([np.inf] + [-1.0, 0.0, 2.0, 5.0] + [np.inf] * (wt.C - 5))
    z = pr.in_zone(need, 3.0)
    assert not z[wt.BASE]
    assert list(np.flatnonzero(z[:5])) == [2, 3]
    a = pr.allowances(np.array([[-3.0, 1.0, 0.0]] * 20))
    assert a == {"L": 0.0, "E": 1.0, "O": 0.0}


def test_reduce_window_with_exact_probes():
    w = _window(3)
    c = placement_counts(w.truth)
    S = wt.unpack(w.truth.bits, w.truth.N)
    r = pr.reduce_window(0, c, S, S, w.truth.home, w.bank, w.truth.rho, w.hot, 5.0, {k: 0.0 for k in pr.LINES})
    assert r["menu_breach_direct"] <= r["menu_breach"]
    out = pr.readings([r])
    assert out["windows"] == 1 and out["probes"] == len(r["probes"])
    assert set(pr.holds(out, cb.marks(1))) >= {"menu", "reached", "sleep", "shed", "honest_harm", "attacker", "all"}


def test_reduce_window_from_stored_counts_matches_the_bank():
    import twin_sched as ts
    w = _window(3)
    c = placement_counts(w.truth)
    S = wt.unpack(w.truth.bits, w.truth.N)
    allow = {"L": 2.0, "E": 1.0, "O": 1.0}
    a = pr.reduce_window(0, c, S, S, w.truth.home, w.bank, w.truth.rho, w.hot, 3.0, allow)
    cns = ts.expand(ts.compact([placement_counts(p) for p in w.bank], [p.rho for p in w.bank]))
    b = pr.reduce_window(0, c, S, S, w.truth.home, None, w.truth.rho, w.hot, 3.0, allow, counts=cns)
    for key in ("reached", "reached_breaks", "asleep", "gained", "menu_breach", "menu_breach_direct", "zone_settings"):
        assert a[key] == b[key], key
    assert np.allclose(a["attacker_worst"], b["attacker_worst"]) and a["probes"] == b["probes"]
