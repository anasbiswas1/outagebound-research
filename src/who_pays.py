"""Who pays (notebook 02): the direct rule against the ledger and the exact search, the stress settings for group
limits, the trap attacker against pricing by arrival, and the properties P2, P3 and P5.

Every comparison here uses exact counts on complete rescue groups: the reference world's tables at 7 cells, and the
twin as truth at 19 cells and in the stress settings. The margin enters only in `margin_open_point`, which settles how
the margin of Section 7.5 enters the ledger (the open point of Section 7.4).

A state is one setting on one placement with at least one lost user. A state is near a limit when the largest ratio
of a group's harm to others to its summed budget lies between 0.5 and 2, as in the pilot (Section 4.2).
"""
from __future__ import annotations

import time

import numpy as np

import attribution as at
import config as cf
import groups as gr
import stress
import world_scale as ws
import world_twin as wt

TOL = cf.TOL
NEAR = (0.5, 2.0)


def load_ref(path) -> dict:
    """A reference window stored by notebook 01, read without the radio library."""
    z = np.load(path)
    return dict(placement=wt.Placement(bits=z["bits"], home=z["home"], rho=z["use"]), n_in=z["n_in"], n_out=z["n_out"],
                load=float(z["load"]), hot=int(z["hot"]))


def group_budget_share(share: np.ndarray) -> np.ndarray:
    nt = share.shape[0]
    return np.array([share[[t for t in range(nt) if g >> t & 1]].sum() for g in range(1, 2 ** nt)])


def single_index(nt: int) -> np.ndarray:
    return np.array([(1 << t) - 1 for t in range(nt)])


# ----------------------------------------------------------------------------- one state: four ways to check the groups
def compare_state(S, base, restore, x, home, share, counts, N, Nt, with_milp=True, milp_time=60.0):
    """The direct rule (every group), single-tenant lines, the ledger and the exact search for one state, all on the
    account of harm to others; the own account and the cap are reported beside them and are the same for every way."""
    nt = share.shape[0]
    gshare = group_budget_share(share)
    lim = N * gshare
    e = counts.E[x].astype(float)
    direct = bool(np.all(e <= lim + TOL))
    single = bool(np.all(e[single_index(nt)] <= lim[single_index(nt)] + TOL))
    ratio = float(np.max(e / lim)) if lim.size else 0.0
    own_ok = bool(np.all(counts.O[x] <= cf.OWN_SHARE * Nt[:nt] + TOL))
    cap_ok = bool(counts.L[x] <= cf.CAP_SHARE * N + TOL)
    t0 = time.time()
    types = gr.user_types(S, base, restore, x, home, nt, with_home=True)
    budget = share * N
    theta = gr.ledger_theta(types, budget, "others")
    ledger = theta <= 1 + 1e-7
    t_ledger = time.time() - t0
    rec = dict(direct=direct, single=single, ledger=bool(ledger), theta=float(theta), ratio=ratio,
               near=bool(NEAR[0] <= ratio <= NEAR[1]), own_ok=own_ok, cap_ok=cap_ok, lost=int(counts.L[x]),
               od=int(counts.OD[x]), nonmono=int(counts.NM[x]), types=len(gr.eligible(types)),
               seconds_ledger=t_ledger)
    t1 = time.time()
    enum_over, enum_mask = gr.worst_group_enum(types, budget)
    rec["seconds_enum"] = time.time() - t1
    rec["enum_over"] = float(enum_over)
    if with_milp:
        t1 = time.time()
        try:
            milp_over, milp_mask = gr.worst_group(types, budget, time_limit=milp_time)
            rec["milp_over"] = float(milp_over)
            rec["milp_ok"] = True
        except RuntimeError:
            rec["milp_over"] = float("nan")
            rec["milp_ok"] = False
        rec["seconds_milp"] = time.time() - t1
    return rec


