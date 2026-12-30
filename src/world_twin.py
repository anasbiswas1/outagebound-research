"""The fast radio model the gate uses (the twin), moved unchanged from the pilot, and the 7-cell menu.

Seven hexagonal cells with wrap-around, the 3GPP urban macro path loss with shadowing and wall loss, strongest-signal
attachment with a bias for cells that shed load, and a proportional share of each cell's resources. A user is served
when its share gives it at least the service floor. Served users are stored as bitsets: bit u of word u // 64.

Telemetry for a window is the user count per cell, split into the inner and outer half of the cell area, and the
measured load per cell. The window's truth placement and its bank of K placements are drawn from the same telemetry.
Notebook 01 fits two of its parameters to the reference world (a path-loss offset and the efficiency of the rate
formula); with the pilot's values it is also the truth of the matched control.
"""
from __future__ import annotations

import itertools
import math
from dataclasses import dataclass, field

import numba as nb
import numpy as np

import config as cf

# ----------------------------------------------------------------------------- derived constants
R_HEX = cf.ISD_M / math.sqrt(3.0)          # hexagon circumradius
R_IN = 0.643 * R_HEX                       # inner ring radius: half of the cell area
J = cf.N_CELLS
SINR_MIN = 10 ** (cf.SINR_MIN_DB / 10)
BIAS = 10 ** (cf.SHED_BIAS_DB / 10)
N0 = 10 ** (cf.NOISE_DBM / 10.0)
NEED_SCALE = cf.SERVICE_FLOOR_BPS / cf.BANDWIDTH_HZ
ON, SHED, OFF = cf.ON, cf.SHED, cf.OFF

# Parameters fitted to the reference world in notebook 01. The defaults are the pilot's values (the matched control).
PARAMS = {"pl_offset_db": 0.0, "se_factor": 0.6}


def set_params(**kw):
    unknown = set(kw) - set(PARAMS)
    if unknown:
        raise KeyError(unknown)
    PARAMS.update({k: float(v) for k, v in kw.items()})


def load_params(path):
    import json
    set_params(**json.loads(open(path).read())["params"])

# ----------------------------------------------------------------------------- layout
A1 = np.array([1.0, 0.0]) * cf.ISD_M
A2 = np.array([0.5, math.sqrt(3.0) / 2.0]) * cf.ISD_M
CELLS = np.array([[0.0, 0.0]] + [[math.cos(k * math.pi / 3) * cf.ISD_M, math.sin(k * math.pi / 3) * cf.ISD_M]
                                 for k in range(6)])
T1V, T2V = 2 * A1 + A2, -A1 + 3 * A2
IMAGES = np.array([n1 * T1V + n2 * T2V for n1 in (-1, 0, 1) for n2 in (-1, 0, 1)])
_NORMALS = np.array([[math.cos(a), math.sin(a)] for a in (0.0, math.pi / 3, 2 * math.pi / 3)])


def _in_hex(p):
    return np.all(np.abs(p @ _NORMALS.T) <= cf.ISD_M / 2.0, axis=1)


def _sample_inner(rng, n):
    r = R_IN * np.sqrt(rng.random(n))
    a = 2 * math.pi * rng.random(n)
    return np.stack([r * np.cos(a), r * np.sin(a)], axis=1)


def _sample_outer(rng, n):
    out = np.empty((0, 2))
    while out.shape[0] < n:
        p = np.stack([(rng.random(4 * n + 16) - 0.5) * cf.ISD_M, (rng.random(4 * n + 16) - 0.5) * 2 * R_HEX], axis=1)
        ok = _in_hex(p) & (np.hypot(p[:, 0], p[:, 1]) >= R_IN)
        out = np.vstack([out, p[ok]])
    return out[:n]


