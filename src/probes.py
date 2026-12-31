"""Route 3 of gate G3: restore probes (amendment 4).

A request that passes at the calibrated margin step is admitted as before. A request that fails there but passes with
no margin (the twin's mean count inside every limit) may be probed once per tenant per window: the change is put in
place for a 1-minute test, then the requesting tenant's change is undone for a 1-minute restore test, and in each test
the network counts users below the service floor by home tenant. From the two tests come three measured counts for the
requesting tenant t: total loss L_p, its harm to other tenants' users E_p (lost users of other tenants served again when
t alone is put back) and its own account O_p (lost users of t served again when t is put back). The change is kept when

    L_p + s_L <= c N,   E_p + s_E <= N b_t,   O_p + s_O <= o_t N_t                              (18) to (20)

and every other line, group lines with other tenants included, passes on the bank's calibrated upper values; otherwise
it is rolled back. The probe uses the extra request the request limit allows after a refusal, so a probed request gets
no counter-offer. Its exposure is one fifteenth of the window's lost users under the new setting plus one fifteenth of
the lost users during the restore minute.

In the simulation a probe table holds the served users of a short test burst for every setting (`world_ref.
build_probe_table`); the matched control's probes read the twin's truth exactly. The allowances s are set on the
development windows as the 95th percentile of the window's count minus the probe's count over probed settings, never
below zero.
"""
from __future__ import annotations

import numpy as np

import config as cf
import world_twin as wt
from attribution import placement_counts
from calibrate import best_safe
from gate import BankStats, truth_breaks
from policy import honest_requests, wanted_levels

TOL = cf.TOL
EXPOSURE_SHARE = 1.0 / 15.0          # one test minute in a 15-minute window
LINES = ("L", "E", "O")


def single_counts(S, home, y: int, t: int):
    """From a served table S [C, U] (window or probe): total loss under y, and lost users served again when tenant t
    alone is put back, split into other tenants' users and t's own."""
    lost = S[wt.BASE] & ~S[y]
    back = lost & S[wt.RESTORE[y, (1 << t) - 1]]
    return int(lost.sum()), int((back & (home != t)).sum()), int((back & (home == t)).sum())


def needs(stats: BankStats) -> np.ndarray:
    return np.array([stats.need(y) if y != wt.BASE else np.inf for y in range(wt.C)])


def in_zone(need: np.ndarray, m: float) -> np.ndarray:
    """Settings that fail at margin m but pass with no margin."""
    z = (need >= -TOL) & (m > need + TOL)
    z[wt.BASE] = False
    return z


def changed_tenants(y: int):
    ch = int(wt.CHANGED[y])
    return [t for t in range(wt.NT) if ch >> t & 1]


def other_lines_ok(stats: BankStats, y: int, t: int, m: float) -> bool:
    """Every line the probe does not measure passes on the calibrated upper values: group lines for harm to others
    except t's own single line, and other tenants' own accounts. The cap is measured by the probe."""
    _, uE, uO = stats.upper(y, m)
    gi = int(wt.SINGLE[t])
    e = np.delete(uE - stats.lim_E, gi)
    o = np.delete(uO - stats.lim_O, t)
    return bool(np.all(e <= TOL) and np.all(o <= TOL))


def keep(stats: BankStats, S_probe, home, y: int, t: int, m: float, allow: dict) -> bool:
    Lp, Ep, Op = single_counts(S_probe, home, y, t)
    N = stats.N
    return bool(Lp + allow["L"] <= cf.CAP_SHARE * N + TOL
                and Ep + allow["E"] <= wt.SHARE[t] * N + TOL
                and Op + allow["O"] <= cf.OWN_SHARE * stats.Nt_hat[t] + TOL
                and other_lines_ok(stats, y, t, m))


