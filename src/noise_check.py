"""Decoding noise in the reference world (notebook 14, amendment 32).

The reference world decodes each user's data with random block errors, so a user near the edge of service can be served
in one run of a window and not in another run on the same users and channels. This module draws the settings whose truth
the locked test read again, with fresh decoding draws, and counts how many users change and whether the truth verdicts
and the charges stay the same. The gate's own decisions come from the twin's bank and do not change."""
import numpy as np

import config as cf
import world_twin as wt
from attribution import count_tables

FRESH_OFFSETS = (20_000_003, 40_000_009, 60_000_011)   # each fresh draw's own scheduler start and decoding draws
TOL = cf.TOL


def family(x: int) -> list:
    """The settings whose served users the truth of setting x reads: x, the baseline and every restore of x."""
    return sorted({int(x), int(wt.BASE), *(int(v) for v in wt.RESTORE[int(x)])})


def needed(settings) -> list:
    """Union of the families of the given settings, in index order."""
    out = set()
    for x in settings:
        out.update(family(int(x)))
    return sorted(out)


def draw_rows(simulate, gain, link, seed: int, settings, batch: int = 256) -> dict:
    """Served users [U] bool for each listed setting, from a run of the window's burst with its own decoding draws."""
    settings = list(settings)
    rows = {}
    for a0 in range(0, len(settings), batch):
        part = settings[a0:a0 + batch]
        served, _, _, _ = simulate(gain, wt.LEVELS[part], link, int(seed) + a0)
        s_np = served.cpu().numpy() if hasattr(served, "cpu") else np.asarray(served)
        for i, x in enumerate(part):
            rows[int(x)] = s_np[i].astype(bool)
    return rows


def hybrid_counts(stored_bits: np.ndarray, home: np.ndarray, rows: dict):
    """Counts of the stored window with the drawn rows put in place of the stored ones. The counts of a setting are those
    of the fresh draw alone when its whole family is among the rows."""
    bits = np.array(stored_bits, dtype=np.uint64, copy=True)
    W = bits.shape[1]
    for x, served in rows.items():
        bits[int(x)] = wt.bitset(served, W)
    return count_tables(bits, wt.BASE, wt.RESTORE, home, wt.SHARE, wt.NT)


def worst_ratio(counts, x: int) -> float:
    """The largest of the setting's losses against the cap, harm to others against each group's budget and each tenant's
    own account against its own budget; above 1 means a limit is broken."""
    N = counts.N
    r = [float(counts.L[x]) / (cf.CAP_SHARE * N)]
    r.append(float(np.max(counts.E[x] / (N * wt.GROUP_SHARE))))
    own = cf.OWN_SHARE * counts.Nt
    with np.errstate(divide="ignore", invalid="ignore"):
        o = np.where(own > 0, counts.O[x] / np.where(own > 0, own, 1.0), 0.0)
    r.append(float(np.max(o)))
    return max(r)


def breaks(counts, x: int) -> bool:
    """The truth verdict of setting x, as in gate.truth_breaks."""
    N = counts.N
    if counts.L[x] > cf.CAP_SHARE * N + TOL:
        return True
    if np.any(counts.E[x] > N * wt.GROUP_SHARE + TOL):
        return True
    return bool(np.any(counts.O[x] > cf.OWN_SHARE * counts.Nt + TOL))


def single_ratio(counts, x: int, t: int) -> float:
    """Harm to others of tenant t alone at setting x as a multiple of its budget (the menu attacker's reading)."""
    return float(counts.E[x, wt.SINGLE[t]] / (counts.N * wt.SHARE[t]))


def flips(a: np.ndarray, b: np.ndarray) -> dict:
    """Users served in draw a and not in draw b, and the other way round."""
    a, b = np.asarray(a, bool), np.asarray(b, bool)
    return {"lost": int((a & ~b).sum()), "gained": int((~a & b).sum()), "users": int(a.size)}


def quantiles(v, qs=(0.5, 0.95, 1.0)) -> dict:
    v = np.asarray(v, dtype=float)
    if v.size == 0:
        return {}
    return {("max" if q == 1.0 else f"p{int(round(q * 100))}"): float(np.quantile(v, q)) for q in qs} | {"mean": float(v.mean())}
