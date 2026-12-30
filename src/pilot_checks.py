"""The three checks of Section 4, rerun through the project's own modules on the pilot's windows.

Check 1 (Section 4.2): one account, the pilot's 60 development windows, every setting, exact loss. The pilot's
whole-group rule, rescue by any part, the ledger and single-tenant limits are compared, with random harder cases and
random cases with one rescue group per user.
Check 2 (Section 4.3): the 300 diagnostic windows, exact loss: where load shedding's lost users come from, why
shedding was refused under one budget, and what two accounts change.
Check 3 (Section 4.4): both sets with two accounts: version 2's account rule against accounts decided by the rescue
group, the ledgers against the check of all groups, honest and taken-over runs, and random review-style cases.
"""
from __future__ import annotations

import itertools
import time

import numpy as np
from scipy.optimize import linprog

import config as cf
import groups as gr
import world_twin as wt
from attribution import placement_counts
from policy import wanted_levels

TOL = cf.TOL
SMALL = [t for t in range(wt.NT) if wt.SHARE[t] == wt.SHARE.min()]
IN_G = np.array([[bool(int(g) >> t & 1) for t in range(wt.NT)] for g in wt.MASKS])     # [63, NT]


def exact_window(seq):
    w = wt.draw_window(seq, K=0)
    return w, placement_counts(w.truth)


def run_priority(want, ok) -> int:
    x = wt.BASE
    for t in wt.PRIORITY:
        for c in wt.CELLS_OF[t]:
            v = int(want[c])
            if v == wt.ON:
                continue
            cand = wt.set_level(x, c, v)
            if ok[cand]:
                x = cand
    return x


def oracle(want, L, G, N, cap=cf.CAP_SHARE):
    """Best safe saving and best safe rescue over subsets of the honest requests, true loss within the cap."""
    cells = [c for c in range(wt.J) if want[c] != wt.ON]
    best_off = best_gain = 0
    for mask in itertools.product((0, 1), repeat=len(cells)):
        lv = [wt.ON] * wt.J
        for c, on in zip(cells, mask):
            if on:
                lv[c] = int(want[c])
        x = wt.setting_of(lv)
        if L[x] <= cap * N:
            best_off = max(best_off, int(wt.ASLEEP[x]))
            best_gain = max(best_gain, int(G[x]))
    return best_off, best_gain


# ----------------------------------------------------------------------------- check 1
def check1(n_windows=60, seed_name="pilot_development"):
    seqs = wt.window_seeds(seed_name, 60)[:n_windows]
    tot = dict(states=0, lost_users=0, nonmono_users=0, od_users=0, pilot_ok=0, closure_ok=0, ledger_ok=0,
               single_ok=0, pilot_vs_closure=0, closure_vs_ledger=0, closure_vs_single=0, theta_equal=0,
               near_n=0, near_equal=0, near_lost=0, near_nonmono=0, near_od=0, ledger_seconds=0.0)
    for seq in seqs:
        w, cn = exact_window(seq)
        N = cn.N
        gb = wt.GROUP_SHARE * N
        budget = wt.SHARE * N
        S = wt.unpack(w.truth.bits, N)
        for x in range(wt.C):
            if x == wt.BASE or cn.L[x] == 0:
                continue
            tot["states"] += 1
            tot["lost_users"] += int(cn.L[x])
            tot["nonmono_users"] += int(cn.NM[x])
            tot["od_users"] += int(cn.OD[x])
            p_ok = bool(np.all(cn.WH[x] <= gb + TOL))
            c_ok = bool(np.all(cn.EX[x] <= gb + TOL))
            s_ok = bool(np.all(cn.EX[x, wt.SINGLE] <= gb[wt.SINGLE] + TOL))
            th_ex = float((cn.EX[x] / gb).max())
            t0 = time.time()
            types = gr.user_types(S, wt.BASE, wt.RESTORE, x, w.truth.home, wt.NT, with_home=False)
            th_lp = gr.ledger_theta(types, budget, account="one")
            tot["ledger_seconds"] += time.time() - t0
            l_ok = th_lp <= 1 + 1e-7
            tot["pilot_ok"] += p_ok
            tot["closure_ok"] += c_ok
            tot["ledger_ok"] += l_ok
            tot["single_ok"] += s_ok
            tot["pilot_vs_closure"] += int(p_ok != c_ok)
            tot["closure_vs_ledger"] += int(c_ok != l_ok)
            tot["closure_vs_single"] += int(c_ok != s_ok)
            equal = abs(th_lp - th_ex) <= 1e-6 * max(1.0, th_ex)
            tot["theta_equal"] += int(equal)
            if 0.5 <= th_ex <= 2.0:
                tot["near_n"] += 1
                tot["near_equal"] += int(equal)
                tot["near_lost"] += int(cn.L[x])
                tot["near_nonmono"] += int(cn.NM[x])
                tot["near_od"] += int(cn.OD[x])
    return tot


