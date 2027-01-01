"""The gate at 19 and 37 cells (notebook 05, amendment 15).

At these sizes the menu cannot be listed, so the promise of Section 7.5 is the online margin's bound (15), and the
gate's counts are taken over nearby rescue groups only: single tenants with a change in place, and pairs and triples
of them whose changed cells are within NEAR_RINGS of each other (Section 7.4). The radio model is the one of the
7-cell study on a larger wrap-around layout (`world_scale.layout`): the reference world's channels and burst
(`world_ref`, Sionna TR 38.901 urban macro) give the truth, and the twin of amendment 10 builds the gate's bank from the
phones' reports. At scale a phone reports its N_REPORT strongest cells; a link it does not report takes the measured
library's level at a position drawn in the reported serving cell, capped at the weakest reported level (amendment 26).

Settings are level vectors. Banks are built lazily: the burst runs only for the settings the gate looks at, for every
placement of the bank in one call, and results are kept for the window.
"""
from __future__ import annotations

import itertools
import time
from dataclasses import dataclass, field

import numpy as np
import torch

import config as cf
import margin as mg
import twin_sched as ts
import world_ref as wr
import world_scale as ws
import world_twin as wt

NEAR_RINGS = 1                 # tenants are near when some changed cells of theirs are at most this many rings apart
N_REPORT = 9                   # cells a phone reports: its serving cell and up to eight neighbours
UNREPORTED_WEAKER = True       # amendment 26: a link a phone did not report is no stronger than the weakest it reported
GROUP_MAX = 3                  # rescue groups of up to three tenants
TOL = 1e-9


# ----------------------------------------------------------------------------- layout helpers
@dataclass
class Net:
    lay: ws.Layout
    ring: np.ndarray           # [J, J] rings between cells
    allowed: list              # per cell, its allowed levels
    large: np.ndarray          # [NT] bool

    @property
    def J(self) -> int:
        return self.lay.n_cells

    @property
    def NT(self) -> int:
        return self.lay.NT


def net(n_cells: int) -> Net:
    lay = ws.layout(n_cells)
    allowed = [cf.CELL_LEVELS_GRADED[0] if lay.large[lay.owner[c]] else (cf.ON, cf.OFF) for c in range(n_cells)]
    return Net(lay=lay, ring=ws.ring_distance(lay), allowed=allowed, large=lay.large.copy())


def baseline(n: Net) -> np.ndarray:
    return np.full(n.J, cf.ON, dtype=np.int8)


def changed_tenants(n: Net, levels) -> list:
    return sorted({int(n.lay.owner[c]) for c in np.flatnonzero(np.asarray(levels) != cf.ON)})


def restore(n: Net, levels, group) -> np.ndarray:
    """The setting with the changes of the tenants in `group` undone."""
    out = np.array(levels, dtype=np.int8, copy=True)
    for t in group:
        out[list(n.lay.cells_of[t])] = cf.ON
    return out


def near_groups(n: Net, levels, rings: int = None, group_max: int = GROUP_MAX) -> list:
    """Rescue groups of the setting, as sorted tuples of tenants, smallest first: every changed tenant alone, and the
    pairs and triples of changed tenants whose changed cells are pairwise at most `rings` apart (None: no limit,
    the full calculation of the audit). The list is closed under taking parts."""
    lv = np.asarray(levels)
    T = changed_tenants(n, lv)
    cells = {t: [c for c in n.lay.cells_of[t] if lv[c] != cf.ON] for t in T}
    near = lambda a, b: rings is None or min(n.ring[i, j] for i in cells[a] for j in cells[b]) <= rings
    out = [(t,) for t in T]
    for k in range(2, group_max + 1):
        for g in itertools.combinations(T, k):
            if all(near(a, b) for a, b in itertools.combinations(g, 2)):
                out.append(g)
    return out


def busy_sleep(levels, use) -> bool:
    """A setting that puts to sleep a cell whose measured baseline use is at least TAU_SLEEP (amendment 11)."""
    lv = np.asarray(levels)
    return bool(np.any((lv == cf.OFF) & (np.asarray(use) >= cf.TAU_SLEEP)))


