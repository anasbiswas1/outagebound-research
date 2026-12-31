"""The time study of notebook 04 (amendment 14): the day's load, the lazy bank against the full bank, the setting
during a move, and the window step of each arm with its balance, attacker and online margin."""
import numpy as np
import pytest
import torch

import config as cf
import gate as gt
import ledger as lg
import margin as mg
import timeline as tl
import twin_sched as ts
import world_ref as wr
import world_twin as wt
from attribution import placement_counts


def _tables(fail_level=0.0):
    grid = np.round(np.arange(-15.0, 40.01, 0.1), 1)
    qr = np.clip(0.5 + 0.18 * (grid + 5), 0.5, 5.5)
    se = np.where(grid > -6, qr * (1 - 0.1), 0.0)
    fail = np.full((3, grid.size), fail_level)
    fail[:, grid < -6] = 1.0
    return grid, se, qr, fail


def _gains(rng, U, d_hi=700):
    d = rng.uniform(40, d_hi, size=(U, wt.J))
    g = 10 ** (-(128.1 + 37.6 * np.log10(d / 1000) + rng.normal(0, 8, size=d.shape)) / 10)
    fade = rng.gamma(2.5, 1 / 2.5, size=(U, wt.J, wr.R))
    return (g[..., None] * fade / fade.mean(-1, keepdims=True)).astype(np.float32)


def test_day_counts_follow_the_profile_inside_the_calibration_range():
    rng = np.random.default_rng(0)
    t = np.arange(7 * tl.WPD)
    rel = (0.4 + np.exp(-((t % tl.WPD) / 4.0 - 13) ** 2 / 8))[:, None] * np.ones((1, wt.J))
    rel[5, 0] *= 4.0
    events = [(5, 0), (9, 4)]
    out = tl.day_counts(rel, events, 0, rng)
    assert len(out) == tl.WPD
    loads = np.array([o[2] for o in out])
    assert loads.min() >= cf.LOAD_LO and loads.max() <= cf.LOAD_HI
    assert loads[13 * 4] > loads[3 * 4]                  # busier at 13:00 than at 03:00
    assert out[5][3] == 0 and out[9][3] == -1            # a crowd only on the large tenant's cells
    assert all(o[0].shape == (wt.J,) and np.all(o[0] >= 0) and np.all(o[1] >= 0) for o in out)


def test_lazy_bank_equals_the_full_bank_without_block_errors():
    rng = np.random.default_rng(31)
    Gs = [_gains(rng, 60) for _ in range(3)]
    link = ts.TableLink(*_tables(0.0))
    full = [placement_counts(p) for p in ts.placements_many(Gs, link, 1, "cpu")]
    lazy = tl.LazyBank.from_gains(Gs, link, "cpu")
    ys = [int(v) for v in rng.choice(wt.C, 6, replace=False)]
    for y in ys:
        lazy.ensure([y])
    for y in ys:
        for f in tl.LazyBank.family(y):
            assert lazy.done[f]
        for k in range(3):
            for name in ("L", "E", "O", "D", "EX"):
                assert np.array_equal(getattr(lazy.counts[k], name)[y], getattr(full[k], name)[y]), (name, y)
    assert lazy.settings_run < wt.C


def test_move_setting_takes_the_lower_level_of_each_cell():
    a = np.array([wt.ON] * wt.J); a[0] = wt.SHED; a[3] = wt.OFF
    b = np.array([wt.ON] * wt.J); b[0] = cf.SHED_LIGHT; b[4] = wt.OFF
    x = tl.move_setting(wt.setting_of(a), wt.setting_of(b))
    lv = wt.LEVELS[x]
    assert lv[0] == wt.SHED and lv[3] == wt.OFF and lv[4] == wt.OFF and lv[2] == wt.ON
    assert tl.move_setting(wt.BASE, wt.BASE) == wt.BASE


def _world(seed=41, U=70):
    rng = np.random.default_rng(seed)
    Gs = [_gains(rng, U, d_hi=900) for _ in range(4)]
    link = ts.TableLink(*_tables(0.0))
    truth = placement_counts(ts.placements_many(Gs[:1], link, 3, "cpu")[0])
    return Gs, link, truth


@pytest.mark.parametrize("kind", ["honest", "E5", "E3"])
def test_arm_steps_keep_the_charged_loss_inside_the_bound(kind):
    Gs, link, truth = _world()
    n_ref = float(truth.N)
    refill, cap = 0.25, 2.0
    arm = tl.Arm("a", step=4, balances=lg.Balances.from_budgets(n_ref, refill, cap),
                 attacker=-1 if kind == "honest" else wt.NT - 1, kind=kind)
    debits = []
    use = np.full(wt.J, 0.2)                              # every honest cell wants to sleep
    for w in range(6):
        bank = tl.LazyBank.from_gains(Gs, link, "cpu", seed=w)
        rec = tl.step_arm(arm, bank, truth, use, 0, w)
        debits.append(rec["charged"])
        assert bank.settings_run < wt.C
    d = np.array(debits)
    for t in range(wt.NT):
        assert lg.bound_17_holds(d[:, t], arm.balances.cap[t], arm.balances.rate[t])
    assert np.all(arm.balances.value >= -1e-9)


