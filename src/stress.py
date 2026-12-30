"""Stress settings for group limits (notebook 02, RQ2): where do limits on groups change a decision?

Group limits can only matter through users that no single member of a group could rescue alone: if every user that a
group could rescue without its home could also be rescued by one member, the group's count is at most the sum of its
members' counts (P3). The 7-cell menu rarely makes such users near a limit (Section 4.2), so three stress settings
look for them:

1. Interference. A power boost of 3 dB is added as a fourth level on every cell. It raises the boosted cell's signal
   and its interference to every other cell's users. The boost menu has 4 x 4 x 3^5 = 3,888 settings, closed under
   restore.
2. Standing changes under rising load. The users of a window are kept and more are added (load times 1.25 and 1.5,
   drawn from the same telemetry), and every setting is checked again on the larger placement.
3. Joint requests. Settings in which two or more tenants change together, each tenant's part admitted on its own.

The twin with the parameters fitted in notebook 01 stands in for the truth in settings 1 and 2; setting 3 uses the
reference world's tables.
"""
from __future__ import annotations

import itertools

import numpy as np

import config as cf
import world_twin as wt

BOOST = 4                        # level code after the light shed (3)
BOOST_DB = 3.0
BOOST_GAIN = 10 ** (BOOST_DB / 10)
LEVEL_NAMES = {**cf.LEVEL_NAMES, BOOST: "power boost"}


def _boost_menu():
    levels = np.array(list(itertools.product(*[tuple(lv) + (BOOST,) for lv in cf.CELL_LEVELS])), dtype=np.int8)
    index = {tuple(int(v) for v in row): i for i, row in enumerate(levels)}
    return levels, index


LEVELS_B, INDEX_B = _boost_menu()
C_B = LEVELS_B.shape[0]
BASE_B = INDEX_B[tuple([cf.ON] * wt.J)]


def _restore_b():
    out = np.zeros((C_B, wt.NG), dtype=np.int64)
    for x in range(C_B):
        for gi, g in enumerate(wt.MASKS):
            row = [cf.ON if (int(g) >> int(wt.OWNER[c]) & 1) else int(LEVELS_B[x, c]) for c in range(wt.J)]
            out[x, gi] = INDEX_B[tuple(row)]
    return out


RESTORE_B = _restore_b()
CHANGED_B = np.array([sum(1 << int(wt.OWNER[c]) for c in set(int(c) for c in np.flatnonzero(LEVELS_B[x] != cf.ON)))
                      for x in range(C_B)], dtype=np.int64)
HAS_BOOST = (LEVELS_B == BOOST).any(axis=1)
IN_288 = ~HAS_BOOST                                  # boost-free settings are the ordinary menu


def served_boost(P: np.ndarray, rho: np.ndarray) -> np.ndarray:
    """Served bitsets for all 3,888 settings: settings are grouped by which cells boost; for each group the boosted
    columns of the received power are scaled (signal and interference alike) and the boost level is read as on."""
    U = P.shape[0]
    W = (U + 63) // 64
    bits = np.zeros((C_B, W), dtype=np.uint64)
    pattern = (LEVELS_B == BOOST).astype(np.int64) @ (1 << np.arange(wt.J))
    for pat in np.unique(pattern):
        idx = np.flatnonzero(pattern == pat)
        Pp = P.copy()
        for c in range(wt.J):
            if pat >> c & 1:
                Pp[:, c] *= BOOST_GAIN
        lv = LEVELS_B[idx].copy()
        lv[lv == BOOST] = cf.ON
        b, _ = wt.served_tables(Pp, lv, rho, wt.N0, wt.NEED_SCALE, wt.SINR_MIN, cf.SPECTRAL_CAP, wt.BIAS,
                                wt.PARAMS["se_factor"])
        bits[idx] = b
    return bits


def kinds_in(levels_row, mask: int) -> str:
    """The kinds of change made by the tenants of a group: 'boost' when any member boosts, else 'capacity'."""
    for c in range(wt.J):
        if mask >> int(wt.OWNER[c]) & 1 and int(levels_row[c]) == BOOST:
            return "boost"
    return "capacity"


# ----------------------------------------------------------------------------- rising load on the same users
def grown_power(seed_seq, n_in, n_out, scales=(1.0, 1.25, 1.5)):
    """Received power for the window's users at each load scale: the users at scale 1 are kept and extra users are
    added cell by cell (counts rounded from (scale - 1) times the telemetry), each drawn from its own stream. The
    streams are children of the window's seed made without spawning, so a rerun draws the same users."""
    child = lambda k: np.random.SeedSequence(entropy=seed_seq.entropy, spawn_key=tuple(seed_seq.spawn_key) + (1000 + k,))
    base_rng, extra_ss = np.random.default_rng(child(0)), [child(k + 1) for k in range(len(scales))]
    P1 = wt.draw_power(base_rng, n_in, n_out)
    out = {}
    for s, ss in zip(scales, extra_ss):
        if s <= 1.0:
            out[s] = P1
            continue
        rng = np.random.default_rng(ss)
        e_in = np.rint((s - 1.0) * np.asarray(n_in)).astype(int)
        e_out = np.rint((s - 1.0) * np.asarray(n_out)).astype(int)
        out[s] = np.vstack([P1, wt.draw_power(rng, e_in, e_out)])
    return out


# ----------------------------------------------------------------------------- does a group limit change the decision?
def group_effect(counts, levels, own_share=cf.OWN_SHARE, cap_share=cf.CAP_SHARE, share=None, group_share=None,
                 single_index=None, base=None):
    """Per setting: decision with every group line (5) and with single-tenant lines only, both with the own account and
    the cap. Returns (lossy, ok_all, ok_single)."""
    share = wt.SHARE if share is None else share
    group_share = wt.GROUP_SHARE if group_share is None else group_share
    single_index = wt.SINGLE if single_index is None else single_index
    N = counts.N
    lim = N * group_share
    own = np.all(counts.O <= own_share * counts.Nt[None, :len(share)] + cf.TOL, axis=1)
    cap = counts.L <= cap_share * N + cf.TOL
    ok_all = np.all(counts.E <= lim[None, :] + cf.TOL, axis=1) & own & cap
    ok_single = np.all(counts.E[:, single_index] <= lim[single_index][None, :] + cf.TOL, axis=1) & own & cap
    lossy = counts.L > 0
    if base is not None:
        lossy[base] = False
    return lossy, ok_all, ok_single


def cause_of(counts, x: int, levels_row, group_share=None, single_index=None) -> dict:
    """Why only a group line refuses setting x: the first violating multi-tenant group (smallest, then lowest mask),
    the kind of its members' changes, and whether some of its users are rescued only through a part of it."""
    group_share = wt.GROUP_SHARE if group_share is None else group_share
    N = counts.N
    viol = np.flatnonzero(counts.E[x] > N * group_share + cf.TOL)
    masks = sorted((int(g) + 1 for g in viol), key=lambda g: (bin(g).count("1"), g))
    g = masks[0]
    return {"group": g, "size": bin(g).count("1"), "kind": kinds_in(levels_row, g),
            "non_monotone": bool(counts.NM[x] > 0), "over_by_users": float(counts.E[x, g - 1] - N * group_share[g - 1])}