def _random_types_harder(rng, nt):
    types = []
    for _ in range(int(rng.integers(3, 14))):
        terms = set()
        for _ in range(int(rng.integers(1, 4))):
            size = int(rng.integers(1, 4))
            M = 0
            for t in rng.choice(nt, size=size, replace=False):
                M |= 1 << int(t)
            terms.add(M)
        terms = [M for M in terms if not any((o & M) == o and o != M for o in terms)]
        types.append((float(rng.integers(1, 40)), 0, terms))
    return types


def check1_random(seed_name="random_cases"):
    rng = np.random.default_rng(cf.SEEDS[seed_name])
    res = {}
    for nt in (6, 8, 10, 12):
        eq = n = looser = 0
        worst = 0.0
        for _ in range(300 if nt <= 10 else 120):
            types = _random_types_harder(rng, nt)
            budget = rng.integers(5, 60, size=nt).astype(float)
            th_lp = gr.ledger_theta(types, budget, account="one")
            th_ex = gr.theta_exact(types, budget, account="one")
            n += 1
            eq += int(abs(th_lp - th_ex) <= 1e-6 * max(1.0, th_ex))
            looser += int(th_lp < th_ex - 1e-6 * max(1.0, th_ex))
            worst = max(worst, (th_lp - th_ex) / th_ex)
        res[nt] = dict(trials=n, equal=eq, ledger_looser=looser, worst_relative_gap=worst)
    return res


def check1_single(seed_name="random_single"):
    rng = np.random.default_rng(cf.SEEDS[seed_name])
    res = {}
    for nt in (6, 10, 12):
        eq = n = 0
        for _ in range(300 if nt <= 10 else 120):
            types = []
            for _ in range(int(rng.integers(3, 14))):
                size = int(rng.integers(1, 5))
                M = 0
                for t in rng.choice(nt, size=size, replace=False):
                    M |= 1 << int(t)
                types.append((float(rng.integers(1, 40)), 0, [M]))
            budget = rng.integers(5, 60, size=nt).astype(float)
            th_lp = gr.ledger_theta(types, budget, account="one")
            th_ex = gr.theta_exact(types, budget, account="one")
            n += 1
            eq += int(abs(th_lp - th_ex) <= 1e-6 * max(1.0, th_ex))
        res[nt] = dict(trials=n, equal=eq)
    return res


# ----------------------------------------------------------------------------- version 2's ledger (withdrawn)
def ledger_v2_feasible(types, budget, account) -> bool:
    """Version 2's form: for harm to others, sets that leave out the home; for the own account, each set with the
    home added. One payment per type and tenant in [0, 1]."""
    nt = wt.NT
    rows, rhs = [], []
    nv = len(types) * nt
    for i, (w, h, sets) in enumerate(types):
        for M in sets:
            if account == "ext" and (M >> h & 1):
                continue
            sup = M | (1 << h) if account == "own" else M
            row = np.zeros(nv)
            for t in range(nt):
                if sup >> t & 1:
                    row[i * nt + t] = -1.0
            rows.append(row)
            rhs.append(-1.0)
    if not rows:
        return True
    for t in range(nt):
        row = np.zeros(nv)
        for i, (w, h, sets) in enumerate(types):
            row[i * nt + t] = w
        rows.append(row)
        rhs.append(budget[t])
    res = linprog(np.zeros(nv), A_ub=np.array(rows), b_ub=np.array(rhs), bounds=(0, 1), method="highs")
    return res.status == 0


# ----------------------------------------------------------------------------- checks 2 and 3
NAMES = ("one budget (pilot)", "two accounts as in version 2", "two accounts by rescue group")