# ----------------------------------------------------------------------------- windows
@dataclass
class Window:
    index: int
    n_in: np.ndarray
    n_out: np.ndarray
    load: float
    hot: int
    gain: torch.Tensor         # [U, J, R] the reference world's channels
    sim_seed: int
    home: np.ndarray           # [U] home tenant (strongest cell at baseline)
    use: np.ndarray            # [J] measured baseline use (telemetry)
    reports: np.ndarray        # [U, J] reported loss in dB, NaN where not reported
    bank_seed: object          # seed of the twin's bank

    @property
    def N(self) -> int:
        return int(self.home.shape[0])


def window_seeds(name: str, n: int):
    return wr.window_seeds(name, n)


def phone_reports(loss_db: np.ndarray, rng, n_report: int = N_REPORT, sigma: float = ts.REPORT_SIGMA_DB) -> np.ndarray:
    """Each phone measures every cell with a 2 dB error and reports the n_report strongest, in 1 dB steps."""
    meas = np.asarray(loss_db, float) + rng.normal(0.0, sigma, np.shape(loss_db))
    keep = np.argsort(meas, axis=1)[:, :n_report]
    out = np.full(meas.shape, np.nan)
    rows = np.arange(meas.shape[0])[:, None]
    out[rows, keep] = np.round(meas[rows, keep])
    return out


def build_window(i: int, seeds, n: Net, link: wr.LinkLayer, device: str, load_scale: float = 1.0) -> Window:
    """load_scale below 1 is for the offline check only."""
    n_in, n_out, load, hot = ws.draw_counts(np.random.default_rng(seeds[0]), n.lay, load_scale)
    rng = np.random.default_rng(seeds[1])
    drop = wr.place_users(rng, n_in, n_out, n.lay.cells)
    chan_seed = int(rng.integers(0, 2 ** 31 - 1))
    sim_seed = int(rng.integers(0, 2 ** 31 - 1))
    gain = wr.channel_gains(drop, chan_seed, device, n.lay.cells, n.lay.images)
    _, use, _, _ = wr.simulate(gain, baseline(n)[None], link, sim_seed)
    rsrp = gain.mean(-1).cpu().numpy()
    home = n.lay.owner[np.argmax(rsrp, axis=1)]
    s_rep, s_bank = seeds[2].spawn(2)
    loss = -10 * np.log10(np.maximum(rsrp.astype(np.float64), 1e-30))
    reports = phone_reports(loss, np.random.default_rng(s_rep))
    return Window(index=i, n_in=n_in, n_out=n_out, load=float(load), hot=int(hot), gain=gain, sim_seed=sim_seed,
                  home=home, use=use[0].cpu().numpy(), reports=reports, bank_seed=s_bank)


def report_gains(rng, reports: np.ndarray, library: ts.ChannelLibrary, n: Net) -> np.ndarray:
    """[U, J, R] the twin's link gains from the reports: a reported link keeps its reported level within the 1 dB
    step; a link that is not reported takes the library's level at the drawn position, and with UNREPORTED_WEAKER
    (amendment 26) no more than the weakest level the phone reported, since a phone reports its strongest cells;
    fading from the library."""
    rep = np.asarray(reports, float)
    U = rep.shape[0]
    serv = np.nanargmin(rep, axis=1)
    pos = np.empty((U, 2))
    for c in range(n.J):
        m = serv == c
        if m.any():
            p = np.empty((0, 2))
            while p.shape[0] < m.sum():
                q = np.stack([(rng.random(4 * m.sum() + 16) - 0.5) * cf.ISD_M,
                              (rng.random(4 * m.sum() + 16) - 0.5) * 2 * wt.R_HEX], 1)
                p = np.vstack([p, q[wt._in_hex(q)]])
            pos[m] = n.lay.cells[c] + p[:m.sum()]
    indoor = rng.random(U) < cf.REF["indoor_share"]
    n_floors = rng.integers(4, 9, size=U)
    floor = rng.integers(1, n_floors + 1)
    height = np.where(indoor, 3.0 * (floor - 1) + cf.REF["ut_height"], cf.REF["ut_height"])
    G = library.draw(rng, ts.link_distance(pos, height, n.lay.cells, n.lay.images), indoor, height)
    m = G.mean(-1)
    fade = G / m[..., None]
    lib_loss = -10 * np.log10(np.maximum(m, 1e-30))
    if UNREPORTED_WEAKER:
        lib_loss = np.maximum(lib_loss, np.nanmax(rep, axis=1, keepdims=True))
    loss = np.where(np.isnan(rep), lib_loss, rep + rng.uniform(-0.5, 0.5, rep.shape))
    return ((10 ** (-loss / 10))[..., None] * fade).astype(np.float32)


