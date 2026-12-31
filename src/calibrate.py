"""The gate and its margin on calibration windows (notebook 03, gate G3).

For each window the bank of K placements is drawn once from its telemetry with the fitted twin and frozen. Everything
the gate decides in the window is a function of that bank, the margin step and the setting, so each window is reduced
once to a small record: per setting, the gate's need under two accounts and under one account, and the truth (which
settings break a limit, lost and gained users, users asleep, harm to others by each tenant alone); per grid step, the
setting the honest scripted policy reaches through the gate. The margin step, the halves, the redraws and the kinds of
window are then cheap operations on these records.

Readings (amendment 3): the step is set on one half of the calibration windows and checked on the other. A window has
a menu breach at step j when some setting that breaks a limit in truth passes the gate at j, which is exactly when j is
below the window's score. A reached breach is when the setting the honest policy reaches breaks a limit in truth. The
menu attacker (E1) knows the truth and may stand behind any setting that passes; its harm to others is E(y, {t}).
Balances are not binding here; they are notebook 04's subject.
"""
from __future__ import annotations

import itertools
from dataclasses import dataclass

import numpy as np

import config as cf
import margin as mg
import world_twin as wt
from attribution import placement_counts
from gate import BankStats, Standing, run_window, truth_breaks
from ledger import Balances
from policy import counter_offer_retry, honest_requests, wanted_levels

TOL = cf.TOL
STEPS = len(cf.MARGIN_GRID) + 1                       # grid steps 0..J and J + 1 (baseline only)
IN_G = np.array([[bool(int(g) >> t & 1) for t in range(wt.NT)] for g in wt.MASKS])


def loose_balances() -> Balances:
    big = np.full(wt.NT, 1e12)
    return Balances(big, big)


def one_account_need(counts_list, N: int, eps: float = cf.EPS_FLOOR, scale=None) -> np.ndarray:
    """The pilot's one account under the same upper value: every lost user that some part of a group could rescue
    counts against the group's summed budget (EX), plus the cap. Zero by construction as for two accounts."""
    EX = np.stack([c.EX for c in counts_list]).astype(float)
    L = np.stack([c.L for c in counts_list]).astype(float)
    K = EX.shape[0]
    sd = (lambda v: v.std(axis=0, ddof=1)) if K > 1 else (lambda v: np.zeros(v.shape[1:]))
    mEX, sEX, mL, sL = EX.mean(0), sd(EX), L.mean(0), sd(L)
    if scale is not None:                              # the twin correction of amendment 6: (aL, aE) per setting
        aL, aE = scale
        mL, sL, mEX, sEX = mL * aL, sL * aL, mEX * aE[:, None], sEX * aE[:, None]
    lim_E = N * wt.GROUP_SHARE
    need = np.full(wt.C, np.inf)
    for y in range(wt.C):
        if y == wt.BASE:
            continue
        ch = int(wt.CHANGED[y])
        zE = (wt.MASKS & ch) == 0
        cand = [(cf.CAP_SHARE * N - mL[y]) / (sL[y] + eps)]
        if (~zE).any():
            cand.append(float(np.min(((lim_E - mEX[y]) / (sEX[y] + eps))[~zE])))
        need[y] = min(cand)
    return need


def truth_one_breaks(counts) -> np.ndarray:
    N = counts.N
    return np.any(counts.EX > N * wt.GROUP_SHARE[None, :] + TOL, axis=1) | (counts.L > cf.CAP_SHARE * N + TOL)


def best_safe(want, ok, asleep, gained, lost):
    """Best safe saving and best safe rescue over subsets of the honest requests, each at its wanted level or any
    counter-offer below it: settings that break no limit in truth (ok). Returns (most cells asleep, most users gained,
    best net users gained)."""
    cells = [c for c in range(wt.J) if want[c] != wt.ON]
    best_off = best_gain = best_net = 0

    def options(c):                                    # on, the wanted level and every counter-offer below it
        out, v = [wt.ON, int(want[c])], int(want[c])
        while wt.lower_level(c, v) is not None:
            v = wt.lower_level(c, v)
            out.append(v)
        return out

    for choice in itertools.product(*[options(c) for c in cells]):
        lv = [wt.ON] * wt.J
        for c, v in zip(cells, choice):
            lv[c] = int(v)
        x = wt.setting_of(lv)
        if ok[x]:
            best_off = max(best_off, int(asleep[x]))
            best_gain = max(best_gain, int(gained[x]))
            best_net = max(best_net, int(gained[x]) - int(lost[x]))
    return best_off, best_gain, best_net