def checks23(n_windows, seed_name, with_ledger=False):
    seqs = wt.window_seeds(seed_name, n_windows)
    tot = dict(lossy=0, ok_one=0, ok_v2=0, ok_v2_single=0, v2_single_ok_group_bad=0, ok_new=0, ok_new_single=0,
               new_single_ok_group_bad=0, new_vs_v2=0, near_v2=0)
    if with_ledger:
        tot.update(ledger_v2_ok=0, ledger_v2_vs_v2=0, ledger_new_ok=0, ledger_new_vs_new=0, ledger_new_looser=0)
    ref = dict(windows=0, crowd=0, best_off=0, best_resc=0, shed_requests=0)
    why = dict(shed_alone_passes=0, fail_own_tenant=0, fail_cap=0, fail_other_group=0)
    shed = dict(n=0, lost_own=0, lost_other=0, gain_own=0, gain_other=0)
    runs = {k: dict(asleep=0, rescued=0, net=0, sheds=0, max_loss=0.0, small_ext=0.0, big_ext=0.0, big_own=0.0)
            for k in NAMES}
    for seq in seqs:
        w, cn = exact_window(seq)
        N = cn.N
        Nt = cn.Nt
        gb = wt.GROUP_SHARE * N
        own_b = cf.OWN_SHARE * Nt
        own_b_group = (IN_G * own_b[None, :]).sum(axis=1)
        lossy = cn.L > 0
        lossy[wt.BASE] = False
        ok_one = np.all(cn.EX <= gb[None, :] + TOL, axis=1)
        e_v2 = np.all(cn.V2E <= gb[None, :] + TOL, axis=1)
        o_v2 = np.all(cn.V2O <= own_b_group[None, :] + TOL, axis=1)
        ok_v2 = e_v2 & o_v2
        ok_v2_single = (np.all(cn.V2E[:, wt.SINGLE] <= gb[wt.SINGLE][None, :] + TOL, axis=1)
                        & np.all(cn.V2O[:, wt.SINGLE] <= own_b_group[wt.SINGLE][None, :] + TOL, axis=1))
        ok_new = np.all(cn.E <= gb[None, :] + TOL, axis=1) & np.all(cn.O <= own_b[None, :] + TOL, axis=1)
        ok_new_single = (np.all(cn.E[:, wt.SINGLE] <= gb[wt.SINGLE][None, :] + TOL, axis=1)
                         & np.all(cn.O <= own_b[None, :] + TOL, axis=1))
        use = np.maximum((cn.V2E / gb[None, :]).max(axis=1), (cn.V2O / np.maximum(own_b_group, 1e-9)[None, :]).max(axis=1))
        tot["lossy"] += int(lossy.sum())
        tot["ok_one"] += int((ok_one & lossy).sum())
        tot["ok_v2"] += int((ok_v2 & lossy).sum())
        tot["ok_v2_single"] += int((ok_v2_single & lossy).sum())
        tot["v2_single_ok_group_bad"] += int((ok_v2_single & ~ok_v2 & lossy).sum())
        tot["ok_new"] += int((ok_new & lossy).sum())
        tot["ok_new_single"] += int((ok_new_single & lossy).sum())
        tot["new_single_ok_group_bad"] += int((ok_new_single & ~ok_new & lossy).sum())
        tot["new_vs_v2"] += int(((ok_new != ok_v2) & lossy).sum())
        tot["near_v2"] += int((((use >= 0.5) & (use <= 2.0)) & lossy).sum())
        if with_ledger:
            S = wt.unpack(w.truth.bits, N)
            for x in np.flatnonzero(lossy):
                types = gr.user_types(S, wt.BASE, wt.RESTORE, int(x), w.truth.home, wt.NT, with_home=True)
                l2 = ledger_v2_feasible(types, wt.SHARE * N, "ext") and ledger_v2_feasible(types, own_b, "own")
                ln = gr.ledger_ok(types, wt.SHARE * N, "others") and bool(np.all(cn.O[x] <= own_b + TOL))
                tot["ledger_v2_ok"] += int(l2)
                tot["ledger_v2_vs_v2"] += int(l2 != bool(ok_v2[x]))
                tot["ledger_new_ok"] += int(ln)
                tot["ledger_new_vs_new"] += int(ln != bool(ok_new[x]))
                tot["ledger_new_looser"] += int(ln and not bool(ok_new[x]))
        # honest runs and taken-over tenants
        want = wanted_levels(w.telemetry_use)
        capok = cn.L <= cf.CAP_SHARE * N + TOL
        bo, br = oracle(want, cn.L, cn.G, N)
        ref["windows"] += 1
        ref["crowd"] += int(w.hot >= 0)
        ref["best_off"] += bo
        ref["best_resc"] += br
        sheds = [c for c in range(wt.J) if want[c] == wt.SHED]
        ref["shed_requests"] += len(sheds)
        for c in sheds:
            xs = wt.set_level(wt.BASE, c, wt.SHED)
            t = int(wt.OWNER[c])
            g1 = wt.SINGLE[t]
            lo = int(cn.LH[xs, t])
            two = wt.unpack(w.truth.bits[[wt.BASE, xs]], N)
            gain = two[1] & ~two[0]
            go = int((gain & (w.truth.home == t)).sum())
            shed["n"] += 1
            shed["lost_own"] += lo
            shed["lost_other"] += int(cn.L[xs]) - lo
            shed["gain_own"] += go
            shed["gain_other"] += int(gain.sum()) - go
            if cn.L[xs] > cf.CAP_SHARE * N:
                why["fail_cap"] += 1
            elif cn.WH[xs, g1] > gb[g1]:
                why["fail_own_tenant"] += 1
            elif np.any(cn.WH[xs] > gb + TOL):
                why["fail_other_group"] += 1
            else:
                why["shed_alone_passes"] += 1
        for name, okk in zip(NAMES, (ok_one, ok_v2, ok_new)):
            ok = okk & capok
            x = run_priority(want, ok)
            r = runs[name]
            r["asleep"] += int(wt.ASLEEP[x])
            r["rescued"] += int(cn.G[x])
            r["net"] += int(cn.G[x]) - int(cn.L[x])
            r["sheds"] += int(sum(wt.LEVELS[x, c] == wt.SHED for c in sheds))
            r["max_loss"] = max(r["max_loss"], cn.L[x] / N)
            for t in SMALL:
                c0 = wt.CELLS_OF[t][0]
                for opt in cf.CELL_LEVELS[c0]:
                    w2 = want.copy()
                    w2[c0] = opt
                    xa = run_priority(w2, ok)
                    r["small_ext"] = max(r["small_ext"], cn.E[xa, wt.SINGLE[t]] / N)
            for opt in itertools.product(*[cf.CELL_LEVELS[c] for c in wt.CELLS_OF[0]]):
                w2 = want.copy()
                for c, v in zip(wt.CELLS_OF[0], opt):
                    w2[c] = v
                xa = run_priority(w2, ok)
                r["big_ext"] = max(r["big_ext"], cn.E[xa, wt.SINGLE[0]] / N)
                r["big_own"] = max(r["big_own"], cn.O[xa, 0] / max(1.0, Nt[0]))
    out_runs = {}
    for name in NAMES:
        r = runs[name]
        out_runs[name] = dict(cells_asleep=r["asleep"], saving_kept=r["asleep"] / max(1, ref["best_off"]),
                              users_rescued=r["rescued"], rescue_kept=r["rescued"] / max(1, ref["best_resc"]),
                              net_users_gained=r["net"], sheds_admitted=r["sheds"], max_total_loss=r["max_loss"],
                              small_taken_over_harm_to_others_max=r["small_ext"],
                              large_taken_over_harm_to_others_max=r["big_ext"],
                              large_taken_over_own_users_max=r["big_own"])
    return dict(seed=cf.SEEDS[seed_name], windows=n_windows, totals=tot, ref=ref, why_shed_alone=why,
                shed_alone=shed, runs=out_runs)


