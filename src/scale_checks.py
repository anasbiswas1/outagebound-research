"""Checks on windows already run at 19 and 37 cells (notebook 13, amendment 31).

A recorded window is run again with the margins it had, with no other process on the GPU. The run is
`scale_runs.run_one` unchanged. Two things are read that the first run did not keep: which limit was over in truth
for each arm (the cap, a tenant's own account, or a group's harm to others) and by how much, and the decision times
on a GPU that is not shared. From the stored settings alone, the cells that honest tenants kept asleep while three
tenants were taken over are counted against the run with honest tenants only.

Run as a script, one size per process and one process at a time:
    python src/scale_checks.py --size 37 --store nb10 --tag scale --out nb13 --extra 12
"""
from __future__ import annotations

import argparse
import json
import os
import pickle
import sys
import time
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import config as cf  # noqa: E402

TOL = 1e-9


def lines_over(L: float, cap: float, O, own, E, grp, groups, attackers=()) -> list:
    """Every limit that the counts are over, largest ratio first: dicts with kind ('cap', 'own' or 'others'),
    tenants (tuple), ratio (count / limit) and taken_over (True when a tenant of the line is an attacker)."""
    att = set(int(a) for a in attackers)
    out = []
    if L > cap + TOL:
        out.append({"kind": "cap", "tenants": (), "ratio": float(L / cap), "taken_over": False})
    for t, (o, l) in enumerate(zip(O, own)):
        if l > 0 and o > l + TOL:
            out.append({"kind": "own", "tenants": (int(t),), "ratio": float(o / l), "taken_over": int(t) in att})
    for g, e, l in zip(groups, E, grp):
        if e > l + TOL:
            out.append({"kind": "others", "tenants": tuple(int(t) for t in g), "ratio": float(e / l),
                        "taken_over": any(int(t) in att for t in g)})
    return sorted(out, key=lambda d: -d["ratio"])


def asleep_of(setting: str, owner, tenants) -> int:
    """Cells asleep in a stored setting (one digit per cell) that belong to one of `tenants`."""
    keep = set(int(t) for t in tenants)
    return int(sum(int(ch) == cf.OFF and int(owner[c]) in keep for c, ch in enumerate(setting)))


def honest_kept(recs, owner, attackers, n_tenants: int) -> dict:
    """Over stored records: cells that the tenants not taken over have asleep in arm B (three tenants taken over)
    against arm A (every tenant honest), and the same for the taken-over tenants' cells."""
    honest = [t for t in range(n_tenants) if t not in set(attackers)]
    a = sum(asleep_of(r["A_setting"], owner, honest) for r in recs)
    b = sum(asleep_of(r["B_setting"], owner, honest) for r in recs)
    ta = sum(asleep_of(r["A_setting"], owner, attackers) for r in recs)
    tb = sum(asleep_of(r["B_setting"], owner, attackers) for r in recs)
    return {"windows": len(recs), "honest_asleep_all_honest": int(a), "honest_asleep_under_attack": int(b),
            "honest_kept_under_attack": float(b / a) if a else None,
            "taken_over_cells_asleep_all_honest": int(ta), "taken_over_cells_asleep_under_attack": int(tb)}


def rerun(S, J: int, rec: dict, seeds, K: int) -> dict:
    """One recorded window again. Returns the new record, the limits over in truth per arm and whether the counts of the
    first run came back."""
    import scale as sc
    import scale_runs as sr
    kept = []
    real = sc.truth

    def spy(win, n, ref, x, *a, **k):
        tc = real(win, n, ref, x, *a, **k)
        kept.append(tc)
        return tc

    sc.truth = spy
    try:
        new = sr.run_one(S, J, int(rec["window"]), seeds, K, {"A": float(rec["A_margin"]), "B": float(rec["B_margin"])})
    finally:
        sc.truth = real
    assert len(kept) == 3, "run_one counts three reached settings in truth"
    over = {}
    for arm, tc in zip(("A", "B", "X"), kept):
        cap, own, grp = sc.limits(tc, S.n)
        over[arm] = lines_over(float(tc.L[0]), cap, tc.O[0], own, tc.E[0], grp, tc.groups, S.attackers if arm == "B" else ())
    same = {arm: bool(new[f"{arm}_setting"] == rec[f"{arm}_setting"] and abs(new[f"{arm}_worst_ratio"] - rec[f"{arm}_worst_ratio"]) < 1e-6)
            for arm in ("A", "B", "X")}
    return {"window": int(rec["window"]), "new": new, "over": over, "same_as_first_run": same,
            "first_ms": {arm: json.loads(rec[f"{arm}_decision_ms"]) for arm in ("A", "B")},
            "first_broke": {arm: bool(rec[f"{arm}_broke"]) for arm in ("A", "B")}}


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--size", type=int, required=True)
    ap.add_argument("--store", required=True, help="folder under the Drive store that holds the first run")
    ap.add_argument("--tag", default="scale")
    ap.add_argument("--out", required=True, help="folder under the Drive store for this check")
    ap.add_argument("--extra", type=int, default=0, help="also run the first windows again, this many, for the decision times")
    a = ap.parse_args(argv)
    smoke = os.environ.get("OUTAGEBOUND_SMOKE", "") == "1"
    import torch
    import scale_runs as sr
    import world_ref as wr
    first = pickle.loads((cf.STORE / a.store / f"{a.tag}_{a.size}.pkl").read_bytes())
    recs, K = first["recs"], int(first["K"])
    want = sorted({int(r["window"]) for r in recs if r["A_broke"] or r["B_broke"]} | set(range(min(a.extra, len(recs)))))
    device = "cuda:0" if torch.cuda.is_available() else "cpu"
    S = sr.load_setup(a.size, device, smoke)
    seeds = wr.window_seeds(first["seeds"], max(len(recs), 1))
    d = cf.STORE / a.out
    d.mkdir(parents=True, exist_ok=True)
    path = d / f"checks_{a.size}.pkl"
    done = pickle.loads(path.read_bytes()) if path.exists() else {}
    by = {int(r["window"]): r for r in recs}
    t0 = time.time()
    for k, w in enumerate(want):
        if w not in done:
            done[w] = rerun(S, a.size, by[w], seeds[w], K)
            tmp = path.with_suffix(".tmp")
            tmp.write_bytes(pickle.dumps(done))
            tmp.rename(path)
        print(f"{a.size} cells: {k + 1}/{len(want)} | window {w} | same as first run {done[w]['same_as_first_run']} | elapsed {time.time() - t0:.0f} s",
              flush=True)
    owner = S.n.lay.owner
    out = {"size": a.size, "windows_first_run": len(recs), "windows_run_again": want, "attackers": list(S.attackers), "K": K,
           "honest": honest_kept(recs, owner, S.attackers, S.n.NT),
           "cells_of": {int(t): len(S.n.lay.cells_of[t]) for t in range(S.n.NT)},
           "share": {int(t): float(S.n.lay.share[t]) for t in range(S.n.NT)}, "device": device,
           "gpu": torch.cuda.get_device_name(0) if device != "cpu" else "none"}
    (d / f"checks_{a.size}.json").write_text(json.dumps(out, indent=1))
    (d / f"checks_{a.size}.done").write_text(json.dumps({"windows": len(want)}))
    print("done", a.size, len(want), flush=True)


if __name__ == "__main__":
    main()
