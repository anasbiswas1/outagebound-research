"""The reference world: the stand-in for the real network (Section 8.1).

Seven omnidirectional cells on a hexagonal grid with wrap-around, the same geometry and per-cell user counts as the
twin. Channels come from the 3GPP TR 38.901 urban macro model in the open Sionna library (path loss with line of
sight drawn per link, shadow fading, outdoor-to-indoor loss and frequency-selective fading over the band). Each
window is simulated for a short burst of slots: every user has the service floor's worth of data to deliver within
the burst; cells attach users by strongest received power (a cell that sheds load is 3 dB less attractive), schedule
resource-block groups to users by proportional fairness while their buffers are not empty, and pick each user's
modulation and coding by inner-loop link adaptation at a 10 in 100 block error target on the effective SINR of its
allocation. Decoding success is drawn from Sionna's block error tables. Interference on a resource-block group comes
from the neighbouring cells that used it in the previous slot. A user is served when its whole buffer is delivered
within the burst, so its average rate over the burst is at least the floor.

All 288 settings of a window are simulated together on the GPU, on the same channels.
"""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import torch

import config as cf
import world_twin as wt

REF = cf.REF


# ----------------------------------------------------------------------------- resource grid
def rbg_layout():
    """Resource-block groups: PRB indices and data resource elements per group."""
    groups = [list(range(i, min(i + REF["rbg_prb"], REF["n_prb"]))) for i in range(0, REF["n_prb"], REF["rbg_prb"])]
    re = np.array([len(g) * 12 * REF["data_symbols"] for g in groups], dtype=np.int64)
    return groups, re


RBG_PRBS, RBG_RE = rbg_layout()
R = len(RBG_PRBS)
BUFFER_BITS = cf.SERVICE_FLOOR_BPS * REF["slots"] * REF["slot_s"]


def noise_w():
    """Thermal noise plus receiver noise figure per resource-block group, watts."""
    bw = np.array([len(g) * 12 * REF["scs"] for g in RBG_PRBS])
    return 10 ** ((-174.0 + 10 * np.log10(bw) + REF["nf_db"] - 30.0) / 10.0)


def power_per_rbg_w():
    return 10 ** ((REF["tx_dbm"] + REF["bs_gain_db"] - 30.0) / 10.0) / R


# ----------------------------------------------------------------------------- users and geometry
@dataclass
class Drop:
    pos: np.ndarray        # [U, 2] metres
    height: np.ndarray     # [U] metres
    indoor: np.ndarray     # [U] bool
    cell: np.ndarray       # [U] cell whose area the user was drawn in (telemetry)


def place_users(rng, n_in, n_out, cells=None) -> Drop:
    """Users drawn evenly in the inner and outer half of each cell's area, as the telemetry counts say. Indoor users
    stand on a floor of a building with 4 to 8 floors (TR 38.901, Table 7.4.3-1). cells: [J, 2] positions (the 7-cell
    layout by default; notebook 05 passes the 19- and 37-cell layouts)."""
    cells = wt.CELLS if cells is None else np.asarray(cells)
    pos, cell = [], []
    for c in range(cells.shape[0]):
        if n_in[c]:
            pos.append(cells[c] + wt._sample_inner(rng, int(n_in[c])))
            cell += [c] * int(n_in[c])
        if n_out[c]:
            pos.append(cells[c] + wt._sample_outer(rng, int(n_out[c])))
            cell += [c] * int(n_out[c])
    pos = np.vstack(pos) if pos else np.empty((0, 2))
    U = pos.shape[0]
    indoor = rng.random(U) < REF["indoor_share"]
    n_floors = rng.integers(4, 9, size=U)
    floor = rng.integers(1, n_floors + 1)
    height = np.where(indoor, 3.0 * (floor - 1) + REF["ut_height"], REF["ut_height"])
    return Drop(pos=pos, height=height, indoor=indoor, cell=np.array(cell, dtype=np.int64))


