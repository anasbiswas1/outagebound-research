"""The scheduler-aware twin of amendment 7: the burst kernel against the reference world's code, the link tables'
draws, the channel library and the stored counts."""
import numpy as np
import pytest
import torch

import calibrate as cb
import config as cf
import gate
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


def _gains(rng, U):
    d = rng.uniform(40, 700, size=(U, wt.J))
    g = 10 ** (-(128.1 + 37.6 * np.log10(d / 1000) + rng.normal(0, 8, size=d.shape)) / 10)
    fade = rng.gamma(2.5, 1 / 2.5, size=(U, wt.J, wr.R))
    return (g[..., None] * fade / fade.mean(-1, keepdims=True)).astype(np.float32)


@pytest.mark.parametrize("fail_level", [0.0, 0.2])
def test_burst_serves_the_same_users_as_the_reference_code(fail_level):
    rng = np.random.default_rng(3)
    gain = torch.as_tensor(_gains(rng, 90))
    idx = np.r_[wt.BASE, rng.choice(wt.C, 9, replace=False)]
    link = ts.TableLink(*_tables(fail_level))
    link.reseed(11)
    a, ua = wr.simulate(gain, wt.LEVELS[idx], link, 1)[:2]
    link.reseed(11)
    b, ub = ts.burst(gain, wt.LEVELS[idx], link)
    assert torch.equal(a, b)
    assert torch.allclose(ua, ub)


def test_table_link_draws():
    grid, se, qr, fail = _tables(0.25)
    link = ts.TableLink(grid, se, qr, fail)
    link.reseed(4)
    n = 20000
    sinr = torch.full((n,), 10 ** (10 / 10))
    n_re = torch.full((n,), 4 * 576, dtype=torch.int32)
    bits = link.transmit(sinr, n_re).numpy()
    k = int(np.floor((10 - grid[0]) / 0.1 + 1e-9))
    vals = np.unique(bits)
    assert vals.size == 2 and vals[0] == 0.0 and np.isclose(vals[1], qr[k] * 4 * 576, rtol=1e-5)
    assert abs((bits == 0).mean() - 0.25) < 0.02
    dead = link.transmit(torch.full((10,), 10 ** (-10 / 10)), torch.full((10,), 576, dtype=torch.int32))
    assert float(dead.sum()) == 0.0


def test_channel_library_fit_and_draw():
    rng = np.random.default_rng(8)
    records = []
    for _ in range(3):
        pos, indoor, height = ts.draw_users(rng, np.full(wt.J, 60), np.full(wt.J, 60))
        d = ts.link_distance(pos, height)
        loss = 15 + 40.0 * np.log10(d) + 18.0 * indoor[:, None] - 0.5 * height[:, None] + rng.normal(0, 3, d.shape)
        fade = rng.gamma(2.5, 1 / 2.5, size=d.shape + (wr.R,))
        fade /= fade.mean(-1, keepdims=True)
        drop = type("D", (), {"pos": pos, "height": height, "indoor": indoor})()
        records.append(ts.measured_links(drop, (10 ** (-loss / 10))[..., None] * fade))
    lib = ts.ChannelLibrary.fit(records)
    assert abs(lib.coef[0] - 40.0) < 1.0 and abs(lib.coef[1] - 18.0) < 1.0 and abs(lib.coef[2] + 0.5) < 0.1
    pos, indoor, height = ts.draw_users(rng, np.full(wt.J, 30), np.full(wt.J, 30))
    G = lib.draw(rng, ts.link_distance(pos, height), indoor, height)
    assert G.shape == (pos.shape[0], wt.J, wr.R) and np.all(G > 0)
    assert abs(float(np.mean(G / G.mean(-1, keepdims=True))) - 1.0) < 1e-3
    s = lib.summary()
    assert s["links"] == sum(r["d"].size for r in records)


def test_compact_counts_round_trip_gives_the_same_reduction():
    w = wt.draw_window(np.random.SeedSequence(5), K=4)
    cns = [placement_counts(p) for p in w.bank]
    z = ts.compact(cns, [p.rho for p in w.bank])
    back = ts.expand(z)
    s1, s2 = gate.BankStats.from_counts(cns), gate.BankStats.from_counts(back)
    for f in ("mL", "sL", "mE", "sE", "mO", "sO", "mD", "mX1", "Nt_hat"):
        assert np.allclose(getattr(s1, f), getattr(s2, f)), f
    truth = placement_counts(w.truth)
    a = cb.reduce_window(0, truth, w.bank, w.truth.rho, w.hot)
    b = cb.reduce_window(0, truth, None, w.truth.rho, w.hot, counts=back)
    assert a.score_two == b.score_two and a.score_one == b.score_one
    assert np.array_equal(a.reached_two, b.reached_two) and np.array_equal(a.reached_one, b.reached_one)
    assert np.allclose(a.attacker_two, b.attacker_two)


def test_phone_reports_and_report_gains():
    rng = np.random.default_rng(12)
    loss = rng.uniform(80, 140, size=(50, wt.J))
    rep = ts.phone_reports(loss, rng)
    assert rep.dtype == np.int16 and rep.shape == loss.shape
    assert abs(float(np.mean(rep - loss))) < 0.4 and 1.6 < float(np.std(rep - loss)) < 2.4
    records = []
    for _ in range(2):
        pos, indoor, height = ts.draw_users(rng, np.full(wt.J, 40), np.full(wt.J, 40))
        d = ts.link_distance(pos, height)
        l = 15 + 40.0 * np.log10(d) + 18.0 * indoor[:, None] + rng.normal(0, 3, d.shape)
        fade = rng.gamma(2.5, 1 / 2.5, size=d.shape + (wr.R,))
        fade /= fade.mean(-1, keepdims=True)
        drop = type("D", (), {"pos": pos, "height": height, "indoor": indoor})()
        records.append(ts.measured_links(drop, (10 ** (-l / 10))[..., None] * fade))
    lib = ts.ChannelLibrary.fit(records)
    G = ts.report_gains(rng, rep, lib)
    assert G.shape == (50, wt.J, wr.R)
    got = -10 * np.log10(G.mean(-1))
    assert np.all(np.abs(got - rep) <= 0.5 + 1e-3)