# ----------------------------------------------------------------------------- allowances (development windows)
def zone_differences(stats, S_true, S_probe, home, m: float) -> np.ndarray:
    """Window count minus probe count for every probed setting and requesting tenant: rows (dL, dE, dO)."""
    need = needs(stats)
    rows = []
    for y in np.flatnonzero(in_zone(need, m)):
        for t in changed_tenants(int(y)):
            w = single_counts(S_true, home, int(y), t)
            p = single_counts(S_probe, home, int(y), t)
            rows.append([w[0] - p[0], w[1] - p[1], w[2] - p[2]])
    return np.array(rows, dtype=float).reshape(-1, 3)


def allowances(diffs: np.ndarray, q: float = 95.0) -> dict:
    if diffs.size == 0:
        return {k: 0.0 for k in LINES}
    return {k: float(max(0.0, np.percentile(diffs[:, i], q))) for i, k in enumerate(LINES)}


# ----------------------------------------------------------------------------- one window under route 3
def run_with_probes(stats, need, S_probe, home, requests, m: float, allow: dict, truth_L):
    """Algorithm 1 with Algorithm 1b, from baseline in one window. Returns the reached setting and the probes made
    as (tenant, setting, kept, exposure in users)."""
    x = wt.BASE
    used = {}
    probed = set()
    probes = []
    for req in sorted(requests, key=lambda r: (-wt.SHARE[r.tenant], r.tenant, r.cell)):
        n = used.get(req.cell, 0)
        if n >= cf.REQUESTS_PER_CELL + cf.EXTRA_AFTER_REFUSAL:
            continue
        used[req.cell] = n + 1
        y = wt.set_level(x, req.cell, req.level)
        if m <= need[y] + TOL:
            x = y
            continue
        t = req.tenant
        if need[y] >= -TOL and t not in probed:
            probed.add(t)
            used[req.cell] += 1
            kept = keep(stats, S_probe, home, y, t, m, allow)
            exposure = EXPOSURE_SHARE * (truth_L[y] + truth_L[wt.RESTORE[y, (1 << t) - 1]])
            probes.append((t, int(y), kept, float(exposure)))
            if kept:
                x = y
            continue
        low = wt.lower_level(req.cell, req.level)
        if low is None or low == wt.LEVELS[x, req.cell]:
            continue
        used[req.cell] += 1
        y2 = wt.set_level(x, req.cell, low)
        if m <= need[y2] + TOL:
            x = y2
    return x, probes


def reduce_window(index, truth_counts, S_true, S_probe, home, bank, use, hot, m: float, allow: dict, counts=None) -> dict:
    """Route-3 readings of one calibration window at margin m, plus the diagnostic of amendment 4, Section 1.
    counts: the bank's stored counts (amendment 9); bank is then ignored."""
    stats = BankStats.from_counts(counts if counts is not None else [placement_counts(p) for p in bank])
    need = needs(stats)
    N = int(truth_counts.N)
    breaks = truth_breaks(truth_counts)
    req = honest_requests(use)
    want = wanted_levels(use)
    L = truth_counts.L
    x, probes = run_with_probes(stats, need, S_probe, home, req, m, allow, L)
    harm = truth_counts.E[:, wt.SINGLE].astype(float)
    ratio = harm / (N * wt.SHARE[None, :])
    direct = m <= need + TOL
    direct[wt.BASE] = True
    zone = in_zone(need, m)
    kept_any = direct.copy()
    for y in np.flatnonzero(zone):
        if any(keep(stats, S_probe, home, int(y), t, m, allow) for t in changed_tenants(int(y))):
            kept_any[y] = True
    attacker = ratio[kept_any].max(axis=0)
    probe_only = zone & ~kept_any
    for y in np.flatnonzero(probe_only):
        for t in changed_tenants(int(y)):
            attacker[t] = max(attacker[t], EXPOSURE_SHARE * ratio[y, t])
    best_off, best_gain, _ = best_safe(want, ~breaks, wt.ASLEEP, truth_counts.G, L)
    diag = []
    if hot >= 0:
        for c in np.flatnonzero(want == wt.SHED):
            y = wt.set_level(wt.BASE, int(c), wt.SHED)
            uL, uE, uO = stats.upper(y, m)
            diag.append({"safe_in_truth": bool(~breaks[y]), "passes": bool(direct[y]),
                         "cap": bool(uL > stats.lim_L + TOL), "others": bool(np.any(uE > stats.lim_E + TOL)),
                         "own": bool(np.any(uO > stats.lim_O + TOL))})
    return {"index": index, "hot": int(hot), "N": N, "reached": int(x), "reached_breaks": bool(breaks[x]),
            "asleep": int(wt.ASLEEP[x]), "gained": int(truth_counts.G[x]), "best_off": int(best_off),
            "best_gain": int(best_gain), "honest_harm_over": bool(np.any(harm[x] > N * wt.SHARE + TOL)),
            "menu_breach": bool(np.any(breaks & kept_any)), "menu_breach_direct": bool(np.any(breaks & direct)),
            "attacker_worst": [float(v) for v in attacker], "probes": probes,
            "zone_settings": int(zone.sum()), "diag": diag}


