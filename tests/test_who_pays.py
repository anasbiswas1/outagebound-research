"""Notebook 02: the 19- and 37-cell layouts, the boost menu, rising load, the comparison of the four ways to check
groups, pricing by arrival, the trap search, P3 and P5 on small cases, and the margin rule for the ledger."""
import numpy as np
import pytest

import attribution as at
import config as cf
import groups as gr
import stress
import who_pays as wp
import world_scale as ws
import world_twin as wt


def busy_window(seed: int, K: int = 0):
    """One of the pilot's development windows (index = seed), drawn with K bank placements."""
    return wt.draw_window(wt.window_seeds("pilot_development", 60)[seed], K=K)


# ----------------------------------------------------------------------------- layouts
@pytest.mark.parametrize("n_cells,n_tenants", [(7, 6), (19, 12), (37, 24)])
def test_layouts_tile_the_plane(n_cells, n_tenants):
    lay = ws.layout(n_cells)
    assert lay.NT == n_tenants and lay.cells.shape == (n_cells, 2)
    rd = ws.ring_distance(lay)
    assert np.all((rd == 1).sum(axis=1) == 6)                       # every cell has six neighbours under wrap-around
    assert sorted(c for cs in lay.cells_of for c in cs) == list(range(n_cells))


def test_seven_cell_layout_is_the_twin():
    lay = ws.layout(7)
    assert np.allclose(lay.cells, wt.CELLS) and np.array_equal(lay.owner, wt.OWNER)
    assert np.allclose(lay.share, wt.SHARE)


def test_state_table_is_closed_under_restore():
    lay = ws.layout(19)
    st = ws.draw_state(np.random.default_rng(3), lay, 4)
    nm = 2 ** 4
    assert st.levels.shape == (nm, 19) and st.full == nm - 1
    assert np.all(st.levels[0] == cf.ON)
    for s in range(nm):
        for g in range(1, nm):
            assert st.restore[s, g - 1] == s & ~g


def test_scale_counts_match_reference_definitions():
    lay = ws.layout(19)
    ss = np.random.SeedSequence(41).spawn(2)
    win = ws.draw_window(ss[0], lay, load_scale=1.6)
    rng = np.random.default_rng(ss[1])
    for _ in range(3):
        st = ws.draw_state(rng, lay, 4)
        bits = ws.served_bits(win, st.levels)
        hl = ws.local_home(win, st)
        cn = at.count_tables(bits, 0, st.restore, hl, lay.share[st.tenants], n_tenants=4)
        S = wt.unpack(bits, win.N)
        x = st.full
        lost = np.flatnonzero(S[0] & ~S[x])
        losses = []
        for u in lost:
            fam = [g for g in range(1, 16) if S[st.restore[x, g - 1], u]]
            closed = [g for g in range(1, 16) if any((q & g) == q for q in fam)]
            losses.append((int(hl[u]), at.minimal_sets(closed)))
        for R in range(1, 16):
            assert cn.E[x, R - 1] == at.harm_to_others(losses, R)
        for t in range(4):
            assert cn.O[x, t] == at.own_account(losses, t)


# ----------------------------------------------------------------------------- the boost menu
def test_boost_menu_shape_and_restores():
    assert stress.C_B == int(np.prod([len(lv) + 1 for lv in cf.CELL_LEVELS]))
    assert np.all(stress.LEVELS_B[stress.BASE_B] == cf.ON)
    assert stress.IN_288.sum() == wt.C
    x = stress.INDEX_B[(stress.BOOST, cf.ON, cf.OFF, cf.ON, cf.ON, stress.BOOST, cf.ON)]
    y = stress.RESTORE_B[x, (1 << 0) - 1]                            # restore T0: cells 0 and 1 back on
    assert tuple(stress.LEVELS_B[y]) == (cf.ON, cf.ON, cf.OFF, cf.ON, cf.ON, stress.BOOST, cf.ON)