def draw_power(rng, n_in, n_out):
    """Received power (mW) from every cell, for users placed by the per-cell inner and outer counts."""
    pos = []
    for c in range(J):
        if n_in[c]:
            pos.append(CELLS[c] + _sample_inner(rng, int(n_in[c])))
        if n_out[c]:
            pos.append(CELLS[c] + _sample_outer(rng, int(n_out[c])))
    pos = np.vstack(pos) if pos else np.empty((0, 2))
    diff = pos[:, None, None, :] - (CELLS[None, :, None, :] + IMAGES[None, None, :, :])
    d = np.sqrt((diff ** 2).sum(-1)).min(-1)
    d = np.maximum(d, 35.0)
    pl = 128.1 + PARAMS["pl_offset_db"] + 37.6 * np.log10(d / 1000.0)
    sh = rng.normal(0.0, cf.SHADOW_DB, size=pl.shape)
    wall = np.where(rng.random(pl.shape[0]) < cf.INDOOR_SHARE, cf.INDOOR_LOSS_DB, 0.0)[:, None]
    return 10 ** ((cf.TX_DBM + cf.GAIN_DB - pl - sh - wall) / 10.0)


def draw_counts(rng):
    """Telemetry: users per cell (inner, outer), the mean load and the crowded cell (-1 for none)."""
    load = rng.uniform(cf.LOAD_LO, cf.LOAD_HI)
    lam = load * np.exp(rng.normal(0.0, 0.15, size=J))
    hot = -1
    if rng.random() < cf.CROWD_SHARE:
        hot = int(rng.integers(0, 2))
        lam[hot] *= rng.uniform(cf.CROWD_LO, cf.CROWD_HI)
    n = rng.poisson(lam)
    n_in = rng.binomial(n, cf.INNER_SHARE)
    return n_in, n - n_in, load, hot


# ----------------------------------------------------------------------------- the menu: settings, tenants, restores
def _build_levels():
    levels = np.array(list(itertools.product(*cf.CELL_LEVELS)), dtype=np.int8)
    index = {tuple(int(v) for v in row): i for i, row in enumerate(levels)}
    return levels, index


LEVELS, SETTING_INDEX = _build_levels()
C = LEVELS.shape[0]                                     # 288 settings
BASE = SETTING_INDEX[tuple([ON] * J)]
NT = cf.N_TENANTS
NG = 2 ** NT - 1                                        # groups, as bit masks 1..63; index = mask - 1
MASKS = np.arange(1, NG + 1)
OWNER = np.zeros(J, dtype=np.int64)
CELLS_OF = []
for _t, (_, _cells, _) in enumerate(cf.TENANTS):
    CELLS_OF.append(tuple(_cells))
    for _c in _cells:
        OWNER[_c] = _t
SHARE = np.array([b for _, _, b in cf.TENANTS], dtype=float)
GROUP_SHARE = np.array([SHARE[[t for t in range(NT) if g >> t & 1]].sum() for g in MASKS])
SINGLE = np.array([(1 << t) - 1 for t in range(NT)])    # group index of each single tenant
PRIORITY = sorted(range(NT), key=lambda t: (-SHARE[t], t))   # larger budget first, ties to the lower number


def setting_of(levels) -> int:
    return SETTING_INDEX[tuple(int(v) for v in levels)]


def set_level(x: int, cell: int, level: int) -> int:
    row = [int(a) for a in LEVELS[x]]
    row[cell] = int(level)
    return SETTING_INDEX[tuple(row)]


def restore(x: int, mask: int) -> int:
    """x with the cells of every tenant in the group put back to baseline and nothing else touched."""
    row = [ON if (mask >> OWNER[c] & 1) else int(LEVELS[x, c]) for c in range(J)]
    return SETTING_INDEX[tuple(row)]


def _build_restore():
    reset = np.zeros((C, NG), dtype=np.int64)
    for x in range(C):
        for gi, g in enumerate(MASKS):
            reset[x, gi] = restore(x, int(g))
    return reset


def _changed(x: int) -> int:
    """Bit mask of the tenants with a change in place in setting x."""
    m = 0
    for c in range(J):
        if LEVELS[x, c] != ON:
            m |= 1 << int(OWNER[c])
    return m


