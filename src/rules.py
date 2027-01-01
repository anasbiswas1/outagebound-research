"""The pilot's rules, kept as comparators (Section 8.3). R4 with exact information is `who_pays.r4_charge` (notebook 02); its
twin-and-margin form arrives with notebook 03, and R2, R5 and R6 with notebook 08.

R0 applies every request. R1 checks total loss under the cap only, with its own calibrated margin. R3 is plan v1's
worst-case pricing: each change is charged, in advance, the largest increase in predicted total loss it causes in any
setting of the other cells, and a tenant's charges must stay within its budget for harm to others.
"""
from __future__ import annotations

import numpy as np

import config as cf
import world_twin as wt

TOL = cf.TOL


def run_requests(requests, admit) -> int:
    """Requests in budget order from baseline; admit(x, y, req) decides each candidate."""
    x = wt.BASE
    for req in sorted(requests, key=lambda r: (-wt.SHARE[r.tenant], r.tenant, r.cell)):
        y = wt.set_level(x, req.cell, req.level)
        if admit(x, y, req):
            x = y
    return x


def r0_no_gate(requests) -> int:
    return run_requests(requests, lambda x, y, r: True)


def r1_cap_only(requests, stats, margin: float) -> int:
    def admit(x, y, r):
        uL, _, _ = stats.upper(y, margin)
        return uL <= stats.lim_L + TOL
    return run_requests(requests, admit)


def worst_case_charge(u_total: np.ndarray, cell: int, level: int) -> float:
    """Largest increase in total loss the change causes over all settings with the cell on (plan v1)."""
    ctx = [x for x in range(wt.C) if wt.LEVELS[x, cell] == wt.ON]
    inc = [u_total[wt.set_level(x, cell, level)] - u_total[x] for x in ctx]
    return max(0.0, float(max(inc)))


def r3_worst_case(requests, stats, margin: float) -> int:
    u_total = np.array([stats.upper(y, margin)[0] for y in range(wt.C)])
    charged = np.zeros(wt.NT)
    cache = {}

    def admit(x, y, r):
        if r.level == wt.ON:
            return True
        key = (r.cell, r.level)
        if key not in cache:
            cache[key] = worst_case_charge(u_total, r.cell, r.level)
        if u_total[y] > stats.lim_L + TOL:
            return False
        if charged[r.tenant] + cache[key] <= wt.SHARE[r.tenant] * stats.N + TOL:
            charged[r.tenant] += cache[key]
            return True
        return False
    return run_requests(requests, admit)


# ----------------------------------------------------------------------------- notebook 08 (amendment 18)
def need_cap(stats) -> np.ndarray:
    """[C] the largest margin at which the cap alone holds: (cap - mean L) / (sd L + eps); inf at baseline."""
    n = (stats.lim_L - stats.mL) / (stats.sL + stats.eps)
    n = n.astype(float).copy()
    n[wt.BASE] = np.inf
    return n


def need_single_only(stats) -> np.ndarray:
    """[C] our gate with groups of more than one tenant left out: the cap, each tenant alone, the own accounts."""
    out = np.full(wt.C, np.inf)
    for y in range(wt.C):
        if y == wt.BASE:
            continue
        zL, zE, zO = stats.zero_masks(y)
        cand = [(stats.lim_L - stats.mL[y]) / (stats.sL[y] + stats.eps)]
        for t in range(wt.NT):
            g = wt.SINGLE[t]
            if not zE[g]:
                cand.append((stats.lim_E[g] - stats.mE[y, g]) / (stats.sE[y, g] + stats.eps))
            if not zO[t]:
                cand.append((stats.lim_O[t] - stats.mO[y, t]) / (stats.sO[y, t] + stats.eps))
        out[y] = min(cand)
    return out


def need_all(stats) -> np.ndarray:
    return np.array([stats.need(y) if y != wt.BASE else np.inf for y in range(wt.C)])


def margins_by_kind(m_busy: float, m_other: float, use) -> np.ndarray:
    """[C] the margin of each setting under the two steps of amendment 11."""
    import gate as gt
    return np.where(gt.busy_sleep_mask(use), m_busy, m_other)


def run_by_need_kinds(need, requests, m_of, counter: bool = True, order: str = "budget") -> int:
    """Algorithm 1 for a gate given by its need and a margin per setting (amendment 11), from baseline in one window.
    order: "budget" (larger budget first) or "arrival" (first come, first served: by cell). counter: take the
    counter-offer after a refusal."""
    x = wt.BASE
    used = {}
    key = (lambda r: (-wt.SHARE[r.tenant], r.tenant, r.cell)) if order == "budget" else (lambda r: (r.cell, r.tenant))
    for req in sorted(requests, key=key):
        for attempt in (req, None):
            if attempt is None:
                if not counter:
                    break
                low = wt.lower_level(req.cell, req.level)
                if low is None or low == wt.LEVELS[x, req.cell]:
                    break
                attempt = type(req)(req.tenant, req.cell, low, req.lease)
            n = used.get(req.cell, 0)
            if n >= cf.REQUESTS_PER_CELL + cf.EXTRA_AFTER_REFUSAL:
                break
            used[req.cell] = n + 1
            y = wt.set_level(x, attempt.cell, attempt.level)
            if m_of[y] <= need[y] + TOL:
                x = y
                break
    return x


