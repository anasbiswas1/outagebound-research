"""Checking the groups (Section 7.4): the direct rule, the ledger shortcut and the exact search.

Direct rule: every group stays inside the sum of its members' budgets for harm to others, every tenant inside its
own budget, and total loss under the cap, equations (5) and (6). At 7 cells all 63 groups are checked; this is the
reference for everything else.

Ledger: each smallest rescue group M that leaves out a user's home must pay for the user in full, in shares, and a
tenant pays for a user once, at its largest share, equations (7) and (8). Shares that sum to one inside M and sit
under a tenant's payment exist exactly when the payments over M sum to at least one, so the program is solved over
the payments p alone. If a valid ledger exists, no group is over its summed budget; the reverse holds when every lost
user has one such rescue group (Hall's theorem). Users are merged when their homes and rescue groups agree.

Exact search: a small mixed-integer program finds the group with the largest overrun for harm to others.
"""
from __future__ import annotations

import numpy as np
from scipy.optimize import Bounds, LinearConstraint, linprog, milp

import config as cf

TOL = cf.TOL


# ----------------------------------------------------------------------------- direct rule on exact counts
def direct_ok(E_row, O_row, L_val, N, Nt, group_share, own_share=cf.OWN_SHARE, cap_share=cf.CAP_SHARE,
              singles_only=False, single_index=None):
    """Equations (5) and (6) for one setting from exact counts."""
    lim_E = N * np.asarray(group_share)
    e = np.asarray(E_row)
    if singles_only:
        e, lim_E = e[single_index], lim_E[single_index]
    return bool(np.all(e <= lim_E + TOL) and np.all(np.asarray(O_row) <= own_share * np.asarray(Nt) + TOL)
                and L_val <= cap_share * N + TOL)


def direct_ok_all(counts, group_share, own_share=cf.OWN_SHARE, cap_share=cf.CAP_SHARE, with_cap=True):
    """Vector over all settings of one placement."""
    N = counts.N
    ok = np.all(counts.E <= N * np.asarray(group_share)[None, :] + TOL, axis=1)
    ok &= np.all(counts.O <= own_share * counts.Nt[None, :] + TOL, axis=1)
    if with_cap:
        ok &= counts.L <= cap_share * N + TOL
    return ok


# ----------------------------------------------------------------------------- user types for the ledger
def closure_bool(r: np.ndarray, n_tenants: int) -> np.ndarray:
    """r: [2**n - 1, n_users] raw rescue per group. Rescue by any part of the group."""
    full = np.zeros((2 ** n_tenants, r.shape[1]), dtype=bool)
    full[1:] = r
    for i in range(n_tenants):
        bit = 1 << i
        for mask in range(2 ** n_tenants):
            if mask & bit:
                full[mask] |= full[mask ^ bit]
    return full[1:]


def minimal_from_signature(sig: np.ndarray) -> list:
    """sig: bool over masks 1..2**n - 1 of an upward-closed family. Its minimal masks."""
    mins = []
    for mask in range(1, sig.shape[0] + 1):
        if sig[mask - 1]:
            sub = (mask - 1) & mask
            is_min = True
            while sub:
                if sig[sub - 1]:
                    is_min = False
                    break
                sub = (sub - 1) & mask
            if is_min:
                mins.append(mask)
    return mins


def user_types(S: np.ndarray, base: int, restore: np.ndarray, x: int, home: np.ndarray, n_tenants: int,
               with_home: bool = True):
    """Lost users of setting x merged into types (count, home, [minimal rescue masks]).
    S: [C, U] boolean served table of one placement."""
    lost = S[base] & ~S[x]
    idx = np.flatnonzero(lost)
    if idx.size == 0:
        return []
    ng = restore.shape[1]
    r = np.zeros((ng, idx.size), dtype=bool)
    for gi in range(ng):
        y = restore[x, gi]
        if y != x:
            r[gi] = S[y, idx]
    rb = closure_bool(r, n_tenants)
    sig = np.packbits(rb, axis=0, bitorder="little").T
    hcol = home[idx].astype(np.uint8)[:, None] if with_home else np.zeros((idx.size, 1), np.uint8)
    key = np.concatenate([sig, hcol], axis=1)
    uniq, counts = np.unique(key, axis=0, return_counts=True)
    types = []
    nbytes = sig.shape[1]
    for row, cnt in zip(uniq, counts):
        bits = np.unpackbits(row[:nbytes], bitorder="little")[:ng].astype(bool)
        types.append((float(cnt), int(row[nbytes]), minimal_from_signature(bits)))
    return types


def eligible(types, account: str = "others"):
    """Per type, the rescue groups that can carry a charge: for harm to others those that leave out the home;
    for one shared account (the pilot's check 1) every smallest rescue group. Types whose eligible groups agree are
    merged (their weights added): the ledger, the exact search and the group counts depend on nothing else, and
    averaging two solutions of the ledger keeps it valid, so merging changes no answer."""
    merged = {}
    for w, h, sets in types:
        ms = tuple(sorted(M for M in sets if not (account == "others" and (M >> h & 1))))
        if ms:
            merged[ms] = merged.get(ms, 0.0) + w
    return [(w, -1, list(ms)) for ms, w in merged.items()]


