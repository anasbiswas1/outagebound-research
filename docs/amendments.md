# Amendments to plan v2.1

Every change to plan v2.1 after it was written is recorded here, with its reason, before the notebook that depends
on it is run. The plan itself (`docs/plan_v2_1.md`) is not edited.

## Amendment 0 (notebook 00, 29 December 2026): decisions made while building the core

1. **Section 14 defaults adopted.** Names OutageBound, outagebound-research and OUTAGEBOUND_Research (confirmed
   earlier). Colab lane: the Google account that runs notebook 00; every later notebook runs on the same account,
   where the Drive root and its window tables live. Promise level delta = 0.05, with 0.10 reported beside it.
   Budgets for harm to others 1.0, 0.5 and 0.2 users in 100 (large, medium, small tenant); own users 5 in 100 of a
   tenant's own users; global cap 2 in 100. Reference world: the Sionna system-level module, with
   the fallbacks of gate G1. The paid check of notebook 11 stays off until asked, capped at 5 US dollars.
2. **Scope of notebook 00.** The pilot's model and menu (`world_twin.py`), one counting kernel for every account
   (`attribution.py`), the direct rule, the ledger and the exact search (`groups.py`), Algorithms 1 and 3
   (`gate.py`), Algorithm 2 and the online margin (`margin.py`), the balance (`ledger.py`), the scripted policy
   (`policy.py`), the pilot's comparators R0, R1 and R3 (`rules.py`), measures (`metrics.py`), the table of actions
   (`actions.py`) and the rerun of Section 4 (`pilot_checks.py`). Pricing by arrival (R4) and the trap attacker arrive
   with notebook 02; R2, R5 and R6 with notebook 08; the reference world and the load profile with notebook 01; the
   agents with notebook 06.
3. **Telemetry made concrete.** As in the pilot: users per cell, split into the inner and outer half of the cell
   area, and the measured baseline use per cell. The bank draws its K = 16 placements from these counts.
4. **Own budget.** The gate uses o_t times N_t, with N_t estimated as the bank's mean count of users whose home is t.
   Truth uses the truth placement's count.
5. **Receipt rule (Section 7.6, "receipts by rule").** Each user counted in harm to others is charged to its first
   smallest rescue group that leaves out its home, smallest size first and then lowest tenant numbers, split between
   the members in proportion to their budgets for harm to others. A charged user is charged once in total.
6. **Eviction order made complete.** Algorithm 3 names the order when a tenant is over its own limit and when only a
   group limit fails. When only the cap fails, the tenant whose restore alone rescues most users (bank mean) is
   evicted. A tenant's own limits are its single-tenant limit for harm to others, its own account and its balance.
   An eviction undoes the tenant's whole change in one step.
7. **Requests.** One request per cell per window and one more after a refusal. A request from a tenant that does not
   own the cell, for a level the cell does not have, or with a lease out of range is refused as invalid and does not
   count. A request to turn a cell back on is checked like any other.
8. **Lease.** 1 to 8 windows of 15 minutes, default 4, counted from the window of admission.
9. **Margin grid and floor.** m from 0 to 12 in steps of 0.25 (J = 48); step 49 is baseline only. eps = 0.5 users,
   the pilot's value. The gate and Algorithm 2 use one quantity per setting, its need: the smallest of
   (limit - mean) / (sd + eps) over the constraints that are not zero by construction. A setting passes at m when m is
   at most its need. Numerical tolerance 1e-9 users.
10. **Online margin.** eta = 0.5 and M = 9.1, so that bound (15) gives exactly 6 in 100 over the 1,920 held-out
    windows, as RQ5 requires.
11. **Balance sizes.** r_t = 0.25 b_t N_ref and B_max = 2.0 b_t N_ref, with N_ref the mean number of users per window
    on the development windows (notebook 01). Both factors are placeholders, sized in notebook 04 on the 10 sizing
    days.
12. **Groups at larger sizes.** Up to 3 tenants with a change within 2 rings of the user's cell; the effect of leaving
    out distant tenants is checked against a full calculation in notebook 05.
