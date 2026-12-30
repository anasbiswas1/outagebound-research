"""The reference world on a small drop (CPU), the load profile's fallback, and the twin's adjustable parameters."""
import numpy as np
import pytest

torch = pytest.importorskip("torch")
pytest.importorskip("sionna")

import config as cf          # noqa: E402
import load                  # noqa: E402
import world_ref as wr       # noqa: E402
import world_twin as wt      # noqa: E402
from attribution import placement_counts  # noqa: E402

DEV = "cpu"


@pytest.fixture(scope="module")
def small():
    rng = np.random.default_rng(3)
    drop = wr.place_users(rng, np.full(7, 4), np.full(7, 4))
    gain = wr.channel_gains(drop, 5, DEV)
    return drop, gain


@pytest.fixture(scope="module")
def link():
    return wr.LinkLayer(DEV)


def test_resource_grid():
    assert sum(len(g) for g in wr.RBG_PRBS) == cf.REF["n_prb"] and wr.R == 13
    assert wr.RBG_RE[0] == 4 * 12 * cf.REF["data_symbols"] and wr.RBG_RE[-1] == 3 * 12 * cf.REF["data_symbols"]
    assert wr.BUFFER_BITS == cf.SERVICE_FLOOR_BPS * cf.REF["slots"] * cf.REF["slot_s"]


def test_drop_matches_telemetry_and_wraparound_is_nearest(small):
    drop, _ = small
    assert np.array_equal(np.bincount(drop.cell, minlength=7), np.full(7, 8))
    assert np.all(drop.height >= cf.REF["ut_height"]) and np.all(drop.height[~drop.indoor] == cf.REF["ut_height"])
    vb = wr.virtual_bs(drop.pos)
    img = wt.CELLS[:, None, :] + wt.IMAGES[None, :, :]
    for c in range(7):
        d_virt = np.hypot(*(drop.pos - vb[c]).T)
        d_all = np.sqrt(((drop.pos[:, None, :] - img[c][None]) ** 2).sum(-1)).min(1)
        assert np.allclose(d_virt, d_all)


def test_gains_are_finite_and_own_area_mostly_strongest(small):
    drop, gain = small
    g = gain.numpy()
    assert g.shape == (56, 7, wr.R) and np.all(np.isfinite(g)) and np.all(g > 0)
    assert np.mean(g.mean(-1).argmax(1) == drop.cell) > 0.4


def test_link_layer_rate_rises_with_sinr(link):
    se = [float(link.bits_per_re(torch.tensor(10 ** (x / 10)))) for x in (-12, 0, 10, 20)]
    assert se[0] == 0.0 and se[1] < se[2] < se[3]


def test_burst_basic_properties(small, link):
    drop, gain = small
    levels = wt.LEVELS[[wt.BASE, wt.setting_of([2] * 7), wt.set_level(wt.BASE, 3, wt.OFF)]]
    served, use, serv, _ = wr.simulate(gain, levels, link, 1)
    assert served.shape == (3, 56) and use.shape == (3, 7)
    assert served[0].float().mean() > 0.9                    # a light load is served at baseline
    assert not served[1].any() and (serv[1] < 0).all()       # every cell asleep: nobody is served
    assert float(use.max()) <= 1.0 and float(use[1].max()) == 0.0
    assert (serv[2] != 3).all()                               # nobody attaches to a sleeping cell


def test_neighbour_check_holds(small):
    _, gain = small
    r = wr.neighbour_check(gain)
    assert r["pairs"] > 0 and r["users_compared"] > 0 and r["violations"] == 0


def test_window_round_trip(tmp_path, link):
    seeds = wr.window_seeds("development_7", 1)[0]
    n_in, n_out, load_, hot = wr.telemetry(seeds[0])
    assert n_in.shape == (7,) and n_out.shape == (7,)
    w = wr.RefWindow(n_in=np.full(7, 2), n_out=np.full(7, 2), load=1.0, hot=-1,
                     bits=np.zeros((wt.C, 1), np.uint64), home=np.zeros(28, np.int64), use=np.zeros(7), seconds=0.0)
    wr.save_window(tmp_path / "w.npz", w)
    w2 = wr.load_window(tmp_path / "w.npz")
    assert w2.N == 28 and placement_counts(wr.as_placement(w2)).L.sum() == 0


def test_synthetic_profile_and_crowd_events():
    rel = load.synthetic_profile(1)
    assert rel.shape == (7 * 96, 7) and np.allclose(np.median(rel, axis=0), 1.0)
    assert len(load.crowd_events(rel)) > 0


def test_twin_parameters_default_to_the_pilot():
    assert wt.PARAMS == {"pl_offset_db": 0.0, "se_factor": 0.6}
    keep = dict(wt.PARAMS)
    wt.set_params(pl_offset_db=5.0)
    assert wt.PARAMS["pl_offset_db"] == 5.0
    wt.set_params(**keep)
    with pytest.raises(KeyError):
        wt.set_params(gain=1.0)


def test_short_test_burst(small, link):
    """Amendment 4: the default burst is unchanged when its length is passed explicitly, and a probe (the same burst
    with its own random draws) serves users at a similar rate."""
    drop, gain = small
    lv = wt.LEVELS[[wt.BASE, wt.set_level(wt.BASE, 2, cf.OFF)]]
    a, _, _, _ = wr.simulate(gain, lv, link, 11)
    b, _, _, _ = wr.simulate(gain, lv, link, 11, slots=cf.REF["slots"], buffer_bits=wr.BUFFER_BITS)
    assert torch.equal(a, b)
    c, _, _, _ = wr.simulate(gain, lv, link, 11 + wr.PROBE_SEED_OFFSET)     # a probe: same burst, its own draws
    assert c.shape == a.shape
    assert abs(float(c.float().mean()) - float(a.float().mean())) < 0.25
