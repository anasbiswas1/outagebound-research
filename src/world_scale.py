"""The twin at 19 and 37 cells (Section 8.2): hexagonal layouts with wrap-around and the tenants that own them.

The radio model is the 7-cell twin's (same path loss, shadowing, wall loss, attachment, proportional share and service
floor, same kernel `world_twin.served_tables`), on a larger layout. At 19 cells there are 12 tenants and at 37 cells
24: one or two large tenants with three cells, medium tenants with two cells and small tenants with one, with the
budgets for harm to others of the 7-cell study by size (1.0, 0.5 and 0.2 users in 100). Cells are given to tenants by
a fixed seeded order, so a tenant's cells are spread over the layout.

The menu at these sizes cannot be listed. A state is drawn by choosing which tenants have a change in place and what
it is: a large tenant may shed load or sleep on each of its cells; other tenants sleep one of their cells. The table of
settings for a state is the state with every subset of its changes undone, so every restore of the state is in the
table (the same shape as `attribution.toy_menu`), and the counting kernel runs on it unchanged.
"""
from __future__ import annotations

import math
from dataclasses import dataclass

import numpy as np

import config as cf
import world_twin as wt

# cells: (rings, lattice (i, j) of the wrap-around cluster, tenants as (cells, budget) by size)
LAYOUTS = {
    7: (1, (2, 1)),
    19: (2, (3, 2)),
    37: (3, (4, 3)),
}
TENANT_SIZES = {
    19: [3] + [2] * 5 + [1] * 6,                 # 12 tenants
    37: [3] * 2 + [2] * 9 + [1] * 13,            # 24 tenants
}
BUDGET_BY_SIZE = {3: 0.010, 2: 0.005, 1: 0.002}
LAYOUT_SEED = 2026123051


@dataclass
class Layout:
    n_cells: int
    cells: np.ndarray        # [J, 2] positions, metres
    images: np.ndarray       # [9, 2] wrap-around translations
    owner: np.ndarray        # [J] tenant of each cell
    cells_of: list           # per tenant, its cells
    share: np.ndarray        # [NT] budget for harm to others, share of all users
    large: np.ndarray        # [NT] bool: may shed load

    @property
    def NT(self) -> int:
        return int(self.share.shape[0])


def layout(n_cells: int) -> Layout:
    rings, (i, j) = LAYOUTS[n_cells]
    a1 = np.array([1.0, 0.0]) * cf.ISD_M
    a2 = np.array([0.5, math.sqrt(3.0) / 2.0]) * cf.ISD_M
    pos = []
    for q in range(-rings, rings + 1):
        for r in range(-rings, rings + 1):
            if max(abs(q), abs(r), abs(q + r)) <= rings:
                pos.append(q * a1 + r * a2)
    pos = np.array(sorted(pos, key=lambda p: (round(float(np.hypot(*p)), 3), round(math.atan2(p[1], p[0]) % (2 * math.pi), 6) % round(2 * math.pi, 6))))
    assert pos.shape[0] == n_cells
    t1 = i * a1 + j * a2
    t2 = i * a2 + j * (a2 - a1)                                   # t1 turned by 60 degrees
    images = np.array([n1 * t1 + n2 * t2 for n1 in (-1, 0, 1) for n2 in (-1, 0, 1)])
    if n_cells == 7:
        assert np.allclose(pos, wt.CELLS) and np.allclose(images, wt.IMAGES)
        owner = wt.OWNER.copy()
        share = wt.SHARE.copy()
        large = np.array([len(c) > 1 for c in wt.CELLS_OF])
    else:
        sizes = TENANT_SIZES[n_cells]
        order = np.random.default_rng(LAYOUT_SEED + n_cells).permutation(n_cells)
        owner = np.empty(n_cells, dtype=np.int64)
        k = 0
        for t, s in enumerate(sizes):
            owner[order[k:k + s]] = t
            k += s
        share = np.array([BUDGET_BY_SIZE[s] for s in sizes], dtype=float)
        large = np.array([s == 3 for s in sizes])
    cells_of = [tuple(int(c) for c in np.flatnonzero(owner == t)) for t in range(len(share))]
    return Layout(n_cells=n_cells, cells=pos, images=images, owner=owner, cells_of=cells_of, share=share, large=large)


def ring_distance(lay: Layout) -> np.ndarray:
    """Rings between cells under wrap-around (1 for neighbours)."""
    d = np.sqrt((((lay.cells[:, None, None, :] - lay.cells[None, :, None, :] - lay.images[None, None]) ** 2)
                 .sum(-1))).min(-1)
    return np.rint(d / cf.ISD_M + 1e-9).astype(int)


# ----------------------------------------------------------------------------- users and power
def draw_counts(rng, lay: Layout, load_scale: float = 1.0):
    """The 7-cell load draw per cell: mean load, log-normal spread, a crowd on one cell in 30 in 100 windows."""
    J = lay.n_cells
    load = rng.uniform(cf.LOAD_LO, cf.LOAD_HI) * load_scale
    lam = load * np.exp(rng.normal(0.0, 0.15, size=J))
    hot = -1
    if rng.random() < cf.CROWD_SHARE:
        hot = int(rng.integers(0, J))
        lam[hot] *= rng.uniform(cf.CROWD_LO, cf.CROWD_HI)
    n = rng.poisson(lam)
    n_in = rng.binomial(n, cf.INNER_SHARE)
    return n_in, n - n_in, load, hot


