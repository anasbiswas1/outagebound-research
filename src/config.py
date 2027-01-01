"""Every path, constant, seed and pass mark of the OutageBound study.

A change to any value in this file is a dated entry in docs/amendments.md, written before the run it affects.
The plan is docs/plan_v2_1.md; section numbers in comments refer to it.
"""
from __future__ import annotations

import os
from pathlib import Path

# ----------------------------------------------------------------------------- names and paths
PROJECT = "OutageBound"
REPO_NAME = "outagebound-research"
DRIVE_ROOT = Path(os.environ.get("OUTAGEBOUND_DRIVE_ROOT", "/content/drive/MyDrive/OUTAGEBOUND_Research"))
REPO_DIR = Path(os.environ.get("OUTAGEBOUND_REPO_ROOT", str(Path(__file__).resolve().parents[1])))
SRC = REPO_DIR / "src"
TESTS = REPO_DIR / "tests"
DOCS = REPO_DIR / "docs"
REPORTS = REPO_DIR / "reports"
FIGURES = REPO_DIR / "figures"
RECORDS = REPO_DIR / "records"
NOTEBOOKS = REPO_DIR / "notebooks"
STORE = DRIVE_ROOT / "store"            # window tables and other large files; never committed
DATASETS = DRIVE_ROOT / "datasets"      # raw public data; never committed

# ----------------------------------------------------------------------------- the 7-cell model (pilot, Section 4.1)
ISD_M = 500.0                    # distance between neighbouring cells, metres
TX_DBM, GAIN_DB, NOISE_DBM = 46.0, 12.0, -92.0
SHADOW_DB = 6.0
INDOOR_SHARE, INDOOR_LOSS_DB = 0.8, 20.0
BANDWIDTH_HZ = 20e6
SERVICE_FLOOR_BPS = 30e3         # a user is served when it gets at least this rate; exactly at the floor counts
SINR_MIN_DB = -7.0               # below this a user is not connected
SPECTRAL_CAP = 5.0               # bit/s/Hz
SHED_BIAS_DB = -3.0              # attach offset of a cell that sheds load
ON, SHED, OFF = 0, 1, 2
SHED_LIGHT = 3                   # light shed: half the attach offset of a full shed (amendment 5)
LEVEL_NAMES = {ON: "on", SHED: "shed load", OFF: "asleep", SHED_LIGHT: "light shed"}
N_CELLS = 7
# Menu (amendment 5): the large tenant's cells may also shed load lightly, so a counter-offer can step down from a full
# shed. OUTAGEBOUND_MENU=pilot restores the pilot's menu of 288 settings, used only to rerun Section 4.
MENU = os.environ.get("OUTAGEBOUND_MENU", "graded")
assert MENU in ("graded", "pilot"), MENU
CELL_LEVELS_PILOT = [(ON, SHED, OFF), (ON, SHED, OFF)] + [(ON, OFF)] * 5
CELL_LEVELS_GRADED = [(ON, SHED_LIGHT, SHED, OFF), (ON, SHED_LIGHT, SHED, OFF)] + [(ON, OFF)] * 5
CELL_LEVELS = CELL_LEVELS_GRADED if MENU == "graded" else CELL_LEVELS_PILOT
# tenant name, its cells, budget for harm to others as a share of all users (b_t, Section 7.3)
TENANTS = [
    ("T0", (0, 1), 0.010),       # large tenant
    ("T1", (2,), 0.005),         # medium tenant
    ("T2", (3,), 0.002),         # small tenants
    ("T3", (4,), 0.002),
    ("T4", (5,), 0.002),
    ("T5", (6,), 0.002),
]
N_TENANTS = len(TENANTS)
OWN_SHARE = 0.05                 # o_t: budget for a tenant's own users, as a share of its own users
CAP_SHARE = 0.02                 # c: global cap on lost users, as a share of all users
LOAD_LO, LOAD_HI = 135.0, 600.0  # mean users per cell, drawn evenly between these
CROWD_SHARE, CROWD_LO, CROWD_HI = 0.30, 3.0, 4.5
TAU_SLEEP, TAU_SHED = 0.35, 0.90  # scripted honest policy: sleep below, shed load above this use of the own cell
INNER_SHARE = 0.5                # telemetry counts users per cell split into the inner and outer half of the area

