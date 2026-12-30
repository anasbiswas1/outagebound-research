"""Fitting the twin to the reference world on development windows, and measuring its error (Section 8.1, gate G1).

Two twin parameters are fitted by a grid search: a path-loss offset (it absorbs the carrier frequency, building
penetration and antenna differences) and the efficiency of the rate formula (it absorbs link adaptation and
scheduling). The objective is the mean absolute difference, as a share of all users, between the twin's mean lost
users and the reference world's lost users over every setting, plus the same difference for users served at
baseline. Only development windows are used.
"""
from __future__ import annotations

import itertools

import numpy as np

import config as cf
import world_ref as wr
import world_twin as wt
from attribution import placement_counts
from gate import BankStats, truth_breaks
from margin import window_score

PL_GRID = (0.0, 5.0, 10.0, 15.0, 20.0, 25.0, 30.0)
SE_GRID = (0.4, 0.5, 0.6, 0.7, 0.8, 0.9, 1.0)


def served_share(bits_row, N):
    return float(np.unpackbits(bits_row.astype("<u8").view(np.uint8), bitorder="little")[:N].sum()) / N


def fit(windows, bank_seeds, pl_grid=PL_GRID, se_grid=SE_GRID, K: int = 2):
    """windows: reference windows; bank_seeds: one seed sequence per window. Returns the best parameters and the
    whole grid of objectives."""
    ref = [(placement_counts(wr.as_placement(w)), served_share(w.bits[wt.BASE], w.N)) for w in windows]
    keep = dict(wt.PARAMS)
    grid = []
    try:
        for pl, se in itertools.product(pl_grid, se_grid):
            wt.set_params(pl_offset_db=pl, se_factor=se)
            eL, eS = [], []
            for w, ss, (rc, rs) in zip(windows, bank_seeds, ref):
                bank = wt.bank_from_telemetry(w.n_in, w.n_out, ss, K)
                L = np.mean([placement_counts(p).L for p in bank], axis=0)
                eL.append(float(np.abs(L - rc.L).mean() / w.N))
                eS.append(abs(np.mean([served_share(p.bits[wt.BASE], p.N) for p in bank]) - rs))
            grid.append({"pl_offset_db": pl, "se_factor": se, "loss_error": float(np.mean(eL)),
                         "baseline_served_error": float(np.mean(eS)), "objective": float(np.mean(eL) + np.mean(eS))})
    finally:
        wt.set_params(**keep)
    best = min(grid, key=lambda g: (g["objective"], g["pl_offset_db"], g["se_factor"]))
    edge = best["pl_offset_db"] in (min(pl_grid), max(pl_grid)) or best["se_factor"] in (min(se_grid), max(se_grid))
    return {"params": {"pl_offset_db": best["pl_offset_db"], "se_factor": best["se_factor"]}, "grid": grid,
            "best_on_grid_edge": bool(edge), "windows": len(windows), "placements_per_window": K}


def twin_error(windows, bank_seeds, K: int = cf.K_BANK):
    """The fitted twin against the reference world on development windows: errors of the counts the gate uses,
    agreement on which settings break a limit, and a preview of each window's margin score."""
    rows = []
    for w, ss in zip(windows, bank_seeds):
        rc = placement_counts(wr.as_placement(w))
        bank = wt.bank_from_telemetry(w.n_in, w.n_out, ss, K)
        bc = [placement_counts(p) for p in bank]
        st = BankStats.from_counts(bc)
        N = w.N
        nz = np.arange(wt.C) != wt.BASE
        bad_true = truth_breaks(rc)
        lim_E = N * wt.GROUP_SHARE
        bad_mean = ((st.mL > cf.CAP_SHARE * N + cf.TOL) | np.any(st.mE > lim_E[None, :] + cf.TOL, axis=1)
                    | np.any(st.mO > cf.OWN_SHARE * st.Nt_hat[None, :] + cf.TOL, axis=1))
        score = window_score(st, bad_true)
        rows.append({
            "N": N,
            "loss_abs_error_share": float(np.abs(st.mL - rc.L)[nz].mean() / N),
            "loss_bias_share": float((st.mL - rc.L)[nz].mean() / N),
            "harm_abs_error_share": float(np.abs(st.mE - rc.E)[nz].mean() / N),
            "own_abs_error_share": float(np.abs(st.mO - rc.O)[nz].mean() / N),
            "baseline_served_ref": served_share(w.bits[wt.BASE], N),
            "baseline_served_twin": float(np.mean([served_share(p.bits[wt.BASE], p.N) for p in bank])),
            "breaking_true": int(bad_true.sum()), "breaking_twin_mean": int(bad_mean.sum()),
            "missed": int((bad_true & ~bad_mean).sum()), "false_alarm": int((~bad_true & bad_mean).sum()),
            "score": int(score),
        })
    return rows


def summary(rows):
    a = lambda k: np.array([r[k] for r in rows], dtype=float)
    scores = a("score").astype(int)
    return {
        "windows": len(rows),
        "loss_abs_error_share_mean": float(a("loss_abs_error_share").mean()),
        "loss_abs_error_share_p90": float(np.quantile(a("loss_abs_error_share"), 0.9)),
        "loss_bias_share_mean": float(a("loss_bias_share").mean()),
        "harm_abs_error_share_mean": float(a("harm_abs_error_share").mean()),
        "own_abs_error_share_mean": float(a("own_abs_error_share").mean()),
        "baseline_served_ref_mean": float(a("baseline_served_ref").mean()),
        "baseline_served_twin_mean": float(a("baseline_served_twin").mean()),
        "settings_breaking_true": int(a("breaking_true").sum()),
        "settings_breaking_twin_mean": int(a("breaking_twin_mean").sum()),
        "missed_by_twin_mean": int(a("missed").sum()), "false_alarms_of_twin_mean": int(a("false_alarm").sum()),
        "score_last_step_windows": int((scores >= len(cf.MARGIN_GRID)).sum()),
        "score_median": float(np.median(scores)), "score_p95": float(np.quantile(scores, 0.95)),
    }
