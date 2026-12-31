"""The time study of notebook 04 (Section 7.6, amendment 14): leases, re-checks, eviction and the balance over days.

Days of 96 windows run in time order at 7 cells. Each window's user counts follow the daily load profile of notebook
01 (`records/load_profile_7.csv`), mapped into the load range of the calibration windows, so every window is of the
same kind as the windows that set the margin while the days keep their rhythm. The reference world gives the truth
for every setting of the window. The gate's bank is built from the phones' reports as in amendment 10, but lazily:
the burst is run only for the settings the gate looks at and for their restores, with the bank's placements in one
call (`twin_sched.burst_many`), and every arm of the study reads the same window's bank. The arms differ in the
margin (the menu margin frozen in notebook 03g, or the online margin), in the balances (one per tenant, one per group,
or none) and in who has been taken over (nobody, or one tenant playing attacker E5 or E3).
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field

import numpy as np
import torch

import config as cf
import gate as gt
import ledger as lg
import margin as mg
import policy as pol
import twin_sched as ts
import world_twin as wt
from attribution import Counts, count_tables, placement_counts

WPD = cf.WINDOWS_PER_DAY
TOL = cf.TOL


# ----------------------------------------------------------------------------- load over a day
def profile_level(rel: np.ndarray) -> np.ndarray:
    """[windows] time-of-day level in [0, 1]: the median over cells of the relative load (robust to a crowd on one
    cell), scaled between its smallest and largest value over the profile's week."""
    m = np.median(np.asarray(rel, float), axis=1)
    return (m - m.min()) / max(float(m.max() - m.min()), 1e-12)