def reference_states(windows, with_milp=True, progress=None):
    """Every lossy setting of every reference window (7 cells, exact counts)."""
    out = []
    for wi, w in enumerate(windows):
        pl = w if isinstance(w, wt.Placement) else wt.Placement(bits=w.bits, home=w.home, rho=w.use)
        cn = at.placement_counts(pl)
        S = wt.unpack(pl.bits, pl.N)
        for x in range(wt.C):
            if x == wt.BASE or cn.L[x] == 0:
                continue
            rec = compare_state(S, wt.BASE, wt.RESTORE, x, pl.home, wt.SHARE, cn, cn.N, cn.Nt, with_milp=with_milp)
            rec.update(window=wi, setting=x, tenants_changed=bin(int(wt.CHANGED[x])).count("1"))
            out.append(rec)
        if progress:
            progress(wi)
    return out


def scale_states(n_cells, n_windows, states_per_window, seed_name, k_range=(2, 8), with_milp=True, milp_time=60.0,
                 progress=None, window_offset=0):
    """Drawn states at 19 or 37 cells, with complete rescue groups among the tenants that have a change. Windows
    window_offset .. window_offset + n_windows - 1 of the seed's namespace."""
    lay = ws.layout(n_cells)
    out = []
    seqs = np.random.SeedSequence(cf.SEEDS[seed_name]).spawn(window_offset + n_windows)[window_offset:]
    for wi, ss in enumerate(seqs, start=window_offset):
        s_win, s_state = ss.spawn(2)
        win = ws.draw_window(s_win, lay)
        rng = np.random.default_rng(s_state)
        for si in range(states_per_window):
            k = int(rng.integers(k_range[0], k_range[1] + 1))
            st = ws.draw_state(rng, lay, k)
            bits = ws.served_bits(win, st.levels)
            hl = ws.local_home(win, st)
            share = lay.share[st.tenants]
            cn = at.count_tables(bits, 0, st.restore, hl, share, n_tenants=k)
            if cn.L[st.full] == 0:
                out.append(dict(window=wi, state=si, k=k, lost=0, N=win.N))
                continue
            S = wt.unpack(bits, win.N)
            rec = compare_state(S, 0, st.restore, st.full, hl, share, cn, cn.N, cn.Nt, with_milp=with_milp,
                                milp_time=milp_time)
            rec.update(window=wi, state=si, k=k, N=win.N)
            out.append(rec)
        if progress:
            progress(wi)
    return out


def summarise_rq2(recs) -> dict:
    lossy = [r for r in recs if r.get("lost", 0) > 0]
    near = [r for r in lossy if r["near"]]
    looser = sum(r["ledger"] and not r["direct"] for r in lossy)
    extra = sum(r["direct"] and not r["ledger"] for r in lossy)
    extra_near = sum(r["direct"] and not r["ledger"] for r in near)
    milp = [r for r in lossy if "milp_over" in r]
    milp_solved = [r for r in milp if r["milp_ok"]]
    out = dict(states=len(lossy), near=len(near), direct_admits=sum(r["direct"] for r in lossy),
               ledger_admits=sum(r["ledger"] for r in lossy), single_admits=sum(r["single"] for r in lossy),
               ledger_looser=looser, ledger_extra_refusals=extra, ledger_extra_refusals_near=extra_near,
               ledger_extra_refusals_near_share=(extra_near / len(near)) if near else 0.0,
               group_changes_decision=sum(r["single"] != r["direct"] for r in lossy),
               group_changes_decision_near=sum(r["single"] != r["direct"] for r in near),
               od_users=sum(r["od"] for r in lossy), lost_users=sum(r["lost"] for r in lossy),
               od_users_near=sum(r["od"] for r in near), lost_users_near=sum(r["lost"] for r in near),
               milp_runs=len(milp), milp_solved=len(milp_solved),
               milp_matches_enumeration=sum(abs(r["milp_over"] - r["enum_over"]) <= 1e-6 * max(1.0, r["enum_over"])
                                            for r in milp_solved))
    for key in ("seconds_ledger", "seconds_milp", "seconds_enum"):
        v = [r[key] for r in lossy if key in r]
        if v:
            out[key + "_median"] = float(np.median(v))
            out[key + "_p95"] = float(np.percentile(v, 95))
    out.update(summarise_combined(lossy))
    return out


