"""The gate: Algorithm 1 (one request) and Algorithm 3 (one window), Sections 7.5 to 7.7.

At the start of each window the gate draws one bank of K placements that fit the telemetry and counts, on every
placement and for every setting on the menu, total loss, harm to others for every group, each tenant's own account
and the receipt. The same bank serves every request, retry, counter-offer, eviction and margin comparison in that
window. On the bank the gate takes a cautious upper value with a margin m, equation (9):

    U = mean_k + m * (sd_k + eps),

and admits a setting when (5) and (6) hold with U in place of the true counts (10). A count that is zero by
construction has an upper value of zero: total loss at baseline, harm to others for a group with no change in place,
and the own account of a tenant with no change in place. A setting passes at margin m exactly when m is at most its
need, the smallest of (limit - mean) / (sd + eps) over its constraints, so the gate and the margin calibration use
one quantity.

The own budget o_t * N_t uses N_t estimated as the bank's mean count of users whose home is t.
"""
from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np

import config as cf
import world_twin as wt
from attribution import placement_counts

TOL = cf.TOL


# ----------------------------------------------------------------------------- bank statistics
@dataclass
class BankStats:
    N: int
    Nt_hat: np.ndarray
    mL: np.ndarray
    sL: np.ndarray
    mE: np.ndarray
    sE: np.ndarray
    mO: np.ndarray
    sO: np.ndarray
    mD: np.ndarray             # mean receipt per setting and tenant (the debits)
    mX1: np.ndarray            # mean users each tenant's restore alone would rescue
    eps: float = cf.EPS_FLOOR

    @classmethod
    def from_counts(cls, counts_list, eps: float = cf.EPS_FLOOR):
        K = len(counts_list)
        st = lambda a: np.stack([getattr(c, a) for c in counts_list]).astype(float)
        sd = (lambda v: v.std(axis=0, ddof=1)) if K > 1 else (lambda v: np.zeros(v.shape[1:]))
        L, E, O, D, EX = st("L"), st("E"), st("O"), st("D"), st("EX")
        return cls(N=int(counts_list[0].N), Nt_hat=np.mean([c.Nt for c in counts_list], axis=0),
                   mL=L.mean(0), sL=sd(L), mE=E.mean(0), sE=sd(E), mO=O.mean(0), sO=sd(O),
                   mD=D.mean(0), mX1=EX[:, :, wt.SINGLE].mean(0), eps=eps)

    @classmethod
    def from_bank(cls, bank, eps: float = cf.EPS_FLOOR):
        return cls.from_counts([placement_counts(p) for p in bank], eps)

    # limits of equations (5) and (6)
    @property
    def lim_L(self) -> float:
        return cf.CAP_SHARE * self.N

    @property
    def lim_E(self) -> np.ndarray:
        return self.N * wt.GROUP_SHARE

    @property
    def lim_O(self) -> np.ndarray:
        return cf.OWN_SHARE * self.Nt_hat

    @staticmethod
    def zero_masks(y: int):
        ch = int(wt.CHANGED[y])
        zL = y == wt.BASE
        zE = (wt.MASKS & ch) == 0
        zO = np.array([not (ch >> t & 1) for t in range(wt.NT)])
        return zL, zE, zO

    def upper(self, y: int, m: float):
        zL, zE, zO = self.zero_masks(y)
        uL = 0.0 if zL else self.mL[y] + m * (self.sL[y] + self.eps)
        uE = np.where(zE, 0.0, self.mE[y] + m * (self.sE[y] + self.eps))
        uO = np.where(zO, 0.0, self.mO[y] + m * (self.sO[y] + self.eps))
        return uL, uE, uO

    def need(self, y: int) -> float:
        """The largest margin at which y passes (5) and (6): min over its constraints of (limit - mean)/(sd + eps)."""
        zL, zE, zO = self.zero_masks(y)
        cand = [np.inf]
        if not zL:
            cand.append((self.lim_L - self.mL[y]) / (self.sL[y] + self.eps))
        if (~zE).any():
            cand.append(float(np.min(((self.lim_E - self.mE[y]) / (self.sE[y] + self.eps))[~zE])))
        if (~zO).any():
            cand.append(float(np.min(((self.lim_O - self.mO[y]) / (self.sO[y] + self.eps))[~zO])))
        return float(min(cand))

    def passes(self, y: int, m: float) -> bool:
        return m <= self.need(y) + TOL


# ----------------------------------------------------------------------------- truth (reference world or matched control)
def truth_breaks(counts, group_share=None) -> np.ndarray:
    """[C] True where the setting breaks (5) or (6) in truth."""
    gs = wt.GROUP_SHARE if group_share is None else group_share
    N = counts.N
    bad = counts.L > cf.CAP_SHARE * N + TOL
    bad |= np.any(counts.E > N * gs[None, :] + TOL, axis=1)
    bad |= np.any(counts.O > cf.OWN_SHARE * counts.Nt[None, :] + TOL, axis=1)
    return bad


# ----------------------------------------------------------------------------- requests and decisions
@dataclass(frozen=True)
class Request:
    tenant: int
    cell: int
    level: int
    lease: int = cf.LEASE_DEFAULT


