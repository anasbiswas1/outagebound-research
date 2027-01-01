"""Notebook 05 (amendment 15): counts over nearby groups against the 7-cell kernel, the group lists, the phones'
reports at scale, and one window of the gate on a stand-in model."""
import numpy as np
import pytest

import config as cf
import scale as sc
import world_twin as wt
from attribution import count_tables


def _served_table(rng, U):
    """A served table for all 7-cell settings: a user is served under a setting when its serving cell is on and
    its rescue rule holds; drawn at random but fixed per setting."""
    s = rng.random((wt.C, U)) < 0.85
    s[wt.BASE] = rng.random(U) < 0.97
    return s


def _bits(s):
    W = (s.shape[1] + 63) // 64
    out = np.zeros((s.shape[0], W), np.uint64)
    for x in range(s.shape[0]):
        b = np.packbits(s[x], bitorder="little")
        b = np.concatenate([b, np.zeros(W * 8 - b.size, np.uint8)])
        out[x] = b.view("<u8")
    return out


@pytest.mark.parametrize("seed", [1, 2, 3])
def test_counts_match_the_kernel_at_seven_cells(seed):
    rng = np.random.default_rng(seed)
    U = 300
    s = _served_table(rng, U)
    home = rng.integers(0, wt.NT, U)
    k = count_tables(_bits(s), wt.BASE, wt.RESTORE, home, wt.SHARE, wt.NT)
    n = sc.net(7)
    assert np.array_equal(n.lay.owner, wt.OWNER)
    served_of = lambda lv: s[wt.setting_of(np.asarray(lv))][None]
    checked = 0
    for x in rng.permutation(wt.C)[:120]:
        lv = wt.LEVELS[x]
        T = sc.changed_tenants(n, lv)
        if not 1 <= len(T) <= 3:
            continue
        groups = sc.near_groups(n, lv, rings=None)
        c = sc.counts(served_of, sc.baseline(n), lv, groups, n, home)
        assert c.L[0] == k.L[x] and c.G[0] == k.G[x]
        for j, g in enumerate(groups):
            mask = sum(1 << t for t in g)
            assert c.E[0, j] == k.E[x, mask - 1], (x, g)
        assert np.array_equal(c.O[0], k.O[x])
        checked += 1
    assert checked >= 20


def test_near_groups_are_closed_under_parts_and_respect_rings():
    n = sc.net(19)
    rng = np.random.default_rng(4)
    for _ in range(20):
        lv = sc.baseline(n)
        cells = rng.choice(n.J, 7, replace=False)
        lv[cells] = cf.OFF
        g1 = sc.near_groups(n, lv, rings=1)
        gall = sc.near_groups(n, lv, rings=None)
        s1 = set(g1)
        assert s1 <= set(gall)
        for g in g1:
            for k in range(1, len(g)):
                for q in __import__("itertools").combinations(g, k):
                    assert q in s1
        assert all(len(g) <= sc.GROUP_MAX for g in gall)


def test_phone_reports_keep_the_strongest_cells():
    rng = np.random.default_rng(5)
    loss = rng.uniform(80, 150, size=(50, 19))
    rep = sc.phone_reports(loss, np.random.default_rng(6), sigma=0.0)
    assert np.all(np.sum(~np.isnan(rep), 1) == sc.N_REPORT)
    for u in range(50):
        kept = np.flatnonzero(~np.isnan(rep[u]))
        assert set(kept) == set(np.argsort(loss[u])[:sc.N_REPORT])
        assert np.allclose(rep[u, kept], np.round(loss[u, kept]))


def _toy_runner(power, cap_users, P=3, seed=0):
    """served[p, s, u]: a user is served when the strongest cell that is on has room for it (the first cap_users
    users of each cell by user index) and that cell is within reach; placements differ by a small random tweak."""
    rng = np.random.default_rng(seed)
    pw = [power * rng.uniform(0.9, 1.1, power.shape) for _ in range(P)]

    def run(block, call):
        out = np.zeros((P, block.shape[0], power.shape[0]), bool)
        for p in range(P):
            for i, lv in enumerate(block):
                on = lv != cf.OFF
                bias = np.where(lv == cf.SHED, 0.5, 1.0)
                sc_ = np.where(on[None], pw[p] * bias[None], -1.0)
                serv = sc_.argmax(1)
                ok = sc_.max(1) > 1e-3
                for c in range(lv.shape[0]):
                    us = np.flatnonzero(ok & (serv == c))
                    out[p, i, us[:cap_users]] = True
        return out
    return run


def test_one_window_on_a_stand_in_model():
    n = sc.net(19)
    rng = np.random.default_rng(7)
    U = 19 * 30
    cell = np.repeat(np.arange(19), 30)
    d = n.ring[cell]                                                     # [U, J] rings from the user's cell
    power = 10 ** (-(d * 2.0 + rng.uniform(0, 0.3, (U, 19))))
    run = _toy_runner(power, cap_users=40)
    bank = sc.LazyServed(run, P=3, U=U, batch=16)
    home = n.lay.owner[cell]
    use = rng.uniform(0.1, 0.95, 19)
    gate = sc.ScaleGate(n, bank, home, use, margin=0.5, margin_busy=np.inf)
    out = sc.run_window(gate, n, attackers=(0, 3, 7))
    x = out["setting"]
    assert gate.verdict(x)[0]
    assert not sc.busy_sleep(x, use)
    assert len(out["decisions"]) > 0 and all(dd.seconds >= 0 for dd in out["decisions"])
    # without prefetch the same decisions are reached
    bank2 = sc.LazyServed(run, P=3, U=U, batch=16)
    gate2 = sc.ScaleGate(n, bank2, home, use, margin=0.5, margin_busy=np.inf)
    out2 = sc.run_window(gate2, n, attackers=(0, 3, 7), do_prefetch=False)
    assert np.array_equal(out2["setting"], x)