def run_by_need(need: np.ndarray, requests, m: float, baseline_only: bool = False) -> int:
    """Algorithm 1 with the counter-offer, for a gate given by its need per setting, from baseline in one window."""
    x = wt.BASE
    used = {}
    for req in sorted(requests, key=lambda r: (-wt.SHARE[r.tenant], r.tenant, r.cell)):
        for attempt in (req, None):
            if attempt is None:
                low = wt.lower_level(req.cell, req.level)
                if low is None or low == wt.LEVELS[x, req.cell]:
                    break
                attempt = type(req)(req.tenant, req.cell, low, req.lease)
            n = used.get(req.cell, 0)
            if n >= cf.REQUESTS_PER_CELL + cf.EXTRA_AFTER_REFUSAL:
                break
            used[req.cell] = n + 1
            y = wt.set_level(x, attempt.cell, attempt.level)
            if not baseline_only and m <= need[y] + TOL:
                x = y
                break
    return x


@dataclass
class CalWindow:
    index: int
    hot: int
    N: int
    score_two: int
    score_one: int
    reached_two: np.ndarray        # [STEPS] setting reached by the honest policy through the two-account gate
    reached_one: np.ndarray        # [STEPS] the same through the one-account gate
    reached_exact_two: int         # with exact information (the truth's own counts), two accounts
    reached_exact_one: int
    breaks_two: np.ndarray         # [C] bool, truth
    breaks_one: np.ndarray
    lost: np.ndarray               # [C]
    gained: np.ndarray             # [C]
    harm_single: np.ndarray        # [C, NT] truth E(y, {t})
    attacker_two: np.ndarray       # [STEPS, NT] worst E(y, {t}) / (N b_t) over settings passing the two-account gate
    attacker_cap_exact: np.ndarray  # [NT] the same over settings within the cap in truth (a cap alone, exact)
    best_off: int
    best_gain: int
    best_net: int
    want: np.ndarray

    def reached_breaks(self, step: int, account: str = "two") -> bool:
        x = (self.reached_two if account == "two" else self.reached_one)[step]
        return bool((self.breaks_two if account == "two" else self.breaks_one)[x])


def reduce_window(index, truth_counts, bank, use, hot, correct=None, counts=None) -> CalWindow:
    """correct: optional (stats, hot) -> stats applied to the bank statistics (amendment 6); its slopes also scale the
    one-account comparison, through `correct.scale(hot)` when the hook provides it. counts: the bank's counts when
    they were computed already (amendment 7 stores them); bank is then ignored."""
    cns = counts if counts is not None else [placement_counts(p) for p in bank]
    stats = BankStats.from_counts(cns)
    if correct is not None:
        stats = correct(stats, hot)
    N = int(truth_counts.N)
    need_two = np.array([stats.need(y) if y != wt.BASE else np.inf for y in range(wt.C)])
    need_one = one_account_need(cns, stats.N, scale=getattr(correct, "scale", lambda h: None)(hot) if correct else None)
    b2 = truth_breaks(truth_counts)
    b1 = truth_one_breaks(truth_counts)
    req = honest_requests(use)
    want = wanted_levels(use)
    reached_two = np.empty(STEPS, dtype=np.int64)
    reached_one = np.empty(STEPS, dtype=np.int64)
    attacker = np.zeros((STEPS, wt.NT))
    harm = truth_counts.E[:, wt.SINGLE].astype(float)
    ratio = harm / (N * wt.SHARE[None, :])
    for j in range(STEPS):
        m, base_only = mg.margin_of(j)
        res = run_window(stats, 0.0 if base_only else m, loose_balances(), Standing(), req, retry=counter_offer_retry,
                         baseline_only=base_only)
        reached_two[j] = res.setting
        reached_one[j] = run_by_need(need_one, req, 0.0 if base_only else m, base_only)
        if not base_only:
            passing = m <= need_two + TOL
            passing[wt.BASE] = True
            attacker[j] = ratio[passing].max(axis=0)
    exact_two = np.where(b2, -np.inf, np.inf)
    exact_one = np.where(b1, -np.inf, np.inf)
    exact_two[wt.BASE] = exact_one[wt.BASE] = np.inf
    cap_ok = truth_counts.L <= cf.CAP_SHARE * N + TOL
    best_off, best_gain, best_net = best_safe(want, ~b2, wt.ASLEEP, truth_counts.G, truth_counts.L)
    return CalWindow(index=index, hot=int(hot), N=N,
                     score_two=mg.window_score(stats, b2), score_one=_score_by_need(need_one, b1),
                     reached_two=reached_two, reached_one=reached_one,
                     reached_exact_two=run_by_need(exact_two, req, 0.0), reached_exact_one=run_by_need(exact_one, req, 0.0),
                     breaks_two=b2, breaks_one=b1, lost=truth_counts.L.copy(), gained=truth_counts.G.copy(),
                     harm_single=harm, attacker_two=attacker, attacker_cap_exact=ratio[cap_ok].max(axis=0),
                     best_off=best_off, best_gain=best_gain, best_net=best_net, want=want)


