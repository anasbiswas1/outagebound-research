"""The gate: P1 (same inputs, same decision), P6 (always a way back), the request limit, counter-offers, leases,
eviction order, one bank per window, and plan v1's review cases on order and moves."""
import numpy as np

import config as cf
import world_twin as wt
from gate import Gate, Request, Standing, decide, recheck, run_window
from helpers import small_stats, synthetic_stats
from ledger import Balances
from policy import counter_offer_retry, honest_requests, plain_retry

BIG = Balances(np.full(wt.NT, 1e9), np.full(wt.NT, 1e9))


def test_p1_verdict_depends_only_on_setting_bank_margin_balances():
    st = small_stats()
    g1, g2 = Gate(st, 1.0, BIG), Gate(st, 1.0, BIG)
    rng = np.random.default_rng(1)
    for y in rng.choice(wt.C, size=40, replace=False):
        a, b = g1.verdict(int(y)), g2.verdict(int(y))
        assert (a.ok, a.reason, a.group, round(a.over, 9)) == (b.ok, b.reason, b.group, round(b.over, 9))


def test_p1_request_order_given_does_not_matter():
    st = small_stats()
    reqs = [Request(5, 6, wt.OFF), Request(0, 0, wt.SHED), Request(2, 3, wt.OFF), Request(1, 2, wt.OFF)]
    out = []
    for order in (reqs, reqs[::-1]):
        r = run_window(st, 1.0, Balances(np.full(wt.NT, 1e9), np.full(wt.NT, 1e9)), Standing(), order)
        out.append((r.setting, tuple(np.round(r.receipt, 9))))
    assert out[0] == out[1]


def test_p6_baseline_always_passes():
    st = small_stats()
    zero = Balances(np.zeros(wt.NT), np.zeros(wt.NT))
    for margin in (0.0, 5.0, 1e6):
        assert Gate(st, margin, zero).verdict(wt.BASE).ok
    assert Gate(st, 0.0, zero, baseline_only=True).verdict(wt.BASE).ok


def test_p6_eviction_ends_within_the_number_of_changed_tenants():
    st = small_stats()
    rng = np.random.default_rng(3)
    zero = Balances(np.zeros(wt.NT), np.zeros(wt.NT))
    for _ in range(60):
        s = Standing()
        x = int(rng.integers(0, wt.C))
        s.levels[:] = wt.LEVELS[x]
        s.lease[s.levels != wt.ON] = 3
        n_changed = bin(int(wt.CHANGED[x])).count("1")
        for g in (Gate(st, 2.0, BIG), Gate(st, 50.0, zero), Gate(st, 0.0, BIG, baseline_only=True)):
            s2 = Standing()
            s2.levels[:], s2.lease[:] = s.levels, s.lease
            y, ev = recheck(g, s2)
            assert g.verdict(y).ok and len(ev) <= n_changed


def test_request_limit_and_plain_retry_use_the_same_bank():
    st = synthetic_stats(N=1000)
    y = wt.set_level(wt.BASE, 3, wt.OFF)
    st.mE[y, wt.SINGLE[2]] = 5.0                              # T2's sleep harms 5 users of others; budget 2
    g = Gate(st, 0.0, BIG)
    used = {}
    req = Request(2, 3, wt.OFF)
    d1 = decide(g, wt.BASE, req, used)
    d2 = decide(g, wt.BASE, req, used)
    d3 = decide(g, wt.BASE, req, used)
    assert (d1.admitted, d1.reason) == (False, "harm_to_others") and abs(d1.over - 3.0) < 1e-9
    assert (d2.reason, d2.over) == (d1.reason, d1.over)        # no fresh draw on a retry
    assert d3.reason == "request_limit"
    used2 = {}
    ok = decide(Gate(synthetic_stats(N=1000), 0.0, BIG), wt.BASE, req, used2)
    assert ok.admitted and decide(Gate(synthetic_stats(N=1000), 0.0, BIG), ok.setting, req, used2).reason == "request_limit"


def test_counter_offer_is_the_lower_level():
    st = synthetic_stats(N=1000)
    y_off = wt.set_level(wt.BASE, 0, wt.OFF)
    st.mE[y_off, wt.SINGLE[0]] = 25.0                         # sleep breaks T0's budget of 10; shedding does not
    d = decide(Gate(st, 0.0, BIG), wt.BASE, Request(0, 0, wt.OFF), {})
    assert not d.admitted and d.counter_offer == Request(0, 0, wt.SHED)
    r = run_window(st, 0.0, Balances(np.full(wt.NT, 1e9), np.full(wt.NT, 1e9)), Standing(), [Request(0, 0, wt.OFF)],
                   retry=counter_offer_retry)
    assert wt.LEVELS[r.setting, 0] == wt.SHED
    r2 = run_window(st, 0.0, Balances(np.full(wt.NT, 1e9), np.full(wt.NT, 1e9)), Standing(), [Request(0, 0, wt.OFF)],
                    retry=plain_retry)
    assert r2.setting == wt.BASE


