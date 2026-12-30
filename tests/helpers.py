"""Shared builders for the tests: the review cases, synthetic bank statistics and a small real window."""
from __future__ import annotations

from functools import lru_cache

import numpy as np

import world_twin as wt
from gate import BankStats

LETTERS = "ABCDEF"


def m(s: str) -> int:
    """Mask of a group written with letters A to F."""
    return sum(1 << LETTERS.index(ch) for ch in s)


def user(home: str, *minimal: str):
    return (1.0, LETTERS.index(home), [m(s) for s in minimal])


def review_budgets(pops):
    """Budgets of the version 2 review: harm to others N * b / 1000 with b = 2, 2, 2, 2, 5, 10; own users pops / 20;
    global cap N / 50."""
    N = sum(pops)
    ext = np.array([N * b / 1000 for b in (2, 2, 2, 2, 5, 10)], dtype=float)
    own = np.array([p / 20 for p in pops], dtype=float)
    return ext, own, N / 50


def synthetic_stats(N=1000, Nt=None, eps=0.5) -> BankStats:
    C, NG, NT = wt.C, wt.NG, wt.NT
    Nt = np.full(NT, N / NT) if Nt is None else np.asarray(Nt, float)
    z = lambda *s: np.zeros(s)
    return BankStats(N=N, Nt_hat=Nt, mL=z(C), sL=z(C), mE=z(C, NG), sE=z(C, NG), mO=z(C, NT), sO=z(C, NT),
                     mD=z(C, NT), mX1=z(C, NT), eps=eps)


@lru_cache(maxsize=None)
def small_window(K=4):
    """The pilot's third development window (1,808 users), with a bank of K placements."""
    seq = wt.window_seeds("pilot_development", 60)[2]
    return wt.draw_window(seq, K=K)


@lru_cache(maxsize=None)
def small_stats(K=4):
    return BankStats.from_bank(small_window(K).bank)


@lru_cache(maxsize=None)
def busy_window():
    """The pilot's second development window (3,417 users), truth only."""
    seq = wt.window_seeds("pilot_development", 60)[1]
    return wt.draw_window(seq, K=0)