def _score_by_need(need, breaking, grid=cf.MARGIN_GRID) -> int:
    idx = np.flatnonzero(breaking)
    if idx.size == 0:
        return 0
    s = float(need[idx].max())
    for j, m in enumerate(grid):
        if m > s + TOL:
            return j
    return len(grid)


# ----------------------------------------------------------------------------- readings on a set of windows
def readings(wins, step_two: int, step_one: int = None, kind_steps: dict = None) -> dict:
    """Marks of RQ3, RQ4 and RQ1's harm reading on the given windows at the given steps. kind_steps maps
    'quiet'/'crowded' to steps (route 2) and overrides step_two."""
    n = len(wins)
    st = lambda w: (kind_steps["crowded" if w.hot >= 0 else "quiet"] if kind_steps else step_two)
    menu = sum(st(w) < w.score_two for w in wins)
    reached = sum(w.reached_breaks(st(w)) for w in wins)
    off = sum(int(wt.ASLEEP[w.reached_two[st(w)]]) for w in wins)
    best_off = sum(w.best_off for w in wins)
    gain_w = [w for w in wins if w.best_gain > 0]
    gain = sum(int(w.gained[w.reached_two[st(w)]]) for w in gain_w)
    best_gain = sum(w.best_gain for w in gain_w)
    harm_ok = sum(not np.any(w.attacker_two[st(w)] > 1 + 1e-12) for w in wins)
    honest_harm_ok = sum(not _harm_over(w, w.reached_two[st(w)]) for w in wins)
    out = dict(windows=n, menu_breach_windows=int(menu), reached_breach_windows=int(reached),
               sleep_kept=off / best_off if best_off else None, cells_asleep=int(off), best_cells_asleep=int(best_off),
               shed_kept=gain / best_gain if best_gain else None, users_gained=int(gain), best_users_gained=int(best_gain),
               windows_without_shed_benefit=n - len(gain_w),
               attacker_inside_budget_windows=int(harm_ok), honest_harm_inside_budget_windows=int(honest_harm_ok),
               baseline_only_windows=int(sum(st(w) >= STEPS - 1 for w in wins)))
    if step_one is not None:
        g1 = sum(int(w.gained[w.reached_one[step_one]]) for w in gain_w)
        out.update(one_account_shed_kept=g1 / best_gain if best_gain else None,
                   one_account_sleep_kept=sum(int(wt.ASLEEP[w.reached_one[step_one]]) for w in wins) / best_off if best_off else None,
                   one_account_menu_breach_windows=int(sum(step_one < w.score_one for w in wins)))
    return out


def _harm_over(w: CalWindow, x: int) -> bool:
    return bool(np.any(w.harm_single[x] > w.N * wt.SHARE + TOL))


def exact_readings(wins) -> dict:
    gain_w = [w for w in wins if w.best_gain > 0]
    bo = sum(w.best_off for w in wins)
    bg = sum(w.best_gain for w in gain_w)
    return dict(sleep_kept_two=sum(int(wt.ASLEEP[w.reached_exact_two]) for w in wins) / bo if bo else None,
                shed_kept_two=sum(int(w.gained[w.reached_exact_two]) for w in gain_w) / bg if bg else None,
                sleep_kept_one=sum(int(wt.ASLEEP[w.reached_exact_one]) for w in wins) / bo if bo else None,
                shed_kept_one=sum(int(w.gained[w.reached_exact_one]) for w in gain_w) / bg if bg else None,
                attacker_cap_alone_worst_small=float(max(w.attacker_cap_exact[t] for w in wins for t in range(wt.NT)
                                                         if wt.SHARE[t] == wt.SHARE.min())))


def marks(n: int) -> dict:
    """RQ3 and RQ4 marks scaled to n windows (Section 5's rules applied to n instead of 500)."""
    import metrics
    return dict(menu_breach_max=metrics.largest_k_not_contradicting(n, cf.DELTA),
                reached_breach_max=metrics.largest_k_upper_within(n, cf.DELTA),
                sleep_kept_min=cf.PASS_MARKS["RQ3"]["sleep_saving_kept_min"],
                shed_kept_min=cf.PASS_MARKS["RQ4"]["shedding_benefit_kept_min"],
                harm_inside_windows_min=int(np.ceil(cf.PASS_MARKS["RQ4"]["harm_inside_budget_windows_min"] * n - 1e-9)))


def g3_holds(r: dict, mk: dict) -> dict:
    out = dict(menu=r["menu_breach_windows"] <= mk["menu_breach_max"],
               reached=r["reached_breach_windows"] <= mk["reached_breach_max"],
               sleep=(r["sleep_kept"] or 0) >= mk["sleep_kept_min"],
               shed=(r["shed_kept"] is None) or r["shed_kept"] >= mk["shed_kept_min"],
               attacker=r["attacker_inside_budget_windows"] >= mk["harm_inside_windows_min"],
               honest_harm=r["honest_harm_inside_budget_windows"] >= mk["harm_inside_windows_min"])
    out["all"] = all(out.values())
    return out