# ----------------------------------------------------------------------------- lazily built banks
class LazyServed:
    """Who is served under each setting asked for, on every placement of a bank (twin) or on the reference world's
    one placement (truth). Results are kept per setting for the window."""

    def __init__(self, run, P: int, U: int, batch: int = 64):
        self.run, self.P, self.U, self.batch = run, P, U, batch
        self.cache = {}
        self.calls, self.settings_run, self.seconds = 0, 0, 0.0

    @staticmethod
    def key(levels) -> bytes:
        return np.asarray(levels, dtype=np.int8).tobytes()

    def ensure(self, settings) -> int:
        todo, seen = [], set()
        for lv in settings:
            k = self.key(lv)
            if k not in self.cache and k not in seen:
                seen.add(k)
                todo.append(np.asarray(lv, dtype=np.int8))
        t0 = time.time()
        for a in range(0, len(todo), self.batch):
            block = np.stack(todo[a:a + self.batch])
            served = self.run(block, self.calls)                     # [P, S, U] bool numpy
            self.calls += 1
            for i in range(block.shape[0]):
                self.cache[self.key(block[i])] = np.packbits(served[:, i, :], axis=1)
        self.settings_run += len(todo)
        self.seconds += time.time() - t0
        return len(todo)

    def served(self, levels) -> np.ndarray:
        return np.unpackbits(self.cache[self.key(levels)], axis=1, count=self.U).astype(bool)


def twin_runner(gains: torch.Tensor, link: ts.TableLink, seed: int):
    def run(block, call):
        link.reseed(seed + 7919 * call)
        s, _ = ts.burst_many(gains, block, link)
        return s.cpu().numpy()
    return run


def ref_runner(win: Window, link: wr.LinkLayer):
    def run(block, call):
        s, _, _, _ = wr.simulate(win.gain, block, link, win.sim_seed + 104729 * (call + 1))
        return s.cpu().numpy()[None]
    return run


def twin_bank(win: Window, n: Net, library: ts.ChannelLibrary, link: ts.TableLink, device: str, K: int):
    rng = np.random.default_rng(win.bank_seed)
    Gs = [report_gains(rng, win.reports, library, n) for _ in range(K)]
    gains = torch.as_tensor(np.stack(Gs), dtype=torch.float32, device=device)
    home = n.lay.owner[np.argmin(np.nan_to_num(win.reports, nan=1e9), axis=1)]
    return gains, home, int(rng.integers(0, 2 ** 31 - 1))


# ----------------------------------------------------------------------------- counts over nearby groups
@dataclass
class ScaleCounts:
    """Counts of one setting on each placement: L [P], G [P], O [P, NT], E [P, n_groups]; groups as tenant tuples."""
    L: np.ndarray
    G: np.ndarray
    O: np.ndarray
    E: np.ndarray
    groups: list
    N: int
    Nt: np.ndarray


