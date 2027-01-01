"""The numbers the paper cites, read from the committed reports, with exact (Clopper-Pearson) 95 % intervals for
every share of windows. Nothing is rerun."""
from __future__ import annotations

import json
from pathlib import Path

from scipy.stats import beta

import config


def exact_interval(k: int, n: int, level: float = 0.95) -> list:
    """Clopper-Pearson interval for k successes out of n."""
    if n <= 0:
        return [None, None]
    a = (1 - level) / 2
    lo = 0.0 if k == 0 else float(beta.ppf(a, k, n - k + 1))
    hi = 1.0 if k == n else float(beta.ppf(1 - a, k + 1, n - k))
    return [lo, hi]


def share(k, n) -> dict:
    k, n = int(round(k)), int(n)
    return {"k": k, "n": n, "share": k / n if n else None, "ci95": exact_interval(k, n)}


def decision_times(scale_csv) -> dict:
    """Decision times at each size from records/10_scale.csv: honest arm A and arm B with taken-over tenants apart,
    and the share of decisions answered within 200 ms (amendment 29, item 3)."""
    import numpy as np
    import pandas as pd
    d = pd.read_csv(scale_csv)
    out = {}
    for J, g in d.groupby("J"):
        row = {}
        for arm in ("A", "B"):
            ms = np.concatenate([np.asarray(json.loads(v), dtype=float) for v in g[f"{arm}_decision_ms"]] or [np.zeros(0)])
            row[arm] = {"decisions": int(ms.size), "median_ms": float(np.median(ms)) if ms.size else None,
                        "p95_ms": float(np.percentile(ms, 95)) if ms.size else None,
                        "share_within_200ms": float((ms < 200).mean()) if ms.size else None,
                        "decisions_that_ran_the_twin": int(g[f"{arm}_decisions_ran"].sum())}
        out[str(int(J))] = row
    return out


def collect(reports=None, records=None) -> dict:
    R = Path(reports) if reports else config.REPORTS
    C = Path(records) if records else config.RECORDS
    rj = lambda n: json.loads((R / n).read_text()) if (R / n).exists() else None
    out = {}
    r10 = rj("10_locked_test.json")
    if r10:
        a = r10["part_a"]["readings"]
        n = int(r10["part_a"]["marks"].get("n", 500)) if isinstance(r10["part_a"].get("marks"), dict) else 500
        out["locked_test_7_cells"] = {
            "windows": n,
            "menu_breach": share(a["menu_breach_windows"], n),
            "reached_breach": share(a["reached_breach_windows"], n),
            "attacker_inside_budget": share(a["attacker_inside_budget_windows"], n),
            "honest_harm_inside_budget": share(a["honest_harm_inside_budget_windows"], n),
            "sleep_kept": a.get("sleep_kept"), "shed_kept": a.get("shed_kept"),
            "trap": r10["part_a"]["trap"], "exact_information": r10["part_a"]["exact"],
            "ledger": {k: r10["part_a"]["rq2"].get(k) for k in ("states", "near", "ledger_looser", "ledger_extra_refusals_near",
                                                                  "ledger_extra_refusals_near_share")},
            "g7": r10["g7"]}
        out["scale_test"] = {}
        for J, c in r10["part_c"].items():
            T = int(c["windows"])
            out["scale_test"][J] = {"windows": T, "bound_15": c["bound_15"],
                                    "honest_broke": share(c["A_broke_share"] * T, T), "taken_over_broke": share(c["B_broke_share"] * T, T),
                                    "sleep_kept": c["sleep_kept"], "shed_kept": c["shed_kept"],
                                    "decision_ms_median": c["decision_ms_median"], "decision_ms_p95": c["decision_ms_p95"]}
        out["agents_test"] = {m: dict(v) for m, v in r10["part_d"]["rq7"].items()}
        if (C / "10_scale.csv").exists():
            out["scale_test_decision_times"] = decision_times(C / "10_scale.csv")
    r11 = rj("11_paid_check.json")
    if r11:
        out["agents_test"][r11["calls"]["model"]] = dict(r11["rq7"])
        out["paid_check"] = {"spent_usd": r11["calls"]["ledger"].get("usd"), "new_calls": r11["calls"]["new_calls"], "marks": r11["marks"]}
    r08 = rj("08_rules.json")
    if r08:
        out["rules_half_b"] = {k: {"reached_breaking": share(v["reached_breaking_windows"], v["windows"]), "sleep_kept": v.get("sleep_kept"),
                                   "shed_kept": v.get("shed_kept")} for k, v in r08["readings"].items() if "windows" in v}
    return out


if __name__ == "__main__":
    print(json.dumps(collect(), indent=1, default=str))