def test_boost_free_settings_equal_the_ordinary_menu():
    w = busy_window(seed=5)
    P = wt.draw_power(np.random.default_rng(1), w.n_in, w.n_out)
    rho = wt.baseline_use(P)
    bb = stress.served_boost(P, rho)
    b0, _ = wt.served_tables(P, wt.LEVELS, rho, wt.N0, wt.NEED_SCALE, wt.SINR_MIN, cf.SPECTRAL_CAP, wt.BIAS,
                             wt.PARAMS["se_factor"])
    for x in range(wt.C):
        assert np.array_equal(bb[stress.INDEX_B[tuple(int(v) for v in wt.LEVELS[x])]], b0[x])


def test_grown_power_keeps_the_users_of_scale_one():
    w = busy_window(seed=6)
    ss = np.random.SeedSequence(9)
    Ps = stress.grown_power(ss, w.n_in, w.n_out)
    n1 = Ps[1.0].shape[0]
    assert np.array_equal(Ps[1.25][:n1], Ps[1.0]) and np.array_equal(Ps[1.5][:n1], Ps[1.0])
    assert Ps[1.5].shape[0] > Ps[1.25].shape[0] > n1


# ----------------------------------------------------------------------------- the four ways to check groups
def test_compare_state_never_looser_and_exact_search_agrees():
    w = busy_window(seed=7)
    cn = at.placement_counts(w.truth)
    S = wt.unpack(w.truth.bits, w.truth.N)
    n = 0
    for x in range(wt.C):
        if x == wt.BASE or cn.L[x] == 0:
            continue
        r = wp.compare_state(S, wt.BASE, wt.RESTORE, x, w.truth.home, wt.SHARE, cn, cn.N, cn.Nt)
        assert not (r["ledger"] and not r["direct"])
        assert abs(r["milp_over"] - r["enum_over"]) <= 1e-6 * max(1.0, r["enum_over"])
        assert r["direct"] == (r["enum_over"] <= 1e-9)
        if not r["single"]:
            assert not r["direct"]
        n += 1
        if n >= 60:
            break
    assert n > 0


def test_summary_counts():
    recs = [dict(lost=3, near=True, direct=True, ledger=False, single=True, od=0, theta=1.2),
            dict(lost=5, near=False, direct=False, ledger=False, single=True, od=2, theta=3.0),
            dict(lost=0)]
    s = wp.summarise_rq2(recs)
    assert s["states"] == 2 and s["near"] == 1 and s["ledger_looser"] == 0
    assert s["ledger_extra_refusals_near"] == 1 and s["group_changes_decision"] == 1


# ----------------------------------------------------------------------------- pricing by arrival and the trap
def _toy_counts():
    """Two tenants on the 7-cell menu shape is too large for a hand case; use a busy window instead."""
    return at.placement_counts(busy_window(seed=8).truth)


def test_r4_charges_added_loss_on_two_accounts():
    cn = _toy_counts()
    for x in (wt.set_level(wt.BASE, 2, cf.OFF), wt.set_level(wt.BASE, 0, cf.SHED)):
        t = int(wt.OWNER[np.flatnonzero(wt.LEVELS[x] != cf.ON)[0]])
        other, own = wp.r4_charge(cn, wt.BASE, x, t)
        assert other + own == cn.L[x]
        assert own == cn.LH[x, t]


def test_trap_search_records_are_consistent():
    cn = _toy_counts()
    tr = wp.trap_search(cn)
    for key in ("best_admitted", "best_any"):
        r = tr[key]
        if r["multiple"] > 0:
            xa = wt.set_level(wt.BASE, *r["attacker_change"])
            assert cn.L[xa] == 0                                     # pricing by arrival charged the attacker nothing
            y = wt.set_level(xa, *r["honest_change"])
            assert abs(r["multiple"] - cn.E[y, (1 << r["attacker"]) - 1] / (wt.SHARE[r["attacker"]] * cn.N)) < 1e-9
            if r["multiple"] > 1:
                assert not r["direct_admits"]                        # the restore rule refuses the trap's state
    assert tr["best_admitted"]["multiple"] <= tr["best_any"]["multiple"]