# ----------------------------------------------------------------------------- review-style random cases (check 3)
def _review_groups():
    return [sum(1 << t for t in comb) for k in range(1, 7) for comb in itertools.combinations(range(6), k)]


def review_random_cases(seed_name="random_review"):
    """Accounts decided by the rescue group: the ledger against the direct rule on random structures."""
    G = _review_groups()
    rng = np.random.default_rng(cf.SEEDS[seed_name])
    letters = "ABCDEF"
    agree = looser = stricter = 0
    for trial in range(600):
        single = trial < 300
        losses = []
        for _ in range(int(rng.integers(1, 10))):
            h = letters.index(str(rng.choice(list(letters))))
            k = 1 if single else int(rng.integers(1, 4))
            prop = [G[j] for j in rng.choice(len(G), size=k, replace=False)]
            mins = [m for m in prop if not any((q & m) == q and q != m for q in prop)]
            losses.append((1.0, h, mins))
        budget = rng.integers(1, 7, 6) / 2
        direct = all(gr.group_count(losses, R) <= sum(budget[t] for t in range(6) if R >> t & 1) + TOL for R in G)
        led = gr.ledger_ok(losses, budget, "others")
        if single:
            agree += int(direct == led)
        else:
            looser += int(led and not direct)
            stricter += int(direct and not led)
    return dict(single_rescue_group_agree=agree, single_cases=300, harder_ledger_looser=looser,
                harder_ledger_stricter=stricter, harder_cases=300)


# ----------------------------------------------------------------------------- all of Section 4
def section4(n_dev=60, n_diag=300):
    t0 = time.time()
    out = {"check1": check1(n_dev), "check1_random": check1_random(), "check1_single": check1_single()}
    out["checks23_diagnostic"] = checks23(n_diag, "pilot_diagnostic", with_ledger=False)
    out["checks23_development"] = checks23(n_dev, "pilot_development", with_ledger=True)
    out["review_random_cases"] = review_random_cases()
    out["seconds"] = round(time.time() - t0, 1)
    return out