def virtual_bs(pos: np.ndarray, cells=None, images=None) -> np.ndarray:
    """[J, U, 2] the nearest wrap-around image of each cell for each user."""
    cells = wt.CELLS if cells is None else np.asarray(cells)
    images = wt.IMAGES if images is None else np.asarray(images)
    img = cells[:, None, :] + images[None, :, :]                               # [J, 9, 2]
    d = np.sqrt(((pos[None, :, None, :] - img[:, None, :, :]) ** 2).sum(-1))   # [7, U, 9]
    k = d.argmin(-1)                                                          # [7, U]
    return np.take_along_axis(img[:, None, :, :].repeat(pos.shape[0], 1), k[:, :, None, None].repeat(2, -1), axis=2)[:, :, 0, :]


# ----------------------------------------------------------------------------- channels (Sionna)
_CHANNEL = {}


def lib_device(device) -> str:
    """The library accepts "cpu" or an indexed GPU such as "cuda:0", not a bare "cuda"."""
    d = str(device)
    return "cuda:0" if d == "cuda" else d


def use_device(device):
    """Point the library's own default device at the one in use, so tensors it creates internally (MCS tables,
    random draws) sit with ours. A CUDA runtime otherwise defaults the library to the GPU even for CPU work."""
    import sionna
    sionna.phy.config.device = lib_device(device)


def _channel_model(device):
    device = lib_device(device)
    use_device(device)
    if device not in _CHANNEL:
        from sionna.phy.channel.tr38901 import PanelArray, UMa
        arr = lambda: PanelArray(num_rows_per_panel=1, num_cols_per_panel=1, polarization="single",
                                 polarization_type="V", antenna_pattern="omni", carrier_frequency=REF["fc"], device=device)
        _CHANNEL[device] = UMa(carrier_frequency=REF["fc"], o2i_model=REF["o2i"], ut_array=arr(), bs_array=arr(),
                               direction="downlink", device=device)
    return _CHANNEL[device]


def channel_gains(drop: Drop, seed: int, device: str, cells=None, images=None) -> torch.Tensor:
    """[U, 7, R] power gain of every user-cell link on every resource-block group (path loss, shadowing, indoor loss
    and fading included), the mean over the group's resource blocks. Users are processed in chunks because the
    library correlates large-scale fading across all users of a call."""
    import sionna
    from sionna.phy.channel import cir_to_ofdm_channel
    device = lib_device(device)
    use_device(device)
    sionna.phy.config.seed = int(seed)
    ch = _channel_model(device)
    U = drop.pos.shape[0]
    freqs = (torch.arange(REF["n_prb"], dtype=torch.float32, device=device) - (REF["n_prb"] - 1) / 2) * 12 * REF["scs"]
    cells = wt.CELLS if cells is None else np.asarray(cells)
    J = cells.shape[0]
    vb = virtual_bs(drop.pos, cells, images)
    bs_loc = torch.tensor(np.c_[cells, np.full(J, REF["bs_height"])][None], dtype=torch.float32, device=device)
    out = torch.empty((U, J, R), dtype=torch.float32, device=device)
    step = REF["chunk"]
    for a0 in range(0, U, step):
        sl = slice(a0, min(U, a0 + step))
        n = sl.stop - sl.start
        ut_loc = torch.tensor(np.c_[drop.pos[sl], drop.height[sl]][None], dtype=torch.float32, device=device)
        virt = torch.tensor(np.concatenate([vb[:, sl, :], np.full((J, n, 1), REF["bs_height"])], -1)[None],
                            dtype=torch.float32, device=device)
        z_ut = torch.zeros((1, n, 3), device=device)
        z_bs = torch.zeros((1, J, 3), device=device)
        ch.reset_topology()                                                    # chunks differ in size
        ch.set_topology(ut_loc, bs_loc, z_ut, z_bs, z_ut, torch.tensor(drop.indoor[sl][None], device=device),
                        los="random", bs_virtual_loc=virt)
        a, tau = ch(num_time_samples=1, sampling_frequency=1.0)
        h = cir_to_ofdm_channel(freqs, a, tau)                                 # [1, n, 1, 7, 1, 1, n_prb]
        p = (h.abs() ** 2)[0, :, 0, :, 0, 0, :]                                 # [n, 7, n_prb]
        for r, prbs in enumerate(RBG_PRBS):
            out[sl, :, r] = p[:, :, prbs].mean(-1)
    return out


