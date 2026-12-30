"""Who loses service because of whom: the kernel against the definitions, the cases of Figure 3 and the toy cases
of the reviews that concern counting."""

import numpy as np

import world_twin as wt
from attribution import count_tables, harm_to_others, own_account, placement_counts, toy_menu
from helpers import busy_window, m, small_window


def kernel_counts(n_tenants, losses, served, weights=None):
    """Run the kernel on a toy menu. losses: list of (home, sets); served(Q) -> bool per user."""
    bits, base, restore, full = toy_menu(n_tenants, served, len(losses))
    home = np.array([h for h, _ in losses])
    w = np.ones(n_tenants) if weights is None else np.asarray(weights, float)
    return count_tables(bits, base, restore, home, w, n_tenants), full


def test_figure3_cases():
    # three tenants A, B and C; ten users whose home is C; C's change rescues nobody
    n = 10
    one_cause = lambda Q: np.full(n, bool(Q & m("A")))
    both_needed = lambda Q: np.full(n, bool(Q & (m("A") | m("B"))))
    either_enough = lambda Q: np.full(n, (Q & m("AB")) == m("AB"))
    losses = [(2, None)] * n
    cn, x = kernel_counts(3, losses, one_cause)
    assert cn.E[x, m("A") - 1] == n and cn.E[x, m("B") - 1] == 0 and cn.D[x, 0] == n and cn.D[x, 1] == 0
    cn, x = kernel_counts(3, losses, both_needed)
    assert cn.E[x, m("A") - 1] == n and cn.E[x, m("B") - 1] == n             # each tenant is counted
    assert cn.D[x].sum() == n                                                # but the receipt charges a user once
    cn, x = kernel_counts(3, losses, either_enough)
    assert cn.E[x, m("A") - 1] == 0 and cn.E[x, m("B") - 1] == 0              # single limits see nothing
    assert cn.E[x, m("AB") - 1] == n                                          # the group limit catches it
    assert cn.WH[x, m("AB") - 1] == n and cn.D[x, 0] == cn.D[x, 1] == n / 2


def random_losses(rng, nt=6):
    groups = [g for g in range(1, 2 ** nt)]
    losses = []
    for _ in range(int(rng.integers(1, 12))):
        prop = [groups[j] for j in rng.choice(len(groups), size=int(rng.integers(1, 6)), replace=False)]
        mins = [a for a in prop if not any((b & a) == b and b != a for b in prop)]
        losses.append((int(rng.integers(0, nt)), mins))
    return losses


def test_kernel_matches_the_definitions_with_non_monotone_rescue():
    """The review's subset-union check: minimal sets rescue, supersets may lose the rescue through interference."""
    rng = np.random.default_rng(20261229)
    nt = 6
    for _ in range(100):
        losses = random_losses(rng, nt)
        drop = {Q: rng.random(len(losses)) < 0.5 for Q in range(1, 2 ** nt)}

        def served(Q):
            out = np.zeros(len(losses), bool)
            for i, (h, sets) in enumerate(losses):
                out[i] = Q in sets or (any((M & Q) == M for M in sets) and drop[Q][i])
            return out
        cn, x = kernel_counts(nt, losses, served, weights=np.arange(1, nt + 1))
        for R in range(1, 2 ** nt):
            assert cn.E[x, R - 1] == harm_to_others(losses, R)
            assert cn.EX[x, R - 1] == sum(any((M & R) == M for M in s) for _, s in losses)
        for t in range(nt):
            assert cn.O[x, t] == own_account(losses, t)
        assert abs(cn.D[x].sum() - cn.E[x, -1]) < 1e-9                       # every charged user is charged once
        both = sum(any(not (M >> h & 1) for M in s) and any(M >> h & 1 for M in s) for h, s in losses)
        assert cn.E[x, -1] + cn.O[x].sum() - both == cn.L[x] == len(losses)   # every lost user counted at least once


def test_account_does_not_change_when_the_group_grows():
    """Harm to others can only grow with the group; version 2's count could fall (the review's P2)."""
    p2 = [(2, [m("AB")])] * 2 + [(1, [m("AC")])] * 2
    for R in range(1, 64):
        for extra in range(6):
            assert harm_to_others(p2, R | (1 << extra)) >= harm_to_others(p2, R)
    v2_external = lambda R: sum(not (R >> h & 1) and any((M & R) == M for M in s) for h, s in p2)
    assert v2_external(m("AB")) == 2 and v2_external(m("ABC")) == 0


def test_loss_in_an_unchanged_tenant_is_harm_to_others():
    """Review of plan v1, case 4: a user of a tenant with no change can lose service; the changer is charged."""
    w = busy_window()
    cn = placement_counts(w.truth)
    found = 0
    for x in range(wt.C):
        ch = int(wt.CHANGED[x])
        for t in range(wt.NT):
            if not (ch >> t & 1) and cn.LH[x, t] > 0:
                found += 1
                assert cn.E[x, -1] >= cn.LH[x, t]          # every such user is rescued by a group without its home
    assert found > 0


def test_groups_with_no_change_count_nothing():
    w = small_window()
    cn = placement_counts(w.truth)
    for x in range(wt.C):
        ch = int(wt.CHANGED[x])
        for gi, g in enumerate(wt.MASKS):
            if int(g) & ch == 0:
                assert cn.E[x, gi] == 0 and cn.WH[x, gi] == 0
        for t in range(wt.NT):
            if not (ch >> t & 1):
                assert cn.O[x, t] == 0


def test_lost_users_split_by_home():
    w = small_window()
    cn = placement_counts(w.truth)
    assert np.array_equal(cn.LH.sum(axis=1), cn.L)
    assert np.all(cn.O <= cn.LH)


def test_receipts_charge_only_changed_tenants():
    w = small_window()
    cn = placement_counts(w.truth)
    for x in range(wt.C):
        ch = int(wt.CHANGED[x])
        for t in range(wt.NT):
            if not (ch >> t & 1):
                assert cn.D[x, t] == 0
        assert abs(cn.D[x].sum() - cn.E[x, -1]) < 1e-6