def test_group_balances_and_online_margin():
    Gs, link, truth = _world(seed=42)
    n_ref = float(truth.N)
    arm = tl.Arm("g", margin="online", balances=tl.GroupBalances(n_ref, 0.25, 2.0), online=mg.OnlineMargin())
    use = np.full(wt.J, 0.2)
    ms = []
    for w in range(5):
        bank = tl.LazyBank.from_gains(Gs, link, "cpu", seed=w)
        rec = tl.step_arm(arm, bank, truth, use, 0, w)
        ms.append(rec["margin"])
        assert np.all(arm.balances.value >= -1e-9)
    # the online margin moves by eta * (e - delta) each window
    for a, b, r in zip(ms[:-1], ms[1:], arm.records[:-1]):
        assert b == pytest.approx(max(0.0, a + cf.ONLINE_ETA * (float(r["broke"]) - cf.DELTA)))


def test_loose_arm_never_refuses_for_a_balance():
    Gs, link, truth = _world(seed=43)
    arm = tl.Arm("loose", step=0, balances=tl.Loose())
    use = np.full(wt.J, 0.2)
    bank = tl.LazyBank.from_gains(Gs, link, "cpu", seed=0)
    tl.step_arm(arm, bank, truth, use, 0, 0)
    assert all(r for r in arm.records)


def test_per_day_and_day_bound():
    recs = [{"day": d, "charged": np.ones(wt.NT), "true_receipt": 2 * np.ones(wt.NT), "honest_evicted": False,
             "honest_evicted_balance": False,
             "broke": d == 1, "move_loss_fifteenth": 0.5, "asleep": 1} for d in (0, 0, 1)]
    days = tl.per_day(recs)
    assert [d["windows"] for d in days] == [2, 1]
    assert np.allclose(days[0]["charged"], 2.0) and np.allclose(days[0]["true"], 4.0) and days[1]["broke"] == 1
    b = tl.day_bound(0.25, 2.0, 1000.0)
    assert np.allclose(b, (2.0 + 0.25 * tl.WPD) * wt.SHARE * 1000.0)


class _FakeGate:
    def __init__(self, mE, mL, allowed):
        self.stats = type("S", (), {"mE": mE, "mL": mL})()
        self.allowed = set(allowed)

    def _sync(self, ys):
        pass

    def verdict(self, y):
        return gt.Verdict(int(y) in self.allowed)


@pytest.mark.parametrize("kind", ["E5", "E3"])
def test_attacker_takes_the_admitted_change_with_the_highest_score(kind):
    a = 0
    x = int(wt.BASE)
    cands = tl.own_candidates(x, a)
    mE = np.zeros((wt.C, wt.NG))
    mL = np.zeros(wt.C)
    ys = [y for c, lev, y in cands if c == 0 and lev != wt.ON]
    allowed = {x, ys[0], ys[1]}
    h = 3
    pair = int(np.flatnonzero(wt.MASKS == ((1 << a) | (1 << h)))[0])
    if kind == "E5":
        mE[ys[0], wt.SINGLE[a]] = 1.0
        mE[ys[1], wt.SINGLE[a]] = 2.0
        mE[ys[2], wt.SINGLE[a]] = 9.0                     # not admitted
    else:
        mE[ys[0], pair] = 5.0                             # cut together with tenant 3, charged to neither alone
        mE[ys[1], pair] = 1.0
    st = gt.Standing()
    x2, dec = tl.attacker_turn(_FakeGate(mE, mL, allowed), x, a, kind, st)
    want = ys[1] if kind == "E5" else ys[0]
    assert dec and dec[0].setting == want
    assert st.levels[0] == wt.LEVELS[want, 0] and st.lease[0] == cf.LEASE_MAX


def test_bound_17_excess_agrees_with_the_direct_check():
    rng = np.random.default_rng(5)
    for _ in range(200):
        d = rng.exponential(1.0, size=int(rng.integers(1, 40))) * (rng.random() < 0.7)
        cap, rate = float(rng.uniform(0, 5)), float(rng.uniform(0, 2))
        assert (tl.bound_17_excess(d, cap, rate) <= 1e-9) == lg.bound_17_holds(d, cap, rate)


def test_prefetch_changes_no_decision_without_block_errors():
    Gs, link, truth = _world(seed=45)
    use = np.full(wt.J, 0.2)
    out = []
    for pre in (False, True):
        arms = [tl.Arm("a", step=4, balances=lg.Balances.from_budgets(float(truth.N), 0.25, 2.0)),
                tl.Arm("b", step=0, balances=tl.Loose(), attacker=0, kind="E5")]
        for w in range(3):
            bank = tl.LazyBank.from_gains(Gs, link, "cpu", seed=w)
            if pre:
                tl.prefetch(bank, arms, use)
            for arm in arms:
                tl.step_arm(arm, bank, truth, use, 0, w)
        out.append([(r["setting"], tuple(np.round(r["debit"], 9))) for a in arms for r in a.records])
    assert out[0] == out[1]


@pytest.mark.parametrize("kind", ["E5", "E3"])
def test_busy_step_at_the_end_of_the_grid_refuses_every_busy_sleep(kind):
    Gs, link, truth = _world(seed=44)
    use = np.array([0.6, 0.5, 0.2, 0.2, 0.2, 0.2, 0.2])  # the large tenant's cells are busy
    arm = tl.Arm("c", step=4, step_busy=len(cf.MARGIN_GRID), balances=tl.Loose(), attacker=0, kind=kind)
    for w in range(2):
        bank = tl.LazyBank.from_gains(Gs, link, "cpu", seed=w)
        rec = tl.step_arm(arm, bank, truth, use, 0, w)
        assert not rec["busy_sleep"]
        assert rec["margin_busy"] == float("inf")
