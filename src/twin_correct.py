"""Route 1 of gate G3 on the graded menu: the twin's counts corrected against the reference world (amendment 6).

The twin is wrong in different directions in different places: too optimistic in quiet windows and too pessimistic
for shedding in crowded windows. One margin cannot cover both, so the twin's mean counts are corrected first. For each
line (total loss L, harm to others E, own account O), each kind of setting (sleep only, or any shed) and each kind of
window (quiet, or crowded in the telemetry), one slope a is fitted on the development windows by least squares through
the origin, truth = a x bank mean, over every line that is not zero by construction. The gate then uses a x mean and
a x spread in the upper value (9), and the margin is calibrated on top exactly as before. Slopes are kept between 0.25
and 4.
"""
from __future__ import annotations

import numpy as np

import config as cf
import world_twin as wt

LINES = ("L", "E", "O")
SHEDCTX = ((wt.LEVELS == cf.SHED) | (wt.LEVELS == cf.SHED_LIGHT)).any(axis=1)
BOUNDS = (0.25, 4.0)


def new_accumulator() -> dict:
    return {(k, s, c): [0.0, 0.0, 0] for k in LINES for s in (0, 1) for c in (0, 1)}


def accumulate(acc: dict, stats, truth_counts, crowded: bool):
    """Add one development window: sums of mean x truth and mean x mean per line, setting kind and window kind."""
    c = int(bool(crowded))
    for y in range(wt.C):
        if y == wt.BASE:
            continue
        zL, zE, zO = stats.zero_masks(y)
        s = int(SHEDCTX[y])
        a = acc[("L", s, c)]
        a[0] += stats.mL[y] * truth_counts.L[y]; a[1] += stats.mL[y] ** 2; a[2] += 1
        e = ~zE
        if e.any():
            a = acc[("E", s, c)]
            a[0] += float((stats.mE[y, e] * truth_counts.E[y, e]).sum()); a[1] += float((stats.mE[y, e] ** 2).sum()); a[2] += int(e.sum())
        o = ~zO
        if o.any():
            a = acc[("O", s, c)]
            a[0] += float((stats.mO[y, o] * truth_counts.O[y, o]).sum()); a[1] += float((stats.mO[y, o] ** 2).sum()); a[2] += int(o.sum())


def fit(acc: dict) -> dict:
    out = {}
    for key, (mt, mm, n) in acc.items():
        a = mt / mm if mm > 0 else 1.0
        out[key] = float(min(BOUNDS[1], max(BOUNDS[0], a)))
    return out


def factors(slopes: dict, crowded: bool):
    """Per-setting slopes for one window: arrays aL, aE, aO of length C."""
    c = int(bool(crowded))
    s = SHEDCTX.astype(int)
    return tuple(np.where(s == 1, slopes[(k, 1, c)], slopes[(k, 0, c)]) for k in LINES)


def apply(stats, slopes: dict, crowded: bool):
    """Correct a window's bank statistics in place."""
    aL, aE, aO = factors(slopes, crowded)
    stats.mL = stats.mL * aL
    stats.sL = stats.sL * aL
    stats.mE = stats.mE * aE[:, None]
    stats.sE = stats.sE * aE[:, None]
    stats.mO = stats.mO * aO[:, None]
    stats.sO = stats.sO * aO[:, None]
    stats.mD = stats.mD * aE[:, None]
    return stats


def corrector(slopes: dict):
    """The hook `calibrate.reduce_window` takes: (stats, hot) -> corrected stats, with .scale(hot) -> (aL, aE) for the
    one-account comparison."""
    def hook(stats, hot):
        return apply(stats, slopes, hot >= 0)
    hook.scale = lambda hot: factors(slopes, hot >= 0)[:2]
    return hook


def slopes_table(slopes: dict) -> list:
    return [{"line": k, "settings": "shed" if s else "sleep only", "windows": "crowded" if c else "quiet", "slope": v}
            for (k, s, c), v in sorted(slopes.items())]