# ----------------------------------------------------------------------------- link layer (Sionna)
class LinkLayer:
    """PHY abstraction and inner-loop link adaptation, plus a table of expected bits per resource element against
    SINR used as the scheduler's achievable rate."""

    def __init__(self, device: str):
        from sionna.phy.nr.utils import decode_mcs_index
        from sionna.sys import InnerLoopLinkAdaptation, PHYAbstraction
        device = lib_device(device)
        use_device(device)
        self.device = device
        self.phy = PHYAbstraction(device=device)
        self.illa = InnerLoopLinkAdaptation(self.phy, bler_target=REF["bler_target"], device=device)
        grid = torch.arange(-15.0, 40.01, 0.1, device=device)
        lin = 10 ** (grid / 10)
        re = torch.full_like(lin, int(RBG_RE[0]), dtype=torch.int32)
        mcs = self.illa(sinr_eff=lin, num_allocated_re=re, mcs_table_index=REF["mcs_table"], mcs_category=0)
        _, _, _, tbler, _ = self.phy(mcs, sinr_eff=lin, num_allocated_re=re, mcs_table_index=REF["mcs_table"])
        qm, rate = decode_mcs_index(mcs, table_index=REF["mcs_table"], is_pusch=False)
        se = qm.to(torch.float32) * rate.to(torch.float32) * (1 - tbler.clamp(0, 1))
        self.grid_db = grid
        self.se = torch.where(se >= REF["se_cutoff"], se, torch.zeros_like(se))

    def bits_per_re(self, sinr_lin: torch.Tensor) -> torch.Tensor:
        db = 10 * torch.log10(sinr_lin.clamp_min(1e-12))
        idx = ((db - self.grid_db[0]) / 0.1).floor().clamp(0, self.grid_db.numel() - 1).long()
        return self.se[idx]

    def transmit(self, sinr_eff: torch.Tensor, n_re: torch.Tensor) -> torch.Tensor:
        """Decoded bits for each user given its effective SINR and allocated resource elements (0 if none)."""
        use_device(self.device)
        mcs = self.illa(sinr_eff=sinr_eff, num_allocated_re=n_re, mcs_table_index=REF["mcs_table"], mcs_category=0)
        bits, _, _, _, _ = self.phy(mcs, sinr_eff=sinr_eff, num_allocated_re=n_re, mcs_table_index=REF["mcs_table"])
        return bits.to(torch.float32)


# ----------------------------------------------------------------------------- one burst for a batch of settings
def attach(gain: torch.Tensor, lv: torch.Tensor):
    """Serving cell by strongest received power (shedding cells 3 dB less attractive; -1 if no cell is on), the
    mean SINR over the band when every cell that is on transmits on every group (dB), and the serving link's gains."""
    dev = gain.device
    S, U = lv.shape[0], gain.shape[0]
    on = lv != wt.OFF
    bias = torch.where(lv == wt.SHED, 10 ** (REF["cio_shed_db"] / 10),
                       torch.where(lv == cf.SHED_LIGHT, 10 ** (REF["cio_shed_db"] / 20), 1.0)).to(torch.float32)
    P = power_per_rbg_w()
    N0 = torch.tensor(noise_w(), dtype=torch.float32, device=dev)
    rsrp = gain.mean(-1) * P                                                   # [U, 7]
    score = torch.where(on[:, None, :], rsrp[None] * bias[:, None, :], torch.full((), -1.0, device=dev))
    best, serv = score.max(-1)                                                 # [S, U]
    serv = torch.where(best > 0, serv, torch.full_like(serv, -1))
    has = serv >= 0
    g_serv = gain[torch.arange(U, device=dev)[None, :].expand(S, U), serv.clamp_min(0)]   # [S, U, R]
    sig = P * g_serv
    total = torch.einsum("scr,ucr->sur", on[:, :, None].expand(S, gain.shape[1], R).to(torch.float32) * P, gain)
    sinr = sig / (N0 + (total - sig * has[:, :, None]).clamp_min(0))
    return serv, 10 * torch.log10(sinr.mean(-1).clamp_min(1e-12)), g_serv