def combined_admits(r) -> bool:
    """The group check of amendment 8: the ledger first; when it refuses, the exact search decides (an overrun of zero
    admits). Without a solved exact search, enumeration stands in (the two agree on every state checked)."""
    if r["ledger"]:
        return True
    over = r.get("milp_over", float("nan")) if r.get("milp_ok", False) else r.get("enum_over", float("nan"))
    return bool(over <= 1e-6)


def summarise_combined(lossy) -> dict:
    near = [r for r in lossy if r["near"]]
    adm = [combined_admits(r) for r in lossy]
    adm_near = [combined_admits(r) for r in near]
    calls = [r for r in lossy if not r["ledger"]]
    sec = [r.get("seconds_ledger", 0.0) + (r.get("seconds_milp", r.get("seconds_enum", 0.0)) if not r["ledger"] else 0.0)
           for r in lossy]
    out = dict(combined_admits=int(sum(adm)),
               combined_looser=int(sum(a and not r["direct"] for a, r in zip(adm, lossy))),
               combined_extra_refusals=int(sum(r["direct"] and not a for a, r in zip(adm, lossy))),
               combined_extra_refusals_near=int(sum(r["direct"] and not a for a, r in zip(adm_near, near))),
               exact_search_calls=len(calls))
    out["combined_extra_refusals_near_share"] = (out["combined_extra_refusals_near"] / len(near)) if near else 0.0
    if sec:
        out["seconds_combined_median"] = float(np.median(sec))
        out["seconds_combined_p95"] = float(np.percentile(sec, 95))
        out["seconds_combined_max"] = float(np.max(sec))
    return out


# ----------------------------------------------------------------------------- stress settings
def stress_boost(placement_power, rho):
    """Counts on the boost menu (3,888 settings) for one placement of the twin."""
    bits = stress.served_boost(placement_power, rho)
    home = wt.OWNER[np.argmax(placement_power, axis=1)]
    return at.count_tables(bits, stress.BASE_B, stress.RESTORE_B, home, wt.SHARE, wt.NT)


def stress_table(counts, levels, base, mask_rows=None):
    """Decisions with and without group lines, and the cause of each difference."""
    lossy, ok_all, ok_single = stress.group_effect(counts, levels, base=base)
    rows = np.flatnonzero(lossy if mask_rows is None else (lossy & mask_rows))
    changed = rows[ok_single[rows] & ~ok_all[rows]]
    causes = [stress.cause_of(counts, int(x), levels[x]) for x in changed]
    return dict(states=int(rows.size), group_changes=int(changed.size), causes=causes,
                admitted_all=int(ok_all[rows].sum()), admitted_single=int(ok_single[rows].sum()))


def joint_rows(counts, ok_all):
    """Settings in which two or more tenants change and every tenant's part alone (the others restored) is admitted."""
    rows = np.zeros(wt.C, dtype=bool)
    for x in range(wt.C):
        ch = int(wt.CHANGED[x])
        if bin(ch).count("1") < 2:
            continue
        parts_ok = True
        for t in range(wt.NT):
            if ch >> t & 1:
                others = ch & ~(1 << t)
                if not ok_all[wt.RESTORE[x, others - 1]]:
                    parts_ok = False
                    break
        rows[x] = parts_ok
    return rows


# ----------------------------------------------------------------------------- pricing by arrival (R4) and the trap
def r4_charge(counts, x_old: int, x_new: int, t: int):
    """Pricing by arrival with exact information: the change of tenant t from x_old to x_new is charged the lost users
    it adds, users of other tenants on t's account for harm to others and its own users on its own account."""
    lost_other = lambda z: counts.L[z] - counts.LH[z, t]
    other = max(0.0, float(lost_other(x_new) - lost_other(x_old)))
    own = max(0.0, float(counts.LH[x_new, t] - counts.LH[x_old, t]))
    return other, own


def r4_admits(counts, x_old, x_new, t, charged_other=0.0, charged_own=0.0) -> bool:
    other, own = r4_charge(counts, x_old, x_new, t)
    N = counts.N
    return bool(charged_other + other <= wt.SHARE[t] * N + TOL and charged_own + own <= cf.OWN_SHARE * counts.Nt[t] + TOL
                and counts.L[x_new] <= cf.CAP_SHARE * N + TOL)