# ----------------------------------------------------------------------------- the reference world (Section 8.1, notebook 01)
REF = {
    "fc": 3.5e9,             # carrier, Hz
    "scs": 30e3,             # subcarrier spacing, Hz
    "n_prb": 51,             # 20 MHz at 30 kHz
    "rbg_prb": 4,            # resource blocks per scheduling group (13 groups)
    "data_symbols": 12,      # data symbols per slot after control and reference signals
    "slots": 80,             # simulated burst per window
    "slot_s": 0.5e-3,        # slot length, s
    "tx_dbm": 46.0,
    "bs_gain_db": 12.0,      # antenna gain of the omnidirectional cells
    "nf_db": 9.0,            # user receiver noise figure
    "bs_height": 25.0,
    "ut_height": 1.5,
    "o2i": "low",            # TR 38.901 low-loss building model
    "indoor_share": 0.8,
    "cio_shed_db": -3.0,     # a cell that sheds load is this much less attractive
    "bler_target": 0.1,
    "pf_beta": 0.98,         # proportional fairness averaging
    "mcs_table": 1,
    "se_cutoff": 0.05,       # bits per resource element below which a group is not schedulable for the user
    "chunk": 512,            # users per channel call
}

# ----------------------------------------------------------------------------- requests, leases, windows (Sections 7.6, 8.2)
WINDOW_MINUTES = 15
REQUESTS_PER_CELL = 1            # one request per cell per window ...
EXTRA_AFTER_REFUSAL = 1          # ... and one more after a refusal
LEASE_MAX = 8                    # windows (two hours)
LEASE_DEFAULT = 4                # windows (one hour)
TIME_DAYS, WINDOWS_PER_DAY = 30, 96
SIZING_DAYS, HELD_OUT_DAYS = 10, 20

# ----------------------------------------------------------------------------- the gate (Section 7.5)
K_BANK = 16                      # placements in a window's bank
EPS_FLOOR = 0.5                  # floor added to the spread, users
MARGIN_GRID = tuple(round(0.25 * j, 2) for j in range(49))   # m_0 = 0 < m_1 < ... < m_J = 12; step J + 1 = baseline only
DELTA = 0.05                     # promise level
DELTA_REPORTED = 0.10            # reported beside it
ONLINE_ETA = 0.5                 # online margin step (14)
ONLINE_CEILING = 9.1             # M: baseline only whenever m >= M
ONLINE_WINDOWS = 1920            # held-out windows of the time study: 20 days of 96
SPLITS_SCALE = {"development": 60, "tuning": 240}   # windows at 19 and 37 cells (Section 8.2)
SCALE_ATTACKERS = 3              # tenants taken over at 19 and 37 cells
SCALE_K_OPTIONS = (16, 8, 4)     # bank sizes at scale, the largest that fits SCALE_HOURS_MAX (amendment 15)
SCALE_HOURS_MAX = 7.0            # projected hours for the tuning runs at both sizes
SCALE_AUDIT_WINDOWS = {19: 20, 37: 10}   # development windows of the audit of tenants left out as distant
TOL = 1e-9

# ----------------------------------------------------------------------------- the balance over time (Section 7.6)
# r_t = BALANCE_REFILL * b_t * N_REF users per window; B_max_t = BALANCE_CAP * b_t * N_REF users.
# N_REF is the mean number of users per window on the development windows (notebook 01). Both factors are sized in
# notebook 04 on the 10 sizing days; the values here are placeholders used by unit tests only.
BALANCE_REFILL = 0.25
BALANCE_CAP = 2.0