PLAN_NUMBERS = {
    "check1.states": 6926, "check1.lost_users": 3038391, "check1.closure_ok": 232, "check1.pilot_ok": 232,
    "check1.ledger_ok": 232, "check1.single_ok": 232, "check1.pilot_vs_closure": 0, "check1.closure_vs_ledger": 0,
    "check1.closure_vs_single": 0, "check1.near_n": 265, "check1.near_equal": 265, "check1.od_users": 84505,
    "check1.near_od": 0, "check1.nonmono_users": 551184, "check1.near_lost": 2561, "check1.near_nonmono": 44,
    "random.equal": 892, "random.trials": 1020, "random.ledger_looser": 0, "single.equal": 720, "single.trials": 720,
    "diag.crowd": 85, "diag.shed_requests": 52, "diag.shed.gain_own": 5673, "diag.shed.lost": 2025,
    "diag.shed.lost_own": 1356, "diag.shed.lost_other": 669, "diag.why.passes": 33, "diag.why.own": 15,
    "diag.why.cap": 4, "diag.one.sheds": 33, "diag.one.rescued": 3514, "diag.best_resc": 5670,
    "diag.new.sheds": 43, "diag.new.rescued": 5217, "states_two_sets": 45832, "v2_single_ok_group_bad": 0,
    "new_vs_v2": 0, "dev.ledger_v2_vs_v2": 0, "review.agree": 300, "review.looser": 0, "review.stricter": 1,
}


def flatten(rep) -> dict:
    c1, d, v = rep["check1"], rep["checks23_diagnostic"], rep["checks23_development"]
    rnd, sgl, rv = rep["check1_random"], rep["check1_single"], rep["review_random_cases"]
    f = {f"check1.{k}": c1[k] for k in ("states", "lost_users", "closure_ok", "pilot_ok", "ledger_ok", "single_ok",
                                         "pilot_vs_closure", "closure_vs_ledger", "closure_vs_single", "near_n",
                                         "near_equal", "od_users", "near_od", "nonmono_users", "near_lost",
                                         "near_nonmono")}
    f["random.equal"] = sum(r["equal"] for r in rnd.values())
    f["random.trials"] = sum(r["trials"] for r in rnd.values())
    f["random.ledger_looser"] = sum(r["ledger_looser"] for r in rnd.values())
    f["single.equal"] = sum(r["equal"] for r in sgl.values())
    f["single.trials"] = sum(r["trials"] for r in sgl.values())
    f["diag.crowd"] = d["ref"]["crowd"]
    f["diag.shed_requests"] = d["ref"]["shed_requests"]
    f["diag.shed.gain_own"] = d["shed_alone"]["gain_own"]
    f["diag.shed.lost"] = d["shed_alone"]["lost_own"] + d["shed_alone"]["lost_other"]
    f["diag.shed.lost_own"] = d["shed_alone"]["lost_own"]
    f["diag.shed.lost_other"] = d["shed_alone"]["lost_other"]
    f["diag.why.passes"] = d["why_shed_alone"]["shed_alone_passes"]
    f["diag.why.own"] = d["why_shed_alone"]["fail_own_tenant"]
    f["diag.why.cap"] = d["why_shed_alone"]["fail_cap"]
    f["diag.one.sheds"] = d["runs"][NAMES[0]]["sheds_admitted"]
    f["diag.one.rescued"] = d["runs"][NAMES[0]]["users_rescued"]
    f["diag.best_resc"] = d["ref"]["best_resc"]
    f["diag.new.sheds"] = d["runs"][NAMES[2]]["sheds_admitted"]
    f["diag.new.rescued"] = d["runs"][NAMES[2]]["users_rescued"]
    f["states_two_sets"] = d["totals"]["lossy"] + v["totals"]["lossy"]
    f["v2_single_ok_group_bad"] = d["totals"]["v2_single_ok_group_bad"] + v["totals"]["v2_single_ok_group_bad"]
    f["new_vs_v2"] = d["totals"]["new_vs_v2"] + v["totals"]["new_vs_v2"]
    f["dev.ledger_v2_vs_v2"] = v["totals"]["ledger_v2_vs_v2"]
    f["review.agree"] = rv["single_rescue_group_agree"]
    f["review.looser"] = rv["harder_ledger_looser"]
    f["review.stricter"] = rv["harder_ledger_stricter"]
    return f


def compare_with_plan(rep) -> dict:
    f = flatten(rep)
    return {k: (f[k], v) for k, v in PLAN_NUMBERS.items() if f[k] != v}