def draw_power(rng, lay: Layout, n_in, n_out) -> np.ndarray:
    pos = []
    for c in range(lay.n_cells):
        if n_in[c]:
            pos.append(lay.cells[c] + wt._sample_inner(rng, int(n_in[c])))
        if n_out[c]:
            pos.append(lay.cells[c] + wt._sample_outer(rng, int(n_out[c])))
    pos = np.vstack(pos) if pos else np.empty((0, 2))
    P = np.empty((pos.shape[0], lay.n_cells))
    for a in range(0, pos.shape[0], 2048):                       # in blocks, to bound memory at 37 cells
        p = pos[a:a + 2048]
        diff = p[:, None, None, :] - (lay.cells[None, :, None, :] + lay.images[None, None, :, :])
        d = np.maximum(np.sqrt((diff ** 2).sum(-1)).min(-1), 35.0)
        pl = 128.1 + wt.PARAMS["pl_offset_db"] + 37.6 * np.log10(d / 1000.0)
        sh = rng.normal(0.0, cf.SHADOW_DB, size=pl.shape)
        wall = np.where(rng.random(pl.shape[0]) < cf.INDOOR_SHARE, cf.INDOOR_LOSS_DB, 0.0)[:, None]
        P[a:a + 2048] = 10 ** ((cf.TX_DBM + cf.GAIN_DB - pl - sh - wall) / 10.0)
    return P


def baseline_use(P, n_cells: int) -> np.ndarray:
    rho = np.zeros(n_cells)
    lv = np.zeros((1, n_cells), dtype=np.int8)
    for _ in range(8):
        _, util = wt.served_tables(P, lv, rho, wt.N0, wt.NEED_SCALE, wt.SINR_MIN, cf.SPECTRAL_CAP, wt.BIAS,
                                   wt.PARAMS["se_factor"])
        rho = util[0].copy()
    return rho


@dataclass
class ScaleWindow:
    P: np.ndarray            # [U, J] received power
    rho: np.ndarray          # baseline use per cell
    home: np.ndarray         # [U] home tenant
    load: float
    hot: int

    @property
    def N(self) -> int:
        return int(self.home.shape[0])


def draw_window(seed_seq, lay: Layout, load_scale: float = 1.0) -> ScaleWindow:
    rng = np.random.default_rng(seed_seq)
    n_in, n_out, load, hot = draw_counts(rng, lay, load_scale)
    P = draw_power(rng, lay, n_in, n_out)
    return ScaleWindow(P=P, rho=baseline_use(P, lay.n_cells), home=lay.owner[np.argmax(P, axis=1)], load=float(load),
                       hot=int(hot))


# ----------------------------------------------------------------------------- states and their restore tables
@dataclass
class State:
    changes: list            # [(tenant, cell, level)], one entry per tenant with a change
    tenants: np.ndarray      # [k] tenants with a change, in the order of the local bits
    levels: np.ndarray       # [2**k, J] the state with each subset of its changes undone; index = applied subset
    restore: np.ndarray      # [2**k, 2**k - 1] restore map over local group masks
    full: int                # index of the state itself (all changes applied)


def draw_state(rng, lay: Layout, k: int) -> State:
    """k tenants with a change: large tenants shed or sleep one or two of their cells, others sleep one cell."""
    tenants = np.sort(rng.choice(lay.NT, size=k, replace=False))
    changes = []
    for t in tenants:
        cells = lay.cells_of[int(t)]
        if lay.large[t]:
            n = int(rng.integers(1, 3))
            for c in rng.choice(cells, size=n, replace=False):
                changes.append((int(t), int(c), int(rng.choice([cf.SHED, cf.OFF]))))
        else:
            changes.append((int(t), int(rng.choice(cells)), cf.OFF))
    return state_table(lay, tenants, changes)


def state_table(lay: Layout, tenants, changes) -> State:
    tenants = np.asarray(tenants, dtype=np.int64)
    k = tenants.shape[0]
    local = {int(t): i for i, t in enumerate(tenants)}
    nm = 2 ** k
    levels = np.zeros((nm, lay.n_cells), dtype=np.int8)
    for s in range(nm):
        for t, c, lv in changes:
            if s >> local[t] & 1:
                levels[s, c] = lv
    restore = np.array([[s & ~g for g in range(1, nm)] for s in range(nm)], dtype=np.int64)
    return State(changes=list(changes), tenants=tenants, levels=levels, restore=restore, full=nm - 1)


def served_bits(win: ScaleWindow, levels: np.ndarray) -> np.ndarray:
    bits, _ = wt.served_tables(win.P, levels, win.rho, wt.N0, wt.NEED_SCALE, wt.SINR_MIN, cf.SPECTRAL_CAP, wt.BIAS,
                               wt.PARAMS["se_factor"])
    return bits


def local_home(win: ScaleWindow, st: State) -> np.ndarray:
    """Home in local tenant numbers; users whose home has no change get k (outside every group)."""
    k = st.tenants.shape[0]
    m = np.full(win.N, k, dtype=np.int64)
    for i, t in enumerate(st.tenants):
        m[win.home == t] = i
    return m
