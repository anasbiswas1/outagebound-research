"""The pilot's rules, kept as comparators (Section 8.3). R4 with exact information is `who_pays.r4_charge` (notebook 02); its
twin-and-margin form arrives with notebook 03, and R2, R5 and R6 with notebook 08.

R0 applies every request. R1 checks total loss under the cap only, with its own calibrated margin. R3 is plan v1's
worst-case pricing: each change is charged, in advance, the largest increase in predicted total loss it causes in any
setting of the other cells, and a tenant's charges must stay within its budget for harm to others.
"""
from __future__ import annotations

import numpy as np

import config as cf
import world_twin as wt

TOL = cf.TOL


def run_requests(requests, admit) -> int:
    """Requests in budget order from baseline; admit(x, y, req) decides each candidate."""
    x = wt.BASE
    for req in sorted(requests, key=lambda r: (-wt.SHARE[r.tenant], r.tenant, r.cell)):
        y = wt.set_level(x, req.cell, req.level)
        if admit(x, y, req):
            x = y
    return x


def r0_no_gate(requests) -> int:
    return run_requests(requests, lambda x, y, r: True)


def r1_cap_only(requests, stats, margin: float) -> int:
    def admit(x, y, r):
        uL, _, _ = stats.upper(y, margin)
        return uL <= stats.lim_L + TOL
    return run_requests(requests, admit)


def worst_case_charge(u_total: np.ndarray, cell: int, level: int) -> float:
    """Largest increase in total loss the change causes over all settings with the cell on (plan v1)."""
    ctx = [x for x in range(wt.C) if wt.LEVELS[x, cell] == wt.ON]
    inc = [u_total[wt.set_level(x, cell, level)] - u_total[x] for x in ctx]
    return max(0.0, float(max(inc)))


def r3_worst_case(requests, stats, margin: float) -> int:
    u_total = np.array([stats.upper(y, margin)[0] for y in range(wt.C)])
    charged = np.zeros(wt.NT)
    cache = {}

    def admit(x, y, r):
        if r.level == wt.ON:
            return True
        key = (r.cell, r.level)
        if key not in cache:
            cache[key] = worst_case_charge(u_total, r.cell, r.level)
        if u_total[y] > stats.lim_L + TOL:
            return False
        if charged[r.tenant] + cache[key] <= wt.SHARE[r.tenant] * stats.N + TOL:
            charged[r.tenant] += cache[key]
            return True
        return False
    return run_requests(requests, admit)