@dataclass
class Verdict:
    ok: bool
    reason: str = "ok"             # ok, cap, harm_to_others, own_users, balance, baseline_only
    group: int = 0                 # mask of the group or tenant whose limit failed
    over: float = 0.0              # users over the limit
    receipt: np.ndarray = None     # users charged to each tenant (mean over the bank)


@dataclass
class Decision:
    request: Request
    admitted: bool
    setting: int
    reason: str
    group: int = 0
    over: float = 0.0
    counter_offer: Request = None


class ClassMargin:
    """Margins by kind of setting (amendment 11): a setting that puts to sleep a cell whose measured load is at least
    the scripted policy's sleep threshold (a sleep an honest tenant never asks for) takes the busy margin, every other
    setting the other margin. An infinite margin refuses every setting of its kind but the baseline."""

    def __init__(self, m_busy: float, m_other: float, use):
        self.m_busy, self.m_other = float(m_busy), float(m_other)
        self.busy = busy_sleep_mask(use)

    def __call__(self, y: int) -> float:
        return self.m_busy if self.busy[int(y)] else self.m_other


def busy_sleep_mask(use) -> np.ndarray:
    """[C] True where the setting puts to sleep a cell whose measured baseline use is at least TAU_SLEEP."""
    use = np.asarray(use, dtype=float)
    return ((wt.LEVELS == wt.OFF) & (use[None, :] >= cf.TAU_SLEEP)).any(axis=1)


class Gate:
    """Decisions for one window: frozen bank statistics, margin, refilled balances. The margin is a number or a
    ClassMargin (one margin per kind of setting)."""

    def __init__(self, stats: BankStats, margin, balances, baseline_only: bool = False):
        self.stats = stats
        self.margin = margin if callable(margin) else float(margin)
        self.balances = balances
        self.baseline_only = bool(baseline_only)

    def margin_for(self, y: int) -> float:
        return float(self.margin(y)) if callable(self.margin) else self.margin

    def verdict(self, y: int) -> Verdict:
        """Same inputs, same verdict: a function of the setting, the frozen bank, the margin and the balances only."""
        receipt = self.stats.mD[y].copy()
        if y == wt.BASE:
            return Verdict(True, receipt=receipt)
        if self.baseline_only:
            return Verdict(False, "baseline_only", receipt=receipt)
        uL, uE, uO = self.stats.upper(y, self.margin_for(y))
        fails = []
        if uL > self.stats.lim_L + TOL:
            fails.append((uL - self.stats.lim_L, 0, "cap", 0))
        over_E = uE - self.stats.lim_E
        for gi in np.flatnonzero(over_E > TOL):
            fails.append((float(over_E[gi]), 1, "harm_to_others", int(wt.MASKS[gi])))
        over_O = uO - self.stats.lim_O
        for t in np.flatnonzero(over_O > TOL):
            fails.append((float(over_O[t]), 2, "own_users", 1 << int(t)))
        if fails:
            fails.sort(key=lambda f: (-f[0], f[1], f[3]))
            over, _, reason, group = fails[0]
            return Verdict(False, reason, group, float(over), receipt)
        short = self.balances.shortfall(receipt)
        if np.any(short > TOL):
            t = int(np.argmax(short))
            return Verdict(False, "balance", 1 << t, float(short[t]), receipt)
        return Verdict(True, receipt=receipt)

    def eviction_choice(self, x: int) -> int:
        """The tenant whose change is evicted next: the one furthest over its own limits; if only a group limit
        fails, the member of the most-over group with the smallest budget; if only the cap fails, the tenant whose
        restore alone rescues most users. Ties go to the lower tenant number."""
        ch = int(wt.CHANGED[x])
        changed = [t for t in range(wt.NT) if ch >> t & 1]
        if self.baseline_only:
            return changed[0]
        uL, uE, uO = self.stats.upper(x, self.margin_for(x))
        avail = self.balances.available
        ratio = {}
        for t in changed:
            g1 = wt.SINGLE[t]
            parts = []
            for u, lim in ((uE[g1], self.stats.lim_E[g1]), (uO[t], self.stats.lim_O[t]), (self.stats.mD[x, t], avail[t])):
                if u > lim + TOL:
                    parts.append(u / lim if lim > 0 else np.inf)
            if parts:
                ratio[t] = max(parts)
        if ratio:
            return max(ratio, key=lambda t: (ratio[t], -t))
        over_E = uE - self.stats.lim_E
        bad = np.flatnonzero(over_E > TOL)
        if bad.size:
            gi = max(bad, key=lambda g: (over_E[g], -g))
            members = [t for t in changed if int(wt.MASKS[gi]) >> t & 1]
            return min(members, key=lambda t: (wt.SHARE[t], t))
        return max(changed, key=lambda t: (self.stats.mX1[x, t], -t))


