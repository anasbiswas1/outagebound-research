"""Layout, configuration, menu and table of actions."""
import re

import numpy as np

import config as cf
import world_twin as wt


def test_layout():
    for d in ("src", "tools", "tests", "reports", "figures", "docs", "notebooks", "records"):
        assert (cf.REPO_DIR / d).is_dir(), d
    assert (cf.REPO_DIR / "tools" / "commit_cell.py").is_file()
    for f in ("plan_v2_1.md", "amendments.md", "design_log.md", "table_of_actions.md"):
        assert (cf.DOCS / f).is_file(), f


def test_no_tokens_in_docs_or_code():
    pat = re.compile(r"(ghp_[A-Za-z0-9]{30,}|github_pat_[A-Za-z0-9_]{40,}|hf_[A-Za-z0-9]{20,}|sk-ant-[A-Za-z0-9_\-]{20,})")
    for f in list(cf.DOCS.glob("*.md")) + list(cf.SRC.glob("*.py")) + list(cf.TESTS.glob("*.py")):
        assert not pat.search(f.read_text()), f.name


def test_seed_namespaces_are_distinct():
    assert len(set(cf.SEEDS.values())) == len(cf.SEEDS)


def test_splits_and_sizes():
    assert cf.SPLITS_7 == {"development": 100, "calibration": 400, "test": 500}
    assert cf.SPLITS_LARGE == {"development": 60, "tuning": 240, "test": 300}
    assert cf.NETWORK_SIZES == {7: 6, 19: 12, 37: 24} and cf.MAX_GROUP_SIZE_LARGE == 3
    assert cf.TIME_DAYS * cf.WINDOWS_PER_DAY == 2880 and cf.HELD_OUT_DAYS * cf.WINDOWS_PER_DAY == cf.ONLINE_WINDOWS


def test_budgets_and_levels():
    assert [b for _, _, b in cf.TENANTS] == [0.010, 0.005, 0.002, 0.002, 0.002, 0.002]
    assert cf.OWN_SHARE == 0.05 and cf.CAP_SHARE == 0.02 and cf.DELTA == 0.05 and cf.DELTA_REPORTED == 0.10
    assert cf.SERVICE_FLOOR_BPS == 30e3 and cf.WINDOW_MINUTES == 15


def test_grid_is_rising_and_starts_at_zero():
    g = cf.MARGIN_GRID
    assert g[0] == 0.0 and all(a < b for a, b in zip(g, g[1:]))


def test_menu_size_and_restores_stay_on_it():
    n = {"pilot": 3 * 3 * 2 ** 5, "graded": 4 * 4 * 2 ** 5}[cf.MENU]       # 288 on the pilot's menu, 512 (amendment 5)
    assert wt.C == n
    assert wt.NG == 63 and wt.RESTORE.shape == (n, 63)
    assert set(np.unique(wt.RESTORE)) <= set(range(wt.C))
    for x in range(wt.C):
        assert wt.RESTORE[x, -1] == wt.BASE                       # restoring every tenant is the baseline
        for gi, g in enumerate(wt.MASKS):
            y = wt.RESTORE[x, gi]
            for c in range(wt.J):
                expect = wt.ON if (int(g) >> wt.OWNER[c] & 1) else wt.LEVELS[x, c]
                assert wt.LEVELS[y, c] == expect


def test_ownership_and_counter_offers():
    assert [wt.CELLS_OF[t] for t in range(wt.NT)] == [(0, 1), (2,), (3,), (4,), (5,), (6,)]
    assert wt.lower_level(0, wt.OFF) == wt.SHED and wt.lower_level(2, wt.OFF) is None
    assert wt.lower_level(0, wt.SHED) == (cf.SHED_LIGHT if cf.MENU == "graded" else None)
    assert wt.lower_level(0, cf.SHED_LIGHT) is None
    assert wt.PRIORITY == [0, 1, 2, 3, 4, 5]


def test_pass_marks_match_section5():
    pm = cf.PASS_MARKS
    assert pm["RQ3"]["menu_breach_windows_max"] == 33 and pm["RQ3"]["reached_breach_windows_max"] == 16
    assert pm["RQ5"]["online_breach_share_max"] == 0.06 and pm["RQ7"]["honest_agent_saving_vs_scripted_min"] == 0.80


def test_table_of_actions_is_published():
    t = (cf.DOCS / "table_of_actions.md").read_text()
    assert "Request limit" in t and "Lease" in t and "288" in t
    assert (cf.REPORTS / "00_menu.csv").is_file() and (cf.REPORTS / "00_restores.csv").is_file()
