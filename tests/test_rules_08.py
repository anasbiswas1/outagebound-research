"""Notebook 08 (amendment 18): the need-based run equals the gate's run, the comparators, the attacker's reachable
settings."""
import numpy as np

import calibrate as cb
import config as cf
import gate as gt
import ledger as lg
import policy as pol
import rules as ru
import world_twin as wt


def _stats(seed):
    rng = np.random.default_rng(seed)
    K = 6
    from types import SimpleNamespace
    cns = []
    N = 3000
    for _ in range(K):
        L = rng.poisson(30, wt.C).astype(float); L[wt.BASE] = 0
        E = rng.poisson(6, (wt.C, wt.NG)).astype(float); E[wt.BASE] = 0
        O = rng.poisson(4, (wt.C, wt.NT)).astype(float); O[wt.BASE] = 0
        cns.append(SimpleNamespace(L=L, E=E, O=O, D=np.zeros((wt.C, wt.NT)), EX=E.copy(), G=np.zeros(wt.C), N=N,
                                   Nt=np.full(wt.NT, N / wt.NT)))
    return gt.BankStats.from_counts(cns), cns


def test_need_run_equals_the_gate_run_with_two_steps():
    for seed in range(4):
        stats, _ = _stats(seed)
        use = np.random.default_rng(seed + 9).uniform(0.05, 0.95, wt.J)
        req = pol.honest_requests(use)
        need = ru.need_all(stats)
        for m_busy, m_other in ((np.inf, 0.5), (2.0, 0.0), (1.0, 1.0)):
            m_of = ru.margins_by_kind(m_busy, m_other, use)
            a = ru.run_by_need_kinds(need, req, m_of)
            big = np.full(wt.NT, 1e12)
            b = gt.run_window(stats, gt.ClassMargin(m_busy, m_other, use), lg.Balances(big, big), gt.Standing(), req,
                              retry=pol.counter_offer_retry).setting
            assert a == b
            if m_busy == m_other:
                assert a == cb.run_by_need(need, req, m_other)


def test_comparators_and_attacker_sets():
    stats, _ = _stats(11)
    use = np.full(wt.J, 0.2)
    req = pol.honest_requests(use)
    rules = ru.comparators(stats, 1.0)
    assert [r.name[:2] for r in rules] == ["R0", "R1", "R2", "R3", "R4", "R5", "R6"]
    x0 = rules[0].run(req)
    assert x0 == ru.r0_no_gate(req)
    for r in rules:
        r.run(req)
        r.run(req, order="arrival")
    for a in (0, wt.NT - 1):
        allset = [y for y, _ in ru.attacker_settings(a)]
        assert len(allset) == np.prod([len(cf.CELL_LEVELS[c]) for c in wt.CELLS_OF[a]]) - 1
        assert set(ru.attacker_admitted_rule(rules[0], a)) == set(allset)
        need = ru.need_all(stats)
        ok = ru.attacker_admitted_need(need, np.zeros(wt.C), a)
        assert all(need[y] >= -1e-9 for y in ok)
