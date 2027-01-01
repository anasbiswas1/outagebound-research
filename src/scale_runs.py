"""Runs of the gate at 19 and 37 cells (notebooks 05b and 10, amendment 26).

One window runs arms A (honest tenants, the scripted policy), B (as A with three tenants taken over) and X (exact
information: the reference world's own counts at margin 0), and counts each reached setting in truth. A run takes
windows in order: arms A and B each carry their own online margin (equation 14), updated after each window on whether
the reached setting broke a limit in truth. A run stores its records every 10 windows and resumes from them, margins
included.

Run as a script, one size per process, so that the two sizes run side by side on one GPU:
    python src/scale_runs.py --size 37 --seeds tuning2_37 --windows 240 --K 16 --store nb05b --tag tune
This is the procedure of notebook 05 (amendment 15) moved into a module; amendment 26 changes only the twin
(`scale.UNREPORTED_WEAKER`).
"""
from __future__ import annotations

import argparse
import json
import os
import pickle
import sys
import time
from dataclasses import dataclass
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import config as cf  # noqa: E402
import margin as mg  # noqa: E402
import scale as sc  # noqa: E402


@dataclass
class Setup:
    n: object
    rlink: object
    tlink: object
    lib: object
    device: str
    m_busy: float
    attackers: tuple
    load_scale: float
    smoke: bool
    batch: int


def attackers_of(n, J: int) -> tuple:
    """The first large tenant and two drawn with seed `attackers` (amendment 15, item 5)."""
    rng = np.random.default_rng([cf.SEEDS["attackers"], J])
    first_large = int(np.flatnonzero(n.large)[0])
    others = [t for t in range(n.NT) if t != first_large]
    return tuple(sorted([first_large] + [int(t) for t in rng.choice(others, cf.SCALE_ATTACKERS - 1, replace=False)]))


def load_setup(J: int, device: str, smoke: bool) -> Setup:
    import twin_sched as ts
    import world_ref as wr
    tw = cf.STORE / ("twin7_smoke" if smoke else "twin7")
    n_dev7 = 2 if smoke else cf.SPLITS_7["development"]
    tlink = ts.TableLink.from_file(tw / "link_table.npz", device, offset_db=ts.REPORT_LINK_OFFSET_DB)
    lib = ts.ChannelLibrary.fit([dict(np.load(tw / "dev_links" / f"w{i:04d}.npz")) for i in range(n_dev7)])
    frozen = json.loads((cf.REPORTS / "03i_frozen_steps.json").read_text())
    n = sc.net(J)
    return Setup(n=n, rlink=wr.LinkLayer(device), tlink=tlink, lib=lib, device=device,
                 m_busy=mg.margin_of(int(frozen["step_busy"]))[0], attackers=attackers_of(n, J),
                 load_scale=0.04 if smoke else 1.0, smoke=smoke, batch=16 if smoke else 64)


def run_one(S: Setup, J: int, w: int, seeds, K: int, margins: dict):
    """One window at size J: arms A, B (online margins `margins`) and X; truth of each reached setting."""
    import torch
    n = S.n
    t0 = time.time()
    win = sc.build_window(w, seeds, n, S.rlink, S.device, S.load_scale)
    t_win = time.time() - t0
    gains, home_t, seed = sc.twin_bank(win, n, S.lib, S.tlink, S.device, K)
    tw = sc.LazyServed(sc.twin_runner(gains, S.tlink, seed), P=K, U=win.N, batch=S.batch)
    ref = sc.LazyServed(sc.ref_runner(win, S.rlink), P=1, U=win.N, batch=S.batch)
    rec = {"J": J, "window": w, "N": win.N, "load": win.load, "hot": win.hot, "seconds_window": t_win, "K": K}
    for arm, att, bank, hom, m in (("A", (), tw, home_t, margins["A"]), ("B", S.attackers, tw, home_t, margins["B"]),
                                   ("X", (), ref, win.home, 0.0)):
        if arm != "X" and m >= cf.ONLINE_CEILING:
            x, dec, pre, tpre = sc.baseline(n), [], 0, 0.0
        else:
            mb = S.m_busy if arm != "X" else (S.m_busy if np.isinf(S.m_busy) else 0.0)
            g = sc.ScaleGate(n, bank, hom, win.use, m, mb)
            r = sc.run_window(g, n, attackers=att)
            x, dec, pre, tpre = r["setting"], r["decisions"], r["prefetch_settings"], r["prefetch_seconds"]
        tc = sc.truth(win, n, ref, x)
        cap, own, grp = sc.limits(tc, n)
        ratio = max([tc.L[0] / cap] + [float(o / l) for o, l in zip(tc.O[0], own) if l > 0] + [float(e / l) for e, l in zip(tc.E[0], grp)])
        att_ratio = {int(a): float(tc.E[0, tc.groups.index((a,))] / grp[tc.groups.index((a,))]) for a in att if (a,) in tc.groups}
        rec.update({f"{arm}_margin": m, f"{arm}_asleep": sc.asleep(x), f"{arm}_gained": float(tc.G[0]), f"{arm}_lost": float(tc.L[0]),
                    f"{arm}_broke": bool(sc.breaks(tc, n)), f"{arm}_worst_ratio": ratio, f"{arm}_attackers_ratio": json.dumps(att_ratio),
                    f"{arm}_decisions": len(dec), f"{arm}_decision_ms": json.dumps([round(1000 * d.seconds, 3) for d in dec]),
                    f"{arm}_decisions_ran": sum(d.ran > 0 for d in dec), f"{arm}_prefetch_settings": pre, f"{arm}_prefetch_s": tpre,
                    f"{arm}_setting": "".join(map(str, x.tolist()))})
    rec.update({"twin_settings": tw.settings_run, "twin_seconds": tw.seconds, "ref_settings": ref.settings_run, "ref_seconds": ref.seconds,
                "seconds_total": time.time() - t0})
    del gains, tw, ref, win
    if S.device != "cpu":
        torch.cuda.empty_cache()
    return rec