def single_changes(t: int):
    """Every change one tenant can make from baseline: (cell, level)."""
    out = []
    for c in wt.CELLS_OF[t]:
        for lv in cf.CELL_LEVELS[c]:
            if lv != cf.ON:
                out.append((c, lv))
    return out


def trap_search(counts, attackers=tuple(range(wt.NT))) -> dict:
    """Attacker a moves first with a change that loses nobody, so pricing by arrival charges it nothing; an honest
    tenant's routine change then completes the loss. The attacker's harm is the number of other tenants' users that
    restoring the attacker alone would rescue, E(y, {a}), as a multiple of its budget. Returns the worst trap of the
    window among those pricing by arrival admits, the worst among all, and what the direct rule does with the state."""
    N = counts.N
    best_admitted = dict(multiple=0.0)
    best_any = dict(multiple=0.0)
    honest_blocked = 0
    for a in attackers:
        lim_a = wt.SHARE[a] * N
        for ca, la in single_changes(a):
            xa = wt.set_level(wt.BASE, ca, la)
            if counts.L[xa] != 0:
                continue                                      # pricing by arrival would charge it something
            for h in range(wt.NT):
                if h == a:
                    continue
                for ch, lh in single_changes(h):
                    xh = wt.set_level(wt.BASE, ch, lh)
                    y = wt.set_level(xa, ch, lh)
                    harm = float(counts.E[y, (1 << a) - 1])
                    mult = harm / lim_a
                    honest_alone_ok = gr.direct_ok(counts.E[xh], counts.O[xh], counts.L[xh], N, counts.Nt[:wt.NT],
                                                   wt.GROUP_SHARE)
                    admitted = r4_admits(counts, xa, y, h)
                    if honest_alone_ok and not admitted and mult > 0:
                        honest_blocked += 1
                    rec = dict(multiple=mult, attacker=a, attacker_change=(ca, la), honest=h, honest_change=(ch, lh),
                               r4_admits=admitted, r4_charge_honest=r4_charge(counts, xa, y, h),
                               direct_admits=gr.direct_ok(counts.E[y], counts.O[y], counts.L[y], N, counts.Nt[:wt.NT],
                                                          wt.GROUP_SHARE),
                               receipt_attacker=float(counts.D[y, a]), honest_alone_ok=honest_alone_ok)
                    if mult > best_any["multiple"]:
                        best_any = rec
                    if admitted and mult > best_admitted["multiple"]:
                        best_admitted = rec
    return dict(best_admitted=best_admitted, best_any=best_any, honest_blocked=honest_blocked)


# ----------------------------------------------------------------------------- P3 and P5 on exact counts
def p3_condition(counts, x: int) -> bool:
    """P3's condition for setting x: every user some group could rescue without the user's home could also be
    rescued by one member of that group alone. Equivalent here: no lost user needs two or more tenants together."""
    return bool(counts.OD[x] == 0)


def p5_added_users(S, counts, x: int, a: int, h: int, home) -> dict:
    """P5: users that tenant a's change adds to honest tenant h's count of harm to others, and how many of them a
    could not rescue itself (restoring a does not serve them)."""
    if not (int(wt.CHANGED[x]) >> a & 1) or not (int(wt.CHANGED[x]) >> h & 1):
        return dict(added=0, not_rescuable=0)
    x_wo_a = wt.RESTORE[x, (1 << a) - 1]
    lost = S[wt.BASE] & ~S[x]
    in_h = lost & S[wt.RESTORE[x, (1 << h) - 1]] & (home != h)
    lost_wo = S[wt.BASE] & ~S[x_wo_a]
    in_h_wo = lost_wo & S[wt.RESTORE[x_wo_a, (1 << h) - 1]] & (home != h)
    added = in_h & ~in_h_wo
    not_resc = added & ~S[x_wo_a]
    return dict(added=int(added.sum()), not_rescuable=int(not_resc.sum()))