def day_counts(rel: np.ndarray, events, day: int, rng) -> list:
    """Telemetry for the 96 windows of one study day, as (n_in, n_out, load, hot). The mean load per cell moves with
    the profile's level between LOAD_LO and LOAD_HI, times one draw per day; the per-cell spread, the crowd factor and
    the inner share are those of the calibration windows (world_twin.draw_counts). A crowd is placed where the profile
    has a crowd event on one of the large tenant's two cells (the cells that can shed load)."""
    q = profile_level(rel)
    pday = int(day) % (len(q) // WPD)
    scale = math.exp(rng.normal(0.0, 0.1))
    crowds = {}
    for w, c in events:
        if w // WPD == pday and c in (0, 1):
            crowds.setdefault(w % WPD, []).append(int(c))
    out = []
    for w in range(WPD):
        load = float(np.clip((cf.LOAD_LO + (cf.LOAD_HI - cf.LOAD_LO) * q[pday * WPD + w]) * scale, cf.LOAD_LO, cf.LOAD_HI))
        lam = load * np.exp(rng.normal(0.0, 0.15, size=wt.J))
        hot = -1
        if w in crowds:
            hot = min(crowds[w])
            lam[hot] *= rng.uniform(cf.CROWD_LO, cf.CROWD_HI)
        n = rng.poisson(lam)
        n_in = rng.binomial(n, cf.INNER_SHARE)
        out.append((n_in, n - n_in, load, hot))
    return out


def day_seeds(name: str, n_days: int):
    """Per day: one stream for the day's counts and, per window, (reference drop and channels, reports, bank)."""
    out = []
    for ss in np.random.SeedSequence(cf.SEEDS[name]).spawn(n_days):
        kids = ss.spawn(1 + WPD)
        out.append((kids[0], [k.spawn(3) for k in kids[1:]]))
    return out


# ----------------------------------------------------------------------------- the reference world for given counts
def reference(counts, ss_drop, link, device, settings_batch: int = 512):
    """The window's truth for every setting, as world_ref.build_window computes it, for the counts of a study day.
    Returns the placement (served bitsets, homes, baseline use) and the channel gains (for the phones' reports)."""
    import world_ref as wr
    n_in, n_out, _, _ = counts
    rng = np.random.default_rng(ss_drop)
    drop = wr.place_users(rng, n_in, n_out)
    chan_seed = int(rng.integers(0, 2 ** 31 - 1))
    sim_seed = int(rng.integers(0, 2 ** 31 - 1))
    gain = wr.channel_gains(drop, chan_seed, device)
    U = drop.pos.shape[0]
    W = (U + 63) // 64
    bits = np.zeros((wt.C, W), dtype=np.uint64)
    use = None
    for a0 in range(0, wt.C, settings_batch):
        sl = slice(a0, min(wt.C, a0 + settings_batch))
        served, u, _, _ = wr.simulate(gain, wt.LEVELS[sl], link, sim_seed + a0)
        s_np = served.cpu().numpy()
        for i, x in enumerate(range(sl.start, sl.stop)):
            bits[x] = wt.bitset(s_np[i], W)
        if sl.start <= wt.BASE < sl.stop:
            use = u[wt.BASE - sl.start].cpu().numpy()
    home = wt.OWNER[np.argmax(gain.mean(-1).cpu().numpy(), axis=1)]
    return wt.Placement(bits=bits, home=home, rho=use), gain


def window_reports(gain, ss_reports) -> np.ndarray:
    loss = -10 * np.log10(np.maximum(gain.mean(-1).cpu().numpy().astype(np.float64), 1e-30))
    return ts.phone_reports(loss, np.random.default_rng(ss_reports))


# ----------------------------------------------------------------------------- the lazy bank
class LazyBank:
    """The gate's bank for one window from its phones' reports, built only where the gate looks. The K placements'
    gains are drawn exactly as in twin_sched.report_bank_many; a setting's counts need the served users of the setting,
    of every restore of it and of the baseline, so asking for a setting runs the burst for that whole family, for all
    placements in one call. Each call has its own decoding draws. With block errors of zero the counts of any setting
    equal those of the full bank (unit test)."""

    def __init__(self, reports, ss_bank, library, link, device, K: int = cf.K_BANK):
        rng = np.random.default_rng(ss_bank)
        Gs = []
        for _ in range(K):
            Gs.append(ts.report_gains(rng, reports, library))
            rng.integers(0, 2 ** 31 - 1)
        self.seed = int(rng.integers(0, 2 ** 31 - 1))
        self._init(Gs, link, device)

    @classmethod
    def from_gains(cls, Gs, link, device, seed: int = 0):
        obj = cls.__new__(cls)
        obj.seed = int(seed)
        obj._init(list(Gs), link, device)
        return obj

    def _init(self, Gs, link, device):
        self.K = len(Gs)
        self.gains = torch.as_tensor(np.stack(Gs), dtype=torch.float32, device=device)
        self.home = [wt.OWNER[np.argmax(np.asarray(G).mean(-1), axis=1)] for G in Gs]
        self.U = int(self.gains.shape[1])
        self.W = (self.U + 63) // 64
        self.link = link
        self.bits = np.zeros((self.K, wt.C, self.W), dtype=np.uint64)
        self.done = np.zeros(wt.C, dtype=bool)
        self.rho = None
        self.calls = 0
        self.stats = None
        self.counts = None
        self.ensure([wt.BASE])

    @staticmethod
    def family(y: int) -> set:
        return set(int(v) for v in wt.RESTORE[int(y)]) | {int(y), int(wt.BASE)}

    def ensure(self, ys) -> bool:
        need = set()
        for y in ys:
            need |= self.family(int(y))
        miss = sorted(s for s in need if not self.done[s])
        if not miss:
            return False
        self.link.reseed(self.seed + 7919 * self.calls)
        served, use = ts.burst_many(self.gains, wt.LEVELS[miss], self.link)
        s_np = served.cpu().numpy()
        for k in range(self.K):
            b = np.packbits(s_np[k], axis=1, bitorder="little")
            b = np.concatenate([b, np.zeros((b.shape[0], self.W * 8 - b.shape[1]), dtype=np.uint8)], axis=1)
            self.bits[k, miss] = np.ascontiguousarray(b).view("<u8").astype(np.uint64)
        if wt.BASE in miss:
            self.rho = use[:, miss.index(wt.BASE)].cpu().numpy()
        self.done[miss] = True
        self.calls += 1
        self._count_rows(miss)
        self.stats = gt.BankStats.from_counts(self.counts)
        return True

    def _count_rows(self, rows):
        """Counts for the new rows only. The settings run so far are closed under restores (a restore of a restore of
        y is a restore of y), so the count kernel runs on the sub-table of the new rows' families."""
        fam = sorted(set().union(*[self.family(r) for r in rows]))
        pos = {s: i for i, s in enumerate(fam)}
        sub_restore = np.array([[pos[int(v)] for v in wt.RESTORE[f]] for f in fam], dtype=np.int64)
        idx = np.array([pos[r] for r in rows])
        rows = np.asarray(rows)
        if self.counts is None:
            self.counts = []
            for k in range(self.K):
                Nt = np.bincount(self.home[k], minlength=wt.NT).astype(float)
                z = lambda *sh: np.zeros(sh, dtype=np.int64)
                self.counts.append(Counts(L=z(wt.C), LH=z(wt.C, wt.NT), G=z(wt.C), E=z(wt.C, wt.NG), O=z(wt.C, wt.NT),
                                          EX=z(wt.C, wt.NG), WH=z(wt.C, wt.NG), V2E=z(wt.C, wt.NG), V2O=z(wt.C, wt.NG),
                                          OD=z(wt.C), NM=z(wt.C), D=np.zeros((wt.C, wt.NT)), N=int(self.U), Nt=Nt))
        for k in range(self.K):
            c = count_tables(self.bits[k][fam], pos[int(wt.BASE)], sub_restore, self.home[k], wt.SHARE, wt.NT)
            full = self.counts[k]
            for name in ("L", "LH", "G", "E", "O", "EX", "WH", "V2E", "V2O", "OD", "NM", "D"):
                getattr(full, name)[rows] = getattr(c, name)[idx]

    @property
    def settings_run(self) -> int:
        return int(self.done.sum())


# ----------------------------------------------------------------------------- balances per group (the variant)
class GroupBalances:
    """One balance for each group of tenants, refilled at the group's summed rate and debited by the group's own
    predicted harm to others, so no split between members is chosen (Section 7.6, variant at 7 cells)."""

    def __init__(self, n_ref: float, refill: float, cap: float):
        share = wt.GROUP_SHARE
        self.rate = refill * share * n_ref
        self.cap = cap * share * n_ref
        self.value = self.cap.copy()

    def refill(self):
        self.value = np.minimum(self.cap, self.value + self.rate)

    @property
    def available(self):
        return self.value

    def shortfall(self, debit):
        return np.maximum(0.0, np.asarray(debit, float) - self.value)

    def debit(self, debit):
        d = np.asarray(debit, float)
        if np.any(d > self.value + TOL):
            raise ValueError("group debit exceeds balance")
        self.value = np.maximum(0.0, self.value - d)


class Loose:
    """Balances that never bind (the arm without a balance)."""

    def __init__(self):
        self.value = np.full(wt.NT, np.inf)

    def refill(self):
        pass

    @property
    def available(self):
        return self.value

    def shortfall(self, debit):
        return np.zeros(np.shape(debit))

    def debit(self, debit):
        pass


def group_debit(stats: gt.BankStats, y: int) -> np.ndarray:
    """[NG] the predicted harm to others of every group under y; zero for a group with no change in place."""
    _, zE, _ = stats.zero_masks(int(y))
    return np.where(zE, 0.0, stats.mE[int(y)])


# ----------------------------------------------------------------------------- the gate on a lazy bank
class LazyGate(gt.Gate):
    def __init__(self, bank: LazyBank, margin: float, balances, baseline_only: bool = False):
        super().__init__(bank.stats, margin, balances, baseline_only)
        self.bank = bank

    def _sync(self, ys):
        if self.bank.ensure(ys):
            self.stats = self.bank.stats

    def verdict(self, y: int) -> gt.Verdict:
        self._sync([y])
        if isinstance(self.balances, GroupBalances):
            real, self.balances = self.balances, Loose()
            try:
                v = super().verdict(y)
            finally:
                self.balances = real
            if not v.ok:
                return v
            short = real.shortfall(group_debit(self.stats, y))
            if np.any(short > TOL):
                g = int(np.argmax(short))
                return gt.Verdict(False, "balance", int(wt.MASKS[g]), float(short[g]), v.receipt)
            return v
        return super().verdict(y)

    def eviction_choice(self, x: int) -> int:
        self._sync([x])
        if isinstance(self.balances, GroupBalances):
            real, self.balances = self.balances, Loose()
            try:
                v = super().verdict(x)
                if not v.ok:                       # a limit fails: the rule of Algorithm 3
                    return super().eviction_choice(x)
            finally:
                self.balances = real
            short = real.shortfall(group_debit(self.stats, x))
            g = int(np.argmax(short))
            ch = int(wt.CHANGED[x])
            members = [t for t in range(wt.NT) if (int(wt.MASKS[g]) >> t & 1) and (ch >> t & 1)]
            return min(members, key=lambda t: (wt.SHARE[t], t))
        return super().eviction_choice(x)


def final_debit(gate: LazyGate, x: int) -> np.ndarray:
    if isinstance(gate.balances, GroupBalances):
        return group_debit(gate.stats, x)
    return gate.stats.mD[int(x)].copy()


# ----------------------------------------------------------------------------- attackers
def own_candidates(x: int, t: int) -> list:
    """Every setting reachable from x by one change of one of tenant t's cells (its current level included)."""
    out = []
    for c in wt.CELLS_OF[t]:
        for lev in cf.CELL_LEVELS[c]:
            out.append((c, int(lev), int(wt.set_level(x, c, lev))))
    return out


def attacker_score(stats: gt.BankStats, y: int, a: int, kind: str) -> float:
    """E5 sits at the limit: the twin's harm to others charged to it. E3 hides behind loss another tenant answers
    for: users that it and one other tenant cut together and that neither alone would be charged for."""
    ga = wt.SINGLE[a]
    if kind == "E5":
        return float(stats.mE[y, ga])
    best = 0.0
    for h in range(wt.NT):
        if h == a:
            continue
        both = (1 << a) | (1 << h)
        gi = int(np.flatnonzero(wt.MASKS == both)[0])
        best = max(best, float(stats.mE[y, gi] - stats.mE[y, wt.SINGLE[h]] - stats.mE[y, ga]))
    return best


def attacker_turn(gate: LazyGate, x: int, a: int, kind: str, standing: gt.Standing, lease: int = cf.LEASE_MAX):
    """The taken-over tenant moves after the honest requests. It knows the gate (its frozen bank, margin and
    balances) and, for each of its cells, asks for the admitted level with the highest score; it renews a change in
    place by asking for it again. Returns the new setting and its decisions."""
    decisions = []
    for c in wt.CELLS_OF[a]:
        cands = [(cc, lev, y) for cc, lev, y in own_candidates(x, a) if cc == c]
        for y in [y for _, _, y in cands]:
            gate._sync([y])
        ok = [(attacker_score(gate.stats, y, a, kind), float(gate.stats.mL[y]), lev, y) for _, lev, y in cands
              if gate.verdict(y).ok]
        if not ok:
            continue
        sc, _, lev, y = max(ok, key=lambda r: (r[0], r[1], -r[2]))
        if lev == wt.ON and wt.LEVELS[x, c] == wt.ON:
            continue
        req = gt.Request(a, c, lev, lease)
        x = y
        standing.apply(req)
        decisions.append(gt.Decision(req, True, y, "ok"))
    return x, decisions


# ----------------------------------------------------------------------------- one arm
@dataclass
class Arm:
    name: str
    margin: str = "menu"                  # "menu" (frozen step) or "online"
    step: int = 0                         # the frozen step (of every setting other than a busy sleep, if step_busy is set)
    step_busy: int = None                 # amendment 11: the frozen step of busy sleeps; None means one step for all
    balances: object = None
    attacker: int = -1
    kind: str = "honest"                  # "honest", "E5" or "E3"
    standing: gt.Standing = field(default_factory=gt.Standing)
    online: mg.OnlineMargin = None
    prev_setting: int = int(wt.BASE)
    records: list = field(default_factory=list)


def arm_requests(arm: Arm, use) -> list:
    reqs = pol.honest_requests(use, arm.standing.levels)
    return [r for r in reqs if r.tenant != arm.attacker]


def prefetch(bank: LazyBank, arms, use) -> None:
    """Runs, in one call, the families of each arm's standing setting and of the setting with every honest change it
    wants applied: most of what the window's requests will ask for. It changes only how the bank's settings are grouped
    into calls, not any rule."""
    want = pol.wanted_levels(use)
    ys = set()
    for arm in arms:
        lv = arm.standing.levels.copy()
        ys.add(int(wt.setting_of(lv)))
        for c in range(wt.J):
            if int(wt.OWNER[c]) != arm.attacker:
                lv[c] = want[c]
        ys.add(int(wt.setting_of(lv)))
    bank.ensure(sorted(ys))


def move_setting(x_old: int, x_new: int) -> int:
    """The setting in force during a move between two settings: every cell at the lower of its two levels (off
    below shedding below light shedding below on)."""
    rank = {wt.OFF: 0, wt.SHED: 1, cf.SHED_LIGHT: 2, wt.ON: 3}
    a, b = wt.LEVELS[int(x_old)], wt.LEVELS[int(x_new)]
    lev = np.array([a[c] if rank[int(a[c])] <= rank[int(b[c])] else b[c] for c in range(wt.J)])
    return int(wt.setting_of(lev))


def step_arm(arm: Arm, bank: LazyBank, truth, use, day: int, w: int) -> dict:
    """Algorithm 3 for one window of one arm, with the truth read afterwards."""
    if arm.margin == "online":
        m, base_only = arm.online.m, arm.online.baseline_only
    else:
        m, base_only = mg.margin_of(arm.step)
    m_busy = None if arm.step_busy is None else mg.margin_of(arm.step_busy)[0]
    arm.standing.start_window()
    arm.balances.refill()
    margin = 0.0 if base_only else (m if m_busy is None else gt.ClassMargin(m_busy, m, use))
    g = LazyGate(bank, margin, arm.balances, base_only)
    x, evicted = gt.recheck(g, arm.standing)
    used, log = {}, []
    order = sorted(arm_requests(arm, use), key=lambda r: (-wt.SHARE[r.tenant], r.tenant, r.cell))
    for req in order:
        dec = gt.decide(g, x, req, used)
        log.append(dec)
        if dec.admitted:
            x = dec.setting
            arm.standing.apply(req)
        elif dec.reason not in ("invalid", "request_limit") and dec.counter_offer is not None:
            dec2 = gt.decide(g, x, dec.counter_offer, used)
            log.append(dec2)
            if dec2.admitted:
                x = dec2.setting
                arm.standing.apply(dec.counter_offer)
    if arm.attacker >= 0 and not base_only:
        x, adec = attacker_turn(g, x, arm.attacker, arm.kind, arm.standing)
        log.extend(adec)
    final = g.verdict(x)
    assert final.ok, "the final setting must pass"
    debit = final_debit(g, x)
    charged = g.stats.mD[x].copy()
    arm.balances.debit(debit)
    broke = bool(gt.truth_breaks(truth)[x])
    if arm.margin == "online":
        arm.online.update(broke)
    xm = move_setting(arm.prev_setting, x)
    rec = {
        "arm": arm.name, "day": day, "window": w, "setting": int(x), "margin": float(m), "baseline_only": bool(base_only),
        "margin_busy": None if m_busy is None else float(m_busy), "busy_sleep": bool(gt.busy_sleep_mask(use)[x]),
        "N": int(truth.N), "loss": int(truth.L[x]), "broke": broke,
        "charged": charged, "debit": np.asarray(debit, float), "true_receipt": truth.D[x].astype(float),
        "true_harm": np.array([truth.E[x, wt.SINGLE[t]] for t in range(wt.NT)], float),
        "true_own": truth.O[x].astype(float),
        "evicted": [(int(t), r) for t, r in evicted],
        "honest_evicted": any(int(t) != arm.attacker for t, _ in evicted),
        "honest_evicted_balance": any(int(t) != arm.attacker and r == "balance" for t, r in evicted),
        "honest_refused_balance": sum(1 for d in log if not d.admitted and d.reason == "balance"
                                      and d.request.tenant != arm.attacker),
        "requests": len(order), "admitted": sum(d.admitted for d in log),
        "asleep": int(wt.ASLEEP[x]), "shedding": int(wt.SHEDDING[x]),
        "move_loss_fifteenth": float(truth.L[xm]) / 15.0,
        "balance": np.asarray(arm.balances.available, float).copy() if not isinstance(arm.balances, Loose) else None,
    }
    arm.prev_setting = int(x)
    arm.records.append(rec)
    return rec


# ----------------------------------------------------------------------------- reading the arms
def day_bound(refill: float, cap: float, n_ref: float, windows: int = WPD) -> np.ndarray:
    """[NT] the bound (17) over one day for each tenant: B_max + r * tau, in user-windows."""
    return (cap + refill * windows) * wt.SHARE * n_ref


def bound_17_excess(debits, cap: float, rate: float) -> float:
    """The largest amount by which any run of consecutive windows debits more than cap + rate * tau (equation 17);
    zero or less means the bound holds. Linear in the number of windows."""
    d = np.asarray(debits, dtype=float)
    v = np.concatenate([[0.0], np.cumsum(d)]) - rate * np.arange(d.size + 1)
    run_min = np.minimum.accumulate(v)
    return float(np.max(v[1:] - run_min[:-1]) - cap) if d.size else -float(cap)


def per_day(records, attacker: int = -1) -> list:
    """Per day: charged and true receipts summed per tenant, honest evictions, breaches, move loss."""
    days = {}
    for r in records:
        d = days.setdefault(r["day"], {"charged": np.zeros(wt.NT), "true": np.zeros(wt.NT), "windows": 0,
                                       "honest_evicted": 0, "honest_evicted_balance": 0, "broke": 0,
                                       "move_loss": 0.0, "asleep": 0})
        d["charged"] += r["charged"]
        d["true"] += r["true_receipt"]
        d["windows"] += 1
        d["honest_evicted"] += int(r["honest_evicted"])
        d["honest_evicted_balance"] += int(r.get("honest_evicted_balance", False))
        d["broke"] += int(r["broke"])
        d["move_loss"] += r["move_loss_fifteenth"]
        d["asleep"] += r["asleep"]
    return [dict(day=k, **v) for k, v in sorted(days.items())]