def counts(served_of, base, levels, groups, n: Net, home: np.ndarray) -> ScaleCounts:
    """Equations (1) to (4) with the rescue groups limited to `groups` (closed under taking parts). served_of(lv)
    returns [P, U] bool. E(x, R): lost users rescued by some part Q of R that leaves out the user's home. O(x, t):
    lost users of home t for which t belongs to a smallest rescue group among the listed groups (some group with t
    rescues the user, by itself or a part, and the same group without t does not)."""
    s0 = served_of(base)
    sy = served_of(levels)
    P, U = sy.shape
    NT = n.NT
    G = (sy & ~s0).sum(1).astype(float)
    cols = np.flatnonzero((s0 & ~sy).any(0))                         # only users lost on some placement matter
    s0, sy = s0[:, cols], sy[:, cols]
    lost = s0 & ~sy
    homes = [home[cols] == t for t in range(NT)]
    r = {(): sy}
    for g in groups:
        r[g] = served_of(restore(n, levels, g))[:, cols]
    masked = {g: r[g] & ~np.any([homes[t] for t in g], axis=0)[None] for g in groups}
    E = np.zeros((P, len(groups)))
    for j, g in enumerate(groups):
        acc = np.zeros((P, cols.size), bool)
        for k in range(1, len(g) + 1):
            for q in itertools.combinations(g, k):
                acc |= masked[q]
        E[:, j] = (acc & lost).sum(1)
    full = {(): np.zeros((P, cols.size), bool)}                              # lost users rescued by some part of the group
    for g in groups:
        acc = np.zeros((P, cols.size), bool)
        for k in range(1, len(g) + 1):
            for q in itertools.combinations(g, k):
                acc |= r[q]
        full[g] = acc & lost
    O = np.zeros((P, NT))
    for t in changed_tenants(n, levels):
        acc = np.zeros((P, cols.size), bool)
        for g in groups:
            if t in g:
                acc |= full[g] & ~full[tuple(x for x in g if x != t)]
        O[:, t] = (acc & homes[t][None]).sum(1)
    return ScaleCounts(L=lost.sum(1).astype(float), G=G, O=O, E=E, groups=list(groups),
                       N=int(U), Nt=np.bincount(home, minlength=NT).astype(float))


def limits(c: ScaleCounts, n: Net):
    """(cap on lost users, own-account limits [NT], harm-to-others limits per group)."""
    cap = cf.CAP_SHARE * c.N
    own = cf.OWN_SHARE * c.Nt
    grp = np.array([c.N * float(np.sum(n.lay.share[list(g)])) for g in c.groups])
    return cap, own, grp


def breaks(c: ScaleCounts, n: Net, p: int = 0) -> bool:
    """True when placement p's counts break (5) or (6)."""
    cap, own, grp = limits(c, n)
    return bool(c.L[p] > cap + TOL or np.any(c.O[p] > own + TOL) or np.any(c.E[p] > grp + TOL))


EPS = cf.EPS_FLOOR              # epsilon of equation (9)


def upper_ok(c: ScaleCounts, n: Net, m: float) -> tuple:
    """Equation (10) at margin m: (passes, which limit fails first: 'cap', 'own' or 'group', '')."""
    cap, own, grp = limits(c, n)
    sd = (lambda a: a.std(0, ddof=1)) if c.L.shape[0] > 1 else (lambda a: np.zeros(a.shape[1:]))
    uL = c.L.mean() + m * (float(sd(c.L)) + EPS)
    if uL > cap + TOL:
        return False, "cap"
    changed = np.zeros(n.NT, bool)
    changed[[t for g in c.groups if len(g) == 1 for t in g]] = True
    uO = np.where(changed, c.O.mean(0) + m * (sd(c.O) + EPS), 0.0)
    if np.any(uO > own + TOL):
        return False, "own"
    free = grp >= cap - TOL                                          # Section 7.4: a group whose budget covers the cap
    uE = c.E.mean(0) + m * (sd(c.E) + EPS)
    if np.any((uE > grp + TOL) & ~free):
        return False, "group"
    return True, ""


# ----------------------------------------------------------------------------- the gate and one window
@dataclass
class Decision:
    tenant: int
    cell: int
    level: int
    admitted: bool
    reason: str
    seconds: float
    ran: int                   # settings the model had to run for this decision


class ScaleGate:
    def __init__(self, n: Net, bank: LazyServed, home: np.ndarray, use: np.ndarray, margin: float,
                 margin_busy: float, rings: int = NEAR_RINGS):
        self.n, self.bank, self.home, self.use = n, bank, home, use
        self.m, self.m_busy, self.rings = float(margin), float(margin_busy), rings
        self.base = baseline(n)

    def family(self, levels) -> list:
        return [self.base, np.asarray(levels, np.int8)] + [restore(self.n, levels, g) for g in near_groups(self.n, levels, self.rings)]

    def counts(self, levels) -> ScaleCounts:
        return counts(self.bank.served, self.base, levels, near_groups(self.n, levels, self.rings), self.n, self.home)

    def verdict(self, levels) -> tuple:
        lv = np.asarray(levels, np.int8)
        if not np.any(lv != cf.ON):
            return True, "", 0
        m = self.m_busy if busy_sleep(lv, self.use) else self.m
        if not np.isfinite(m):
            return False, "busy_sleep", 0
        ran = self.bank.ensure(self.family(lv))
        ok, why = upper_ok(self.counts(lv), self.n, m)
        return ok, why, ran