# ----------------------------------------------------------------------------- the ledger, equations (7) and (8)
def ledger_theta(types, budget_users, account: str = "others") -> float:
    """Smallest theta such that payments exist with tenant t paying at most theta * budget_t.
    theta <= 1 means a valid ledger exists. inf when a zero-budget tenant would have to pay."""
    el = eligible(types, account)
    if not el:
        return 0.0
    nt = len(budget_users)
    pidx = {}
    for i, (w, h, ms) in enumerate(el):
        for M in ms:
            for t in range(nt):
                if M >> t & 1 and (i, t) not in pidx:
                    pidx[(i, t)] = len(pidx)
    theta = len(pidx)
    nv = theta + 1
    A_ub, b_ub, A_eq, b_eq = [], [], [], []
    for i, (w, h, ms) in enumerate(el):
        for M in ms:
            row = np.zeros(nv)
            for t in range(nt):
                if M >> t & 1:
                    row[pidx[(i, t)]] = -1.0
            A_ub.append(row)
            b_ub.append(-1.0)
    for t in range(nt):
        row = np.zeros(nv)
        used = False
        for i, (w, h, ms) in enumerate(el):
            if (i, t) in pidx:
                row[pidx[(i, t)]] = w
                used = True
        if not used:
            continue
        if budget_users[t] <= 0:
            A_eq.append(row)
            b_eq.append(0.0)
        else:
            row[theta] = -float(budget_users[t])
            A_ub.append(row)
            b_ub.append(0.0)
    c = np.zeros(nv)
    c[theta] = 1.0
    bounds = [(0.0, 1.0)] * theta + [(0.0, None)]
    res = linprog(c, A_ub=np.array(A_ub), b_ub=np.array(b_ub), A_eq=np.array(A_eq) if A_eq else None,
                  b_eq=np.array(b_eq) if b_eq else None, bounds=bounds, method="highs")
    if res.status != 0:
        return float("inf")
    return float(res.x[theta])


def ledger_ok(types, budget_users, account: str = "others") -> bool:
    return ledger_theta(types, budget_users, account) <= 1 + 1e-7


def theta_exact(types, budget_users, account: str = "others") -> float:
    """max over groups of (users some eligible part of the group could rescue) / (sum of the members' budgets)."""
    el = eligible(types, account)
    nt = len(budget_users)
    best = 0.0
    for R in range(1, 2 ** nt):
        tot = sum(w for w, h, ms in el if any((M & R) == M for M in ms))
        b = sum(budget_users[t] for t in range(nt) if R >> t & 1)
        if tot > 0:
            best = max(best, tot / b if b > 0 else float("inf"))
    return best


def group_count(types, R: int, account: str = "others") -> float:
    return sum(w for w, h, ms in eligible(types, account) if any((M & R) == M for M in ms))


def own_count(types, t: int) -> float:
    return sum(w for w, h, ms in types if h == t and any(M >> t & 1 for M in ms))


def direct_ok_types(types, budget_users, own_users=None) -> bool:
    nt = len(budget_users)
    ok = all(group_count(types, R) <= sum(budget_users[t] for t in range(nt) if R >> t & 1) + TOL
             for R in range(1, 2 ** nt))
    if own_users is not None:
        ok = ok and all(own_count(types, t) <= own_users[t] + TOL for t in range(nt))
    return ok


# ----------------------------------------------------------------------------- exact search
def worst_group(types, budget_users, account: str = "others", time_limit=None):
    """Largest (count - summed budget) over groups, by a mixed-integer program. Returns (overrun >= 0, mask)."""
    el = eligible(types, account)
    nt = len(budget_users)
    if not el:
        return 0.0, 0
    nu = len(el)
    ny = sum(len(ms) for _, _, ms in el)
    nv = nt + nu + ny
    obj = np.zeros(nv)
    obj[:nt] = np.asarray(budget_users, dtype=float)
    obj[nt:nt + nu] = -np.array([w for w, _, _ in el])
    rows, ub = [], []
    j = nt + nu
    for i, (w, h, ms) in enumerate(el):
        terms = np.zeros(nv)
        terms[nt + i] = 1.0
        for M in ms:
            for t in range(nt):
                if M >> t & 1:
                    row = np.zeros(nv)
                    row[j] = 1.0
                    row[t] = -1.0
                    rows.append(row)
                    ub.append(0.0)
            terms[j] = -1.0
            j += 1
        rows.append(terms)
        ub.append(0.0)
    res = milp(obj, integrality=[1] * nt + [0] * (nu + ny), bounds=Bounds(0, 1),
               constraints=LinearConstraint(np.array(rows), -np.inf, np.array(ub)),
               options={"mip_rel_gap": 0, **({"time_limit": float(time_limit)} if time_limit else {})})
    if res.status != 0:
        raise RuntimeError(res.message)
    mask = sum(1 << t for t in range(nt) if res.x[t] > 0.5)
    return max(0.0, float(-res.fun)), int(mask)


def worst_group_enum(types, budget_users, account: str = "others"):
    nt = len(budget_users)
    best, arg = 0.0, 0
    for R in range(1, 2 ** nt):
        v = group_count(types, R, account) - sum(budget_users[t] for t in range(nt) if R >> t & 1)
        if v > best + 1e-9:
            best, arg = v, R
    return best, arg
