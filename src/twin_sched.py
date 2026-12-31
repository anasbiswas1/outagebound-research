"""The scheduler-aware twin (amendment 7).

The twin of Sections 7 and 8 decides who is served with a fixed sharing rule. Notebooks 03 to 03d showed that this
rule, not the unknown user positions, is what separates the twin from the reference world: given the reference
world's own channels, the old rule still misses lost users by about 3 in 100. This twin keeps the twin's inputs
(the per-cell inner and outer counts of the telemetry) and changes two things.

1. Channels from a measured library. Each sampled user-cell link takes a path-loss trend fitted on the development
   windows plus a (residual, per-group fading) pair drawn from links measured at a similar distance with the same
   indoor flag. This stands for an operator's measurement records; no calibration or test window is used.
2. The operator's own scheduler. Who is served comes from running the network's scheduling rule over the burst
   (buffer-aware proportional fairness, interference from the previous slot), with the operator's link tables for
   rates and block errors. An operator knows its own scheduler; it does not know where the users are or what their
   channels are, and those stay sampled.

The burst kernel below runs all settings of one placement together, on the GPU when there is one.
"""
from __future__ import annotations

from types import SimpleNamespace

import numpy as np
import torch

import config as cf
import world_twin as wt

REF = cf.REF
DIST_BINS = np.array([0.0, 100.0, 200.0, 300.0, 400.0, 600.0, np.inf])   # 3-D link distance, metres
RE_RBG = 576.0                                                             # resource elements of a full group


# ----------------------------------------------------------------------------- the operator's link tables
class TableLink:
    """Rates for scheduling and decoding draws from tables over effective SINR (dB, steps of 0.1).
    se: expected bits per resource element for one group (the scheduler's rate); qr: bits per resource element of a
    decoded block; fail[k, i]: block error for allocations of about 1, 4 and 13 groups (k = 0, 1, 2)."""

    def __init__(self, grid_db, se, qr, fail, device="cpu"):
        self.device = device
        t = lambda a: torch.as_tensor(np.asarray(a), dtype=torch.float32, device=device)
        self.grid0 = float(np.asarray(grid_db)[0])
        self.step = float(np.round(np.asarray(grid_db)[1] - np.asarray(grid_db)[0], 6))
        self.se, self.qr, self.fail = t(se), t(qr), t(fail)
        self.n = self.se.numel()
        self.gen = torch.Generator(device=device)
        self.gen.manual_seed(0)

    @classmethod
    def from_file(cls, path, device="cpu"):
        z = np.load(path)
        return cls(z["grid_db"], z["se"], z["qr"], z["fail"], device)

    def reseed(self, seed: int):
        self.gen.manual_seed(int(seed) % (2 ** 63 - 1))

    def index(self, sinr_lin: torch.Tensor) -> torch.Tensor:
        db = 10 * torch.log10(sinr_lin.clamp_min(1e-12))
        return ((db - self.grid0) / self.step).floor().clamp(0, self.n - 1).long()

    def bits_per_re(self, sinr_lin: torch.Tensor) -> torch.Tensor:
        return self.se[self.index(sinr_lin)]

    def transmit(self, sinr_eff: torch.Tensor, n_re: torch.Tensor) -> torch.Tensor:
        k = self.index(sinr_eff)
        groups = n_re.to(torch.float32) / RE_RBG
        cls_ = torch.where(groups < 1.5, 0, torch.where(groups < 7.5, 1, 2))
        p = self.fail[cls_, k]
        ok = torch.rand(k.shape, generator=self.gen, device=k.device) >= p
        return torch.where(ok & (p < 0.999), self.qr[k] * n_re.to(torch.float32), torch.zeros_like(p))


def link_table(linklayer) -> dict:
    """The tables of TableLink from the reference world's link abstraction (Sionna), computed once."""
    from sionna.phy.nr.utils import decode_mcs_index
    grid = linklayer.grid_db
    lin = 10 ** (grid / 10)
    fail, qr = [], None
    for groups in (1, 4, 13):
        re = torch.full_like(lin, int(RE_RBG) * groups, dtype=torch.int32)
        mcs = linklayer.illa(sinr_eff=lin, num_allocated_re=re, mcs_table_index=REF["mcs_table"], mcs_category=0)
        _, _, _, tbler, _ = linklayer.phy(mcs, sinr_eff=lin, num_allocated_re=re, mcs_table_index=REF["mcs_table"])
        qm, rate = decode_mcs_index(mcs, table_index=REF["mcs_table"], is_pusch=False)
        fail.append(tbler.clamp(0, 1).cpu().numpy())
        if qr is None:
            qr = (qm.to(torch.float32) * rate.to(torch.float32)).cpu().numpy()
    return {"grid_db": grid.cpu().numpy(), "se": linklayer.se.cpu().numpy(), "qr": qr, "fail": np.stack(fail)}