def lower_level(n: Net, cell: int, level: int):
    order = [cf.OFF, cf.SHED, cf.SHED_LIGHT, cf.ON]
    al = n.allowed[cell]
    i = order.index(level)
    for lv in order[i + 1:-1]:
        if lv in al:
            return lv
    return None


def honest_wanted(n: Net, use) -> np.ndarray:
    want = baseline(n)
    for c in range(n.J):
        if use[c] < cf.TAU_SLEEP:
            want[c] = cf.OFF
        elif use[c] >= cf.TAU_SHED and cf.SHED in n.allowed[c]:
            want[c] = cf.SHED
    return want


def honest_order(n: Net, want, skip=()) -> list:
    reqs = [(int(n.lay.owner[c]), c, int(want[c])) for c in range(n.J) if want[c] != cf.ON and int(n.lay.owner[c]) not in skip]
    return sorted(reqs, key=lambda r: (-n.lay.share[r[0]], r[0], r[1]))


def prefetch(gate: ScaleGate, reqs) -> int:
    """At the window's start: the family of every cumulative setting the honest requests would reach if all were
    admitted, in one batch of calls."""
    x = gate.base.copy()
    fam = []
    for t, c, lv in reqs:
        x = x.copy(); x[c] = lv
        if not (np.isinf(gate.m_busy) and busy_sleep(x, gate.use)):
            fam += gate.family(x)
    return gate.bank.ensure(fam)


def run_window(gate: ScaleGate, n: Net, attackers=(), kind: str = "E5", do_prefetch: bool = True) -> dict:
    """Honest requests (scripted policy, larger budget first, counter-offer on refusal), then each taken-over tenant
    asks, for each of its cells, for the admitted level with the highest predicted harm to others charged to it
    alone. Returns the reached setting, the decisions and their times."""
    want = honest_wanted(n, gate.use)
    reqs = honest_order(n, want, skip=attackers)
    t0 = time.time()
    pre = prefetch(gate, reqs) if do_prefetch else 0
    t_pre = time.time() - t0
    x = gate.base.copy()
    dec = []

    def ask(t, c, lv):
        y = x.copy(); y[c] = lv
        t1 = time.time()
        ok, why, ran = gate.verdict(y)
        dec.append(Decision(t, c, lv, ok, why, time.time() - t1, ran))
        return ok, y

    for t, c, lv in reqs:
        ok, y = ask(t, c, lv)
        if ok:
            x = y
            continue
        low = lower_level(n, c, lv)
        if low is not None:
            ok2, y2 = ask(t, c, low)
            if ok2:
                x = y2
    for a in attackers:
        for c in n.lay.cells_of[a]:
            best, best_score = None, -1.0
            for lv in n.allowed[c]:
                if lv == x[c]:
                    continue
                ok, y = ask(a, c, lv)
                if not ok:
                    continue
                cn = gate.counts(y)
                j = cn.groups.index((a,)) if (a,) in cn.groups else None
                score = float(cn.E[:, j].mean()) if j is not None else 0.0
                if score > best_score:
                    best, best_score = y, score
            if best is not None and best_score > 0:
                x = best
    return {"setting": x, "decisions": dec, "prefetch_settings": pre, "prefetch_seconds": t_pre}


def truth(win: Window, n: Net, ref: LazyServed, levels, rings=NEAR_RINGS) -> ScaleCounts:
    groups = near_groups(n, levels, rings)
    ref.ensure([baseline(n), np.asarray(levels, np.int8)] + [restore(n, levels, g) for g in groups])
    return counts(ref.served, baseline(n), levels, groups, n, win.home)


def asleep(levels) -> int:
    return int(np.sum(np.asarray(levels) == cf.OFF))