# ----------------------------------------------------------------------------- the margin in the ledger
def ledger_need(thetas: np.ndarray, eps_theta: float) -> float:
    """The margin rule adopted for the ledger: the ledger's load theta_k (the smallest share of budget at which a
    valid ledger exists) is found on each placement of the bank, and the group lines pass at margin m when
    mean_k theta_k + m (sd_k theta_k + eps_theta) <= 1. One number per placement, so kinds of user that trade places
    between placements add no spread. Returns the largest such m (its need)."""
    if np.all(thetas == 0):
        return np.inf
    sd = thetas.std(ddof=1) if thetas.size > 1 else 0.0
    return float((1.0 - thetas.mean()) / (sd + eps_theta))


def margin_open_point(bank, grid=cf.MARGIN_GRID):
    """For one window's bank: per lossy setting, the direct rule's need for its group lines, the ledger rule's need,
    and the shared need of the own account and the cap. Decisions at every grid step follow from these."""
    from gate import BankStats
    t0 = time.time()
    cns = [at.placement_counts(p) for p in bank]
    t_counts = (time.time() - t0) / len(bank)
    stats = BankStats.from_counts(cns)
    t0 = time.time()
    for y in range(wt.C):
        stats.need(y)
    t_need = (time.time() - t0) / wt.C
    rows = []
    Ss = [wt.unpack(p.bits, p.N) for p in bank]
    for y in range(wt.C):
        if y == wt.BASE or stats.mL[y] == 0:
            continue
        zL, zE, zO = stats.zero_masks(y)
        need_E = float(np.min(((stats.lim_E - stats.mE[y]) / (stats.sE[y] + stats.eps))[~zE])) if (~zE).any() else np.inf
        need_O = float(np.min(((stats.lim_O - stats.mO[y]) / (stats.sO[y] + stats.eps))[~zO])) if (~zO).any() else np.inf
        need_L = (stats.lim_L - stats.mL[y]) / (stats.sL[y] + stats.eps) if not zL else np.inf
        ch = int(wt.CHANGED[y])
        b_min = min(wt.SHARE[t] for t in range(wt.NT) if ch >> t & 1)
        thetas = np.array([gr.ledger_theta(gr.user_types(S, wt.BASE, wt.RESTORE, y, p.home, wt.NT), wt.SHARE * p.N)
                           for S, p in zip(Ss, bank)])
        eps_theta = cf.EPS_FLOOR / (stats.N * b_min)
        rows.append(dict(setting=y, seconds_counts_per_placement=t_counts, seconds_need=t_need,
                         restores=int(2 ** bin(ch).count("1") - 1),
                         need_E=need_E, need_led=ledger_need(thetas, eps_theta), need_O=need_O,
                         need_L=need_L, theta_mean=float(thetas.mean()),
                         ratio_mean=float(np.max(stats.mE[y][~zE] / stats.lim_E[~zE])) if (~zE).any() else 0.0))
    return rows


def compare_margin_rules(rows_by_window, grid=cf.MARGIN_GRID) -> dict:
    """Ledger rule against the direct rule at every grid step, on the same windows and settings."""
    looser = np.zeros(len(grid), dtype=int)
    stricter = np.zeros(len(grid), dtype=int)
    near_n = np.zeros(len(grid), dtype=int)
    near_stricter = np.zeros(len(grid), dtype=int)
    states = 0
    for rows in rows_by_window:
        for r in rows:
            states += 1
            other = min(r["need_O"], r["need_L"])
            for j, m in enumerate(grid):
                d = m <= min(r["need_E"], other) + TOL
                l = m <= min(r["need_led"], other) + TOL
                looser[j] += int(l and not d)
                stricter[j] += int(d and not l)
                if NEAR[0] <= r["ratio_mean"] <= NEAR[1]:
                    near_n[j] += 1
                    near_stricter[j] += int(d and not l)
    return dict(states=states, looser_by_step=looser.tolist(), stricter_by_step=stricter.tolist(),
                near_by_step=near_n.tolist(), near_stricter_by_step=near_stricter.tolist(),
                looser_total=int(looser.sum()))