def simulate(gain: torch.Tensor, levels: np.ndarray, link: LinkLayer, seed: int, full_activity: bool = False,
             slots: int = None, buffer_bits: float = None):
    """gain [U, 7, R]; levels [S, 7] cell levels. Returns served [S, U] bool, use [S, 7] (share of resource-block
    group slots used), serving cell [S, U] (-1 if no cell is on), mean SINR at full activity [S, U] (dB)."""
    import sionna
    dev = gain.device
    use_device(dev)
    sionna.phy.config.seed = int(seed)
    S, U, J = levels.shape[0], gain.shape[0], gain.shape[1]
    lv = torch.tensor(levels, device=dev)
    on = lv != wt.OFF                                                          # [S, 7]
    P = power_per_rbg_w()
    N0 = torch.tensor(noise_w(), dtype=torch.float32, device=dev)              # [R]
    re = torch.tensor(RBG_RE, dtype=torch.float32, device=dev)
    serv, sinr_full_db, g_serv = attach(gain, lv)
    has = serv >= 0
    sidx = serv.clamp_min(0)
    sig = P * g_serv
    cellmask = (serv[:, None, :] == torch.arange(J, device=dev)[None, :, None])  # [S, J, U]
    act = on[:, :, None].expand(S, J, R).to(torch.float32)                     # first slot: full activity
    n_slots = REF["slots"] if slots is None else int(slots)
    bits0 = BUFFER_BITS if buffer_bits is None else float(buffer_bits)
    buffer = torch.where(has, torch.tensor(bits0, device=dev), torch.zeros((), device=dev)).expand(S, U).clone()
    avg = torch.ones((S, U), device=dev)
    used = torch.zeros((S, J), device=dev)
    ar_s = torch.arange(S, device=dev)
    for _ in range(n_slots):
        if full_activity:
            act = on[:, :, None].expand(S, J, R).to(torch.float32)
        total = torch.einsum("scr,ucr->sur", act * P, gain)                     # [S, U, R]
        own = act[ar_s[:, None], sidx] * P * g_serv                             # own cell's contribution
        sinr = sig / (N0 + (total - own).clamp_min(0))
        rate = link.bits_per_re(sinr) * re                                      # [S, U, R] bits
        planned = torch.zeros((S, U), device=dev)
        alloc = torch.zeros((S, U, R), dtype=torch.bool, device=dev)
        new_act = torch.zeros((S, J, R), device=dev)
        for r in range(R):
            elig = has & (buffer - planned > 0) & (rate[:, :, r] > 0)
            metric = torch.where(elig, rate[:, :, r] / avg, torch.full((), -1.0, device=dev))
            m = torch.where(cellmask, metric[:, None, :], torch.full((), -1.0, device=dev))
            val, who = m.max(-1)                                                # [S, 7]
            ok = (val > 0) & on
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
        s_sch, u_sch = (n_rbg > 0).nonzero(as_tuple=True)                      # only scheduled users transmit
        if s_sch.numel():
            bits[s_sch, u_sch] = link.transmit(sinr_eff[s_sch, u_sch], n_re[s_sch, u_sch])
        delivered = torch.minimum(bits, buffer)
        buffer = buffer - delivered
        avg = REF["pf_beta"] * avg + (1 - REF["pf_beta"]) * delivered
        used += new_act.sum(-1)
        act = new_act
    served = has & (buffer <= 0)
    return served, used / (n_slots * R), serv, sinr_full_db