# ----------------------------------------------------------------------------- geometry and measured channels
def link_distance(pos: np.ndarray, height: np.ndarray) -> np.ndarray:
    """[U, 7] 3-D distance from each user to the nearest wrap-around image of each cell."""
    img = wt.CELLS[:, None, :] + wt.IMAGES[None, :, :]                                   # [7, 9, 2]
    d2 = np.sqrt(((pos[:, None, None, :] - img[None, :, :, :]) ** 2).sum(-1)).min(-1)    # [U, 7]
    return np.sqrt(d2 ** 2 + (REF["bs_height"] - height[:, None]) ** 2)


def draw_users(rng, n_in, n_out):
    """Positions from the per-cell inner and outer counts; indoor share and floors of the scenario (TR 38.901)."""
    pos = []
    for c in range(wt.J):
        if n_in[c]:
            pos.append(wt.CELLS[c] + wt._sample_inner(rng, int(n_in[c])))
        if n_out[c]:
            pos.append(wt.CELLS[c] + wt._sample_outer(rng, int(n_out[c])))
    pos = np.vstack(pos) if pos else np.empty((0, 2))
    U = pos.shape[0]
    indoor = rng.random(U) < REF["indoor_share"]
    n_floors = rng.integers(4, 9, size=U)
    floor = rng.integers(1, n_floors + 1)
    height = np.where(indoor, 3.0 * (floor - 1) + REF["ut_height"], REF["ut_height"])
    return pos, indoor, height


def measured_links(drop, gain) -> dict:
    """What one development window contributes to the library: distance, indoor flag, height, mean loss (dB) and
    the per-group fading of every link (mean 1 over the groups)."""
    g = gain.detach().cpu().numpy().astype(np.float64) if torch.is_tensor(gain) else np.asarray(gain, np.float64)
    m = g.mean(-1)
    return {"d": link_distance(drop.pos, drop.height).astype(np.float32),
            "indoor": np.asarray(drop.indoor, bool), "height": np.asarray(drop.height, np.float32),
            "loss_db": (-10 * np.log10(np.maximum(m, 1e-30))).astype(np.float32),
            "fade": (g / np.maximum(m, 1e-30)[..., None]).astype(np.float16)}


def _features(d, indoor, height):
    d = np.asarray(d, float)
    ind = np.broadcast_to(np.asarray(indoor, float)[:, None], d.shape)
    h = np.broadcast_to(np.asarray(height, float)[:, None], d.shape)
    return np.stack([np.log10(d), ind, h, np.ones_like(d)], -1)


class ChannelLibrary:
    """Path-loss trend (log distance, indoor, height) fitted by least squares; residuals and fading vectors kept
    together per (distance bin, indoor flag) and drawn as pairs."""

    def __init__(self, coef, bins):
        self.coef = np.asarray(coef, float)
        self.bins = bins                         # {(bin, indoor): (residual [n] float32, fade [n, R] float16)}

    @classmethod
    def fit(cls, records):
        X = np.concatenate([_features(r["d"], r["indoor"], r["height"]).reshape(-1, 4) for r in records])
        y = np.concatenate([r["loss_db"].reshape(-1) for r in records]).astype(float)
        coef, *_ = np.linalg.lstsq(X, y, rcond=None)
        res, fade, b, ind = [], [], [], []
        for r in records:
            f = _features(r["d"], r["indoor"], r["height"])
            res.append((r["loss_db"] - f @ coef).reshape(-1))
            fade.append(r["fade"].reshape(-1, r["fade"].shape[-1]))
            b.append((np.digitize(r["d"], DIST_BINS) - 1).reshape(-1))
            ind.append(np.broadcast_to(r["indoor"][:, None], r["d"].shape).reshape(-1))
        res, fade, b, ind = np.concatenate(res), np.concatenate(fade), np.concatenate(b), np.concatenate(ind)
        bins = {}
        for k in range(len(DIST_BINS) - 1):
            for i in (False, True):
                sel = (b == k) & (ind == i)
                if sel.any():
                    bins[(k, i)] = (res[sel].astype(np.float32), fade[sel])
        return cls(coef, bins)

    def summary(self) -> dict:
        return {"trend": {"log10_distance": float(self.coef[0]), "indoor_db": float(self.coef[1]),
                          "height_db_per_m": float(self.coef[2]), "constant_db": float(self.coef[3])},
                "links": int(sum(v[0].size for v in self.bins.values())),
                "bins": {f"{DIST_BINS[k]:.0f}-{DIST_BINS[k + 1]:.0f} m|{'indoor' if i else 'outdoor'}":
                         {"links": int(v[0].size), "residual_sd_db": float(v[0].std())} for (k, i), v in self.bins.items()}}

    def draw(self, rng, d, indoor, height) -> np.ndarray:
        """[U, 7, R] link gains for sampled users."""
        U = d.shape[0]
        trend = _features(d, indoor, height) @ self.coef
        b = np.digitize(d, DIST_BINS) - 1
        ind = np.broadcast_to(np.asarray(indoor, bool)[:, None], d.shape)
        R = next(iter(self.bins.values()))[1].shape[1]
        G = np.empty((U, wt.J, R), np.float32)
        for key in sorted(self.bins):
            sel = np.argwhere((b == key[0]) & (ind == key[1]))
            if sel.size == 0:
                continue
            res, fade = self.bins[key]
            pick = rng.integers(0, res.size, size=sel.shape[0])
            loss = trend[sel[:, 0], sel[:, 1]] + res[pick]
            G[sel[:, 0], sel[:, 1]] = (10 ** (-loss / 10))[:, None] * fade[pick].astype(np.float32)
        missing = ~np.isin(b * 2 + ind, [k * 2 + i for (k, i) in self.bins])
        if missing.any():
            raise ValueError("a sampled link falls in a bin with no measured links")
        return G