def test_link_offset_reads_the_tables_better():
    z = _tables(0.0)
    a = ts.TableLink(*z)
    import tempfile, os
    f = os.path.join(tempfile.mkdtemp(), "t.npz")
    np.savez(f, grid_db=z[0], se=z[1], qr=z[2], fail=z[3])
    b = ts.TableLink.from_file(f, offset_db=1.0)
    s = torch.tensor([10 ** (5.0 / 10)])
    assert float(b.bits_per_re(s)) >= float(a.bits_per_re(s))
    assert float(b.bits_per_re(s)) == float(a.bits_per_re(torch.tensor([10 ** (6.0 / 10)])))


def test_burst_many_equals_burst_placement_by_placement_without_block_errors():
    """Amendment 11: with block errors of zero the batched burst gives exactly the per-placement burst."""
    rng = np.random.default_rng(21)
    Gs = [_gains(rng, 70) for _ in range(3)]
    idx = np.r_[wt.BASE, rng.choice(wt.C, 23, replace=False)]
    link = ts.TableLink(*_tables(0.0))
    sm, um = ts.burst_many(torch.as_tensor(np.stack(Gs)), wt.LEVELS[idx], link)
    for k, G in enumerate(Gs):
        s1, u1 = ts.burst(torch.as_tensor(G), wt.LEVELS[idx], link)
        assert torch.equal(sm[k], s1)
        assert torch.allclose(um[k], u1)
    # chunking over placements gives the same answer
    sc, uc = ts.burst_many(torch.as_tensor(np.stack(Gs)), wt.LEVELS[idx], link, max_elems=1)
    assert torch.equal(sc, sm) and torch.allclose(uc, um)


def test_burst_many_with_block_errors_matches_burst_in_distribution():
    rng = np.random.default_rng(22)
    G = _gains(rng, 80)
    idx = np.r_[wt.BASE, rng.choice(wt.C, 15, replace=False)]
    link = ts.TableLink(*_tables(0.2))
    reps = 12
    link.reseed(5)
    many = ts.burst_many(torch.as_tensor(np.stack([G] * reps)), wt.LEVELS[idx], link)[0].float().mean(0)
    one = []
    for r in range(reps):
        link.reseed(100 + r)
        one.append(ts.burst(torch.as_tensor(G), wt.LEVELS[idx], link)[0].float())
    one = torch.stack(one).mean(0)
    # served share per setting agrees within sampling noise (12 runs of 80 users)
    assert float((many.mean(1) - one.mean(1)).abs().max()) < 0.06


def test_placements_many_matches_placement_without_block_errors():
    rng = np.random.default_rng(23)
    Gs = [_gains(rng, 66) for _ in range(2)]
    link = ts.TableLink(*_tables(0.0))
    many = ts.placements_many(Gs, link, 7, "cpu")
    for k, G in enumerate(Gs):
        one = ts.placement(G, link, 7, "cpu")
        assert np.array_equal(many[k].bits, one.bits)
        assert np.array_equal(many[k].home, one.home)
        assert np.allclose(many[k].rho, one.rho)


def test_level_noise_changes_levels_only_when_asked():
    rng = np.random.default_rng(12)
    pos, indoor, height = ts.draw_users(rng, np.full(wt.J, 20), np.full(wt.J, 20))
    d = ts.link_distance(pos, height)
    loss = 30 + 35 * np.log10(d)
    rep = ts.phone_reports(loss, np.random.default_rng(1))
    lib = ts.ChannelLibrary.fit([ts.measured_links(type("D", (), {"pos": pos, "height": height, "indoor": indoor})(),
                                                   (10 ** (-loss / 10))[..., None] * np.ones((1, 1, wr.R)))])
    a = ts.report_gains(np.random.default_rng(3), rep, lib)
    b = ts.report_gains(np.random.default_rng(3), rep, lib, level_sigma=0.0)
    assert np.array_equal(a, b)
    c = ts.report_gains(np.random.default_rng(3), rep, lib, level_sigma=2.0)
    lv = lambda g: -10 * np.log10(g.mean(-1))
    diff = lv(c) - lv(a)
    assert 1.0 < float(np.std(diff)) < 3.5


def test_burst_many_scatter_selection_equals_masked():
    """Notebook 05: the scatter selection picks the same user on every group as the masked one, with and without
    block errors (the decoding draws are the same stream), so the two give identical bursts."""
    rng = np.random.default_rng(24)
    Gs = [_gains(rng, 90) for _ in range(3)]
    idx = np.r_[wt.BASE, rng.choice(wt.C, 31, replace=False)]
    for fail in (0.0, 0.2):
        link = ts.TableLink(*_tables(fail))
        link.reseed(3)
        a = ts.burst_many(torch.as_tensor(np.stack(Gs)), wt.LEVELS[idx], link, select="masked")
        link.reseed(3)
        b = ts.burst_many(torch.as_tensor(np.stack(Gs)), wt.LEVELS[idx], link, select="scatter")
        assert torch.equal(a[0], b[0]) and torch.allclose(a[1], b[1])