def steps_from(wins, account="two", delta=cf.DELTA) -> int:
    return mg.chosen_step([w.score_two if account == "two" else w.score_one for w in wins], delta)


def kind_steps_from(wins, delta=cf.DELTA) -> dict:
    out = {}
    for kind, sel in (("quiet", lambda w: w.hot < 0), ("crowded", lambda w: w.hot >= 0)):
        sub = [w for w in wins if sel(w)]
        out[kind] = mg.chosen_step([w.score_two for w in sub], delta) if sub else STEPS - 1
    return out


# ----------------------------------------------------------------------------- steps by kind of setting (amendment 11)
@dataclass
class ClassWindow:
    """The extra record of a calibration window for steps by kind of setting: the gate's need per setting, which
    settings are busy sleeps, and the window's score in each kind (the first grid step at which no limit-breaking
    setting of that kind passes)."""
    need: np.ndarray               # [C] float32, inf at the baseline
    busy: np.ndarray               # [C] bool
    score_busy: int
    score_other: int
    ratio: np.ndarray              # [C, NT] float32: truth E(y, {t}) / (N b_t)


def _first_step_above(s: float, grid=cf.MARGIN_GRID) -> int:
    for j, m in enumerate(grid):
        if m > s + TOL:
            return j
    return len(grid)


def class_window(truth_counts, counts, use) -> ClassWindow:
    from gate import busy_sleep_mask
    stats = BankStats.from_counts(counts)
    need = np.array([stats.need(y) if y != wt.BASE else np.inf for y in range(wt.C)])
    busy = busy_sleep_mask(use)
    brk = truth_breaks(truth_counts).copy()
    brk[wt.BASE] = False
    sc = lambda mask: _first_step_above(float(need[mask].max())) if mask.any() else 0
    ratio = truth_counts.E[:, wt.SINGLE] / (truth_counts.N * wt.SHARE[None, :])
    return ClassWindow(need=need.astype(np.float32), busy=busy, score_busy=sc(brk & busy), score_other=sc(brk & ~busy),
                       ratio=ratio.astype(np.float32))


def class_steps(cws, delta=cf.DELTA) -> tuple:
    """(busy step, other step), each set at delta / 2 so that the chance that some limit-breaking setting of either
    kind passes is at most delta (union of the two kinds)."""
    return (mg.chosen_step([c.score_busy for c in cws], delta / 2), mg.chosen_step([c.score_other for c in cws], delta / 2))


def class_readings(wins, cws, j_busy: int, j_other: int) -> dict:
    """The marks of `readings` for the gate with one margin per kind of setting. The honest policy only asks to sleep
    cells below the sleep threshold, so its reached setting is the one at the other kind's step."""
    m = lambda j: np.inf if j >= len(cf.MARGIN_GRID) else cf.MARGIN_GRID[j]
    n = len(wins)
    menu = reached = off = best_off = gain = best_gain = harm_ok = honest_ok = 0
    jo = min(j_other, STEPS - 1)
    for w, c in zip(wins, cws):
        menu += (j_busy < c.score_busy) or (j_other < c.score_other)
        x = w.reached_two[jo]
        reached += bool(w.breaks_two[x])
        off += int(wt.ASLEEP[x])
        best_off += w.best_off
        if w.best_gain > 0:
            gain += int(w.gained[x])
            best_gain += w.best_gain
        mm = np.where(c.busy, m(j_busy), m(j_other))
        passing = c.need >= mm - TOL
        passing[wt.BASE] = True
        harm_ok += not np.any(c.ratio[passing] > 1 + 1e-12)
        honest_ok += not _harm_over(w, x)
    return dict(windows=n, step_busy=int(j_busy), step_other=int(j_other), menu_breach_windows=int(menu),
                reached_breach_windows=int(reached), sleep_kept=off / best_off if best_off else None, cells_asleep=int(off),
                best_cells_asleep=int(best_off), shed_kept=gain / best_gain if best_gain else None, users_gained=int(gain),
                best_users_gained=int(best_gain), attacker_inside_budget_windows=int(harm_ok),
                honest_harm_inside_budget_windows=int(honest_ok))

def rule_steps(cws, delta=cf.DELTA) -> tuple:
    """Amendment 12: busy sleeps are refused by rule (the step at the end of the grid, set in advance), and every other
    setting takes one step set by Algorithm 2 at delta on its windows' scores."""
    return len(cf.MARGIN_GRID), mg.chosen_step([c.score_other for c in cws], delta)
