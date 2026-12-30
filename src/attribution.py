"""Who loses service because of whom (Sections 7.2 and 7.3), counted for every setting of one placement.

For a setting x and a group R of tenants, a lost user is served at baseline and not under x (1). R can rescue it
when restoring R, or some part Q of R, serves it again (2). Harm to others E(x, R) counts the lost users rescued by
a part of R that leaves out the user's home tenant (3). The own account O(x, t) counts lost users whose home is t
and t belongs to one of the user's smallest rescue groups (4). Groups are formed from tenants with a change in place.

All counts come from one kernel over bitsets. For each setting: the restore of every group gives the raw rescue
sets; a union over subsets (a zeta transform with OR) gives rescue by any part; masking out the members' homes before
the union gives harm to others; t belongs to a smallest rescue group of u exactly when some group containing t
rescues u and the same group without t does not. The receipt charges each user counted in harm to others to its first
smallest rescue group that leaves out its home (smallest size first, then lowest tenant numbers), split between the
members in proportion to their budgets for harm to others.

The kernel is generic: it takes any menu given as served bitsets, the baseline setting, the restore map and the
budgets, so the toy cases of the reviews run through the same code as the radio model.
"""
from __future__ import annotations

from dataclasses import dataclass

import numba as nb
import numpy as np

from world_twin import popcount


def mask_order(n_tenants: int) -> np.ndarray:
    """Group masks by size, then by value: the receipt's order."""
    masks = list(range(1, 2 ** n_tenants))
    return np.array(sorted(masks, key=lambda g: (bin(g).count("1"), g)), dtype=np.int64)


@nb.njit(parallel=True, cache=True)
def _count_kernel(bits, base, restore, home_bits, weights, order):
    C, W = bits.shape
    NG = restore.shape[1]
    NT = home_bits.shape[0]
    NMASK = NG + 1
    gh = np.zeros((NMASK, W), np.uint64)            # homes of the members of each group
    wsum = np.zeros(NMASK)
    for mask in range(1, NMASK):
        for t in range(NT):
            if (mask >> t) & 1:
                wsum[mask] += weights[t]
                for w in range(W):
                    gh[mask, w] |= home_bits[t, w]
    L = np.zeros(C, np.int64)
    LH = np.zeros((C, NT), np.int64)
    G = np.zeros(C, np.int64)
    E = np.zeros((C, NG), np.int64)
    O = np.zeros((C, NT), np.int64)
    EX = np.zeros((C, NG), np.int64)
    WH = np.zeros((C, NG), np.int64)
    V2E = np.zeros((C, NG), np.int64)
    V2O = np.zeros((C, NG), np.int64)
    OD = np.zeros(C, np.int64)
    NMU = np.zeros(C, np.int64)
    D = np.zeros((C, NT))
    for x in nb.prange(C):
        lost = np.empty(W, np.uint64)
        tot = 0
        gained = 0
        for w in range(W):
            lost[w] = bits[base, w] & ~bits[x, w]
            tot += popcount(lost[w])
            gained += popcount(bits[x, w] & ~bits[base, w])
        G[x] = gained
        L[x] = tot
        if tot == 0:
            continue
        for t in range(NT):
            c = 0
            for w in range(W):
                c += popcount(lost[w] & home_bits[t, w])
            LH[x, t] = c
        raw = np.zeros((NMASK, W), np.uint64)
        hf = np.zeros((NMASK, W), np.uint64)
        for mask in range(1, NMASK):
            y = restore[x, mask - 1]
            if y != x:
                for w in range(W):
                    r = lost[w] & bits[y, w]
                    raw[mask, w] = r
                    hf[mask, w] = r & ~gh[mask, w]
        full = raw.copy()
        hfull = hf.copy()
        for i in range(NT):
            bit = 1 << i
            for mask in range(NMASK):
                if mask & bit:
                    src = mask ^ bit
                    for w in range(W):
                        full[mask, w] |= full[src, w]
                        hfull[mask, w] |= hfull[src, w]
        for mask in range(1, NMASK):
            e = 0
            ex = 0
            wh = 0
            v2e = 0
            v2o = 0
            for w in range(W):
                e += popcount(hfull[mask, w])
                ex += popcount(full[mask, w])
                wh += popcount(raw[mask, w])
                v2e += popcount(full[mask, w] & ~gh[mask, w])
                v2o += popcount(full[mask, w] & gh[mask, w])
            E[x, mask - 1] = e
            EX[x, mask - 1] = ex
            WH[x, mask - 1] = wh
            V2E[x, mask - 1] = v2e
            V2O[x, mask - 1] = v2o
        for t in range(NT):
            bit = 1 << t
            acc = np.zeros(W, np.uint64)
            for mask in range(NMASK):
                if mask & bit:
                    for w in range(W):
                        acc[w] |= full[mask, w] & ~full[mask ^ bit, w]
            c = 0
            for w in range(W):
                c += popcount(acc[w] & home_bits[t, w])
            O[x, t] = c
        od = 0
        nmu = 0
        for w in range(W):
            single = np.uint64(0)
            for t in range(NT):
                single |= full[1 << t, w]
            od += popcount(lost[w] & ~single)
            acc2 = np.uint64(0)
            for mask in range(1, NMASK):
                acc2 |= full[mask, w] & ~raw[mask, w]
            nmu += popcount(acc2)
        OD[x] = od
        NMU[x] = nmu
        assigned = np.zeros(W, np.uint64)
        for k in range(order.shape[0]):
            mask = order[k]
            c = 0
            for w in range(W):
                nw = hfull[mask, w] & ~assigned[w]
                c += popcount(nw)
                assigned[w] |= nw
            if c > 0:
                members = 0
                for t in range(NT):
                    if (mask >> t) & 1:
                        members += 1
                for t in range(NT):
                    if (mask >> t) & 1:
                        if wsum[mask] > 0:
                            D[x, t] += c * weights[t] / wsum[mask]
                        else:
                            D[x, t] += c / members
    return L, LH, G, E, O, EX, WH, V2E, V2O, OD, NMU, D