# ----------------------------------------------------------------------------- P3 and P5
def test_p3_fails_when_either_change_alone_cuts_the_users():
    """Figure 3(c): either of two changes alone cuts the same users, so only restoring both rescues them. Each
    tenant's count is zero and the pair's count is the whole loss."""
    U = 40
    served = lambda q: np.ones(U, bool) if q == 0b11 else np.zeros(U, bool)
    bits, base, restore, full = at.toy_menu(2, served, U)
    home = np.full(U, 2)                                              # users of a third tenant with no change
    cn = at.count_tables(bits, base, restore, home, np.array([0.5, 0.5]), n_tenants=2)
    assert cn.E[full, 0] == 0 and cn.E[full, 1] == 0 and cn.E[full, 2] == U
    assert cn.OD[full] == U


def test_p5_attacker_adds_only_users_it_can_rescue_in_a_monotone_window():
    w = busy_window(seed=9)
    cn = at.placement_counts(w.truth)
    S = wt.unpack(w.truth.bits, w.truth.N)
    viol = added = 0
    for x in range(wt.C):
        if cn.NM[x] > 0:
            continue                                                  # P5's last claim needs monotone rescue
        for a in range(wt.NT):
            for h in range(wt.NT):
                if a != h:
                    r = wp.p5_added_users(S, cn, x, a, h, w.truth.home)
                    added += r["added"]
                    viol += r["not_rescuable"]
    assert viol == 0


# ----------------------------------------------------------------------------- the margin rule for the ledger
def test_ledger_need_is_nested_and_zero_counts_pass():
    assert wp.ledger_need(np.zeros(16), 0.1) == np.inf
    th = np.array([0.4, 0.6, 0.5, 0.5])
    need = wp.ledger_need(th, 0.05)
    assert need > 0
    for m in (0.0, need * 0.5, need):
        assert th.mean() + m * (th.std(ddof=1) + 0.05) <= 1 + 1e-12
    assert th.mean() + (need + 0.01) * (th.std(ddof=1) + 0.05) > 1


def test_margin_open_point_rows_and_comparison():
    w = busy_window(seed=10, K=4)
    rows = wp.margin_open_point(w.bank)
    assert rows and all(np.isfinite(r["need_O"]) or r["need_O"] == np.inf for r in rows)
    cmp = wp.compare_margin_rules([rows])
    assert cmp["states"] == len(rows) and len(cmp["looser_by_step"]) == len(cf.MARGIN_GRID)


def test_combined_check_follows_the_exact_search_when_the_ledger_refuses():
    rows = [dict(ledger=True, direct=True, near=True, milp_ok=True, milp_over=0.0, enum_over=0.0, seconds_ledger=0.01),
            dict(ledger=False, direct=True, near=True, milp_ok=True, milp_over=0.0, enum_over=0.0, seconds_ledger=0.01,
                 seconds_milp=0.2),
            dict(ledger=False, direct=False, near=False, milp_ok=True, milp_over=3.5, enum_over=3.5, seconds_ledger=0.01,
                 seconds_milp=0.1),
            dict(ledger=False, direct=True, near=True, milp_ok=False, milp_over=float("nan"), enum_over=0.0,
                 seconds_ledger=0.01, seconds_enum=0.05)]
    assert [wp.combined_admits(r) for r in rows] == [True, True, False, True]
    s = wp.summarise_combined(rows)
    assert s["combined_looser"] == 0 and s["combined_extra_refusals"] == 0 and s["exact_search_calls"] == 3
    assert abs(s["seconds_combined_max"] - 0.21) < 1e-9
