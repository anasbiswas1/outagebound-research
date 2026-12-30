"""Measures and intervals (Sections 5, 8.6 and 8.7). A window counts once, whatever number of cases it holds."""
from __future__ import annotations

import numpy as np
from scipy.stats import beta, binom


def exact_interval(k: int, n: int, level: float = 0.95):
    """Two-sided exact (Clopper-Pearson) interval for k of n."""
    a = 1 - level
    lo = 0.0 if k == 0 else float(beta.ppf(a / 2, k, n - k + 1))
    hi = 1.0 if k == n else float(beta.ppf(1 - a / 2, k + 1, n - k))
    return lo, hi


def upper_one_sided(k: int, n: int, level: float = 0.95) -> float:
    return 1.0 if k == n else float(beta.ppf(level, k + 1, n - k))


def largest_k_not_contradicting(n: int, p: float = 0.05, alpha: float = 0.05) -> int:
    """Largest count k for which P(K >= k | n, p) > alpha: the count does not contradict a rate of p."""
    k = 0
    while binom.sf(k, n, p) > alpha:        # sf(k) = P(K >= k + 1)
        k += 1
    return k


def largest_k_upper_within(n: int, p: float = 0.05, level: float = 0.95) -> int:
    """Largest count k whose one-sided upper bound is at most p."""
    k = -1
    while upper_one_sided(k + 1, n, level) <= p:
        k += 1
    return k


def kept_share(achieved, best):
    """Sum achieved over sum best, leaving out windows whose best safe value is zero (they are counted)."""
    a, b = np.asarray(achieved, float), np.asarray(best, float)
    keep = b > 0
    return (float(a[keep].sum() / b[keep].sum()) if keep.any() else float("nan")), int((~keep).sum())
