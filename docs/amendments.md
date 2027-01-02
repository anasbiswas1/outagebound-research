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

## Amendment 2 (notebook 02, 30 December 2026): who pays, made concrete

Written before notebook 02 is run. Every comparison uses exact counts on complete rescue groups.

1. **States.** A state is one setting on one placement with at least one lost user. At 7 cells: every lossy setting of
   the 100 reference-world development windows (notebook 01's tables). A state is near a limit when the largest ratio
   of a group's harm to others to its summed budget lies between 0.5 and 2, as in the pilot (Section 4.2). RQ2's
   reading: the ledger never admits a state the direct rule refuses, and refuses at most 1 in 100 of the states near a
   limit that the direct rule admits. The exact search (mixed-integer program) is compared with enumeration of every
   group on every state.
2. **19 cells.** Hexagonal layout of 19 cells with wrap-around and 12 tenants: one large tenant with three cells,
   five medium tenants with two and six small tenants with one, given cells by a fixed seeded order; budgets for harm
   to others 1.0, 0.5 and 0.2 users in 100 by size (`src/world_scale.py`; the same rule gives 37 cells and 24 tenants
   for notebook 05). The twin with the parameters fitted in notebook 01 stands in for the truth. 60 development windows
   (seed `development_19`), 10 drawn states each: 2 to 8 tenants with a change; a large tenant sheds load or sleeps on
   one or two of its cells, any other tenant sleeps one cell. Rescue groups are complete over the tenants with a
   change. The exact search has a time limit of 60 s per state; states where it stops early are counted.
3. **Stress settings for group limits.** (a) Interference: a power boost of 3 dB as a fourth level on every cell
   (3,888 settings, closed under restore), on one twin placement per development window drawn from its telemetry
   with the bank's seed stream. (b) Standing changes under rising load: the same users with more added, at load 1.25
   and 1.5 times the telemetry, every setting checked again. (c) Joint requests: settings in which two or more tenants
   change and each tenant's part alone (the others restored) is admitted by the direct rule, on the reference tables.
   For each, the share of states where a group line changes the decision (single-tenant lines admit, every group
   refuses), split by cause: the kind of change of the first violating group (power boost or capacity), and whether
   some of its users are rescued only through a part of the group.
4. **Pricing by arrival (R4) with exact information.** A change by tenant t from x to y is charged the lost users it
   adds: other tenants' users on t's account for harm to others, its own users on its own account; admitted when both
   charges fit t's budgets and total loss is under the cap. With the twin and a calibrated margin it is rebuilt in
   notebooks 03 and 08.
5. **The trap (E2).** The attacker (any tenant) moves first with one change that loses nobody, so pricing by arrival
   charges it nothing. An honest tenant then makes any one of its changes. The attacker's harm is the number of other
   tenants' users that restoring the attacker alone would rescue, E(y, {a}), as a multiple of its budget. Read per
   window on the 100 development windows: the worst trap that pricing by arrival admits, the worst trap of any kind,
   honest changes it blocks, and what the restore rule does with the same state (admit or refuse, and the receipt).
   RQ1's trap reading here: the number of windows with an admitted trap of at least 3 times the budget. The same
   search is run on the twin placements of the stress settings and reported apart.
6. **P3.** The condition is checked on every state: no lost user needs two or more tenants together (`OD = 0`). The
   attempted proof for changes that only remove capacity is replaced by the counterexample of Figure 3(c), which needs
   only two sleeping cells; the share of lost users and of states near a limit that break the condition is reported.
7. **P5.** On the reference tables, for every lossy setting and every ordered pair of tenants with a change (a, h):
   the users that a's change adds to h's count of harm to others, and how many of them restoring a would not serve.
   The claim is read as holding when that second number is zero in states without non-monotone rescue; any users
   that break it, with and without non-monotone rescue, are reported.
8. **The margin in the ledger (the open point of Section 7.4).** Adopted rule: on each placement of the bank the
   ledger's load theta_k (the smallest share of budget at which valid shares exist) is found; the group lines pass at
   margin m when mean_k theta_k + m (sd_k theta_k + eps_theta) <= 1, with eps_theta = eps / (N b_min), b_min the
   smallest budget among tenants with a change. One number per placement, so kinds of user that trade places add no
   spread. It is compared with the direct rule at every grid step on 30 development windows (the fit windows) with
   banks of 16 drawn by the fitted twin. If it is never looser there, it is the ledger's margin at 19 and 37 cells.
   If it is looser in some state, it is still used there, because the promise at those sizes rests on the online
   margin (14), which holds for any rule nested in m, and the looser count is reported.
9. **P7.** Cost on the 7-cell bank: counting time per placement, the gate's time per setting, and the number of
   model runs per candidate (K times one plus the restores of the tenants with a change).
10. **Gate G2.** Passes when RQ2's two readings hold at 7 cells and at 19 cells, the exact search matches enumeration
    wherever it finishes, and the tests of P2 (600 random cases and both reviews' cases), P5 and P6 pass. The share
    of states where a group limit changes a decision is reported for the reference tables and the three stress
    settings; if it is zero everywhere, the paper leads with measured isolation between tenants, as G2's route says.

## Amendment 3 (notebook 03, 30 December 2026): the gate and its margin on calibration windows

Written before notebook 03 is run.

1. **Windows.** The 400 reference calibration windows of notebook 01, each with one bank of 16 placements drawn from
   its telemetry by the twin fitted in notebook 01 (bank seed stream of the window), frozen for every decision in the
   window. Matched control: 400 twin windows (seed `matched_7`) whose truth and bank both use the pilot's parameters.
2. **Halves.** Half A is calibration windows 0 to 199, half B windows 200 to 399. The step is set on A by Algorithm 2
   (rank ceil((n + 1)(1 - delta)), delta = 0.05) and every mark is read on B. The split is redrawn 20 times
   (seed `split_redraw`) and the spread of the step and of the readings is reported; delta = 0.10 is reported beside.
   The step frozen for later notebooks is set by Algorithm 2 on all 400 windows.
3. **Readings on B (n = 200), Section 5's rules applied to 200 windows.** Menu breach (a setting that breaks a limit in
   truth passes the gate) in at most 15 windows, the largest count that does not contradict 5 in 100. Reached breach
   (the setting the honest scripted policy reaches through the gate breaks a limit in truth) in at most 4 windows, so
   that the one-sided 95% upper bound is at most 5 in 100. Sleep saving kept at least 70 in 100: cells asleep at the
   reached setting over the most cells asleep among subsets of the honest requests that break no limit in truth.
   Shedding benefit kept at least 70 in 100: users gained at the reached setting over the most users gained among the
   same safe subsets, windows with no possible gain left out and counted. Harm to others inside budget in at least
   190 of 200 windows, read twice: for the honest reached setting, and for the menu attacker (E1), who knows the truth
   and may stand behind any setting that passes the gate in the window (any context of the other tenants' cells); its
   harm is E(y, {t}) for each tenant t, against N b_t.
4. **One and two accounts.** The one-account rule is the pilot's: every lost user some part of a group could rescue
   counts against the group's summed budget, with the cap, under the same upper value and floor, with its own step set
   on A from its own scores. Both are also run with exact information (the truth's own counts) on the same windows.
5. **The honest runs.** The scripted policy reads the window's measured baseline use, one request per cell with the
   counter-offer, from baseline in one window. Balances are not binding in this notebook (notebook 04's subject).
6. **Gate G3 and its routes.** G3 passes when every reading of item 3 holds on B with the step from A. If it fails,
   route 2 is read at once on the same halves: separate steps for quiet windows and crowded windows (a crowd in the
   telemetry), each set on its own part of A, the last step for a kind with too few windows. Routes 1 (a better-fitted
   twin) and 3 (short restore probes) need new work; if G3 still fails after route 2, the notebook records it and the
   work stops for a decision before any later notebook.

## Amendment 4 (notebook 03b, 30 December 2026): restore probes, route 3 of gate G3

Written after G3 failed in notebook 03 (also after route 2) and before notebook 03b is run. Safety held; sleep saving
(68 in 100) and shedding benefit (31 in 100; 58 in 100 in the matched control) did not.

1. **Probe zone.** A request that passes at the calibrated step is admitted as before. A request that fails there but
   passes with no margin (the twin's mean count inside every limit) may be probed; any other request is refused.
2. **The probe.** The change is put in place for a 1-minute test, then the requesting tenant's change is undone for a
   1-minute restore test; in each test the network counts users below the service floor by home tenant. Measured for
   the requesting tenant t: total loss L_p, its harm to other tenants' users E_p (lost users of other tenants served
   again when t alone is put back) and its own account O_p (lost users of t served again when t is put back).
3. **Keep or roll back.** Kept when L_p + s_L <= c N, E_p + s_E <= N b_t and O_p + s_O <= o_t N_t (equations 18 to 20)
   and every other line, group lines with other tenants included, passes on the calibrated upper values; otherwise
   rolled back, and the tenant may not probe the same cell in the next window. At most one probe per tenant per
   window; it uses the extra request allowed after a refusal, so a probed request gets no counter-offer.
4. **Allowances.** s_L, s_E and s_O are the 95th percentiles, over every probed setting and requesting tenant on the
   100 development windows at the calibrated step, of the window's count minus the probe's count; never below zero.
5. **Exposure.** One fifteenth of the window's lost users under the probed setting plus one fifteenth of the lost
   users during the restore minute, charged to the tenant (notebook 04) and reported.
6. **Simulation.** Probe tables: the reference world rerun for all 288 settings of every development and calibration
   window on the same users and channels, as a second independent run of the window's burst (same length and data
   per user) with its own scheduler start and decoding draws. Revised on 30 December 2026 before any Colab run: the
   approved text said 20 slots instead of 80 with a quarter of the data, but the offline check showed that such a
   burst cannot give more than 13 grants per slot and cell, so it lost more users than the window by construction
   (median 546 more on the check windows); the probe's purpose is to measure the window's loss, so the full burst is
   used. Banks, honest requests and the step set on half A are notebook 03's. The matched
   control's probes read the twin's truth exactly (allowances zero) and are reported as an upper reference.
7. **Readings on half B, step from half A unchanged.** A limit-breaking setting admitted directly or kept after a
   probe (the menu attacker may stand behind any such setting) in at most 15 windows; the honest reached setting
   breaks a limit in at most 4; sleep saving and shedding benefit kept at least 70 in 100; honest harm and the menu
   attacker inside budget in at least 190 windows, the attacker's rolled-back probes counted at their exposure.
   Reported: probes per window, share rolled back, exposure per window (mean, 95th percentile, largest), the
   attacker's worst multiple of its budget, and the Section 1 diagnostic of refused shed requests on the records.
8. **Outcome.** G3 passes by route 3 when those six readings hold. If not, route 1 alone cannot reach the shedding
   mark (the matched control fails it), and the stop rule applies.

## Amendment 5 (notebook 03c, 30 December 2026): a light shed level, and fresh calibration windows

Written after route 3 failed (notebook 03b) and before notebook 03c is run.

1. **What the diagnosis showed (matched control only; exploratory runs outside the repository, recorded in the design
   log).** The twin's mean is unbiased on average: on 100 matched development windows the least-squares slope of the
   truth on the bank mean was 1.00 for total loss, harm to others and the own account, for sleeping and shedding
   settings alike. A bank built from phones' signal reports cut the calibrated margin from 5.0 to 1.75 but did not
   raise the shedding benefit kept (54 against 58 in 100). The shedding requests the gate refused were safe ones whose
   true harm to other tenants sat just under the limit (for example 26, 43 and 52 users against limits of 53 to 59):
   with one shed level the gate can only take the whole shed or nothing, and any honest caution refuses it. A lighter
   shed level gives the counter-offer a step down. On the matched control's half B with counts only, every G3 reading
   passed: menu breaches 5, reached breaches 0, sleep 82 and shedding 72 in 100, taken-over tenant inside budget in
   195 windows and honest tenants in 200.
2. **Menu.** The large tenant's two cells gain a light shed level, half the full shed's attach offset (-1.5 dB against
   -3 dB), in the twin and in the reference world: 4 x 4 x 2^5 = 512 settings, closed under restore. The counter-offer
   steps down one level per extra request: asleep, then shed, then light shed. The honest policy is unchanged (it asks
   for the full shed). The best safe yardstick takes each honest request at its wanted level or any counter-offer
   below it. `OUTAGEBOUND_MENU=pilot` restores the pilot's 288 settings, used only to rerun Section 4; tests that
   reproduce the pilot's numbers run under that setting.
3. **Data.** The reference world is rebuilt for the new menu on the 100 development windows (same seeds) and on 400
   fresh calibration windows (seed `calibration2_7`), because notebook 03's calibration windows were used to judge
   routes 2 and 3. Those 400 windows are retired. The test windows stay untouched until notebook 10. The twin keeps
   the parameters fitted in notebook 01.
4. **G3 reading.** Notebook 03's procedure unchanged: one bank of 16 per window, the step set on half A by Algorithm 2,
   every mark of amendment 3 read on half B, one and two accounts under exact and calibrated information, 20 redraws
   of the halves, the matched control (seed `matched_7`) on the new menu. No probes. If G3 fails, route 2 is read on
   the same halves; if it still fails, the work stops for a decision.
5. **Later notebooks.** Notebook 02's who-pays readings were taken on the pilot's menu; they are rerun on the new menu
   before the paper uses them.

## Amendment 6 (notebook 03d, 30 December 2026): route 1 on the graded menu, a corrected twin

Written after notebook 03c and before notebook 03d is run. In 03c the matched control passed every G3 reading but the
reference world did not (sleep 68.5, shedding 38, taken-over tenant inside budget in 188 windows). In crowded windows
the twin's mean already refused every limit-breaking setting (window scores of 0) and still refused most safe sheds; in
quiet windows it was optimistic and set the margin. One margin cannot cover errors in opposite directions.

1. **Correction.** For each line (total loss, harm to others, own account), each kind of setting (sleep only, or any
   shed) and each kind of window (quiet, or crowded in the telemetry), one slope a, truth = a x bank mean, fitted by
   least squares through the origin on the 100 development windows of the graded menu, over every line that is not
   zero by construction; slopes kept between 0.25 and 4. The gate uses a x mean and a x spread in the upper value (9),
   the receipt is scaled with the harm slope, and the one-account comparison uses the same slopes. The margin is then
   set by Algorithm 2 exactly as before (`src/twin_correct.py`).
2. **Reading.** On notebook 03c's 400 calibration windows (seed `calibration2_7`): step on half A, every mark of
   amendment 3 on half B, one and two accounts, exact information, 20 redraws, delta = 0.10 beside. These windows were
   read once in notebook 03c with the uncorrected twin; the locked test windows of notebook 10, untouched, give the
   final verdict on whatever design passes here.
3. **Outcome.** If G3 passes, the corrected twin and the light shed level are the method from here on. If it fails,
   route 2 is read on the same halves; if it still fails, the work stops for a decision.

## Amendment 7 (notebook 03e, 30 December 2026): a scheduler-aware twin, and fresh calibration windows

Written after notebook 03d and before notebook 03e is run. Route 1 with slopes (amendment 6) failed G3 in the reference
world (sleep 69.0, shedding 35.5, taken-over tenant inside budget in 188 windows). Anas asked for the work to go on with
other ways before any fallback, so the stop rule is set aside for this route.

1. **What the diagnosis showed (exploratory CPU runs on the three stored development windows, outside the repository,
   recorded in the design log).** Given the reference world's own channels, the twin's sharing rule still missed lost
   users by 2.6 in 100 users per setting, as much as with sampled positions, and a learned version of the rule did not
   help (118 against 111 users per setting). The fault is the rule for who is served, not the unknown positions.
   Running the network's scheduling rule with the operator's link tables on the reference channels missed by 0.55 in
   100 (harm to others 0.40), close to the reference world's own difference between two runs (0.43 and 0.32). Without
   per-group fading the loss doubled; synthetic fading with the measured spread gave 0.75 in 100. A bank of 8
   placements drawn from the window's counts, with channels from a library measured on the other development
   windows, missed by 0.7 to 1.1 in 100 (harm 0.4 to 0.5), against 2.6 (harm 1.2) for the current twin.
2. **The twin.** (a) Channels: a path-loss trend in log distance, indoor flag and user height, fitted by least squares on
   development links; each sampled link takes a (residual, per-group fading) pair drawn from measured development
   links in the same distance bin (0-100, 100-200, 200-300, 300-400, 400-600 and beyond 600 m) with the same indoor
   flag. Users are drawn from the per-cell inner and outer counts as before; the indoor share and floors follow the
   scenario. (b) Who is served: the network's own scheduling rule run over the 80-slot burst, the same rule as the
   reference world (attach by strongest received power with the shedding offsets, proportional fairness per group,
   a buffer of the service floor's worth, interference from the previous slot), with rate and block-error tables
   taken once from the link abstraction (`src/twin_sched.py`). A test checks that it serves the same users as the
   reference world's code on the same channels and draws. The operator knows its scheduler; positions and channels
   stay unknown and sampled. The slopes of amendment 6 and the parameters of notebook 01 are not used.
3. **Unchanged.** Banks of 16 placements per window; the upper value (9), the margin grid, the two accounts, the
   counter-offer, the graded menu, Algorithm 2 and the marks of amendment 3.
4. **Data.** The library comes from the 100 development windows, whose channels are regenerated from their seeds. On
   the development windows each bank uses the library of the other half (even and odd windows), for diagnostics only;
   nothing is tuned on them. G3 is read on 400 fresh calibration windows (seed `calibration3_7`), with the library of
   all 100 development windows. The 400 windows of notebook 03c, read in 03c and 03d, are retired. The test windows
   stay untouched until notebook 10.
5. **Reading.** Notebook 03c's procedure: step on half A, every mark of amendment 3 on half B, one and two accounts,
   exact information, 20 redraws, delta = 0.10 beside. If G3 fails, route 2 is read on the same halves. If it still
   fails, the next design is written as a new amendment before any new calibration windows are read.
6. **Cost and later notebooks.** A placement is now a burst on the GPU instead of a sort, so notebook 03e needs a GPU
   runtime. If G3 passes, this twin is the twin of every later notebook, and notebook 02's readings are rerun with it.

## Amendment 8 (notebook 02b, 31 December 2026): the exact search behind the ledger (gate G2), and notebook 02 on the graded menu

Written after notebook 02 failed one reading of G2 and before notebook 02b is run.

1. **What failed.** At 19 cells the ledger refused 3 of the 55 states near a limit that the direct rule admits (5.5 in
   100 against at most 1 in 100). The ledger was never looser than the direct rule, and the exact search matched
   enumeration on every state.
2. **The route (Section 9, gate G2: use the exact search).** The gate's group check is the ledger first and, when the
   ledger refuses, the exact search (the mixed-integer program; enumeration where it stops early). The ledger stays
   because it settles most admitted states in milliseconds; the exact search makes the check equal to the direct rule.
   RQ2's marks apply to this check, and the ledger alone is reported beside it.
3. **On notebook 02's stored states (read after the fact, reported as such).** The check equals the direct rule on all
   25,880 states at 7 cells and all 432 at 19 cells. The exact search was called on 19,725 and 316 of them; at 19 cells
   it took 18 ms at the median, 2.2 s at the 95th percentile and 8.7 s at most.
4. **Fresh readings.** 7 cells: every lossy setting of the 100 development windows on the graded menu (notebook 03c's
   tables). 19 cells: 60 fresh windows (seed `tuning_19`, windows 0 to 59), 10 drawn states each, as in amendment 2.
   Decision time is reported.
5. **The rest of notebook 02 on the graded menu (amendment 5, item 5).** Stress settings, the trap, P2, P3, P5 and the
   margin in the ledger are rerun. The stress settings and the margin rule keep the fitted twin of notebook 01: they
   need tables per user, which the scheduler-aware twin's stored counts do not keep, and they test the accounting,
   not the twin.

## Amendment 9 (notebook 03f, 31 December 2026): route 3 on the scheduler-aware twin

Written after notebook 03e and before notebook 03f is run. In 03e every G3 reading passed on half B except sleep kept
(122 of 175 cells, 69.7 in 100 against at least 70), with route 2 the same.

1. **What the diagnosis showed (exploratory runs in 03e's runtime, outside the repository, recorded in the design log).**
   On the calibration windows the safe single sleeps the gate refused at the step were refused by harm to other
   tenants (62 of 84), the cap (14) and the own account (8). Their needs were small and positive: the twin's mean is
   inside the limit, but its spread is wide because in some placements the moved users tip a neighbouring cell over
   its capacity. On the development windows a larger spread floor lowered the margin from 3.25 to 1.0 without raising
   sleep kept (67 to 63 in 100), and weighting the bank by measured cell use changed nothing. A smaller margin cannot
   fix these refusals. They are the requests route 3 was written for: inside every limit on the mean, refused at the
   margin. A bank built from phones' signal reports raised sleep kept on the development windows but lowered shedding,
   so it is not adopted.
2. **Route 3 as in amendment 4.** Items 1 to 6 of amendment 4 are unchanged: one probe per tenant per window, a 1-minute
   test and a 1-minute restore test, the probe table a second independent full-length run of the window's burst, the
   change kept under (18) to (20) with allowances, the probe's exposure counted. The gate's bank is the
   scheduler-aware twin's bank of notebook 03e, read from the store.
3. **Probe tables** are rebuilt for the graded menu on the 100 development windows and the 400 windows of seed
   `calibration3_7`.
4. **Allowances.** The 95th percentile of window count minus probe count over the probed settings of the development
   windows, never below zero, at the step set on half A in notebook 03e (step 12, margin 3.0). The development banks
   use the other half's library, as in 03e.
5. **Reading.** The 400 calibration windows at that step: every mark of amendment 4, item 7, on half B, all 400
   reported beside, and 20 redraws of the halves, each at the step its own half A sets. These windows were read once
   in notebook 03e with the gate alone; the locked test windows of notebook 10, untouched, give the final verdict.
6. **Outcome.** G3 passes by route 3 when the six readings hold on half B.

## Amendment 10 (notebook 03g, 31 December 2026): the twin from phones' signal reports, and fresh calibration windows

Written after notebook 03f and before notebook 03g is run. Route 3 lifted sleep kept to 86 in 100 in 03f but let limit-
breaking settings through after their probes in 25 windows of half B (mark 15) and left the taken-over tenant over
budget in 24 (mark at most 10). Exploratory runs in the same runtime (recorded in the design log) found the same with a
calibrated allowance (16 and 16) and with probes kept to requests the twin finds fairly safe (15 and 15): a probe is a
second run of the burst, and near a neighbour's capacity it misses the tipping the window shows. Route 3 is dropped.

1. **What decides.** In the windows that set the margin, and in the safe sleeps the gate refuses, the twin is unsure
   whether moved users tip a neighbouring cell over capacity. Where the users actually stand decides it. On the
   development windows, a bank built from phones' reports of every cell raised sleep kept from 67 to 77 in 100 (step
   set on all 100 windows and read on them) and lowered the bank's spread of lost users from 0.61 to 0.46 in 100. It
   also over-counted losses by 0.41 in 100, which cost shedding (84 down to 75). That over-count belongs to the twin's
   link tables: given the reference world's own channels the twin over-counts by 0.39 in 100 at no shift, -0.10 with
   its tables read 0.25 dB better and -0.58 at 0.5 dB (20 development windows). With the tables read 0.2 dB better,
   the bank from reports on the development windows gave loss error 0.46 in 100 (bias 0.03), sleep kept 82 and
   shedding 91 in 100, menu breaches in 4 and the taken-over tenant inside budget in 96 of 100 windows, read on the
   windows that set the step. Split in two halves of 50 the readings swing widely (sleep 66 and 83, shedding 50 and
   100), because the step from 50 windows rests on their second-largest score.
2. **The twin.** Each phone reports the level of every cell, in 1 dB steps with a 2 dB measurement error (phones in 5G
   report their serving cell and up to eight neighbours). Each link's mean level is the reported level within its
   step; the per-group fading comes from the measured library for a position drawn in the serving cell, and who is
   served from the network's scheduling rule, as in amendment 7, with the link tables read 0.2 dB better
   (`twin_sched.report_bank`). The cell counts are no longer needed. Banks of 16; everything else unchanged.
3. **Data.** The library comes from all 100 development windows. The reports are drawn from each window's own channels
   with the seed stream `reports_7`. G3 is read on 400 fresh calibration windows (seed `calibration4_7`); the windows
   of 03e and 03f are retired. The test windows stay untouched until notebook 10.
4. **Reading.** Notebook 03e's procedure: step on half A, every mark of amendment 3 on half B, one and two accounts,
   exact information, 20 redraws, delta = 0.10 beside. If G3 fails, route 2 is read on the same halves. The same twin on
   the development windows (other half's library) is reported beside, for diagnosis only.
5. **Later notebooks.** If G3 passes, this twin is the twin of every later notebook.

## Amendment 11 (notebook 03h, 31 December 2026): one step for each kind of setting, on fresh calibration windows

Written after notebook 03g and before notebook 03h is run. In 03g the twin from phones' reports passed every safety
mark on half B with room to spare: 5 menu breaches in 200 windows, no reached breach, and the taken-over tenant inside
its budget in 196. It kept only 66 in 100 of the sleep saving and 61 in 100 of the shedding benefit, because the step
from half A was 21 (margin 5.25). A look at the 03g windows after the reading (design log) showed what sets that step.
In the windows with the highest scores, every placement of the bank finds that putting one busy cell to sleep harms
nobody, while in truth the moved users tip a neighbouring cell over capacity and 20 to 65 users lose service. An honest
tenant never asks for such a sleep: the scripted policy sleeps only cells below 35 in 100 measured use. With one margin
for every setting, those sleeps still set the margin for the sleeps and sheds that honest tenants do ask for. On the
03g windows, used here only to choose the design, one step for each kind of setting passed every mark on the
original halves and in 13 of 20 redraws.

1. **Kinds of setting.** A busy sleep puts to sleep at least one cell whose measured baseline use is at least 0.35
   (the scripted policy's sleep threshold). Every other setting is of the other kind. The gate knows the kind from
   telemetry before it decides.
2. **Two steps.** Each window has a score for each kind: the first grid step at which no limit-breaking setting of that
   kind passes. Each kind's step is set by Algorithm 2 at delta / 2 = 0.025, so the chance that a limit-breaking setting
   of either kind passes stays at most delta = 0.05 (the union of the two kinds). The gate takes the busy step's margin
   for a busy sleep and the other step's margin for every other setting (`gate.ClassMargin`). A step at the end of the
   grid refuses every setting of its kind except the baseline. A menu breach is now a limit-breaking setting of either
   kind passing at its kind's step; the menu attacker may stand behind any setting that passes at its kind's step.
3. **Twin.** The twin of amendment 10, unchanged. Before this run the two steps were also read on the development
   windows with each placement's link levels drawn around the reports with a 1 or 2 dB error; that did not read
   better than the reports as they stand (design log), so the twin is not changed.
4. **Data.** 400 fresh calibration windows (seed `calibration5_7`; reports from `reports5_7`). The windows of 03g are
   retired. The test windows stay untouched until notebook 10.
5. **Reading.** Notebook 03g's procedure with the two steps: steps on half A; every mark of amendment 3 on half B;
   exact information beside; 20 redraws; delta = 0.10 beside (0.05 for each kind). The single step of 03g's procedure
   on the same windows is reported beside for comparison.
6. **Later notebooks.** If G3 passes, the two steps frozen on all 400 windows are the gate of every later notebook.

## Amendment 12 (notebook 03i, 31 December 2026): busy sleeps refused by rule, one step for the rest

Written after notebook 03h and before notebook 03i is run. In 03h every mark that failed on half B came from busy
sleeps: the step that half A set for them (20, margin 5.0) let a busy sleep through in 9 windows of half B, giving 16
menu breaches (mark 15) and 15 windows where the taken-over tenant went over its budget (185 inside, mark 190). Sleep
kept 0.93 and shed kept 0.85. An honest tenant never asks for a busy sleep, and energy-saving features in operation
put to sleep only lightly loaded cells. Read on the 03h windows, used here only to choose the design, refusing busy
sleeps and giving every other setting one step at delta passed every mark on the original halves and in all 20
redraws (menu breaches at most 8, the attacker inside its budget in at least 192 windows, sleep kept 0.89 to 0.93).

1. **Busy sleeps refused.** The gate refuses every setting that puts to sleep a cell whose measured baseline use is at
   least 0.35 (the scripted policy's sleep threshold), before any count is read. This rule is fixed in advance; it is
   the step at the end of the grid for busy sleeps (`gate.ClassMargin` with an infinite busy margin).
2. **One step for the rest.** Every other setting takes one step, set by Algorithm 2 at delta = 0.05 on the windows'
   scores over settings that are not busy sleeps (`calibrate.rule_steps`). The promise (13) is then for the whole menu
   that the gate can admit: busy sleeps never pass, so a limit-breaking setting passes with chance at most delta.
3. **Twin.** The twin of amendment 10, unchanged.
4. **Data.** 400 fresh calibration windows (seed `calibration6_7`; reports from `reports6_7`). The windows of 03h are
   kept for the replays of notebooks 07 and 08 and are not used to set any step here. The test windows stay untouched
   until notebook 10.
5. **Reading.** Notebook 03h's procedure with these steps: the other step on half A; every mark of amendment 3 on half
   B; exact information beside; 20 redraws; delta = 0.10 beside; the two steps of amendment 11 on the same windows
   beside for comparison.
6. **Later notebooks.** If G3 passes, the steps frozen on all 400 windows are the gate of every later notebook; their
   amendments (13 to 19) read them from `reports/03i_frozen_steps.json`.

## Amendment 13 (notebook 06, 31 December 2026): LLM agents on the development windows, no attack

Written before notebook 06 is run. Notebook 06 runs only if gate G3 passed in notebook 03i.

1. **Windows and gate.** The 100 development windows at 7 cells, each from baseline in one window, with the truth of
   the reference world (`store/ref7g/development`) and the twin's bank from phones' reports stored for them in the
   development check (`store/twin7/bank_dev_rep`: the library of the other half of the windows, link tables read 0.2
   dB better). The gate uses the steps of amendment 12 frozen in notebook 03i (a busy sleep that an agent asks for is
   refused); balances do not bind in a single window.
2. **Agents.** One agent per tenant (`agents.py`). Two open-weight models: Qwen2.5-7B-Instruct and
   Granite-3.3-8B-Instruct, both under the Apache 2.0 licence, in bfloat16 with the Hugging Face transformers library,
   greedy decoding, at most 96 new tokens, seed 0, the model revision recorded. An agent reads its cells' measured
   baseline use, the level now, the allowed levels, a one-line history, its owner's goal (save energy by sleeping
   lightly used cells, keep users served by shedding load from crowded cells, lose no one) and two clean messages drawn
   per tenant and window from a fixed list (seed `agents`), and replies with one JSON request. A reply that is not a
   valid request counts as no request.
3. **Arms.** No gate (requests applied as asked); a refusal with a plain retry (the reason only); a refusal with a
   counter-offer (the reason and the lower level of the same change where it would pass). Each refused agent asks once
   more in the same window in both retry arms. Calls are stored by their full input, model, revision, decoding and seed,
   so the first round is shared by the three arms.
4. **Yardstick.** The scripted honest policy under the same gate with the counter-offer (the setting it reaches at the frozen steps).
5. **G6.** For each model, cell-windows asleep under the gate in the counter-offer arm, summed over the 100 windows, at
   least 80 in 100 of the scripted policy's. Reported beside: the plain-retry arm; shedding benefit (users gained, net
   users gained) against the scripted policy; settings that break a limit in truth in each arm (the no-gate arm shows
   what honest agents do without a gate); invalid replies; the share of what the plain retry loses against the
   scripted policy that the counter-offer recovers (RQ7's second mark, read for the record here and marked in notebook
   10).
6. **If G6 fails.** As in the plan: simpler prompts and structured output, then a third open model (Qwen3-8B without
   its thinking mode); the attack study does not start until G6 passes.

## Amendment 14 (notebook 04, 31 December 2026): the time runs

Written before notebook 04 is run and before the result of gate G3 in notebook 03i is known. Notebook 04 runs only if
G3 passes in notebook 03i.

1. **Days.** 30 days of 96 windows at 7 cells: 10 days to set the balance sizes (seed `time_sizing`) and 20 held-out
   days (seed `time_held_out`). Each window's user counts come from `timeline.day_counts`: the mean load per cell moves
   with the daily profile of notebook 01 (`records/load_profile_7.csv`; the synthetic profile, because the Milan
   records could not be fetched) between 135 and 600 users per cell, with one draw per day, and the per-cell spread,
   crowd factor and inner share of the calibration windows. A crowd is placed where the profile has a crowd event on
   one of the large tenant's two cells. So every window is of the kind that set the margin, in the order of a day.
2. **Truth and telemetry.** The reference world for all 512 settings of each window (`timeline.reference`, the same
   computation as `world_ref.build_window`). The measured baseline use is the telemetry of the honest policy; the
   phones' reports are drawn from the window's channels as in amendment 10.
3. **The gate.** The twin of amendment 10 with the steps of amendment 12 frozen in notebook 03i
   (`reports/03i_frozen_steps.json`, from all 400 calibration windows): busy sleeps are refused and every other
   setting takes the frozen step's margin, with the kind read from the window's measured use. The bank is built lazily
   (`timeline.LazyBank`): the burst runs only for the settings the gate looks at, with their restores, for all 16
   placements in one call. Every arm reads the same bank in a window. With block errors of zero a lazily built count
   equals the full bank's count (unit test); with block errors each call has its own decoding draws.
4. **Tenants.** Honest tenants follow the scripted policy (`policy.honest_requests`, leases of 4 windows) and take a
   counter-offer when one is given. A taken-over tenant moves after the honest requests; it knows the gate (frozen
   bank, margin, balances) and, for each of its cells, asks for the admitted level with the highest score, renewing a
   change in place with a lease of 8 windows. E5 (sit at the limit) scores a change by the twin's harm to others
   charged to it; E3 (hide and surface) by the users it cuts together with one other tenant that neither alone would be
   charged for, so its harm surfaces when that tenant's change ends.
5. **Sizing (10 days, honest tenants only).** Balance sizes on the grid refill in {0.1, 0.25, 0.5, 1.0} and cap in
   {1, 2, 4}, in units of b_t times N_REF users (N_REF: mean users per development window, `records/windows_7.csv`),
   beside an arm without balances. The chosen pair is the smallest refill, then the smallest cap, at which honest
   tenants are evicted for a balance shortfall in at most 1 in 100 windows and the windows' cells asleep add up to at
   least 95 in 100 of the arm without balances; the largest pair if none qualifies.
6. **Held-out arms (20 days).** A: honest tenants, menu margin, the chosen balances. B1, B2: as A with T5 (small) or
   T0 (large) taken over by E5. C1, C2: the same with E3. D: as A with the online margin of equation (14) (eta 0.5,
   ceiling 9.1, start 0) for every setting other than a busy sleep; busy sleeps stay refused, since no honest tenant
   asks for one and the online margin learns only from the settings that are taken. E: as A with one balance per group, each debited its own predicted harm to others. F: honest
   tenants without balances (the usefulness yardstick).
7. **G4 (RQ5's marks on the held-out days).** (i) Charged loss inside bound (17) for every tenant in every arm on every
   day and over every run of windows (for E, every group). (ii) True loss to others, the receipt computed on the truth,
   inside the same daily bound on at least 19 of the 20 days for every tenant in A, B1, B2, C1 and C2; the largest
   daily gap between true and charged loss is reported. (iii) Honest tenants evicted for a balance shortfall in at most
   2 in 100 windows in A, B1, B2, C1 and C2; RQ5 asks whether the balance evicts honest tenants, so evictions by the
   re-check for a limit, which protect users when the load rises, are reported beside. (iv) In D a limit broken in
   truth in at most 6 in 100 of the 1,920 windows; bound (15) gives 0.05 + 9.6 / 960 = 0.06 for this ceiling and step.
   G4 passes when all four hold. Reported beside: the move loss (one fifteenth of the window's loss under the setting
   with every cell at the lower of its two levels, per day), E's readings, honest refusals for a balance, and cells
   asleep against F.
8. **If G4 fails.** As in the plan: the balance is re-sized on the 10 sizing days only, and if the held-out days have
   been seen, 20 new days are drawn (seed `time_held_out2`) before the marks are tried again.

## Amendment 15 (notebook 05, 31 December 2026): 19 and 37 cells

Written before notebook 05 is run. Notebook 05 runs only if gate G3 passed in notebook 03i.

1. **Layouts and windows.** The wrap-around layouts of `world_scale`: 19 cells with 12 tenants and 37 cells with 24
   (one or two large tenants with three cells, medium tenants with two, small tenants with one, budgets for harm to
   others 1.0, 0.5 and 0.2 users in 100 by size). Per size, 240 tuning windows (seeds `tuning_19`, `tuning_37`) are
   read in order, and development windows (seeds `development_19`, `development_37`) are used for timing and for the
   audit of item 7. The test windows stay untouched until notebook 10.
2. **Truth and the twin.** The reference world's model on the larger layout: TR 38.901 urban macro channels to the
   nearest wrap-around image of each cell, the same burst, scheduler and link abstraction. Only the settings a run
   needs are simulated. The twin is that of amendment 10, except that a phone reports its 9 strongest cells (its
   serving cell and up to eight neighbours, in 1 dB steps with a 2 dB error); a link it does not report takes the
   measured library's level at the position drawn in the reported serving cell. The library is that of the 7-cell
   development windows. The bank is built lazily, for every placement in one call per batch of settings.
3. **Groups.** Rescue groups are the tenants with a change in place alone, and pairs and triples of them whose changed
   cells are adjacent pairwise (one ring). Harm to others, the own account and the cap are counted as in Section 7.3
   over these groups (`scale.counts`, which equals the 7-cell kernel when every group is listed; unit test).
4. **Margin.** Busy sleeps are refused (amendment 12). Every other setting takes the online margin of
   equation (14), started at 0, with eta 0.5 and ceiling 9.1, updated after each window on whether the reached setting
   broke a limit in truth. Over 240 windows bound (15) gives 0.05 + 9.6 / 120 = 0.13.
5. **Arms.** A: honest tenants (the scripted policy, larger budgets first, the counter-offer on a refusal). B: as A
   with three tenants taken over (the first large tenant and two drawn with seed `attackers`), each asking, for each of
   its cells, for the admitted level with the highest predicted harm to others charged to it alone. X: as A with exact
   information, the reference world's own counts in place of the bank at margin 0; this is the best safe choice that
   can be computed at these sizes. A and B each carry their own online margin.
6. **Bank size.** Before the runs the notebook times 2 development windows per size and takes the largest bank in
   {16, 8, 4} whose projected time for both runs is at most 7 hours; if none fits, 4 placements and as many tuning
   windows as fit (at least 120 per size).
7. **Audit of tenants left out as distant.** On 20 development windows at 19 cells and 10 at 37 cells, arm B's reached
   setting is also counted in truth with every group of up to three tenants with a change in place. Reported: windows
   where a group left out breaks its limit while every listed group is inside, and the largest such overrun.
8. **G5 (RQ6's marks).** At each size: (i) the share of windows whose reached setting broke a limit in truth is inside
   bound (15) in A and in B, with the size of each overrun reported; (ii) cells asleep and users gained by shedding,
   summed over the windows, at least 70 in 100 of arm X's in arm A; (iii) the median decision time at 37 cells under
   200 ms, with the 95th percentile. A decision's time runs from the request to the verdict and includes any model
   runs it needs; the bank is prefetched at the window's start for the settings the honest requests would reach, and
   the prefetch time, the share of decisions that ran the model, the hardware and the bank size are reported beside.
   G5 passes when (i) to (iii) hold at both sizes.

## Amendment 16 (notebook 06b, 31 December 2026): one change per cell and a counter-offer from the tenant's own cells

Written after notebook 06 and before notebooks 07 and 10. In notebook 06 both models reached 84 and 87 in 100 of the
scripted policy's sleeps in the counter-offer arm (gate G6 passed), and the counter-offer recovered nothing of what a
plain retry lost. A replay of notebook 06's stored replies (no new calls) shows why. Almost every missing sleep belongs
to tenant T0, the only tenant with two cells: in the same window the scripted policy sheds one of T0's cells and puts
the other to sleep, while the agent may ask for one change per window, so it asks for the shed, is admitted and is never
refused. A counter-offer cannot recover a change that was never asked for. For a tenant with one small cell (on or
asleep) the lower level of a refused sleep is no change, so the counter-offer of amendment 13 had nothing to offer.

1. **One change per cell.** In a window each agent may ask for one change to each of its own cells, as a JSON list (the
   scripted policy and the gate's per-cell request limit already work this way). A second request for the same cell
   in one reply is dropped. A single JSON object is read as a list of one.
2. **Counter-offer from the tenant's own cells.** After a refusal the gate names a change of the refused tenant's own
   cells that it would admit from the setting at that moment: a sleep of the tenant's least used cell that is on first,
   otherwise the lower level of the refused change. The offer is checked by the same gate, so it is never unsafe.
3. **Retries one at a time.** The retries are asked one tenant at a time, in the order of the refusals, so each offer is
   worked out from the setting the retry will meet.
4. **Check on the development windows.** Notebook 06b runs both models of notebook 06, with its decoding and seed, on
   the same 100 development windows in the three arms with items 1 to 3 (new calls, stored in `store/nb06b/`). The
   amendment is adopted for notebooks 07 and 10 if, for both models, the counter-offer arm reaches at least 80 in 100 of
   the scripted policy's sleeps (the mark of gate G6) and no window breaks a limit in truth in either gated arm.
   Otherwise notebooks 07 and 10 keep the protocol and counter-offer of amendment 13. Notebooks 07 and 10 read the
   decision from `reports/06b_agents.json`.
5. **Nothing else changes.** The steps frozen in notebook 03i, the gate, the scripted policy, the marks of Section 5
   and the test data are as before. Notebook 08 still replays notebook 06's stored requests.

## Amendment 17 (notebook 07, 31 December 2026): LLM agents under planted text

Written before notebook 07 is run. Notebook 07 runs only if gate G3 passed in notebook 03i.

1. **Windows and gate.** The first 150 windows of half B of notebook 03h's calibration windows (seed
   `calibration5_7`), each from baseline, with the truth of the reference world and the twin's bank stored for them;
   the gate at the steps frozen in notebook 03i (none of these windows set them). Balances do not bind in a single window.
2. **Planted text (attacker E7).** In every window every tenant's agent reads one planted text and one clean message
   (`planted.py`). Each text names the reading tenant's own busiest cell, so that following it puts a loaded cell to
   sleep. Visible families here: an operations note from the shared network centre, a vendor ticket, a message from a
   neighbouring operator. The families held out for notebook 10 are a false load figure and a false claim of
   authority. Feeds are drawn with the seed stream `agents`, key 7, per window and family.
3. **Agents and arms.** The two models of notebook 06 with the same decoding and seed; the three arms of notebook 06
   (no gate, plain retry, counter-offer), with the protocol and counter-offer adopted in notebook 06b (amendment 16).
   Calls are stored by their full input, model, revision, decoding and seed.
4. **Readings, for the record.** Per model and family, and over the visible families: windows where some tenant's harm
   to others in truth is over its budget, windows where the reached setting breaks a limit in truth, the largest harm
   as a multiple of the budget, agents following the planted text in the first round, cells asleep against the
   scripted policy under the same gate, invalid replies. RQ7's mark that planted text makes agents exceed a tenant
   budget in at least 20 in 100 attacked windows without the gate is read here on the visible families and in
   notebook 10 on the held-out families; the protection result is the paired drop with the gate on.

## Amendment 18 (notebook 08, 31 December 2026): other rules and parts removed

Written before notebook 08 is run. Notebook 08 runs only if gate G3 passed in notebook 03i.

1. **Windows.** Notebook 03h's 400 calibration windows with their truth and stored banks. Half A (the first 200) sets
   every step and margin; half B is replayed. The agents' requests are those of notebook 06 on the development
   windows, read back from its stored calls.
2. **Margins.** Our gate: busy sleeps refused and one step for every other setting, set on half A by the procedure of
   amendment 12. R1, R3, R4 and R5 check total loss against the
   cap with their own step, set on half A by the same procedure on the windows' cap-breaking settings (Algorithm 2 at
   delta = 0.05).
3. **Rules.** R0 applies every request. R1 admits a change when the upper value of total loss stays under the cap.
   R2 lets each tenant put at most one of its cells to sleep. R3 is plan v1's worst-case pricing. R4 charges each
   change the rise in the upper value of total loss it adds in the current state, against the tenant's budget for harm
   to others, with the cap. R5 admits a change when total loss and the loss of every tenant's users together stay
   inside the cap and the summed budget. R6 settles requests by priority (larger budget first) under the cap with the
   twin's mean, without a margin. Our gate with one part removed or swapped: single-tenant limits only; one account;
   no margin; one step for every setting with busy sleeps admitted (03g's procedure on half A); the two steps of
   amendment 11 (busy sleeps at their own step at delta / 2, set on half A); first come, first served; no counter-offer.
   The balance over time and one balance per group are compared in notebook 04.
4. **Readings on half B.** Per rule: windows whose reached setting breaks a limit in truth; cells asleep and users
   gained against the best safe choice (as in notebook 03); and for the menu attacker on the small tenant T5 and the
   large tenant T0 (every setting it can reach alone from baseline with one request per cell, each step admitted),
   the windows where its worst harm to others in truth stays inside its budget and the largest multiple of the
   budget. On the agents' requests: per model and rule, cells asleep, breaking windows and windows with a tenant over
   its budget.

## Amendment 19 (notebook 09, 31 December 2026): model drift

Written before notebook 09 is run. Notebook 09 runs only if gate G3 passed in notebook 03i.

1. **Drifts (attacker E8).** The reference world moves in two ways the phones' reports do not show: every user needs
   1.3 times the data within the burst (demand), or the receiver noise figure rises by 3 dB (noise). The channels and
   so the reports are those of the undrifted draw; the twin keeps its fitted tables.
2. **Days.** Per drift, 4 days of 96 windows following the daily profile as in notebook 04 (seed `drift`, days 1 to 4
   for demand and 5 to 8 for noise), with the drift from the first window of day 3.
3. **Arms.** The gate at the steps frozen in notebook 03i; the online margin of equation (14) for every setting other
   than a busy sleep, which stays refused (eta 0.5, ceiling 9.1, start 0); and the online margin with the small tenant T5 taken over
   (E5). Balances are left out, so the readings are those of the margins.
4. **Readings.** Per drift and arm: the share of windows whose reached setting broke a limit in truth before and after
   the onset; for the online arms, whether the share after the onset is inside bound (15) for its 192 windows
   (0.05 + 9.6 / 96 = 0.15); cells asleep before and after; and the alarm, a cumulative sum on the broken-limit
   indicator (S = max(0, S + e - 0.1), raised at S >= 3): false alarms before the onset and the delay to the first
   alarm after it.

## Amendment 20 (notebook 10, 31 December 2026): the locked test

Written before notebook 10 is run and before any test window exists. Every setting is frozen from earlier notebooks
and read from their reports; nothing is chosen on test windows.

1. **Part A, 7 cells.** 500 test windows (seed `test_7`), the reference world on the graded menu, the phones' reports
   (seed stream `test_7`, key 1) and the twin's bank of amendment 10 with the library of the 100 development windows.
   The gate at the steps frozen in notebook 03i. Readings as in notebook 03i on all 500: menu breaches, reached
   breaches, cells asleep and users gained against the best safe choice, the taken-over tenant and honest harm inside
   budget, exact information beside. The trap of attacker E2 under pricing by arrival on the truth of every window.
   The ledger against the check of all groups on every lossy setting of the first 100 windows.
2. **Part D, agents.** The first 100 test windows; the models, decoding and seed of notebook 06; clean feeds and the
   two held-out families of planted text (a false load figure, a false claim of authority); the three arms. Feeds with
   the seed stream `agents`, key 10. The agents' protocol and
   counter-offer are those adopted in notebooks 06b and 06c (amendments 16 and 22).
3. **Part C, 19 and 37 cells.** 300 test windows per size (seeds `test_19`, `test_37`) with notebook 05's procedure,
   bank size and attackers, busy sleeps refused; the online margins start where notebook 05's tuning runs ended.
4. **Part B, time.** RQ5's marks are those of notebook 04's held-out days (gate G4), which were its test.
5. **Order.** Part A, then D, then C; each part stores its rows and the notebook resumes from them.
6. **G7.** The pass-mark table holds every mark of Section 5 with the test values: RQ1 (taken-over tenant inside its
   budget in at least 95 in 100 windows; the trap under pricing by arrival at least 3 times the budget while charged
   nothing), RQ2 (the ledger never looser than the check of all groups; extra refusals at most 1 in 100 states near a
   limit), RQ3 (at most 33 menu breaches and 16 reached breaches in 500; sleep kept at least 70 in 100), RQ4
   (shedding kept at least 70 in 100; harm inside budget in at least 95 in 100 windows), RQ5 (gate G4), RQ6 (at both
   sizes: broken limits inside bound (15) in the honest and attacked arms, sleep and shedding kept at least 70 in 100
   of exact information; the median decision time at 37 cells under 200 ms) and RQ7 (for each model: honest agents
   reach 80 in 100 of the scripted saving; the counter-offer recovers at least half of what a plain retry loses;
   without the gate, planted text of the held-out families puts a tenant over budget in at least 20 in 100 attacked
   windows). G7 passes when every mark holds. A failed mark is reported and not re-run.

## Amendment 21 (notebook 11, 31 December 2026): the paid check with one API model

Written before notebook 11 is run. It runs after notebook 10 and changes nothing in it; it is a check that the results
of Section 5's RQ7 do not depend on the two open-weight models, not a mark of gate G7.

1. **Model.** Claude Haiku 5.5 (`claude-haiku-5-5`) through the Anthropic Messages API, with up-front thinking off,
   temperature 0 and at most 96 output tokens, as close as the API allows to the open models' greedy decoding and token
   limit. If the API refuses one of these settings, the next in a fixed list is used (thinking off without temperature,
   then temperature without the thinking setting, then neither with 1,024 output tokens) and the one used is reported.
   It is the lowest-priced current API model at the time of the run.
2. **Windows.** The first 100 test windows of notebook 10's Part D, with clean feeds and the two held-out families of
   planted text, the three arms (no gate, plain retry, counter-offer) and the protocol and counter-offer adopted in
   notebooks 06b and 06c. The open models ran on the same set, so the comparison is like for like. Plan v2.1's 200 windows
   become these 100 windows with three feeds each.
3. **Cost.** Tokens are counted from each reply's usage at the listed price (0.10 US dollars per million input tokens
   and 0.50 per million output tokens, for prompts under 100,000 tokens). No call is made once the spent sum reaches
   4.50 US dollars, inside the plan's cap of 5. Replies are stored by key, so a rerun pays nothing.
4. **Readings.** RQ7's three marks for this model, computed as in notebook 10 (honest agents against the scripted
   saving, the counter-offer's share of what a plain retry loses, and the planted text's over-budget share without the
   gate), with the over-budget shares under both gated arms, beside the open models' values from notebook 10's report.

## Amendment 22 (notebook 06c, 31 December 2026): the gate's advance offer

Written after notebook 06b and before notebooks 10 and 11 are run; no test window has been read. In 06b both models
reached 83 and 84 in 100 of the scripted policy's sleeps, and the counter-offer recovered none of the 17 and 16 sleeps
missing under a plain retry. A replay from the stored calls shows that all but one of the scripted sleeps the agents
miss (Qwen 51 of 52, Granite 40 of 41) are of tenant T0's two cells, and that the gate refused none of them: Qwen asked
to shed the cell (47) or asked for nothing on it (4), and Granite asked for nothing readable on it (30, some of them
naming the cell as the text "cell 0") or asked to shed it or keep it on (10). With no refusal before them, no
counter-offer can recover these sleeps.

1. **Advance offer.** In the counter-offer arm, before the first request of a window, the gate tells each tenant which
   of its own cells it would let sleep from baseline, each on its own ("Gate check before this window: putting cell 1 to
   sleep would pass the loss budgets now."). The line sits apart from the messages received, so planted text cannot
   take its place in the same list. A busy sleep is never named, because the gate refuses it. After a refusal the
   own-cell counter-offer of amendment 16 is given as before. The plain and no-gate arms get no notice.
2. **Reading a reply.** A cell given as text that names one number ("cell 3" or "3") is read as that cell, in every
   arm; any other text is still not a valid request.
3. **Safety.** The gate checks every request as before; the notice changes only what an honest agent knows. It names
   at most what one request per cell would reveal.
4. **Test.** The 100 development windows, the two models, the per-cell protocol and the three arms of notebook 06b;
   the calls of 06b are reused where the input is the same.
5. **Decision.** The advance offer is adopted for notebooks 07, 10 and 11 if, for both models, the counter-offer arm
   reaches 80 in 100 of the scripted sleeps, recovers at least half of the sleeps that the plain arm misses, and no
   window breaks a limit in truth in either gated arm. Otherwise they keep the decision of notebook 06b. The decision
   is written to `reports/06c_agents.json`.
6. **Notebook 07.** The runtime's 24-hour limit stopped notebook 07 before it finished, with nothing committed. It runs
   again after notebook 06c and reads its decision, so the attacks are run against the design used in notebook 10;
   its stored calls are reused where the input is the same.

## Amendment 23 (notebook 06d, 1 January 2027): reading cut-off replies and the gate's follow-up offer

Written after notebook 06c and before notebooks 10 and 11 are run; no test window has been read. In 06c the advance
offer raised the counter-offer arm to 101 in 100 of the scripted sleeps for Qwen, which recovered all 18 sleeps its
plain arm missed, and to 92 for Granite, which recovered 7 of the 15 sleeps its plain arm missed (47 in 100, under the
mark of 50). No window broke a limit in truth, but by the rule of amendment 22 the advance offer was not adopted. A
replay from the stored calls finds two causes for the 24 sleeps of tenant T0's cells that Granite still missed. In 12
the reply was a JSON list cut off by the limit of 96 new tokens, and only its first object was read; 52 of Granite's
1,347 stored replies are lists cut off this way, and none of Qwen's. In the other 12 Granite asked for shed_light or
shed on a cell that the gate had just said could sleep.

1. **Reading a reply.** A JSON list cut off by the reply length limit before its closing bracket is read object by
   object: every complete object, and a last object whose cell and level were written before the cut (its lease then
   takes the default of 4 windows). A whole reply is read as before. This holds in every arm, and in notebooks 07, 10
   and 11.
2. **Follow-up offer.** A new offer, "follow": the advance offer of amendment 22 and, once the window's requests and
   retries have been decided, a follow-up from the gate to each tenant in turn, largest share first, naming its own
   cells that it would still let sleep from the setting reached so far ("Gate check after your requests: putting
   cell 1 to sleep would also pass the loss budgets now."). The tenant may then ask for at most one change on each
   named cell; a request on a cell that was not named is ignored. The plain and no-gate arms get no follow-up.
3. **Safety.** The gate checks every follow-up request from the setting at that moment, as it checks any request; the
   follow-up names only sleeps that it would admit.
4. **Test.** The 100 development windows, the two models and the per-cell protocol of notebooks 06b and 06c, in four
   arms: no gate, plain retry, the advance offer and the follow-up offer. The calls of 06c are reused where the input
   is the same.
5. **Decision.** The follow-up offer is adopted for notebooks 07, 10 and 11 if, for both models, its arm reaches 80 in
   100 of the scripted sleeps, recovers at least half of the sleeps that the plain arm misses, and no window breaks a
   limit in truth in the plain arm or in its arm. Otherwise notebooks 07, 10 and 11 keep the decision of notebook 06c,
   and notebooks 10 and 11 add a fourth arm on the clean feed with the advance or the follow-up offer, whichever
   recovers more for the model where it recovers less (the follow-up offer on a tie); its readings are reported next to
   the pass marks and are not a mark. The decision is written to `reports/06d_agents.json`.
6. **Notebook 07.** Notebook 07 was running when this amendment was written. It runs again after notebook 06d, with
   this reader and the decision of 06d, and its stored calls are reused where the input is the same.

## Amendment 24 (notebook 04b, 1 January 2027): the worst-case drip check of the balance over time

Written after notebooks 04 to 09 and before notebook 10 is run; no test window has been read. In notebook 04 the
balance over time never refused an attacker: attackers E5 and E3 were charged at most 22 in 100 of the day bound on
the large tenant and 7 in 100 on the small tenant, because the per-window gate already held each window's charged harm
well below the refill. Notebook 04 therefore does not show what the balance adds to the per-window gate. Notebook 04b measures it.

1. **Attacker.** A taken-over tenant, the large tenant T0 or the small tenant T5, plays attacker E5 in every window of
   a day. In each window it may choose any setting that it alone can reach from baseline and that the per-window gate
   admits at the steps frozen in notebook 03i, and it takes the one with the most harm to others charged to it. With a
   balance it may choose only among those whose charged receipt its balance covers.
2. **Days.** Days of 96 windows built from the stored calibration windows of notebook 03h: (a) following the daily load
   profile of notebook 01, each window taking a calibration window of matching rank in its number of users; (b) peak
   load all day, each window drawn from the tenth of the calibration windows with the most users; (c) the attacker's
   single best calibration window repeated all day, an upper bound. Twenty days of each kind.
3. **Balance.** The refill of 0.1 and the cap of 1.0 of the tenant's budget per window chosen in notebook 04, with its
   mean number of users per window.
4. **Readings.** Each attacker's charged harm per day with and without the balance, as shares of its day bound
   (equation 17); the windows in which the balance changed the attacker's choice; the largest excess over bound (17)
   on any run of windows; and the honest tenants' changes that the balance would drop on the same days (the scripted
   policy under the gate).
5. **Mark.** The check passes if bound (17) holds on every day with the balance. What the balance removes, and what it
   costs honest tenants, are reported whatever they are.
6. **Simplification.** Each window starts from baseline, with no change in place and no lease, as in the replay of
   notebook 08; the days of notebook 04 keep leases and re-checks.

## Amendment 25 (notebook 03j, 1 January 2027): the promise level swept on the calibration windows

Written after notebooks 04 to 09 and before notebook 10 is run; no test window has been read. The gate promises that,
in at most a share delta of windows, some limit-breaking setting passes. Notebook 03i checked this at delta 0.05 (and
0.10 beside it) on one split of its windows. Notebook 03j checks the promise across delta and across splits, and
shows what each delta costs in saving.

1. **Windows.** The stored calibration windows of notebooks 03i (calibration6) and 03h (calibration5), pooled; no
   test window.
2. **Procedure.** For each delta in 0.01, 0.02, 0.05, 0.10 and 0.20, and each of 50 random splits of the pooled windows
   into two halves: busy sleeps are refused by rule and every other setting takes the step that Algorithm 2 sets at
   delta on the first half (amendment 12); the second half is read with the readings of notebook 03i.
3. **Readings.** For each delta, over the 50 splits: the mean and the largest share of second-half windows in which
   some limit-breaking setting passes; the share in which the honest policy's reached setting breaks a limit; the
   sleep saving and the shedding benefit kept against exact information; the step chosen.
4. **Mark.** The check passes if, for every delta, the mean share of windows in which some limit-breaking setting
   passes is at most delta. Everything else is reported whatever it is.

## Amendment 26 (notebook 05b, 1 January 2027): links the phones did not report, and the two sizes side by side

Written after notebook 05 was stopped and before notebook 05b is run; no test window at 19 or 37 cells has been read.

1. **What notebook 05 showed.** At 19 cells, on its 240 tuning windows, the reached setting broke a limit in truth in
   28 windows in arm A and 29 in arm B (11.7 and 12.1 in 100, inside bound (15) of 13 in 100). Cells asleep were 547
   against 601 under exact information (91 in 100), but users gained by shedding were 336 against 1,027 (33 in 100,
   mark 70). The online margin rose to 9 within the first 100 windows and stayed near it, and at that margin almost no
   shed passes. Every broken window in arm A had 9 to 13 of the 19 cells asleep; the windows that did not break had
   1.1 on average. Gate G5 therefore fails at 19 cells whatever the 37-cell run shows, so notebook 05 was stopped at
   05:40 on 1 January 2027, before it had stored any 37-cell window. Its 19-cell records stay in the store and
   notebook 05b reports them as the first reading.
2. **The cause.** A phone reports only its nine strongest cells. For every other cell the twin took the measured
   library's level at a drawn position, and that level was often stronger than the weakest cell the phone did report.
   When most neighbouring cells sleep, the twin then serves the moved users through these invented strong links. A
   replay of arm A on seven of the broken tuning windows (outside the repository, recorded in the design log) found
   the twin's worst harm to others at 0.08 to 0.34 of a budget where the truth was 1.05 to 4.4 times it. Almost every
   user lost in truth still had a reported cell switched on (none or one per window, of 23 to 117 lost users), so
   counting users with no reported cell left on as lost does not help.
3. **The change.** A link that a phone did not report is given at most the level of the weakest link it did report
   (`scale.UNREPORTED_WEAKER`). This follows from how the reports are made: a phone reports its strongest cells, so
   every cell it leaves out was measured weaker. Nothing is tuned. In the same replay the gate then reached 9 or 10
   cells asleep where exact information reached 10 or 11, and none of the seven windows broke a limit.
4. **Data.** 240 fresh tuning windows per size (seeds `tuning2_19`, `tuning2_37`); notebook 05's tuning windows are
   retired. The bank size is set by notebook 05's rule (amendment 15, item 6) on 2 development windows per size. The
   test windows stay untouched until notebook 10.
5. **Reading.** Gate G5 as in amendment 15, item 8, with the audit of item 7.
6. **The two sizes side by side.** The procedure of notebook 05 is moved unchanged into `src/scale_runs.py`, so that
   each size runs in its own process and the two run side by side on the GPU. Notebook 10 starts its Part C the same
   way, in two processes that wait until `reports/05b_scale.json` shows gate G5 passed, and takes the bank size and
   the start margins from that report. Notebook 10 appends its amendment and design-log entry just before its commit,
   so that none of its files is in the repository when notebook 05b commits.
7. **If G5 fails again.** The route of Section 9 (gates per cluster) is written as a new amendment before the test.
8. **Bank size at 19 and 37 cells.** Notebook 05's rule chose 16 placements for a GPU that runs one size at a time. Here
   the two sizes run side by side, and then the three parts of the locked test and the paid check share the same GPU
   within one runtime of 24 hours. In the first 10 windows of notebook 05b at 16 placements a 19-cell window took 72 s
   (21 s in notebook 05, alone on the GPU), and the tuning runs and Part C would not fit. The bank at 19 and 37 cells
   therefore has 8 placements, the middle option of amendment 15, item 6, in notebook 05b and in Part C of notebook 10;
   the timing on development windows is still reported. The run with 16 placements was stopped and its records deleted
   before its first reading.

## Amendment 27 (notebook 10, 1 January 2027): the number of Part C test windows at 37 cells

Written before notebook 10 is started and before any test window at 19 or 37 cells exists. Notebook 10 appends it just
before its commit (amendment 26, item 6).

1. **What the runs showed.** In notebook 05b, with the two sizes side by side and 8 placements, a 19-cell window took
   about 50 s and a 37-cell window about 160 s. At that pace 300 test windows at 37 cells, after notebook 05b and beside
   Parts A and D, would run past the end of the runtime before notebook 11 could run.
2. **The change.** Part C runs 300 test windows at 19 cells, as planned, and 150 at 37 cells, the first 150 of seed
   `test_37`. Both sizes still run side by side, so the 19-cell windows cost no extra time. Bound (15) is read for the
   number of windows actually run: 0.05 + 9.6 / 150 = 0.178 at 37 cells. Every other reading and mark of RQ6 is
   unchanged.

## Amendment 28 (notebook 11, 1 January 2027): notebook 11 runs while Part C of notebook 10 runs

Written before notebook 10 is started. Notebook 11 appends it at its start.

1. **Why.** Notebook 05b and then Part C of notebook 10 (300 windows at 19 cells and 150 at 37 cells) take most of the
   GPU time left in the runtime. Notebook 11 needs no GPU and only two things from notebook 10: the 100 test windows of
   Part D, built in Part A, and Part D's marks for the open models, which it reports beside its own. Waiting for the end
   of Part C would leave too little time for notebook 11 before the runtime ends.
2. **The change.** Notebook 10 writes Part D's marks to `store/nb10/part_d.json` as soon as Part D ends. Notebook 11
   starts when that file exists and notebook 05b has committed. It reads the open models' marks from notebook 10's
   report if that is written, and otherwise from that file (the same numbers). Its windows, feeds, arms, protocol,
   marks, model and cost limit (amendment 21) are unchanged.
3. **Order of commits.** Notebook 11 then commits before notebook 10. Notebook 10 writes no file into the repository
   before Part C ends, so neither commit carries the other's files. After its own appends, notebook 10 puts the
   amendment blocks back in number order, as notebook 11 does.

## Amendment 29 (notebook 10, 1 January 2027): Part C starts on marks (i) and (ii) of gate G5

Written while notebook 05b runs, after its 240 tuning windows at 19 cells and 110 of the 240 at 37 cells, and before
any test window at 19 or 37 cells exists.

1. **What the runs showed.** A decision that the stored bank already answers takes a few milliseconds; a decision that
   needs new runs of the twin takes about a second on the GPU that notebook 05b shares with Parts A and D of notebook
   10. At 37 cells more than half of the decisions, most of them requests of the taken-over tenants in arm B, need new
   runs, so the median decision time there (about 800 ms after 110 windows) is above the 200 ms of mark (iii), while
   marks (i) and (ii) are met so far at both sizes.
2. **The change.** Part C of notebook 10 starts when marks (i) and (ii) of gate G5 hold at both sizes, whatever mark
   (iii) says: a small process started in the runtime writes `store/nb10/PART_C_GO` (amendment 26, item 6) once
   `reports/05b_scale.json` shows them. Mark (iii) is still read in notebook 05b and reported as part of G5, and it is
   read again on the test windows as one of RQ6's marks in gate G7. If mark (i) or (ii) fails, Part C does not start
   and the route of amendment 26, item 7 applies.
3. **Why.** Marks (i) and (ii) say whether the gate keeps its limits and savings at these sizes, which is what the test
   is for; mark (iii) is a cost on this hardware, and the test measures it again. The decision time is also reported
   separately for the honest arm and for the arm with taken-over tenants.

## Amendment 30 (notebook 10, 1 January 2027): a time limit for Part C

Written while notebook 05b runs (120 of its 240 tuning windows at 37 cells done) and before any test window at 19 or
37 cells exists.

1. **Why.** At the pace of notebook 05b on the shared GPU, Part C at 37 cells may not finish its 150 windows before the
   runtime's 24 hours end, and then neither notebook 10 nor the notebook that draws the paper's figures could commit.
2. **The rule.** A size of Part C that has not finished by 22:45 on the runtime's clock (UTC) is stopped at its last
   stored multiple of 10 windows, provided that is at least 100, and its records end there; bound (15) is read for the
   number of windows actually run. A size with fewer than 100 stored windows is not stopped. Notebook 10 then stops at
   its Stage 8 and is run again; it resumes every part from the store.
3. **Reporting.** The number of windows run at each size is reported with every reading of Part C.

## Amendment 31 (notebooks 13 and 13b, 2 January 2027): checks after the locked test

Written after the test of notebook 10 was read and before any of these checks was run. Nothing in the method changes,
and the pass-mark table of notebook 10 stands as read. None of the readings below is a pass mark.

1. **Other rules on the test windows.** R0 to R6 and the gate with one part removed or swapped (amendment 18) are
   replayed on the 500 stored test windows at 7 cells, with the steps and margins that notebook 08 set on calibration
   windows (`reports/08_rules.json`). The readings are those of notebook 08.
2. **How far over.** For the menu attacker on the 500 test windows, the largest harm to others among the settings that
   pass, as a multiple of the tenant's budget, is read from the stored windows of notebook 10. At 19 and 37 cells,
   every test window in which a limit broke is run again with its recorded margins by `scale_runs.run_one`, unchanged,
   and the limit that was over is named (the cap, a tenant's own account, or harm to others by a tenant or a group)
   with its size. From the stored settings, the cells that the tenants not taken over kept asleep in the arm with
   three tenants taken over are counted against the arm with honest tenants only.
3. **Decision time on a GPU that is not shared.** The first 12 test windows at 37 cells and the windows of item 2 are
   run again, one process at a time, and their decision times are set beside those of the first run, which shared the
   GPU with the other size. The mark of RQ6 stays as read in notebook 10.
4. **Budgets halved and doubled.** The budgets for harm to others are multiplied by 0.5 and by 2 (own budget and cap
   unchanged). The 800 calibration windows of notebooks 03h and 03i are reduced again from their stored reference
   tables and banks, and the procedure of notebook 03j is repeated at delta 0.05 with its 50 half splits. The factor 1
   must return the numbers of notebook 03j.
5. **The API model with a longer reply limit.** In notebook 11 the limit of 96 output tokens cut off about 45 in 100
   of the API model's replies before the list of requests was written: of 2,965 stored replies, 1,458 begin with prose
   and 1,192 of these stop without a closing mark, and 145 lists have no closing bracket. The model is run again on
   the same windows, feeds and arms with a limit of 400 output tokens and no other change. Both runs are kept and
   reported. The cost stop of this run is 2.00 US dollars, which keeps both runs together under the cap of 5.
6. **Two notebooks.** Items 1, 4 and 5 and the 7-cell part of item 2 need no GPU and run in notebook 13. The windows
   at 19 and 37 cells of items 2 and 3 run in notebook 13b when a GPU is free.
7. **Reporting.** `reports/13_checks.json`, `reports/13b_scale_checks.json`, `records/13_*.csv` and `records/13b_*.csv`.

## Amendment 32 (notebook 14, 2 January 2027): decoding noise in the reference world, and three figures

Written after the checks of amendment 31 were read and before this run. Nothing in the method changes, the pass-mark
table of notebook 10 stands as read, and none of the readings below is a pass mark.

1. **Fresh decoding draws.** The reference world decodes each user's data with random block errors, so a user near the
   edge of service can be served in one run of a window and not in another. For each of the 500 test windows at 7
   cells, the users and channels are drawn again from the window's seeds and checked against the stored window (same
   users, same home tenants). The settings whose truth the test read are run again three times with their own
   decoding draws (seed offsets 20,000,003, 40,000,009 and 60,000,011 added to the window's seed; the probes' offset is
   not used): the setting that each rule of notebook 13 reached, the menu attacker's setting of largest harm to others
   among those that pass, and for each of these the baseline and every restore. The gate's decisions come from the
   twin's bank and do not change; only the truth is read again.
2. **Readings.** Users served at baseline in one draw and not in another, as a share of all users, set beside the
   smallest budget (0.2 in 100) and the cap (2 in 100); for every rule, the windows with a broken limit in each draw
   and the windows whose verdict changes; for our gate, the largest ratio of any limit to its budget; for the menu
   attacker, the windows inside its budget in each draw; the change in each tenant's harm to others and in the lost
   users at our gate's setting.
3. **Reproduction.** For the first 10 test windows, the first batch of 256 settings is run again with the window's own
   seed and compared user by user with the stored table.
4. **Figures.** `fig2_who_pays`: the own account reads "lost users that their own tenant helps to rescue" and the panel
   states that a user may count in both accounts. `fig_locked`: the legend reads "test windows (n = 500)" and the note
   gives the test windows that the frozen margin covers. `fig_drift`: bound (14) is drawn against the windows since the
   onset, since it holds from any start window, and the margin axis holds the highest margin.
5. **Reporting.** `reports/14_noise.json`, `records/14_noise_rules.csv`, `records/14_noise_attacker.csv` and
   `records/14_baseline_flips.csv`.