def test_invalid_requests():
    g = Gate(synthetic_stats(), 0.0, BIG)
    assert decide(g, wt.BASE, Request(1, 0, wt.OFF), {}).reason == "invalid"          # not the owner
    assert decide(g, wt.BASE, Request(2, 3, wt.SHED), {}).reason == "invalid"         # level not on the menu
    assert decide(g, wt.BASE, Request(2, 3, wt.OFF, lease=cf.LEASE_MAX + 1), {}).reason == "invalid"


def test_lease_expires_and_does_not_change_the_check():
    st = synthetic_stats()
    s = Standing()
    b = Balances(np.full(wt.NT, 1e9), np.full(wt.NT, 1e9))
    r = run_window(st, 0.0, b, s, [Request(3, 4, wt.OFF, lease=2)])
    assert wt.LEVELS[r.setting, 4] == wt.OFF
    r = run_window(st, 0.0, b, s, [])
    assert wt.LEVELS[r.setting, 4] == wt.OFF                    # second window of the lease
    r = run_window(st, 0.0, b, s, [])
    assert r.setting == wt.BASE                                # expired


def test_eviction_order():
    st = synthetic_stats(N=1000, Nt=[400, 200, 100, 100, 100, 100])
    x = wt.set_level(wt.set_level(wt.BASE, 3, wt.OFF), 2, wt.OFF)     # T1 and T2 changed
    g = Gate(st, 0.0, BIG)
    st.mO[x, 2] = 50.0                                         # T2 far over its own limit of 5
    st.mE[x, wt.SINGLE[1]] = 6.0                               # T1 a little over its limit of 5
    assert g.eviction_choice(x) == 2
    st.mO[x, 2] = 0.0
    st.mE[x, wt.SINGLE[1]] = 0.0
    st.mE[x, (1 << 1 | 1 << 2) - 1] = 8.0                      # only the group {T1, T2} fails (limit 7)
    assert g.eviction_choice(x) == 2                           # the member with the smaller budget
    st.mE[x, (1 << 1 | 1 << 2) - 1] = 0.0
    st.mL[x] = 25.0                                            # only the cap fails (limit 20)
    st.mX1[x, 1], st.mX1[x, 2] = 10.0, 3.0
    assert g.eviction_choice(x) == 1                           # the restore that rescues most


def test_eviction_reverts_a_tenant_in_one_step():
    """Plan v1's review case 5: moves are not sent one command at a time; a tenant's change is undone at once."""
    s = Standing()
    s.levels[0], s.levels[1] = wt.SHED, wt.OFF
    s.lease[:2] = 4
    s.evict(0)
    assert s.setting() == wt.BASE


def test_budget_order_settles_a_clash():
    """Plan v1's review case on order: with two cells whose joint sleep hurts others, the larger budget goes first."""
    st = synthetic_stats(N=10000)
    both = wt.set_level(wt.set_level(wt.BASE, 2, wt.OFF), 3, wt.OFF)
    st.mE[both, wt.SINGLE[1]] = 300.0                          # restoring T1 alone rescues 300 users of others
    st.mE[both, wt.SINGLE[2]] = 300.0                          # restoring T2 alone does too
    reqs = [Request(2, 3, wt.OFF), Request(1, 2, wt.OFF)]
    r = run_window(st, 0.0, Balances(np.full(wt.NT, 1e9), np.full(wt.NT, 1e9)), Standing(), reqs)
    assert wt.LEVELS[r.setting, 2] == wt.OFF and wt.LEVELS[r.setting, 3] == wt.ON


def test_scripted_policy_requests_only_changes():
    use = np.array([0.95, 0.5, 0.2, 0.5, 0.5, 0.1, 0.5])
    reqs = honest_requests(use)
    assert {(q.tenant, q.cell, q.level) for q in reqs} == {(0, 0, wt.SHED), (1, 2, wt.OFF), (4, 5, wt.OFF)}
    cur = np.full(wt.J, wt.ON)
    cur[2] = wt.OFF
    assert (1, 2, wt.OFF) not in {(q.tenant, q.cell, q.level) for q in honest_requests(use, cur)}