# ----------------------------------------------------------------------------- sizes and splits (Section 8.2)
NETWORK_SIZES = {7: 6, 19: 12, 37: 24}         # cells: tenants
MAX_GROUP_SIZE_LARGE = 3                        # rescue groups at 19 and 37 cells
NEARBY_RINGS = 2                                # tenants with a change within this many rings of the user's cell
SPLITS_7 = {"development": 100, "calibration": 400, "test": 500}
SPLITS_LARGE = {"development": 60, "tuning": 240, "test": 300}
AGENT_MODELS_BILLIONS = (7, 8)                  # two open-weight models, chosen in notebook 06
PAID_CHECK_CAP_USD = 5.0                        # notebook 11, run only when asked

# ----------------------------------------------------------------------------- seeds (one namespace each)
SEEDS = {
    "pilot_development": 11,        # the pilot's 60 development windows (Section 4.2, 4.4)
    "pilot_diagnostic": 7001,       # the 300 diagnostic windows (Section 4.3, 4.4)
    "random_cases": 5,              # Section 4.2, harder random cases
    "random_single": 6,             # Section 4.2, one rescue group per user
    "random_review": 7,             # Section 4.4, cases with accounts by rescue group
    "development_7": 2026123001,
    "calibration_7": 2026123002,
    "test_7": 2026123003,           # used in notebook 10 only
    "matched_7": 2026123004,        # matched control: twin windows whose truth and bank share the pilot's parameters
    "calibration2_7": 2026123006,   # fresh calibration windows for the graded menu (amendment 5)
    "calibration3_7": 2026123007,   # fresh calibration windows for the scheduler-aware twin (amendment 7)
    "calibration4_7": 2026123008,   # fresh calibration windows for the twin from phones' reports (amendment 10)
    "reports_7": 2026123009,        # measurement errors of the phones' reports (amendment 10)
    "calibration5_7": 2026123010,   # fresh calibration windows for one step per kind of setting (amendment 11)
    "reports5_7": 2026123005,       # the phones' reports of those windows
    "calibration6_7": 2026123014,   # fresh calibration windows with busy sleeps refused by rule (amendment 12)
    "reports6_7": 2026123015,       # the phones' reports of those windows
    "development_19": 2026123011,
    "tuning_19": 2026123012,
    "test_19": 2026123013,
    "tuning2_19": 2026123016,       # fresh tuning windows for the twin with unreported links capped (amendment 26)
    "development_37": 2026123021,
    "tuning_37": 2026123022,
    "test_37": 2026123023,
    "tuning2_37": 2026123024,       # fresh tuning windows for the twin with unreported links capped (amendment 26)
    "time_sizing": 2026123031,
    "time_held_out": 2026123032,
    "time_held_out2": 2026123033,   # new held-out days if G4 must be tried again (amendment 14)
    "attackers": 2026123041,
    "agents": 2026123042,
    "split_redraw": 2026123043,
    "drift": 2026123044,
}

# ----------------------------------------------------------------------------- pass marks (Section 5), fixed before data
PASS_MARKS = {
    "RQ1": {"harm_inside_budget_windows_min": 0.95, "trap_multiple_of_budget_min": 3.0},
    "RQ2": {"ledger_looser_max": 0, "ledger_extra_refusals_near_limit_max": 0.01},
    "RQ3": {"menu_breach_windows_max": 33, "reached_breach_windows_max": 16, "test_windows": 500,
            "sleep_saving_kept_min": 0.70},
    "RQ4": {"shedding_benefit_kept_min": 0.70, "harm_inside_budget_windows_min": 0.95},
    "RQ5": {"charged_inside_bound_days": "all", "true_inside_bound_days_min": 19, "held_out_days": 20,
            "honest_evicted_windows_max": 0.02, "online_breach_share_max": 0.06},
    "RQ6": {"sleep_saving_kept_min": 0.70, "shedding_benefit_kept_min": 0.70, "median_decision_ms_37_max": 200.0},
    "RQ7": {"honest_agent_saving_vs_scripted_min": 0.80, "counter_offer_recovery_min": 0.5,
            "no_gate_budget_exceeded_attacked_windows_min": 0.20},
    "G1": {"tables_in_one_colab_session": True},
    "G6": {"honest_agent_saving_vs_scripted_min": 0.80},
    "stop_rule": "if G3 fails after its three routes, the work stops",
}
