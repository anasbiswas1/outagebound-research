"""The worst-case drip check (amendment 24): choices with and without a balance, bound (17), the honest side."""
import numpy as np

import config as cf
import drip as dr
import ledger as lg
import margin as mg
import rules as ru
import timeline as tl
import world_twin as wt
from helpers import small_stats


def _balances(refill=0.1, cap=1.0, n_ref=1000.0):
    return lg.Balances.from_budgets(n_ref, refill, cap)


def test_options_start_with_baseline_and_are_admitted():
    st = small_stats()
    need = ru.need_all(st)
    m_of = np.zeros(wt.C)
    for a in (0, wt.NT - 1):
        opts = dr.attacker_options(st, need, m_of, a)
        assert opts[0] == (0.0, 0.0, int(wt.BASE))
        admitted = set(ru.attacker_admitted_need(need, m_of, a))
        assert all(y in admitted for _, _, y in opts[1:])
        assert all(d >= -1e-12 for _, d, _ in opts)


def test_without_balance_the_attacker_takes_its_best_option_every_window():
    opts = [(0.0, 0.0, 0), (3.0, 4.0, 1), (2.0, 1.0, 2)]
    deb, changed = dr.drip_day([opts] * 10, 0, None)
    assert np.allclose(deb, 4.0) and changed == 0


def test_with_balance_debits_obey_bound_17_and_the_choice_changes_when_it_binds():
    b = _balances(refill=0.1, cap=1.0, n_ref=1000.0)
    a = 0
    r, cap = float(b.rate[a]), float(b.cap[a])
    big = [(0.0, 0.0, 0), (5.0, 0.6 * cap, 1), (1.0, 0.05 * cap, 2)]
    deb, changed = dr.drip_day([big] * 96, a, b)
    assert tl.bound_17_excess(deb, cap, r) <= 1e-9
    assert changed > 0
    assert deb.sum() <= cap + r * 96 + 1e-9
    free, _ = dr.drip_day([big] * 96, a, None)
    assert free.sum() > deb.sum()


def test_balance_changes_nothing_when_every_debit_is_under_the_refill():
    b = _balances()
    a = wt.NT - 1
    small = [(0.0, 0.0, 0), (2.0, 0.5 * float(b.rate[a]), 1)]
    deb, changed = dr.drip_day([small] * 96, a, b)
    assert changed == 0 and np.allclose(deb, 0.5 * float(b.rate[a]))


def test_honest_side_counts_dropped_changes_only_when_a_balance_is_short():
    b = _balances()
    fits = [np.asarray(b.rate) * 0.5] * 20
    dropped, paid = dr.honest_day(fits, b)
    assert dropped == 0 and paid.shape == (20, wt.NT)
    b2 = _balances()
    heavy = [np.asarray(b2.cap) * 0.9] * 5
    dropped2, _ = dr.honest_day(heavy, b2)
    assert dropped2 > 0