@dataclass
class Counts:
    """Exact counts for every setting of one placement. Group arrays are indexed by mask - 1."""
    L: np.ndarray      # [C] lost users |L(x)|
    LH: np.ndarray     # [C, NT] lost users by home tenant
    G: np.ndarray      # [C] users served under x and not at baseline
    E: np.ndarray      # [C, NG] harm to others E(x, R), equation (3)
    O: np.ndarray      # [C, NT] own account O(x, t), equation (4)
    EX: np.ndarray     # [C, NG] exposure: lost users some part of R could rescue, homes ignored (Section 7.2)
    WH: np.ndarray     # [C, NG] lost users rescued by restoring the whole group at once (the pilot's count)
    V2E: np.ndarray    # [C, NG] version 2's harm to others: exposure of users whose home is outside R (withdrawn)
    V2O: np.ndarray    # [C, NG] version 2's own account: exposure of users whose home is inside R (withdrawn)
    OD: np.ndarray     # [C] lost users no single tenant could rescue alone
    NM: np.ndarray     # [C] lost users some group rescues only through a part of it (non-monotone rescue)
    D: np.ndarray      # [C, NT] receipt: users of harm to others charged to each tenant
    N: int             # users in the placement
    Nt: np.ndarray     # [NT] users by home tenant


def count_tables(bits, base, restore, home, weights, n_tenants=None) -> Counts:
    """Run the kernel for one placement. home: [U] home tenant per user; weights: budgets for harm to others."""
    home = np.asarray(home, dtype=np.int64)
    nt = int(n_tenants if n_tenants is not None else len(weights))
    W = bits.shape[1]
    hb = np.zeros((nt, W), np.uint64)
    for t in range(nt):
        b = np.packbits(home == t, bitorder="little")
        b = np.concatenate([b, np.zeros(W * 8 - b.size, dtype=np.uint8)])
        hb[t] = b.view("<u8")
    out = _count_kernel(np.ascontiguousarray(bits, dtype=np.uint64), int(base), np.ascontiguousarray(restore, dtype=np.int64),
                        hb, np.asarray(weights, dtype=float), mask_order(nt))
    return Counts(*out, N=int(home.shape[0]), Nt=np.bincount(home, minlength=nt).astype(float))


def placement_counts(placement) -> Counts:
    """Counts of one placement of the 7-cell model."""
    import world_twin as wt
    return count_tables(placement.bits, wt.BASE, wt.RESTORE, placement.home, wt.SHARE, wt.NT)


# ----------------------------------------------------------------------------- reference definitions (for tests)
def subset_masks(mask: int):
    sub = mask
    while sub:
        yield sub
        sub = (sub - 1) & mask


def minimal_sets(family) -> list:
    """Inclusion-minimal masks of a set of masks."""
    fam = sorted(set(int(m) for m in family), key=lambda g: (bin(g).count("1"), g))
    out = []
    for m in fam:
        if not any((o & m) == o for o in out):
            out.append(m)
    return out


def harm_to_others(losses, R: int) -> int:
    """losses: list of (home, [minimal rescue masks]). Users rescued by a part of R that leaves out the home."""
    return sum(any((M & R) == M and not (M >> h & 1) for M in sets) for h, sets in losses)


def own_account(losses, t: int) -> int:
    return sum(h == t and any(M >> t & 1 for M in sets) for h, sets in losses)


def toy_menu(n_tenants: int, served_under_restore, n_users: int):
    """A menu of 2**n settings where setting s is the set of tenants with their (single) change in place.
    served_under_restore(Q) -> boolean array over users: served when Q is restored from the full setting.
    Returns bits, base, restore, full setting index. Only the full setting's counts are meaningful."""
    nm = 2 ** n_tenants
    full = nm - 1
    W = (n_users + 63) // 64
    bits = np.zeros((nm, W), np.uint64)
    for s in range(nm):
        q = full & ~s                                    # s is the full setting with group q restored
        served = np.ones(n_users, bool) if q == full else (np.zeros(n_users, bool) if q == 0 else served_under_restore(q))
        b = np.packbits(served, bitorder="little")
        b = np.concatenate([b, np.zeros(W * 8 - b.size, dtype=np.uint8)])
        bits[s] = b.view("<u8")
    restore = np.array([[s & ~g for g in range(1, nm)] for s in range(nm)], dtype=np.int64)
    return bits, 0, restore, full
