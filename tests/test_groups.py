"""The direct rule, the ledger and the exact search: the review cases (P2, P3, P5), plan v1's review cases 2 and 3,
the ledger's one-way promise and Hall's case, and the exact search against enumeration."""
import itertools

import numpy as np

import groups as gr
from helpers import m, review_budgets, user


def test_p2_both_refuse_under_accounts_by_rescue_group():
    ext, own, cap = review_budgets([60, 60, 60, 60, 100, 160])
    p2 = [user("C", "AB")] * 2 + [user("B", "AC")] * 2
    assert gr.group_count(p2, m("ABC")) == 4 and ext[:3].sum() == 3
    assert not gr.direct_ok_types(p2, ext, own)
    assert not gr.ledger_ok(p2, ext, "others")                # the ledger and the direct rule now agree


def test_p3_passes_under_accounts_by_rescue_group():
    ext, own, cap = review_budgets([10, 10, 100, 100, 280, 500])
    p3 = [user("A", "B")] * 2
    assert gr.group_count(p3, m("B")) == 2 == ext[1]          # B at 2 of 2
    assert gr.own_count(p3, 0) == 0                          # A made no change and owes nothing
    assert gr.direct_ok_types(p3, ext, own)
    assert gr.ledger_ok(p3, ext, "others")


def test_p5_a_tenant_is_counted_only_for_users_it_can_rescue():
    ext, own, cap = review_budgets([60, 60, 60, 60, 100, 160])
    p5 = [user("D", "A", "B", "C")]
    assert gr.direct_ok_types(p5, ext, own)
    for t in "ABC":
        assert gr.group_count(p5, m(t)) == 1                  # each could rescue the user alone
    assert gr.group_count(p5, m("EF")) == 0                   # the honest tenants E and F are charged nothing


def test_plan_v1_review_case2_pairs():
    """Three pairs of backup cells, 300 users per pair lost only when both cells of the pair are off. Budgets 50 and
    350 alternate; cap 350. The direct rule admits exactly the 27 states with no completed pair; the cap alone 54."""
    budgets = np.array([50, 350, 50, 350, 50, 350, 0], dtype=float)      # tenant 6 holds the users' homes
    pairs = [(0, 1), (2, 3), (4, 5)]
    direct = cap_only = 0
    for s in range(64):
        types = [(300.0, 6, [1 << a, 1 << b]) for a, b in pairs if (s >> a & 1) and (s >> b & 1)]
        loss = sum(w for w, _, _ in types)
        if loss <= 350:
            cap_only += 1
            direct += gr.direct_ok_types(types, budgets)
    assert (cap_only, direct) == (54, 27)


def test_plan_v1_review_case3_groups_catch_what_singles_miss():
    """H and either A or B together cause 100 lost users; budgets A 40, B 40, H 100."""
    budgets = np.array([40, 40, 100, 0], dtype=float)                    # A, B, H, and tenant 3 holds the homes
    types = [(100.0, 3, [1 << 2, (1 << 0) | (1 << 1)])]                  # smallest rescue groups {H} and {A, B}
    singles_ok = all(gr.group_count(types, 1 << t) <= budgets[t] for t in range(3))
    assert singles_ok and gr.group_count(types, 0b011) == 100 > 80
    assert not gr.direct_ok_types(types, budgets)


def review_structures(rng, n=100):
    G = [sum(1 << t for t in comb) for k in range(1, 7) for comb in itertools.combinations(range(6), k)]
    out = []
    for _ in range(n):
        losses = []
        for _ in range(int(rng.integers(1, 10))):
            prop = [G[j] for j in rng.choice(len(G), size=int(rng.integers(1, 6)), replace=False)]
            mins = [a for a in prop if not any((b & a) == b and b != a for b in prop)]
            losses.append((1.0, int(rng.integers(0, 6)), mins))
        out.append((losses, rng.integers(1, 9, 6) / 2))
    return out


def test_exact_search_matches_enumeration_and_the_ledger_is_never_looser():
    rng = np.random.default_rng(20261229)
    ext, own, cap = review_budgets([60, 60, 60, 60, 100, 160])
    cases = [([user("C", "AB")] * 2 + [user("B", "AC")] * 2, ext), ([user("A", "B")] * 2, review_budgets([10, 10, 100, 100, 280, 500])[0]),
             ([user("D", "A", "B", "C")], ext)] + review_structures(rng)
    for losses, b in cases:
        val, R = gr.worst_group(losses, b)
        ref, _ = gr.worst_group_enum(losses, b)
        assert abs(val - ref) < 1e-6
        if R:
            assert abs(gr.group_count(losses, R) - b[[t for t in range(6) if R >> t & 1]].sum() - val) < 1e-6
        assert not (gr.ledger_ok(losses, b) and ref > 1e-7)   # never looser


def test_hall_case_ledger_is_exact():
    rng = np.random.default_rng(6)
    for _ in range(200):
        nt = int(rng.integers(3, 9))
        types = []
        for _ in range(int(rng.integers(1, 12))):
            M = 0
            for t in rng.choice(nt, size=int(rng.integers(1, min(nt, 4) + 1)), replace=False):
                M |= 1 << int(t)
            types.append((float(rng.integers(1, 30)), nt, [M]))             # home outside every group
        b = rng.integers(1, 40, size=nt).astype(float)
        assert gr.ledger_ok(types, np.append(b, 0.0)) == gr.direct_ok_types(types, np.append(b, 0.0))


def test_ledger_theta_equals_exact_theta_on_single_groups():
    types = [(10.0, 0, [0b110]), (5.0, 0, [0b010])]
    b = np.array([0.0, 6.0, 9.0])
    assert abs(gr.ledger_theta(types, b) - gr.theta_exact(types, b)) < 1e-6