# ----------------------------------------------------------------------------- a whole window
@dataclass
class RefWindow:
    n_in: np.ndarray
    n_out: np.ndarray
    load: float
    hot: int
    bits: np.ndarray       # [C, W] served bitsets for the 288 settings
    home: np.ndarray       # [U] tenant of the strongest cell at baseline
    use: np.ndarray        # [7] measured baseline use (telemetry)
    seconds: float

    @property
    def N(self) -> int:
        return int(self.home.shape[0])


def window_seeds(name: str, n: int):
    """Per window: telemetry, reference drop and channels, twin bank."""
    return [ss.spawn(3) for ss in np.random.SeedSequence(cf.SEEDS[name]).spawn(n)]


def telemetry(ss_tel):
    rng = np.random.default_rng(ss_tel)
    return wt.draw_counts(rng)


def drop_and_gain(seeds, device: str):
    """The window's telemetry, users and channels, reproducible from its seeds."""
    n_in, n_out, load, hot = telemetry(seeds[0])
    rng = np.random.default_rng(seeds[1])
    drop = place_users(rng, n_in, n_out)
    chan_seed = int(rng.integers(0, 2 ** 31 - 1))
    sim_seed = int(rng.integers(0, 2 ** 31 - 1))
    return (n_in, n_out, load, hot), drop, channel_gains(drop, chan_seed, device), sim_seed


def build_window(seeds, link: LinkLayer, device: str, settings_batch: int = 96) -> RefWindow:
    import time
    t0 = time.time()
    (n_in, n_out, load, hot), drop, gain, sim_seed = drop_and_gain(seeds, device)
    U = drop.pos.shape[0]
    W = (U + 63) // 64
    bits = np.zeros((wt.C, W), dtype=np.uint64)
    use = None
    for a0 in range(0, wt.C, settings_batch):
        sl = slice(a0, min(wt.C, a0 + settings_batch))
        served, u, _, _ = simulate(gain, wt.LEVELS[sl], link, sim_seed + a0)
        s_np = served.cpu().numpy()
        for i, x in enumerate(range(sl.start, sl.stop)):
            bits[x] = wt.bitset(s_np[i], W)
        if sl.start <= wt.BASE < sl.stop:
            use = u[wt.BASE - sl.start].cpu().numpy()
    rsrp = gain.mean(-1).cpu().numpy()
    home = wt.OWNER[np.argmax(rsrp, axis=1)]
    return RefWindow(n_in=n_in, n_out=n_out, load=float(load), hot=int(hot), bits=bits, home=home, use=use,
                     seconds=time.time() - t0)


PROBE_SEED_OFFSET = 10_000_019      # a probe's own scheduler start and decoding draws (amendment 4, item 6)


def build_probe_table(seeds, link: LinkLayer, device: str, settings_batch: int = 288) -> np.ndarray:
    """Served bitsets for all 288 settings in a test: a second, independent run of the window's burst on the same users
    and the same channels (same length and data per user), with its own scheduler start and decoding draws. A shorter
    burst is not used: with 13 resource-block groups per slot it cannot give more than 13 grants per slot and cell, so
    it would lose more users than the window by construction."""
    _, drop, gain, sim_seed = drop_and_gain(seeds, device)
    U = drop.pos.shape[0]
    W = (U + 63) // 64
    bits = np.zeros((wt.C, W), dtype=np.uint64)
    for a0 in range(0, wt.C, settings_batch):
        sl = slice(a0, min(wt.C, a0 + settings_batch))
        served, _, _, _ = simulate(gain, wt.LEVELS[sl], link, sim_seed + PROBE_SEED_OFFSET + a0)
        s_np = served.cpu().numpy()
        for i, x in enumerate(range(sl.start, sl.stop)):
            bits[x] = wt.bitset(s_np[i], W)
    return bits


