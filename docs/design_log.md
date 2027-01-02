# Design log

Build notes that do not change the plan. Changes to plan v2.1 are recorded in `amendments.md`.

- Notebook 00 (29 December 2026): repository layout, commit tool, configuration, the core modules, the table of
  actions, tests and amendment 0. CPU, no model calls. The pilot's model was moved unchanged; on its first three
  development windows it gives the pilot's own totals, truth and bank. All counts for one placement come from one
  kernel over bitsets (restores, a union over subsets, home masks, the receipt). The tests carry the toy cases of
  both reviews (plan v1 and version 2), P1 and P6. Stage 6 reruns the three checks of Section 4 in full through these
  modules and compares every reported number with the plan. It also measures, for the first time, the ledger of
  equations (7) and (8) against the direct rule on the 6,926 development states.
- Notebook 01 (30 December 2026): the reference world on the GPU, all 288 settings of a window in one batch on one
  channel draw. Link adaptation runs only for users scheduled in a slot (at most 13 groups x 7 cells per setting),
  which made a burst about six times faster on CPU. The twin's two parameters became adjustable (`world_twin.PARAMS`,
  defaults the pilot's), and notebook 00's tests still give the pilot's numbers. Each window has three seed streams:
  telemetry, reference drop and channels, and the twin's bank.
- Notebook 02 (30 December 2026): CPU. The ledger and the exact search merge user types whose eligible rescue groups
  agree (no answer changes). `src/world_scale.py` gives the 19- and 37-cell layouts on the twin's kernel; a drawn state
  carries the table of the state with every subset of its changes undone, so the 7-cell counting kernel runs on it
  unchanged with tenants renumbered locally. `src/stress.py` holds the boost menu and rising load;
  `src/who_pays.py` the comparisons, pricing by arrival with exact information, the trap search, P3, P5 and the
  margin rule for the ledger. Reference windows are read without the radio library, so the notebook runs on a CPU
  runtime.
- Notebook 03 (30 December 2026): CPU. Each calibration window is reduced once to a record (`src/calibrate.py`):
  per setting the gate's need under two accounts and under one, the truth, and per grid step the setting the honest
  policy reaches and the menu attacker's worst harm. Steps, halves, redraws and kinds of window are then operations on
  these records. `calibrate.run_by_need` repeats Algorithm 1 with the counter-offer for a gate given by its need per
  setting (one account, exact information); a test checks that it reaches the same setting as `gate.run_window`.
