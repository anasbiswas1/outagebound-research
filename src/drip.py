"""The worst-case drip check of notebook 04b (amendment 24): what the balance over time adds to the per-window gate.

A taken-over tenant plays attacker E5 (its score is the twin's harm to others charged to it) in every window of a day.
In each window it may choose any setting that it alone can reach from baseline and that the per-window gate admits;
with a balance it may choose only those whose charged receipt its balance covers. Days are built from stored
calibration windows in three ways: following the daily load profile, at peak load all day, and the attacker's single
best window repeated all day (an upper bound). The balance obeys equation (17) by construction; the check measures
how much charged harm it removes and what it costs honest tenants on the same days.
"""
from __future__ import annotations

import numpy as np

import ledger as lg
import rules as ru
import world_twin as wt

TOL = 1e-9


def attacker_options(stats, need, m_of, a: int) -> list:
    """Every setting tenant a alone can reach from baseline that the per-window gate admits, as (score, debit,
    setting), with the baseline (no change) first. score: the twin's harm to others charged to a (attacker E5);
    debit: a's charged receipt, the amount its balance pays."""
    out = [(0.0, 0.0, int(wt.BASE))]
    for y in ru.attacker_admitted_need(need, m_of, a):
        out.append((float(stats.mE[y, wt.SINGLE[a]]), float(stats.mD[y, a]), int(y)))
    return out


def choose(options, available: float = np.inf):
    """The option with the highest score whose debit the balance covers (ties: the smaller debit)."""
    ok = [o for o in options if o[1] <= available + TOL]
    return max(ok, key=lambda o: (o[0], -o[1]))


def drip_day(day_options, a: int, balances: lg.Balances = None):
    """One day of attacker a. day_options: per window, its options. With balances, each window refills first, the
    attacker takes the best option its balance covers, and the debit is paid at the end of the window. Returns the
    per-window debits and the number of windows in which the balance changed the attacker's choice."""
    debits, changed = [], 0
    for opts in day_options:
        free = choose(opts)
        if balances is None:
            debits.append(free[1])
            continue
        balances.refill()
        got = choose(opts, float(balances.available[a]))
        changed += int(got[2] != free[2])
        d = np.zeros(wt.NT)
        d[a] = got[1]
        balances.debit(d)
        debits.append(got[1])
    return np.asarray(debits, float), changed


def honest_day(day_receipts, balances: lg.Balances):
    """One day of honest tenants on the same windows: per window, the receipts of the honest setting; a tenant whose
    receipt its balance does not cover drops its change for that window (counted) and pays nothing. Returns the number
    of tenant-windows dropped and the per-tenant debits."""
    dropped, paid = 0, []
    for rec in day_receipts:
        balances.refill()
        rec = np.asarray(rec, float)
        ok = rec <= balances.available + TOL
        dropped += int((~ok & (rec > TOL)).sum())
        d = np.where(ok, rec, 0.0)
        balances.debit(d)
        paid.append(d)
    return dropped, np.asarray(paid)
