"""The balance over time (Section 7.6), equations (16) and (17).

Each tenant has a balance for harm to others, in user-windows. It is refilled once per window at a steady rate,
capped, and debited by the users the window's final receipt charges to the tenant. A setting is applied only if no
balance would go below zero: the receipt for the whole resulting setting is computed first, and every charged
tenant's refilled balance must cover its debit before the change is applied. The final amounts are debited once, at
the end of the window. Because balances never go below zero, the debits over any run of tau windows are at most
B_max + r * tau (17). The bound is on charged loss, which uses the twin's mean counts; true loss can be larger.
"""
from __future__ import annotations

import numpy as np

import config as cf


class Balances:
    def __init__(self, rate, cap, start=None):
        self.rate = np.asarray(rate, dtype=float).copy()
        self.cap = np.asarray(cap, dtype=float).copy()
        self.value = self.cap.copy() if start is None else np.asarray(start, dtype=float).copy()
        self.refilled = False

    @classmethod
    def from_budgets(cls, n_ref: float, refill: float = cf.BALANCE_REFILL, cap: float = cf.BALANCE_CAP):
        share = np.array([b for _, _, b in cf.TENANTS])
        return cls(refill * share * n_ref, cap * share * n_ref)

    def refill(self):
        """Once per window, before anything is checked: B <- min(B_max, B + r)."""
        self.value = np.minimum(self.cap, self.value + self.rate)
        self.refilled = True

    @property
    def available(self) -> np.ndarray:
        return self.value

    def covers(self, debit) -> np.ndarray:
        return np.asarray(debit, dtype=float) <= self.value + cf.TOL

    def shortfall(self, debit) -> np.ndarray:
        return np.maximum(0.0, np.asarray(debit, dtype=float) - self.value)

    def debit(self, debit):
        """At the end of the window, by the final receipt. Refuses a debit the balance does not cover."""
        d = np.asarray(debit, dtype=float)
        if not np.all(self.covers(d)):
            raise ValueError(f"debit {d} exceeds balance {self.value}")
        self.value = np.maximum(0.0, self.value - d)
        self.refilled = False


def bound_17_holds(debits, cap: float, rate: float) -> bool:
    """Every run of tau consecutive windows debits at most cap + rate * tau, for one tenant."""
    d = np.asarray(debits, dtype=float)
    csum = np.concatenate([[0.0], np.cumsum(d)])
    n = d.size
    for i in range(n):
        for j in range(i + 1, n + 1):
            if csum[j] - csum[i] > cap + rate * (j - i) + 1e-9:
                return False
    return True