- Notebook 03b (30 December 2026): GPU for the probe tables (`world_ref.build_probe_table`, a second independent run
  of the window's burst on the same users and channels), then CPU. `src/probes.py` holds Algorithm 1b, the allowances, the
  route-3 reduction of a window and its readings. `world_ref.simulate` takes the burst length and buffer as optional
  arguments; the default burst is unchanged, which a test checks.
- After notebook 03b (30 December 2026): exploratory matched-control runs outside the repository, on CPU, to find why
  shedding failed. (1) Phone signal reports (top three cells, 1 dB steps, 2 dB error) in the bank: margin 5.0 to 1.75,
  shedding 58 to 54, sleep 83 to 85, reached breaches 0 to 4. (2) Truth against bank mean on 100 matched development
  windows: slopes 1.00 for every line and action kind (counts only). (3) Single sheds the gate refused were safe, with
  true harm to others just under the limit. (4) A light shed level with the counter-offer stepping down: every G3
  reading passed on half B. This led to amendment 5.
- Notebook 03c (30 December 2026): `config.MENU` selects the graded menu (default) or the pilot's; the twin's kernel
  reads level 3 as a light shed (square root of the full shed's attach factor), the reference world gives it half the
  offset in dB, and the boost level of the stress settings moved to code 4.
- Notebook 03d (30 December 2026): CPU. `src/twin_correct.py` fits and applies the slopes; `calibrate.reduce_window`
  takes an optional correction hook, which also scales the one-account comparison. With every slope 1 the reduction is
  unchanged, which a test checks.
- After notebook 03d (30 December 2026): exploratory runs outside the repository, on CPU, on the three development
  windows stored for offline checks. (1) The fitted twin given the reference world's real received powers: loss error
  2.6 in 100 users per setting, the same as its bank from counts; refitting its offset did not help. (2) A logistic
  rule for who is served, on the twin's own per-user quantities: 111 against 118 users per setting. (3) The network's
  scheduling rule with link tables on the reference channels: 1.1 in 100 with expected decoded bits (biased low by
  0.9), 0.55 in 100 with block errors drawn, against 0.43 between two runs of the reference world. (4) The same with
  flat channels: 6 to 9 in 100; with gamma fading of shape 2.47 (the measured spread, little correlation between
  groups): 0.75. (5) A bank of 8 from counts with a measured library: 0.7 to 1.1 in 100, harm 0.4 to 0.5. This led to
  amendment 7.
- Notebook 03e (30 December 2026): GPU. `src/twin_sched.py` holds the link tables (`TableLink`, read from the link
  abstraction once), the channel library and the burst kernel. The kernel picks, per group and cell, the eligible
  user of highest rate over average rate with two scatter operations instead of a mask over cells, ties to the lower
  user index; on the reference channels it serves exactly the users of `world_ref.simulate` given the same tables and
  draws. Each window's bank counts are stored compactly (`twin_sched.compact`), and `calibrate.reduce_window` takes
  them directly.
- Notebook 02b (31 December 2026): CPU. `who_pays.combined_admits` and `summarise_combined` give the group check of
  amendment 8 from each state's ledger verdict and exact overrun; the summary of RQ2 reports it beside the ledger.
- After notebook 03e (31 December 2026): exploratory runs in 03e's runtime, outside the repository. (1) The line that
  sets a window's score is harm to other tenants by one tenant in 87 of 100 development and 320 of 400 calibration
  windows; in the top tenth the bank's mean is near zero and the truth 7 to 28 users (a neighbouring cell tipped over
  capacity). (2) Weighting each bank by its placements' baseline use against the measured use: effective bank size
  stays 13 to 16 of 16, readings unchanged. (3) Spread floor 0.5, 1, 2 and 4 users, and 0.25 to 1 times the square
  root of each line's limit, on the development windows: margin 3.25 down to 1.0, sleep kept 0.67 down to 0.63,
  shedding 0.84 up to 1.00. (4) A bank from phones' reports of all seven cells (1 dB steps, 2 dB error): twin error
  about the same (loss 0.56 against 0.57 in 100), sleep kept 0.77 against 0.67 and shedding 0.75 against 0.84 on the
  development windows. This led to amendment 9.
- Notebook 03f (31 December 2026): GPU for the probe tables, then CPU. `probes.reduce_window` takes the stored counts;
  with the same counts it gives the same reduction as from the bank, which a test checks.
- Notebook 02b result (31 December 2026): RQ2 holds at 7 cells (45,430 states) and at 19 cells (464 states) for the
  group check of amendment 8, with no state admitted that the direct rule refuses and no extra refusal; the ledger
  alone also holds (one extra refusal among 6,845 states near a limit at 7 cells). P2, P5 and P6 hold. The report's
  flag `passed` is false only because the exact search matched enumeration on 45,428 of 45,430 states at 7 cells: in
  the other two the solver stopped 0.2 and 0.7 in 100 short of the largest overrun, both over budget by more than
  1,300 users, so neither decision changed. Group limits change a decision in 21 states of the boost menu.
- After notebook 03f (31 December 2026): exploratory runs in the same runtime, outside the repository. (1) Route 3 with
  one allowance for the three lines set by a window score on the development windows (3.6 users): half B of the
  calibration3 windows gave menu breaches 16, sleep 79, shedding 80, taken-over tenant inside budget 184. (2) Probes
  only where the twin's need lies between half the margin and the margin (allowance 2.3 users): 18, 82, 82, 182; between
  three quarters of the margin and the margin (allowance 0): 15, 74, 79, 185. (3) Banks of 8 against 16 on the
  development windows: the same sleep and shedding kept. (4) The twin on the reference world's own channels, 20
  development windows: loss bias 0.39 in 100 with the tables as built, -0.10 read 0.25 dB better, -0.58 read 0.5 dB
  better. This led to amendment 10.
- Notebook 03g (31 December 2026): run from cells added to notebook 03e's open runtime, without uploading a file.
  `twin_sched.phone_reports`, `report_gains` and `report_bank` give the twin from reports; `TableLink.from_file` takes
  the shift of the link tables. Tests check the reports' error, that each link's level stays within its reported step,
  and the shift.
- Notebook 03g, kernel (31 December 2026): before any bank was built, the bank's 16 placements were moved into one burst
  call (`twin_sched.burst_many`, `report_bank_many`): the same scheduling rule with every step as a dense tensor
  operation, identical to the per-placement burst with block errors of zero, with one stream of decoding draws for the
  whole bank and the gains drawn exactly as in `report_bank`. The paragraph saying so was added to amendment 10 after its
  first launch, which had already written the amendment to the repository, so the committed amendment lacks it; this
  entry records it. A first version chose each cell's user with two
  scatter operations; a GPU profile showed those took about half the time, so after 13 of the 400 banks the run was
  restarted with a masked maximum over the users of each cell. The two versions give identical served users and use,
  checked with block errors on loaded test windows (up to 2,600 users with one in ten unserved), so the 13 banks kept
  their values.
- Notebook 03g result (31 December 2026): G3 fails on usefulness only. Step from half A 21 (margin 5.25); half B: menu
  breaches 5 (mark 15), reached 0, sleep kept 0.66, shed kept 0.61, attacker inside budget 196, honest harm 200; route 2
  fails; 1 of 20 redraws passes (steps 16 to 21; at 17 a redraw gives menu 12, sleep 0.70, shed 0.72, attacker 189).
- After notebook 03g (31 December 2026): exploratory runs in the same runtime, outside the repository. (1) In the
  windows of half A with the highest scores (five at the end of the grid) the limit-breaking setting with the largest
  need puts one cell with high measured use to sleep: every placement gives zero harm to others (mean and spread zero),
  the truth 8 to 43 users of other tenants and 23 to 65 lost users in all. Over single-cell sleeps the twin's mean loss is
  unbiased in every load band, but above about 4,000 users it misses by more than 15 users in 86 cases on the 400
  windows (12 on the development windows), both ways. (2) Steps by load band raise sleep kept to 0.83 but give the busy
  windows a step at or near the end of the grid, which removes shedding (0.06 to 0.57). (3) One step for busy sleeps
  (a cell at or above the scripted policy's sleep threshold put to sleep) and one for every other setting, each at delta
  / 2: on the original halves steps 49 and 9, menu breaches 5, reached 0, sleep kept 0.85, shed kept 0.83, attacker
  inside budget 197, honest harm 200; 13 of 20 redraws pass every mark (sleep kept 0.85 and shed kept 0.89 on average,
  attacker inside budget 187 to 198). These are the 03g windows, already read, so they only chose the design; amendment
  11 reads it on fresh windows. (4) On the development windows the same two steps give, read on the windows that set
  them, steps 24 and 9, menu breaches 2, reached 0, sleep kept 0.85, shed kept 0.91, attacker inside budget 98 of 100.
- Notebook 03h (31 December 2026): before amendment 11 was fixed, the development windows were also read with each
  placement drawing its link levels around the reports with a 1 or 2 dB error (`twin_sched.report_gains`,
  `level_sigma`). With the two steps, read on the windows that set them: no error, steps 24 and 9, sleep kept 0.85,
  shed kept 0.91; 1 dB, steps 24 and 9, sleep 0.85, shed 0.84; 2 dB, steps 14 and 9, sleep 0.82, shed 0.84 (in 40
  random halves of 50 the mean shed kept is 0.93, 0.87 and 0.87). The noise does not read better, so the twin stays
  as it is. The reference windows, reports and banks of seed `calibration5_7` were built in the same runtime just
  before the notebook started, by a script with the notebook's own functions and seeds, and the notebook resumed
  from those files.
- Notebook 03h result (31 December 2026): G3 fails on safety by small margins. Steps from half A: busy 20, other 8.
  Half B: menu breaches 16 (mark 15), reached 0, sleep kept 0.93, shed kept 0.85, attacker inside budget 185 (mark
  190), honest harm 200; 16 of 20 redraws pass. Busy-sleep breaches in 9 windows of half B account for the failures.
- Notebook 03i (31 December 2026): `calibrate.rule_steps` gives the step at the end of the grid to busy sleeps and one
  step at delta to every other setting. The reference windows, reports and banks of seed `calibration6_7` were built in
  the same runtime just before the notebook started, by a script with the notebook's own functions and seeds, and the
  notebook resumed from those files.
- Notebook 06 (31 December 2026): `agents.py` gives each tenant's agent its cells' measured load, the level now, the
  allowed levels, a one-line history, its owner's goal and two clean messages, and reads one JSON request back; a reply
  that is not a valid request counts as no request. A refused agent sees the reason and, in the counter-offer arm, the
  lower level of the same change where it would pass, and asks once more. Calls are cached by a hash of the full input,
  model, revision, decoding and seed, so the three arms share their first round. The gate takes the two steps of
  amendment 11 (`run_window_agents(..., step_busy=...)`). The offline check runs a stub model on two windows.
- Notebook 04 (31 December 2026): `timeline.py` runs the time study of amendment 14. `LazyBank` runs the burst only for
  the settings the gate looks at and their restores; the settings run so far are closed under restores, so the count
  kernel runs on the sub-table of the new rows only; `prefetch` runs, at the start of each window, the families of each
  arm's standing setting and of the setting with all the honest changes it wants, in one call (on two night windows of
  the offline check a window otherwise needed about 20 calls for about 80 settings). `LazyGate` keeps the gate's rules (Algorithms 1 and 3) and adds the
  variant with one balance per group. Tests check the lazy counts against the full bank without block errors, the day's
  load, the setting during a move, the bound (17) on every run of windows in a linear-time check, the online margin's
  update, and the attackers' choice. An arm takes the
  two steps of amendment 11 (`Arm.step_busy`); a test checks that a busy step at the end of the grid admits no busy
  sleep for either attacker.
- Notebook 06 result (31 December 2026): gate G6 passed for both models. In the counter-offer arm Qwen2.5-7B-Instruct
  reached 84 and Granite-3.3-8B-Instruct 87 in 100 of the scripted policy's sleeps, with no window breaking a limit in
  truth in either gated arm; without the gate every window broke a limit. The counter-offer recovered nothing of the
  plain retry's loss: the missing sleeps were changes the agents never asked for (tenant T0 asked for a shed instead).
- Notebook 06b (31 December 2026): amendment 16, one change per cell and a counter-offer from the tenant's own cells,
  checked on the development windows before notebooks 07 and 10.
- Notebook 06c (31 December 2026): `agents.py` adds `advance_notice` and the offer "advance" of `run_window_agents`; the
  notice is computed on the gate of the window from baseline, so it names only sleeps the gate admits. Notebook 06c
  copies the call store of 06b first, so the plain and no-gate arms make no new calls. Notebooks 07, 10 and 11 read
  the decision of 06c when its report exists and that of 06b otherwise.
- Notebook 07 (31 December 2026): `planted.py` holds the five families of planted text of attacker E7, each naming the
  reading tenant's busiest cell, and builds the feeds (one planted and one clean message per agent). Notebook 07 runs
  the visible families through the agents of notebook 06 on 150 calibration windows. The offline check runs a stub
  model that follows any text naming one of its cells.
- Notebook 06d (1 January 2027): `agents.py` adds `cut_list`, which `parse_all` calls when a reply holds a list with no
  closing bracket, and the offer "follow" of `run_window_agents` with `follow_cells` and `follow_text`; the follow-up
  comes after every refusal and its retry have been decided, and each follow-up request is checked from the setting
  reached so far. Notebook 06d copies the call store of 06c first. Notebooks 07, 10 and 11 read the decision of 06d
  when its report exists, then that of 06c, then that of 06b.
- Notebook 08 (31 December 2026): `rules.py` adds R2, R4 to R6 as sequential admission tests on a window's frozen bank,
  the need of our gate with groups of more than one tenant left out, the cap's need, a run of Algorithm 1 for any need
  with a margin per setting (equal to the gate's own run with two steps, unit test), and the settings a tenant can
  reach alone from baseline. The replay reads the steps of notebook 03h from its report and its stored windows.
- Notebook 09 (31 December 2026): `drift.py` runs the reference world with more data per user or a higher noise
  figure, raised only inside the reference world's own runs (unit test), and holds the alarm's cumulative sum. The
  day loop is that of notebook 04 with the drift switched on at the onset.
- Notebook 05 (31 December 2026): `scale.py` runs the gate at 19 and 37 cells (amendment 15). Settings are level
  vectors; `near_groups` lists the changed tenants alone and the pairs and triples with adjacent changes; `counts`
  counts harm to others, the own account and lost users over those groups and equals the 7-cell kernel when every group
  is listed (unit test on random served tables). `world_ref` and `twin_sched` take the larger layouts (the reference
  world's results at 7 cells are unchanged, checked bit for bit), and the bank burst can pick each cell's user by a
  scatter maximum, whose cost does not grow with the number of cells (identical choices to the masked maximum, unit
  test). `LazyServed` keeps who is served under each setting the gate has looked at; at the window's start the gate
  prefetches the settings the honest requests would reach.
- Notebook 04b (1 January 2027): `drip.py` gives the attacker's options in one window, its choice with and without a
  balance, and the honest tenants' side of the same days. Unit tests check bound (17), that a balance changes nothing
  while every debit is under the refill, and that honest changes are dropped only when a balance is short. The
  notebook reads the stored calibration windows of 03h and the balance settings of 04, and uses no GPU.
- Notebook 03j (1 January 2027): the sweep reuses `calibrate.rule_steps` and `calibrate.class_readings` on the stored
  calibration records of 03h and 03i, so it adds no code to `src/` and uses no GPU.
- Notebook 05 stopped (1 January 2027): notebook 05's 19-cell reading failed gate G5 on shedding (amendment 26, item 1),
  so it was stopped during its 37-cell run, before any 37-cell window was stored. It had already written its
  repository files; the commit of notebook 04b (d6d0864) carried them (`src/scale.py`, `src/twin_sched.py`,
  `src/world_ref.py`, `tests/test_scale.py`, `tests/test_twin_sched.py`, amendment 15 and the entry for notebook 05),
  because the commit tool adds every change in the repository.
- Notebook 04b result (1 January 2027): bound (17) held on every day with the balance. On days that follow the load
  profile the balance never changed the attacker's choice (charged harm at most 7 in 100 of the day bound on the large
  tenant). On peak days the large tenant at the per-window limit was charged 1.04 times the day bound on average
  (1.36 at most) without the balance and 0.83 (0.93 at most) with it; with its best window repeated all day, 6.6 times
  without and 0.98 with. The small tenant stayed far inside its bound on every kind of day.
- Notebook 03j result (1 January 2027): the promise held at every level. Over 50 splits of the 800 pooled calibration
  windows the mean share of windows where a limit-breaking setting passed was 0.007, 0.016, 0.033, 0.077 and 0.168 at
  delta 0.01, 0.02, 0.05, 0.10 and 0.20, with sleep saving kept 0.85 to 0.96 and shedding benefit kept 0.87 to 0.96.
- After notebook 05 (1 January 2027): a replay of arm A on tuning windows 0, 13, 27, 64, 82, 140 and 204 of notebook 05
  (broken windows, margins 0 to 9), in a process beside the runtime, outside the repository, compared the twin as built
  with two variants: unreported links capped at the weakest reported level, and users with no reported cell switched
  on counted as lost. Capping removed every broken limit (cells asleep 9, 10, 9, 9, 9, 9 and 9; exact information 10,
  11, 10, 10, 10, 11 and 10; the twin's worst harm ratio 0.06 to 0.67 against a true 0.10 to 0.55); counting such users
  as lost changed nothing, because none or one user per window had no reported cell left on. This led to amendment 26.
- Notebook 05b, first start (1 January 2027): started at 06:06 with 16 placements; after 10 windows at 19 cells (72 s
  each, beside the 37-cell run) it was stopped, its records deleted and its repository files reset, and it was started
  again with 8 placements (amendment 26, item 8). No reading was taken from the stopped run.
- Notebook 05b (1 January 2027): `scale.report_gains` caps each unreported link at the weakest level the phone reported
  (`UNREPORTED_WEAKER`, unit test with a stand-in library); `scale_runs.py` holds notebook 05's window and run
  functions, unchanged, and runs one size per process, resuming from the store.
- Notebook 05b, during its run (1 January 2027): `scale_runs.py` reads a report that is still being written as not
  ready, instead of failing, while it waits for `reports/05b_scale.json` (Part C of notebook 10). The change was made in
  the runtime before notebook 10 started; the two runs of notebook 05b were already running and do not wait for a report.
- Amendment 29 (1 January 2027, during notebook 05b): a process started in the runtime writes `store/nb10/PART_C_GO`
  when `reports/05b_scale.json` shows marks (i) and (ii) of G5 at both sizes; mark (iii), the median decision time at
  37 cells, is read and reported as before.
- Amendment 30 (1 January 2027, during notebook 05b): a process started in the runtime stops a size of Part C that
  has not finished by 22:45 UTC at its last stored multiple of 10 windows (at least 100), writes its done file with
  `scale_runs.py`, and runs notebook 10 again once its first run has ended.
- Notebook 11 (31 December 2026): the paid check calls the API model from the notebook, as notebooks 06, 07 and 10
  call the open models, through the same call store, so `agents.py` is unchanged. A cost ledger on Drive counts every
  reply's tokens and stops before the next call at 4.50 US dollars; the key is read from the runtime's environment, the
  Colab secret or the project's Drive secrets folder, and never written to the repository.
- Notebook 11 (1 January 2027): notebook 11 starts once Part D of notebook 10 has written `store/nb10/part_d.json`
  and notebook 05b has committed (amendment 28), so it runs on the API while Part C of notebook 10 runs on the GPU; it
  commits before notebook 10.
- Notebook 11, first start (1 January 2027): the API library installed at Stage 1 refused the temperature argument
  with a TypeError, which the probe of amendment 21's settings did not catch, and the notebook stopped before any call
  was made; the probe now treats that error like a refusal and tries the next setting. Notebook 11 was started again.
- Notebook 10 (31 December 2026): the locked test runs from the reports of notebooks 03h to 09 (steps, balance sizes,
  bank size at scale, attackers, models), builds the test windows once, and writes the pass-mark table. It adds no
  code to `src/`; its parts reuse the functions of notebooks 03h, 05, 06 and 07.
- Notebook 10 (1 January 2027): Part C runs `scale_runs.py` in two processes that wait for notebook 05b's report (G5
  passed, or a go file written by hand), with 300 test windows at 19 cells and 150 at 37 cells (amendment 27); the
  amendments and design-log entries of notebook 10 are appended just before its commit.
- Notebook 12 (1 January 2027): the paper's figures and numbers, drawn only from the committed reports and records
  (`src/paper_figures.py`, `src/paper_numbers.py`): the explanatory figures, the result figures at 600 dpi or more with
  no overlapping labels, and exact 95 % intervals for every share of windows the paper cites; no experiment is rerun.
- Notebooks 13 and 13b (2 January 2027): `scale_checks.py` (run by notebook 13b) runs recorded windows at 19 and 37 cells again through
  `scale_runs.run_one` and keeps the counts that `scale.truth` returns, so that the limit that was over can be named; a
  rerun is compared with the first run's setting and worst ratio. The replay of the other rules on the test windows
  and the budget sweep reuse `rules.py` and `calibrate.py`; for the sweep the budgets are scaled in place and put
  back. `paper_figures.fig_rules` takes any number of windows, and `fig_agents_test` shows the savings of the gated
  arms only (without the gate the agents put far more cells to sleep than the scripted policy, and limits break).
- Notebook 13, run of 2 January 2027: Stages 1 to 9 ran on a new CPU runtime and wrote the report and records. Stage 10
  then stopped with an import error, because the install of Stage 1 had replaced matplotlib on disk while the kernel
  still held the earlier version (the one in the report's `env`). Stage 1 now drops the loaded matplotlib after the
  install, and Stages 10 and 11 and the commit were run in a new process from the written report and records; no
  reading was computed again.
- Notebook 14 (2 January 2027): `noise_check.py` draws the settings whose truth the test read again with fresh decoding
  draws on the same users and channels. `hybrid_counts` copies the stored table and puts the drawn rows in place, so
  the counts at a setting whose whole family (the setting, the baseline and every restore) was drawn again are those of
  the fresh draw alone; counts at other settings are not read. `paper_figures`: the own-account text of `fig2_who_pays`
  (a user may count in both accounts), the legend and note of `fig_locked`, and bound (14) in `fig_drift` drawn against
  the windows since the onset with the margin axis raised to hold the highest margin.