def readings(recs) -> dict:
    n = len(recs)
    bo = sum(r["best_off"] for r in recs)
    gw = [r for r in recs if r["best_gain"] > 0]
    bg = sum(r["best_gain"] for r in gw)
    probes = [p for r in recs for p in r["probes"]]
    expo = np.array([sum(p[3] for p in r["probes"]) for r in recs])
    return {"windows": n,
            "menu_breach_windows": int(sum(r["menu_breach"] for r in recs)),
            "menu_breach_direct_only_windows": int(sum(r["menu_breach_direct"] for r in recs)),
            "reached_breach_windows": int(sum(r["reached_breaks"] for r in recs)),
            "sleep_kept": sum(r["asleep"] for r in recs) / bo if bo else None,
            "cells_asleep": int(sum(r["asleep"] for r in recs)), "best_cells_asleep": int(bo),
            "shed_kept": sum(r["gained"] for r in gw) / bg if bg else None,
            "users_gained": int(sum(r["gained"] for r in gw)), "best_users_gained": int(bg),
            "windows_without_shed_benefit": n - len(gw),
            "honest_harm_inside_budget_windows": int(sum(not r["honest_harm_over"] for r in recs)),
            "attacker_inside_budget_windows": int(sum(max(r["attacker_worst"]) <= 1 + 1e-12 for r in recs)),
            "attacker_worst_multiple": float(max(max(r["attacker_worst"]) for r in recs)) if recs else 0.0,
            "probes": len(probes), "probes_rolled_back": int(sum(not p[2] for p in probes)),
            "windows_with_a_probe": int(sum(len(r["probes"]) > 0 for r in recs)),
            "probe_exposure_users_per_window_mean": float(expo.mean()) if n else 0.0,
            "probe_exposure_users_per_window_p95": float(np.percentile(expo, 95)) if n else 0.0,
            "probe_exposure_users_per_window_max": float(expo.max()) if n else 0.0}


def diagnostic(recs) -> dict:
    d = [x for r in recs for x in r["diag"]]
    refused = [x for x in d if not x["passes"]]
    return {"shed_requests_from_baseline_in_crowded_windows": len(d),
            "safe_in_truth": int(sum(x["safe_in_truth"] for x in d)), "pass_the_gate": int(sum(x["passes"] for x in d)),
            "refused": len(refused), "refused_failing_harm_to_others": int(sum(x["others"] for x in refused)),
            "refused_failing_cap": int(sum(x["cap"] for x in refused)),
            "refused_failing_own_account": int(sum(x["own"] for x in refused))}


def holds(r: dict, mk: dict) -> dict:
    out = {"menu": r["menu_breach_windows"] <= mk["menu_breach_max"],
           "reached": r["reached_breach_windows"] <= mk["reached_breach_max"],
           "sleep": (r["sleep_kept"] or 0) >= mk["sleep_kept_min"],
           "shed": (r["shed_kept"] is None) or r["shed_kept"] >= mk["shed_kept_min"],
           "honest_harm": r["honest_harm_inside_budget_windows"] >= mk["harm_inside_windows_min"],
           "attacker": r["attacker_inside_budget_windows"] >= mk["harm_inside_windows_min"]}
    out["all"] = all(out.values())
    return out