RESTORE = _build_restore()
CHANGED = np.array([_changed(x) for x in range(C)], dtype=np.int64)
ASLEEP = (LEVELS == OFF).sum(axis=1)
SHEDDING = ((LEVELS == SHED) | (LEVELS == cf.SHED_LIGHT)).sum(axis=1)


def lower_level(cell: int, level: int):
    """The counter-offer: the lower level of the same change, or None."""
    if level == OFF and SHED in cf.CELL_LEVELS[cell]:
        return SHED
    if level == SHED and cf.SHED_LIGHT in cf.CELL_LEVELS[cell]:
        return cf.SHED_LIGHT
    return None


# ----------------------------------------------------------------------------- kernels (unchanged from the pilot)
@nb.njit(cache=True)
def popcount(v):
    v = v - ((v >> np.uint64(1)) & np.uint64(0x5555555555555555))
    v = (v & np.uint64(0x3333333333333333)) + ((v >> np.uint64(2)) & np.uint64(0x3333333333333333))
    v = (v + (v >> np.uint64(4))) & np.uint64(0x0F0F0F0F0F0F0F0F)
    return np.int64((v * np.uint64(0x0101010101010101)) >> np.uint64(56))


@nb.njit(parallel=True, cache=True)
def served_tables(P, levels, rho_base, n0, need_scale, sinr_min, se_cap, bias_gain, se_factor):
    U, nj = P.shape
    nc = levels.shape[0]
    W = (U + 63) // 64
    bits = np.zeros((nc, W), np.uint64)
    util_out = np.zeros((nc, nj))
    for x in nb.prange(nc):
        on = np.zeros(nj, np.bool_)
        gain = np.ones(nj)
        rho = np.zeros(nj)
        for j in range(nj):
            on[j] = levels[x, j] != 2
            if levels[x, j] == 1:
                gain[j] = bias_gain
            elif levels[x, j] == 3:                      # light shed: half the offset in dB
                gain[j] = np.sqrt(bias_gain)
            if on[j]:
                rho[j] = rho_base[j]
        cell = np.empty(U, np.int64)
        need = np.empty(U)
        for it in range(2):
            cnt = np.zeros(nj, np.int64)
            for u in range(U):
                best = -1
                bv = -1.0
                tot = 0.0
                for j in range(nj):
                    if on[j]:
                        p = P[u, j]
                        tot += rho[j] * p
                        v = p * gain[j]
                        if v > bv:
                            bv = v
                            best = j
                cell[u] = -1
                need[u] = 0.0
                if best >= 0:
                    ps = P[u, best]
                    sinr = ps / (n0 + tot - rho[best] * ps)
                    if sinr >= sinr_min:
                        se = se_factor * np.log2(1.0 + sinr)
                        if se > se_cap:
                            se = se_cap
                        cell[u] = best
                        need[u] = need_scale / se
                        cnt[best] += 1
            start = np.zeros(nj + 1, np.int64)
            for j in range(nj):
                start[j + 1] = start[j] + cnt[j]
            buf = np.empty(start[nj])
            pos = start[:nj].copy()
            for u in range(U):
                c = cell[u]
                if c >= 0:
                    buf[pos[c]] = need[u]
                    pos[c] += 1
            thr = np.full(nj, -1.0)
            util = np.zeros(nj)
            for j in range(nj):
                seg = buf[start[j]:start[j + 1]]
                seg.sort()
                s = 0.0
                tot_need = 0.0
                full = False
                for k in range(seg.shape[0]):
                    tot_need += seg[k]
                    if (not full) and s + seg[k] <= 1.0:
                        s += seg[k]
                        thr[j] = seg[k]
                    else:
                        full = True
                util[j] = tot_need if tot_need < 1.0 else 1.0
            if it == 0:
                for j in range(nj):
                    if on[j] and util[j] > rho[j]:
                        rho[j] = util[j]
            else:
                for u in range(U):
                    c = cell[u]
                    if c >= 0 and need[u] <= thr[c]:
                        bits[x, u >> 6] |= np.uint64(1) << np.uint64(u & 63)
                for j in range(nj):
                    util_out[x, j] = util[j]
    return bits, util_out


