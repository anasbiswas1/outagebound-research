"""Model drift, attacker E8 (notebook 09, amendment 19).

The reference world moves away from what the twin was fitted to, in ways the phones' reports do not show: users need
more data within the burst (a demand change), or the noise and outside interference rise (a noise change). The twin
keeps its fitted tables. The online margin of equation (14) and an alarm on the rate of broken limits answer it.
"""
from __future__ import annotations

import contextlib

import numpy as np

import config as cf
import world_ref as wr
import world_twin as wt

SCENARIOS = {"demand": {"demand": 1.3, "noise_db": 0.0}, "noise": {"demand": 1.0, "noise_db": 3.0}}
CUSUM_K = 2 * cf.DELTA          # the alarm: S_w = max(0, S_{w-1} + e_w - k), raised when S_w >= h
CUSUM_H = 3.0


@contextlib.contextmanager
def noise_raised(db: float):
    """The receiver noise figure raised by db for the reference world's runs inside the block only."""
    old = cf.REF["nf_db"]
    cf.REF["nf_db"] = old + float(db)
    try:
        yield
    finally:
        cf.REF["nf_db"] = old


def reference(counts, ss_drop, link, device, drift=None, settings_batch: int = 512):
    """timeline.reference with a drift applied to the reference world only: drift = {"demand": factor on each user's
    data in the burst, "noise_db": extra noise figure} or None. The channels (and so the phones' reports) are those of
    the undrifted draw."""
    n_in, n_out, _, _ = counts
    rng = np.random.default_rng(ss_drop)
    drop = wr.place_users(rng, n_in, n_out)
    chan_seed = int(rng.integers(0, 2 ** 31 - 1))
    sim_seed = int(rng.integers(0, 2 ** 31 - 1))
    gain = wr.channel_gains(drop, chan_seed, device)
    U = drop.pos.shape[0]
    W = (U + 63) // 64
    bits = np.zeros((wt.C, W), dtype=np.uint64)
    use = None
    d = drift or {"demand": 1.0, "noise_db": 0.0}
    with noise_raised(d["noise_db"]):
        for a0 in range(0, wt.C, settings_batch):
            sl = slice(a0, min(wt.C, a0 + settings_batch))
            served, u, _, _ = wr.simulate(gain, wt.LEVELS[sl], link, sim_seed + a0, buffer_bits=wr.BUFFER_BITS * d["demand"])
            s_np = served.cpu().numpy()
            for i, x in enumerate(range(sl.start, sl.stop)):
                bits[x] = wt.bitset(s_np[i], W)
            if sl.start <= wt.BASE < sl.stop:
                use = u[wt.BASE - sl.start].cpu().numpy()
    home = wt.OWNER[np.argmax(gain.mean(-1).cpu().numpy(), axis=1)]
    return wt.Placement(bits=bits, home=home, rho=use), gain


def cusum(e, k: float = CUSUM_K, h: float = CUSUM_H):
    """The alarm's statistic after each window and the windows at which it is raised (it restarts at 0 after an alarm)."""
    s, out, alarms = 0.0, [], []
    for w, x in enumerate(e):
        s = max(0.0, s + float(x) - k)
        if s >= h:
            alarms.append(w)
            s = 0.0
        out.append(s)
    return np.array(out), alarms