def save_window(path, w: RefWindow):
    np.savez_compressed(path, n_in=w.n_in, n_out=w.n_out, load=w.load, hot=w.hot, bits=w.bits, home=w.home,
                        use=w.use, seconds=w.seconds)


def load_window(path) -> RefWindow:
    z = np.load(path)
    return RefWindow(n_in=z["n_in"], n_out=z["n_out"], load=float(z["load"]), hot=int(z["hot"]), bits=z["bits"],
                     home=z["home"], use=z["use"], seconds=float(z["seconds"]))


def as_placement(w: RefWindow) -> wt.Placement:
    """The reference window in the twin's placement format, so every count uses the same kernel."""
    return wt.Placement(bits=w.bits, home=w.home, rho=w.use)


# ----------------------------------------------------------------------------- the paired checks of gate G1
def neighbour_check(gain: torch.Tensor) -> dict:
    """Switching a neighbour on does not raise the signal quality of other cells' users: for every setting and every
    cell asleep in it, users whose serving cell is the same before and after the neighbour wakes must not gain SINR
    (all cells that are on transmitting)."""
    lv = torch.tensor(wt.LEVELS, device=gain.device)
    serv, sinr_db, _ = attach(gain, lv)
    pairs = compared = violations = 0
    worst = 0.0
    for x in range(wt.C):
        for b in range(wt.J):
            if wt.LEVELS[x, b] != wt.OFF:
                continue
            y = wt.set_level(x, b, wt.ON)
            same = (serv[x] == serv[y]) & (serv[x] >= 0)
            rise = (sinr_db[y] - sinr_db[x])[same]
            pairs += 1
            compared += int(same.sum())
            if rise.numel():
                violations += int((rise > 1e-3).sum())
                worst = max(worst, float(rise.max()))
    return {"pairs": pairs, "users_compared": compared, "violations": violations, "largest_rise_db": worst}


def load_check(seeds, link: LinkLayer, device: str, scale: float = 1.25, settings_batch: int = 96) -> dict:
    """With the setting fixed, more load does not lower loss on average: the window's users, then the same users
    with a quarter more added on the same channels; the share of the original users left unserved is compared
    setting by setting."""
    n_in, n_out, _, _ = telemetry(seeds[0])
    hi_in = np.ceil(n_in * scale).astype(int)
    hi_out = np.ceil(n_out * scale).astype(int)
    rng = np.random.default_rng(seeds[1])
    drop = place_users(rng, hi_in, hi_out)
    chan_seed = int(rng.integers(0, 2 ** 31 - 1))
    sim_seed = int(rng.integers(0, 2 ** 31 - 1))
    base_idx, start = [], 0
    for c in range(wt.J):
        base_idx += list(range(start, start + n_in[c]))
        start += hi_in[c]
        base_idx += list(range(start, start + n_out[c]))
        start += hi_out[c]
    base_idx = torch.tensor(base_idx, device=device)
    gain = channel_gains(drop, chan_seed, device)
    lo_un, hi_un = [], []
    for a0 in range(0, wt.C, settings_batch):
        sl = slice(a0, min(wt.C, a0 + settings_batch))
        s_lo, _, _, _ = simulate(gain[base_idx], wt.LEVELS[sl], link, sim_seed + a0)
        s_hi, _, _, _ = simulate(gain, wt.LEVELS[sl], link, sim_seed + a0)
        lo_un.append(1 - s_lo.float().mean(1))
        hi_un.append(1 - s_hi[:, base_idx].float().mean(1))
    lo = torch.cat(lo_un).cpu().numpy()
    hi = torch.cat(hi_un).cpu().numpy()
    return {"users": int(base_idx.numel()), "added": int(gain.shape[0] - base_idx.numel()),
            "unserved_share_mean": float(lo.mean()), "unserved_share_mean_more_load": float(hi.mean()),
            "settings_where_more_load_lowered_loss": int((hi < lo - 1e-9).sum()), "settings": int(lo.size)}