# ----------------------------------------------------------------------------- the burst, every setting of one placement
def burst(gain: torch.Tensor, levels: np.ndarray, link: TableLink, slots: int = None):
    """gain [U, 7, R]; levels [S, 7]. The reference world's scheduling rule (attach by strongest received power with
    the shedding offsets; per group, each cell serves the eligible user of highest rate over average rate; buffers of
    the service floor's worth; interference from the previous slot) with the operator's tables. Ties go to the
    lower user index. Returns served [S, U] bool and use [S, 7]."""
    dev = gain.device
    S, U, R = levels.shape[0], gain.shape[0], gain.shape[2]
    J = wt.J
    lv = torch.as_tensor(np.asarray(levels), device=dev)
    on = lv != wt.OFF
    bias = torch.where(lv == wt.SHED, 10 ** (REF["cio_shed_db"] / 10),
                       torch.where(lv == cf.SHED_LIGHT, 10 ** (REF["cio_shed_db"] / 20), 1.0)).to(torch.float32)
    P = 10 ** ((REF["tx_dbm"] + REF["bs_gain_db"] - 30.0) / 10.0) / R
    N0 = torch.as_tensor(_noise_w(R), dtype=torch.float32, device=dev)
    re = torch.as_tensor(_rbg_re(R), dtype=torch.float32, device=dev)
    rsrp = gain.mean(-1) * P                                                    # [U, 7]
    score = torch.where(on[:, None, :], rsrp[None] * bias[:, None, :], torch.full((), -1.0, device=dev))
    best, serv = score.max(-1)
    serv = torch.where(best > 0, serv, torch.full_like(serv, -1))               # [S, U]
    has = serv >= 0
    sidx = serv.clamp_min(0)
    g_serv = gain[torch.arange(U, device=dev)[None, :].expand(S, U), sidx]       # [S, U, R]
    sig = P * g_serv
    act = on[:, :, None].expand(S, J, R).to(torch.float32)
    n_slots = REF["slots"] if slots is None else int(slots)
    buffer = torch.where(has, torch.tensor(cf.SERVICE_FLOOR_BPS * REF["slots"] * REF["slot_s"], device=dev),
                         torch.zeros((), device=dev)).expand(S, U).clone()
    avg = torch.ones((S, U), device=dev)
    used = torch.zeros((S, J), device=dev)
    ar_s = torch.arange(S, device=dev)
    uidx = torch.arange(U, device=dev)[None, :].expand(S, U)
    flat_cell = (ar_s[:, None] * J + sidx)                                      # [S, U] index into S*J
    big = torch.full((S * J,), U, dtype=torch.long, device=dev)
    for _ in range(n_slots):
        total = torch.einsum("scr,ucr->sur", act * P, gain)
        own = act[ar_s[:, None], sidx] * P * g_serv
        sinr = sig / (N0 + (total - own).clamp_min(0))
        rate = link.bits_per_re(sinr) * re
        planned = torch.zeros((S, U), device=dev)
        alloc = torch.zeros((S, U, R), dtype=torch.bool, device=dev)
        new_act = torch.zeros((S, J, R), device=dev)
        for r in range(R):
            elig = has & (buffer - planned > 0) & (rate[:, :, r] > 0)
            metric = torch.where(elig, rate[:, :, r] / avg, torch.full((), -1.0, device=dev))
            top = torch.full((S * J,), -1.0, device=dev).scatter_reduce(0, flat_cell.reshape(-1), metric.reshape(-1), "amax")
            cand = elig & (metric >= top[flat_cell])
            who = big.clone().scatter_reduce(0, flat_cell.reshape(-1), torch.where(cand, uidx, U).reshape(-1), "amin")
            who = who.view(S, J)
            ok = (who < U) & on
            s_ok, c_ok = ok.nonzero(as_tuple=True)
            u_ok = who[s_ok, c_ok]
            alloc[s_ok, u_ok, r] = True
            planned[s_ok, u_ok] += rate[s_ok, u_ok, r]
            new_act[s_ok, c_ok, r] = 1.0
        n_rbg = alloc.sum(-1)
        n_re = (alloc.to(torch.float32) * re).sum(-1).to(torch.int32)
        cap = (alloc.to(torch.float32) * torch.log2(1 + sinr)).sum(-1) / n_rbg.clamp_min(1)
        sinr_eff = torch.where(n_rbg > 0, 2 ** cap - 1, torch.ones((), device=dev))
        bits = torch.zeros((S, U), device=dev)
        s_sch, u_sch = (n_rbg > 0).nonzero(as_tuple=True)
        if s_sch.numel():
            bits[s_sch, u_sch] = link.transmit(sinr_eff[s_sch, u_sch], n_re[s_sch, u_sch])
        delivered = torch.minimum(bits, buffer)
        buffer = buffer - delivered
        avg = REF["pf_beta"] * avg + (1 - REF["pf_beta"]) * delivered
        used += new_act.sum(-1)
        act = new_act
    return has & (buffer <= 0), used / (n_slots * R)