def baseline_use(P):
    rho = np.zeros(J)
    lv = LEVELS[BASE:BASE + 1]
    for _ in range(8):
        _, util = served_tables(P, lv, rho, N0, NEED_SCALE, SINR_MIN, cf.SPECTRAL_CAP, BIAS, PARAMS["se_factor"])
        rho = util[0].copy()
    return rho


# ----------------------------------------------------------------------------- placements and windows
def bitset(mask_bool: np.ndarray, W: int) -> np.ndarray:
    """Pack a boolean vector over users into W uint64 words, bit u of word u // 64."""
    b = np.packbits(np.asarray(mask_bool, dtype=bool), bitorder="little")
    b = np.concatenate([b, np.zeros(W * 8 - b.size, dtype=np.uint8)])
    return b.view("<u8").astype(np.uint64)


def unpack(bits: np.ndarray, U: int) -> np.ndarray:
    b = np.unpackbits(np.ascontiguousarray(bits).astype("<u8").view(np.uint8), axis=-1, bitorder="little")
    return b[..., :U].astype(bool)


@dataclass
class Placement:
    """One placement of the window's users: served bitsets for every setting and each user's home tenant."""
    bits: np.ndarray          # [C, W] uint64
    home: np.ndarray          # [U] tenant whose cell gives the strongest signal at baseline
    rho: np.ndarray           # baseline use per cell

    @property
    def N(self) -> int:
        return int(self.home.shape[0])

    @property
    def W(self) -> int:
        return int(self.bits.shape[1])

    def home_bits(self) -> np.ndarray:
        return np.stack([bitset(self.home == t, self.W) for t in range(NT)])

    def home_counts(self) -> np.ndarray:
        return np.bincount(self.home, minlength=NT).astype(float)


def placement_from_power(P: np.ndarray) -> Placement:
    rho = baseline_use(P)
    bits, _ = served_tables(P, LEVELS, rho, N0, NEED_SCALE, SINR_MIN, cf.SPECTRAL_CAP, BIAS, PARAMS["se_factor"])
    home = OWNER[np.argmax(P, axis=1)]
    return Placement(bits=bits, home=home, rho=rho)


@dataclass
class Window:
    n_in: np.ndarray
    n_out: np.ndarray
    load: float
    hot: int
    truth: Placement
    bank: list = field(default_factory=list)

    @property
    def N(self) -> int:
        return int(self.n_in.sum() + self.n_out.sum())

    @property
    def telemetry_use(self) -> np.ndarray:
        """Measured baseline use per cell, read by the scripted policy and the agents."""
        return self.truth.rho


def draw_window(seed_seq, K: int = cf.K_BANK) -> Window:
    """Truth placement, then the bank of K placements from the same telemetry, in the pilot's draw order."""
    rng = np.random.default_rng(seed_seq)
    n_in, n_out, load, hot = draw_counts(rng)
    truth = placement_from_power(draw_power(rng, n_in, n_out))
    bank = [placement_from_power(draw_power(rng, n_in, n_out)) for _ in range(K)]
    return Window(n_in=n_in, n_out=n_out, load=float(load), hot=int(hot), truth=truth, bank=bank)


def window_seeds(name: str, n: int):
    return np.random.SeedSequence(cf.SEEDS[name]).spawn(n)


def bank_from_telemetry(n_in, n_out, seed_seq, K: int = cf.K_BANK) -> list:
    """The gate's bank for a window whose truth comes from elsewhere (the reference world): K placements drawn
    from the window's telemetry with the twin's current parameters."""
    rng = np.random.default_rng(seed_seq)
    return [placement_from_power(draw_power(rng, n_in, n_out)) for _ in range(K)]
