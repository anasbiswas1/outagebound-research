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