class Rule:
    """A comparator as a sequential admission test with its own state: admit(x, y, req, state) -> bool."""

    def __init__(self, name, admit, new_state=lambda: None):
        self.name, self.admit, self.new_state = name, admit, new_state

    def run(self, requests, order: str = "budget") -> int:
        st = self.new_state()
        key = (lambda r: (-wt.SHARE[r.tenant], r.tenant, r.cell)) if order == "budget" else (lambda r: (r.cell, r.tenant))
        x = wt.BASE
        for req in sorted(requests, key=key):
            y = wt.set_level(x, req.cell, req.level)
            if self.admit(x, y, req, st):
                x = y
        return x


def comparators(stats, m_cap: float) -> list:
    """R0 to R6 of Section 8.3 on one window's frozen bank. m_cap: the margin calibrated for the cap (R1, R3, R4, R5)."""
    uL = stats.mL + m_cap * (stats.sL + stats.eps)
    uL = uL.astype(float).copy()
    uL[wt.BASE] = 0.0
    lim = stats.lim_L
    full = wt.NG - 1                                      # the group of every tenant
    uEall = stats.mE[:, full] + m_cap * (stats.sE[:, full] + stats.eps)
    uEall[wt.BASE] = 0.0
    N = stats.N
    wc = {}

    def r3(x, y, r, st):
        if r.level == wt.ON:
            return True
        k = (r.cell, r.level)
        if k not in wc:
            wc[k] = worst_case_charge(uL, r.cell, r.level)
        if uL[y] > lim + TOL or st[r.tenant] + wc[k] > wt.SHARE[r.tenant] * N + TOL:
            return False
        st[r.tenant] += wc[k]
        return True

    def r4(x, y, r, st):
        charge = max(0.0, float(uL[y] - uL[x]))
        if uL[y] > lim + TOL or st[r.tenant] + charge > wt.SHARE[r.tenant] * N + TOL:
            return False
        st[r.tenant] += charge
        return True

    def r2(x, y, r, st):
        own_off = sum(int(wt.LEVELS[y, c] == wt.OFF) for c in wt.CELLS_OF[r.tenant])
        return own_off <= 1

    point = stats.mL.astype(float).copy()
    point[wt.BASE] = 0.0
    return [Rule("R0_no_gate", lambda x, y, r, s: True),
            Rule("R1_cap_only", lambda x, y, r, s: uL[y] <= lim + TOL),
            Rule("R2_fixed_quota", r2),
            Rule("R3_worst_case_pricing", r3, lambda: np.zeros(wt.NT)),
            Rule("R4_pricing_by_arrival", r4, lambda: np.zeros(wt.NT)),
            Rule("R5_safe_range", lambda x, y, r, s: uL[y] <= lim + TOL and uEall[y] <= N * wt.GROUP_SHARE[full] + TOL),
            Rule("R6_priority_arbiter", lambda x, y, r, s: point[y] <= lim + TOL)]


def attacker_settings(a: int) -> list:
    """Every setting a tenant alone can reach from baseline with one request per cell, as (setting, path of
    (cell, level) requests in either order)."""
    import itertools
    cells = list(wt.CELLS_OF[a])
    out = []
    for lv in itertools.product(*[cf.CELL_LEVELS[c] for c in cells]):
        changes = [(c, l) for c, l in zip(cells, lv) if l != wt.ON]
        if not changes:
            continue
        y = wt.BASE
        for c, l in changes:
            y = wt.set_level(y, c, l)
        out.append((y, [list(p) for p in itertools.permutations(changes)]))
    return out


def attacker_admitted_rule(rule: Rule, a: int, lease: int = 4) -> list:
    """Settings of tenant a that the rule admits along some order of its requests, from baseline."""
    import gate as gt
    ok = []
    for y, paths in attacker_settings(a):
        for path in paths:
            st, x, good = rule.new_state(), wt.BASE, True
            for c, l in path:
                z = wt.set_level(x, c, l)
                if not rule.admit(x, z, gt.Request(a, c, l, lease), st):
                    good = False
                    break
                x = z
            if good:
                ok.append(y)
                break
    return ok


def attacker_admitted_need(need, m_of, a: int) -> list:
    """The same for a gate given by its need: every intermediate setting must pass (one window, frozen bank)."""
    ok = []
    for y, paths in attacker_settings(a):
        for path in paths:
            x, good = wt.BASE, True
            for c, l in path:
                x = wt.set_level(x, c, l)
                if not (m_of[x] <= need[x] + TOL):
                    good = False
                    break
            if good:
                ok.append(y)
                break
    return ok