def _rbg_re(R):
    import world_ref as wr
    assert R == wr.R
    return np.asarray(wr.RBG_RE, float)


def _noise_w(R):
    import world_ref as wr
    assert R == wr.R
    return np.asarray(wr.noise_w(), float)


def placement(G: np.ndarray, link: TableLink, seed: int, device, settings_batch: int = 512) -> wt.Placement:
    """One sampled placement: who is served under every setting, the home tenants and the baseline use."""
    gain = torch.as_tensor(G, dtype=torch.float32, device=device)
    U = G.shape[0]
    W = (U + 63) // 64
    bits = np.zeros((wt.C, W), dtype=np.uint64)
    use = None
    for a0 in range(0, wt.C, settings_batch):
        sl = slice(a0, min(wt.C, a0 + settings_batch))
        link.reseed(seed + a0)
        served, u = burst(gain, wt.LEVELS[sl], link)
        s_np = served.cpu().numpy()
        for i, x in enumerate(range(sl.start, sl.stop)):
            bits[x] = wt.bitset(s_np[i], W)
        if sl.start <= wt.BASE < sl.stop:
            use = u[wt.BASE - sl.start].cpu().numpy()
    home = wt.OWNER[np.argmax(G.mean(-1), axis=1)]
    return wt.Placement(bits=bits, home=home, rho=use)


def bank(n_in, n_out, seed_seq, library: ChannelLibrary, link: TableLink, device, K: int) -> list:
    """The gate's bank for one window: K placements drawn from the window's telemetry counts."""
    rng = np.random.default_rng(seed_seq)
    out = []
    for _ in range(K):
        pos, indoor, height = draw_users(rng, n_in, n_out)
        G = library.draw(rng, link_distance(pos, height), indoor, height)
        out.append(placement(G, link, int(rng.integers(0, 2 ** 31 - 1)), device))
    return out


# ----------------------------------------------------------------------------- compact counts for the store
COUNT_FIELDS = ("L", "G", "E", "EX", "O", "D")


def compact(counts_list, uses) -> dict:
    out = {}
    for f in COUNT_FIELDS:
        a = np.stack([getattr(c, f) for c in counts_list])
        if f == "D":
            out[f] = a.astype(np.float32)
        else:
            assert np.abs(a).max() < 32000 and np.allclose(a, np.round(a)), f
            out[f] = np.round(a).astype(np.int16)
    out["Nt"] = np.stack([c.Nt for c in counts_list]).astype(np.int32)
    out["N"] = np.array([c.N for c in counts_list], np.int32)
    out["use"] = np.stack(uses).astype(np.float32)
    return out


def expand(z) -> list:
    """Objects with the fields BankStats.from_counts and the one-account comparison read."""
    K = z["L"].shape[0]
    return [SimpleNamespace(**{f: z[f][k].astype(float) for f in COUNT_FIELDS}, Nt=z["Nt"][k].astype(float), N=int(z["N"][k]))
            for k in range(K)]
