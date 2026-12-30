"""Setting the margin (Algorithm 2, equations (11) to (13)) and the online margin (equations (14) and (15)).

Menu margin. The margin takes values on a fixed rising grid m_0 < m_1 < ... < m_J; one further step, J + 1, means
baseline only. For a calibration window, whose truth is known from the reference world, the window's score is the
first grid step at which no limit-breaking setting on its menu passes (0 if no setting breaks a limit). A setting
passes at m exactly when m is at most its need, so the score is the first step strictly above the largest need of a
limit-breaking setting. The chosen step is the r-th smallest score, r = ceil((n + 1)(1 - delta)), or the last step if
r > n. A grid is used because a real-valued margin has no smallest value that refuses a setting whose upper value
reaches the limit exactly.

Online margin. m <- max(0, m + eta * (e - delta)), baseline only whenever m >= M. For any sequence of requests and
any start between 0 and M, the share of windows with a broken limit is at most delta + (M + eta) / (eta * T).
"""
from __future__ import annotations

import math
from fractions import Fraction

import numpy as np

import config as cf

TOL = cf.TOL


def rank(n: int, delta: float = cf.DELTA) -> int:
    return math.ceil(Fraction(n + 1) * (1 - Fraction(str(delta))))


def window_score(stats, breaking: np.ndarray, grid=cf.MARGIN_GRID) -> int:
    """breaking: [C] True where the setting breaks a limit in truth. The menu is every setting."""
    idx = np.flatnonzero(breaking)
    if idx.size == 0:
        return 0
    s = max(stats.need(int(y)) for y in idx)
    for j, m in enumerate(grid):
        if m > s + TOL:
            return j
    return len(grid)                      # J + 1: baseline only


def chosen_step(scores, delta: float = cf.DELTA, n_steps: int = len(cf.MARGIN_GRID)) -> int:
    """r-th smallest window score, or the last step (baseline only, index n_steps) if r exceeds the count."""
    s = sorted(int(v) for v in scores)
    r = rank(len(s), delta)
    if r > len(s):
        return n_steps
    return s[r - 1]


def margin_of(step: int, grid=cf.MARGIN_GRID):
    """(margin value, baseline only)"""
    if step >= len(grid):
        return float("inf"), True
    return float(grid[step]), False


class OnlineMargin:
    def __init__(self, eta: float = cf.ONLINE_ETA, ceiling: float = cf.ONLINE_CEILING, delta: float = cf.DELTA,
                 start: float = 0.0):
        assert 0.0 <= start <= ceiling
        self.eta, self.ceiling, self.delta, self.m = float(eta), float(ceiling), float(delta), float(start)

    @property
    def baseline_only(self) -> bool:
        return self.m >= self.ceiling

    def update(self, broke: bool):
        self.m = max(0.0, self.m + self.eta * (float(bool(broke)) - self.delta))
        return self.m

    @staticmethod
    def bound(delta: float = cf.DELTA, eta: float = cf.ONLINE_ETA, ceiling: float = cf.ONLINE_CEILING,
              T: int = cf.ONLINE_WINDOWS) -> float:
        return delta + (ceiling + eta) / (eta * T)
