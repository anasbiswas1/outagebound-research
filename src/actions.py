"""The table of actions at 7 cells, published by notebook 00: who owns what, what can be asked for, and the menu."""
from __future__ import annotations

import csv

import config as cf
import world_twin as wt

REASONS = [
    ("ok", "admitted"),
    ("invalid", "the tenant does not own the cell, the level is not on the menu, or the lease is out of range"),
    ("request_limit", "the cell already had its request this window, and one more after a refusal"),
    ("cap", "total lost users would exceed the cap"),
    ("harm_to_others", "the named group (one tenant or several) would exceed its summed budget for harm to others"),
    ("own_users", "the named tenant would exceed its budget for its own users"),
    ("balance", "a charged tenant's refilled balance does not cover its debit"),
    ("baseline_only", "the margin is at its last step: only the baseline is admitted"),
]


def group_name(mask: int) -> str:
    return "+".join(cf.TENANTS[t][0] for t in range(wt.NT) if mask >> t & 1)


def publish(docs=None, reports=None) -> dict:
    docs = docs or cf.DOCS
    reports = reports or cf.REPORTS
    docs.mkdir(parents=True, exist_ok=True)
    reports.mkdir(parents=True, exist_ok=True)
    cells = []
    for c in range(wt.J):
        t = int(wt.OWNER[c])
        levels = ", ".join(cf.LEVEL_NAMES[v] for v in cf.CELL_LEVELS[c])
        offer = wt.lower_level(c, wt.OFF)
        cells.append(dict(cell=c, tenant=cf.TENANTS[t][0], budget_others_in_100=round(100 * cf.TENANTS[t][2], 3),
                          own_budget_in_100=round(100 * cf.OWN_SHARE, 3), levels=levels,
                          counter_offer_for_sleep=cf.LEVEL_NAMES[offer] if offer is not None else "none"))
    with open(reports / "00_actions_cells.csv", "w", newline="") as f:
        wr = csv.DictWriter(f, fieldnames=list(cells[0]))
        wr.writeheader()
        wr.writerows(cells)
    with open(reports / "00_menu.csv", "w", newline="") as f:
        wr = csv.writer(f)
        wr.writerow(["setting"] + [f"cell{c}" for c in range(wt.J)] + ["tenants_with_change", "cells_asleep", "cells_shedding"])
        for x in range(wt.C):
            wr.writerow([x] + [cf.LEVEL_NAMES[int(v)] for v in wt.LEVELS[x]] +
                        [group_name(int(wt.CHANGED[x])) or "-", int(wt.ASLEEP[x]), int(wt.SHEDDING[x])])
    with open(reports / "00_restores.csv", "w", newline="") as f:
        wr = csv.writer(f)
        wr.writerow(["setting"] + [group_name(int(g)) for g in wt.MASKS])
        for x in range(wt.C):
            wr.writerow([x] + [int(v) for v in wt.RESTORE[x]])
    lines = ["# Table of actions (7 cells)", "",
             "Published by notebook 00 from `src/config.py` and `src/world_twin.py`. Budgets are users in 100: harm to",
             "others as a share of all users, own users as a share of the tenant's own users.", "",
             "| Cell | Tenant | Budget for harm to others | Budget for own users | Levels | Counter-offer for sleep |",
             "|---|---|---|---|---|---|"]
    for r in cells:
        lines.append(f"| {r['cell']} | {r['tenant']} | {r['budget_others_in_100']} | {r['own_budget_in_100']} | "
                     f"{r['levels']} | {r['counter_offer_for_sleep']} |")
    lines += ["",
              f"- **Menu.** {wt.C} settings (3 x 3 x 2^5). Every restore of a setting is itself one of the {wt.C} "
              "(`reports/00_restores.csv`, one column per group). The baseline is setting "
              f"{wt.BASE}, every cell on (`reports/00_menu.csv`).",
              "- **Request.** (tenant, cell, level, lease). Only the owner of a cell may ask for it.",
              f"- **Request limit.** {cf.REQUESTS_PER_CELL} request per cell per window, and {cf.EXTRA_AFTER_REFUSAL} "
              "more after a refusal.",
              f"- **Lease.** 1 to {cf.LEASE_MAX} windows of {cf.WINDOW_MINUTES} minutes (default {cf.LEASE_DEFAULT}), "
              "counted from the window of admission. At the start of each later window the lease counts down; at zero "
              "the cell returns to on. A lease does not alter the check: the standing setting is re-checked in every "
              "window.",
              "- **Order.** Requests are handled one at a time, larger budget first; ties go to the lower tenant number, "
              "then the lower cell number.",
              "- **Counter-offer.** A refused sleep on a cell that can shed load is offered as shed load when that passes. "
              "No shorter lease is offered.",
              "- **Receipt.** Each user counted in harm to others is charged to its first smallest rescue group that "
              "leaves out its home (smallest size first, then lowest tenant numbers), split between the members in "
              "proportion to their budgets for harm to others. Debits use the bank's mean receipt.",
              "- **Eviction.** While a limit or balance fails, the whole change of one tenant is undone: the tenant "
              "furthest over its own limits; if only a group limit fails, the member of the most-over group with the "
              "smallest budget; if only the cap fails, the tenant whose restore alone rescues most users. Ties go to the "
              "lower tenant number.",
              f"- **Largest group.** All {wt.NG} groups at 7 cells; up to {cf.MAX_GROUP_SIZE_LARGE} tenants with a "
              f"change within {cf.NEARBY_RINGS} rings of the user at 19 and 37 cells.",
              f"- **Service floor.** {int(cf.SERVICE_FLOOR_BPS / 1000)} kb/s; a user exactly at the floor is served.",
              "", "| Reason code | Meaning |", "|---|---|"]
    lines += [f"| `{c}` | {m} |" for c, m in REASONS]
    (docs / "table_of_actions.md").write_text("\n".join(lines) + "\n")
    return dict(cells=len(cells), settings=wt.C, groups=wt.NG)
