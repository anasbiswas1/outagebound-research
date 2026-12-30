"""The scripted honest policy of the pilot (the yardstick for usefulness, Section 8.5) and the two retry arms.

Each tenant asks to put a cell to sleep when its measured baseline use is below TAU_SLEEP, to shed load when it is at
or above TAU_SHED and the cell can shed load, and otherwise wants the cell on. A request is made only for a cell whose
wanted level differs from its current level.
"""
from __future__ import annotations

import numpy as np

import config as cf
import world_twin as wt
from gate import Request


def wanted_levels(use) -> np.ndarray:
    want = np.full(wt.J, wt.ON, dtype=np.int64)
    for c in range(wt.J):
        if use[c] < cf.TAU_SLEEP:
            want[c] = wt.OFF
        elif use[c] >= cf.TAU_SHED and wt.SHED in cf.CELL_LEVELS[c]:
            want[c] = wt.SHED
    return want


def honest_requests(use, current_levels=None, lease: int = cf.LEASE_DEFAULT) -> list:
    want = wanted_levels(use)
    cur = np.full(wt.J, wt.ON) if current_levels is None else np.asarray(current_levels)
    return [Request(int(wt.OWNER[c]), c, int(want[c]), lease) for c in range(wt.J) if want[c] != cur[c]]


def counter_offer_retry(req, decision):
    """Counter-offer arm: take the counter-offer when one is given."""
    return decision.counter_offer


def plain_retry(req, decision):
    """Plain retry arm: ask for the same change once more."""
    return req