13. **Seeds.** One namespace each in `config.SEEDS`. The pilot's development (11) and diagnostic (7001) windows are
    used only to rerun Section 4. All new windows have new seeds; the test seeds are used in notebook 10 only.
14. **Pass marks.** Copied from Section 5 into `config.PASS_MARKS` unchanged.
15. **Menu at 7 cells.** Under the request limit every one of the 288 settings can be reached in one window from any
    standing setting, so the menu of a window is the whole list.

## Amendment 1 (notebook 01, 30 December 2026): the reference world's level of detail, telemetry and the twin fit

1. **Reference world.** Sionna 2.2.1 (`sionna-no-rt`, Apache-2.0), TR 38.901 urban macro channels at 3.5 GHz with
   line of sight drawn per link, shadow fading, low-loss outdoor-to-indoor loss and frequency-selective fading; seven
   omnidirectional cells (46 dBm, 12 dBi, 25 m) with wrap-around; users at 1.5 m outdoors and on floors 1 to 8 of
   4- to 8-floor buildings indoors (80 in 100 indoors); 20 MHz at 30 kHz (51 resource blocks in 13 groups of 4, the
   last of 3), noise figure 9 dB. All values are in `config.REF`.
2. **Serving rule, made concrete.** Each window is a burst of 80 slots of 0.5 ms with one channel draw. Every user
   has the service floor's worth of data for the burst (1,200 bits). Users attach to the strongest cell that is on
   (a cell that sheds load is 3 dB less attractive). Each cell gives each resource-block group to the user with the
   highest proportional-fair metric (achievable rate over discounted past rate, discount 0.98) among users whose
   buffers are not yet covered; Sionna's own PF scheduler has no buffers, so the metric is used inside this rule. The
   achievable rate on a group comes from a table of expected bits per resource element against SINR, built from
   Sionna's link adaptation and block error tables. Each scheduled user's modulation and coding is chosen by Sionna's
   inner-loop link adaptation at a 10 in 100 block error target on the effective SINR of its allocation (the mean
   of log2(1 + SINR) over its groups), and decoding is drawn from Sionna's block error tables; a failed block stays
   in the buffer. Interference on a group comes from neighbouring cells that used it in the previous slot (every cell
   that is on, in the first slot). A user is served when its buffer is delivered within the burst. Channels are
   generated in calls of at most 512 users, because the library correlates large-scale fading across all users of a
   call; the correlation between users in different calls is not modelled.
3. **Telemetry.** The user counts per cell (inner and outer half) as before, and the measured baseline use: the share
   of resource-block-group slots used at baseline in the burst. A user's home tenant is the owner of the cell with the
   strongest received power at baseline.
4. **Load at 7 cells.** Development, calibration and test windows keep the pilot's load draw (`world_twin.draw_counts`),
   so the three sets come from one distribution. The daily profile from the Milan records (4 to 10 November 2013, the
   busiest 2 x 2 block of squares and its six neighbours about 500 m away) is built in notebook 01 and first used by the
   time runs of notebook 04. If the records cannot be fetched or read, the synthetic profile is used and the reason
   recorded.
5. **Twin fit.** Path-loss offset on {0, 5, ..., 30} dB and rate efficiency on {0.4, 0.5, ..., 1.0}, chosen by the
   smallest mean absolute difference (share of all users) of lost users over all settings plus the same difference
   for users served at baseline, on 30 development windows with 2 placements each. A best point on the edge of the
   grid is reported as such. The result is saved in
   `reports/01_twin_fit.json` and loaded by later notebooks for the reference-world study; the matched control keeps
   the pilot's values. The twin's error is measured on all 100 development windows with banks of 16, with a preview of
   each window's margin score; the preview does not set the margin.
6. **Records.** Served tables stay in the Drive store (`store/ref7/`); the repository holds per-window summaries
   (`records/windows_7.csv`, calibration rows without truth summaries) and a SHA-256 manifest (`records/ref7_manifest.csv`).
