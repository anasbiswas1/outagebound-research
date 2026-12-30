"""The balance: debits reserved before acting, bound (17) on every run of windows, and the gap to true loss."""
import itertools

import numpy as np

import world_twin as wt
from gate import Gate
from helpers import synthetic_stats
from ledger import Balances, bound_17_holds


def run_stream(demands, reserve: bool, cap=1.0, refill=0.1):
    """The review's case: one tenant, one demand per window."""
    b = Balances([refill], [cap])
    debits = []
    for d in demands:
        b.refill()
        if reserve:
            ok = bool(b.covers([d])[0])
            debits.append(d if ok else 0.0)
            b.debit([debits[-1]])
        else:                                    # checked only after acting
            debits.append(d)
            b.value = b.value - d
    return debits, float(b.value[0])


def test_late_debits_break_the_bound_and_reserved_ones_do_not():
    late, end = run_stream([1, 1], reserve=False)
    early, end2 = run_stream([1, 1], reserve=True)
    assert sum(late) > 1 + 0.1 * 2 and end < 0
    assert sum(early) <= 1 + 0.1 * 2 and end2 >= 0


def test_bound_17_on_every_short_stream():
    for stream in itertools.product([0, 0.5, 1.0], repeat=6):
        debits, end = run_stream(stream, reserve=True)
        assert end >= 0 and bound_17_holds(debits, 1.0, 0.1)


def test_bound_is_on_charged_loss_not_true_loss():
    charged, true = [0.0] * 6, [1.0] * 6
    assert bound_17_holds(charged, 1.0, 0.1) and not bound_17_holds(true, 1.0, 0.1)


def test_two_changes_in_one_window_are_reserved_together():
    """The receipt is for the whole resulting setting: the second change is refused when the sum is not covered."""
    st = synthetic_stats(N=10000)
    y1 = wt.set_level(wt.BASE, 3, wt.OFF)
    y12 = wt.set_level(y1, 4, wt.OFF)
    st.mD[y1, 2] = 1.0
    st.mD[y12, 2] = 2.0                          # T2 is charged for both
    b = Balances(np.full(wt.NT, 0.2), np.full(wt.NT, 1.0))
    b.refill()
    g = Gate(st, 0.0, b)
    assert g.verdict(y1).ok
    v = g.verdict(y12)
    assert not v.ok and v.reason == "balance" and abs(v.over - 1.0) < 1e-9


def test_debit_refuses_what_is_not_covered():
    b = Balances([0.1], [1.0], start=[0.0])
    b.refill()
    try:
        b.debit([0.5])
        raised = False
    except ValueError:
        raised = True
    assert raised