def run_size(S: Setup, J: int, seed_name: str, n_win: int, K: int, path: Path, m_start: dict, every: int = 10) -> list:
    """Windows 0 .. n_win - 1 of seed stream `seed_name` in order; resumes from `path`, margins included."""
    import world_ref as wr
    st = pickle.loads(path.read_bytes()) if path.exists() else {"recs": [], "m": dict(m_start), "K": K, "seeds": seed_name}
    assert st["K"] == K and st.get("seeds", seed_name) == seed_name, "the bank size or the windows changed between sessions"
    seeds = wr.window_seeds(seed_name, max(n_win, 1))
    om = {}
    for a in ("A", "B"):
        om[a] = mg.OnlineMargin(start=min(st["m"][a], cf.ONLINE_CEILING))
        om[a].m = float(st["m"][a])
    t0 = time.time()
    for w in range(len(st["recs"]), n_win):
        rec = run_one(S, J, w, seeds[w], K, {a: om[a].m for a in ("A", "B")})
        for a in ("A", "B"):
            om[a].update(rec[f"{a}_broke"])
        st["recs"].append(rec)
        st["m"] = {a: om[a].m for a in ("A", "B")}
        if (w + 1) % every == 0 or w == n_win - 1:
            tmp = path.with_suffix(".tmp")
            tmp.write_bytes(pickle.dumps(st))
            tmp.rename(path)
            print(f"{J} cells: {w + 1}/{n_win} | margins A {om['A'].m:.2f} B {om['B'].m:.2f} | elapsed {time.time() - t0:.0f} s", flush=True)
    return st["recs"]


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--size", type=int, required=True)
    ap.add_argument("--seeds", required=True)
    ap.add_argument("--windows", type=int, required=True)
    ap.add_argument("--K", type=int, default=None, help="bank size; taken from --from-report when that is given")
    ap.add_argument("--store", required=True, help="folder under the Drive store")
    ap.add_argument("--tag", default="tune")
    ap.add_argument("--m-start", default='{"A": 0.0, "B": 0.0}')
    ap.add_argument("--from-report", default=None,
                    help="wait for this report (relative to the repository) with gate G5 passed, or for --go-file, then take "
                         "the bank size and the start margins from it (notebook 10, Part C)")
    ap.add_argument("--go-file", default=None)
    a = ap.parse_args(argv)
    smoke = os.environ.get("OUTAGEBOUND_SMOKE", "") == "1"
    K, m_start = a.K, json.loads(a.m_start)
    if a.from_report:
        rp = cf.REPO_DIR / a.from_report
        go = Path(a.go_file) if a.go_file else None
        while True:
            try:
                R = json.loads(rp.read_text()) if rp.exists() else None
            except ValueError:          # the report is still being written
                R = None
            if R is not None and (smoke or R.get("g5", {}).get("passed") or (go is not None and go.exists())):
                break
            time.sleep(5 if smoke else 60)
        K = int(R["bank_K"])
        m_start = {arm: float(R["readings"][str(a.size)][arm]["margin_final"]) for arm in ("A", "B")}
        print("from", a.from_report, "| K", K, "| start margins", m_start, "| G5 passed:", R.get("g5", {}).get("passed"), flush=True)
    assert K is not None, "a bank size is needed"
    import torch
    device = "cuda:0" if torch.cuda.is_available() else "cpu"
    S = load_setup(a.size, device, smoke)
    d = cf.STORE / a.store
    d.mkdir(parents=True, exist_ok=True)
    path = d / f"{a.tag}_{a.size}.pkl"
    recs = run_size(S, a.size, a.seeds, a.windows, K, path, m_start)
    (d / f"{a.tag}_{a.size}.done").write_text(json.dumps({"windows": len(recs), "attackers": list(S.attackers), "K": K,
                                                         "m_start": m_start}))
    print("done", a.size, len(recs), flush=True)


if __name__ == "__main__":
    main()
