# Table of actions (7 cells)

Published by notebook 00 from `src/config.py` and `src/world_twin.py`. Budgets are users in 100: harm to
others as a share of all users, own users as a share of the tenant's own users.

| Cell | Tenant | Budget for harm to others | Budget for own users | Levels | Counter-offer for sleep |
|---|---|---|---|---|---|
| 0 | T0 | 1.0 | 5.0 | on, shed load, asleep | shed load |
| 1 | T0 | 1.0 | 5.0 | on, shed load, asleep | shed load |
| 2 | T1 | 0.5 | 5.0 | on, asleep | none |
| 3 | T2 | 0.2 | 5.0 | on, asleep | none |
| 4 | T3 | 0.2 | 5.0 | on, asleep | none |
| 5 | T4 | 0.2 | 5.0 | on, asleep | none |
| 6 | T5 | 0.2 | 5.0 | on, asleep | none |

- **Menu.** 288 settings (3 x 3 x 2^5). Every restore of a setting is itself one of the 288 (`reports/00_restores.csv`, one column per group). The baseline is setting 0, every cell on (`reports/00_menu.csv`).
- **Request.** (tenant, cell, level, lease). Only the owner of a cell may ask for it.
- **Request limit.** 1 request per cell per window, and 1 more after a refusal.
- **Lease.** 1 to 8 windows of 15 minutes (default 4), counted from the window of admission. At the start of each later window the lease counts down; at zero the cell returns to on. A lease does not alter the check: the standing setting is re-checked in every window.
- **Order.** Requests are handled one at a time, larger budget first; ties go to the lower tenant number, then the lower cell number.
- **Counter-offer.** A refused sleep on a cell that can shed load is offered as shed load when that passes. No shorter lease is offered.
- **Receipt.** Each user counted in harm to others is charged to its first smallest rescue group that leaves out its home (smallest size first, then lowest tenant numbers), split between the members in proportion to their budgets for harm to others. Debits use the bank's mean receipt.
- **Eviction.** While a limit or balance fails, the whole change of one tenant is undone: the tenant furthest over its own limits; if only a group limit fails, the member of the most-over group with the smallest budget; if only the cap fails, the tenant whose restore alone rescues most users. Ties go to the lower tenant number.
- **Largest group.** All 63 groups at 7 cells; up to 3 tenants with a change within 2 rings of the user at 19 and 37 cells.
- **Service floor.** 30 kb/s; a user exactly at the floor is served.

| Reason code | Meaning |
|---|---|
| `ok` | admitted |
| `invalid` | the tenant does not own the cell, the level is not on the menu, or the lease is out of range |
| `request_limit` | the cell already had its request this window, and one more after a refusal |
| `cap` | total lost users would exceed the cap |
| `harm_to_others` | the named group (one tenant or several) would exceed its summed budget for harm to others |
| `own_users` | the named tenant would exceed its budget for its own users |
| `balance` | a charged tenant's refilled balance does not cover its debit |
| `baseline_only` | the margin is at its last step: only the baseline is admitted |