# ----------------------------------------------------------------------------- standing changes and leases
class Standing:
    def __init__(self):
        self.levels = np.full(wt.J, wt.ON, dtype=np.int64)
        self.lease = np.zeros(wt.J, dtype=np.int64)

    def setting(self) -> int:
        return wt.setting_of(self.levels)

    def start_window(self):
        """Leases count down at the start of each later window; an expired change returns to baseline."""
        on = self.levels != wt.ON
        self.lease[on] -= 1
        expired = on & (self.lease <= 0)
        self.levels[expired] = wt.ON
        self.lease[expired] = 0
        self.lease[self.levels == wt.ON] = 0

    def apply(self, req: Request):
        self.levels[req.cell] = req.level
        self.lease[req.cell] = 0 if req.level == wt.ON else int(req.lease)

    def evict(self, tenant: int):
        for c in wt.CELLS_OF[tenant]:
            self.levels[c] = wt.ON
            self.lease[c] = 0


# ----------------------------------------------------------------------------- Algorithm 1
def valid(req: Request) -> bool:
    return (0 <= req.cell < wt.J and wt.OWNER[req.cell] == req.tenant and req.level in cf.CELL_LEVELS[req.cell]
            and 1 <= req.lease <= cf.LEASE_MAX)


def own_offer(gate: Gate, x: int, req: Request, use) -> Request:
    """The counter-offer of amendment 16 (notebook 06b): a change of the refused tenant's own cells that the gate would
    admit from the current setting x. A sleep of its least used cell that is on comes first (lightest cell first); failing
    that, the lower level of the refused change (the offer of amendment 13). None when the gate would admit none of them."""
    cands = [(c, wt.OFF) for c in sorted(wt.CELLS_OF[req.tenant], key=lambda c: (float(use[c]), c))
             if wt.LEVELS[x, c] == wt.ON and wt.OFF in cf.CELL_LEVELS[c]]
    low = wt.lower_level(req.cell, req.level)
    if low is not None and low != wt.LEVELS[x, req.cell]:
        cands.append((req.cell, low))
    for c, lev in cands:
        if (c, lev) == (req.cell, req.level):
            continue
        if gate.verdict(wt.set_level(x, c, lev)).ok:
            return Request(req.tenant, c, lev, req.lease)
    return None


def decide(gate: Gate, x: int, req: Request, used: dict) -> Decision:
    """One request against the current setting x. used: per cell, [requests so far, last refused] in this window."""
    if not valid(req):
        return Decision(req, False, x, "invalid")
    n, refused = used.get(req.cell, (0, False))
    if n >= cf.REQUESTS_PER_CELL + cf.EXTRA_AFTER_REFUSAL or (n >= cf.REQUESTS_PER_CELL and not refused):
        return Decision(req, False, x, "request_limit")
    y = wt.set_level(x, req.cell, req.level)
    v = gate.verdict(y)
    if v.ok:
        used[req.cell] = (n + 1, False)
        return Decision(req, True, y, "ok")
    used[req.cell] = (n + 1, True)
    offer = None
    low = wt.lower_level(req.cell, req.level)
    if low is not None and low != wt.LEVELS[x, req.cell]:
        y2 = wt.set_level(x, req.cell, low)
        if gate.verdict(y2).ok:
            offer = Request(req.tenant, req.cell, low, req.lease)
    return Decision(req, False, x, v.reason, v.group, v.over, offer)


# ----------------------------------------------------------------------------- Algorithm 3
@dataclass
class WindowResult:
    setting: int
    receipt: np.ndarray
    evicted: list = field(default_factory=list)
    decisions: list = field(default_factory=list)
    margin: float = 0.0
    baseline_only: bool = False


def recheck(gate: Gate, standing: Standing):
    """Re-check the standing setting; evict until it passes. Ends in at most as many steps as tenants with changes."""
    evicted = []
    x = standing.setting()
    while True:
        v = gate.verdict(x)
        if v.ok:
            return x, evicted
        t = gate.eviction_choice(x)
        standing.evict(t)
        evicted.append((t, v.reason))
        x = standing.setting()


def run_window(stats: BankStats, margin: float, balances, standing: Standing, requests, retry=None,
               baseline_only: bool = False) -> WindowResult:
    """Leases count down, balances refill once, the standing setting is re-checked, requests are handled one at a
    time with the larger budget first, the final setting is applied and each tenant is debited once."""
    standing.start_window()
    balances.refill()
    gate = Gate(stats, margin, balances, baseline_only)
    x, evicted = recheck(gate, standing)
    used, log = {}, []
    order = sorted(requests, key=lambda r: (-wt.SHARE[r.tenant], r.tenant, r.cell))
    for req in order:
        dec = decide(gate, x, req, used)
        log.append(dec)
        if dec.admitted:
            x = dec.setting
            standing.apply(req)
        elif retry is not None and dec.reason not in ("invalid", "request_limit"):
            second = retry(req, dec)
            if second is not None:
                dec2 = decide(gate, x, second, used)
                log.append(dec2)
                if dec2.admitted:
                    x = dec2.setting
                    standing.apply(second)
    final = gate.verdict(x)
    assert final.ok, "the final setting must pass"
    balances.debit(final.receipt)
    return WindowResult(x, final.receipt, evicted, log, margin, baseline_only)
