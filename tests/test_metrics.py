"""Intervals and pass-mark counts of Sections 4 and 5, and the review's workload arithmetic."""
from math import comb

import config as cf
from metrics import exact_interval, kept_share, largest_k_not_contradicting, largest_k_upper_within, upper_one_sided


def test_pilot_intervals():
    lo, hi = exact_interval(3, 300)
    assert round(100 * lo, 2) == 0.21 and round(100 * hi, 2) == 2.89
    lo, hi = exact_interval(14, 300)
    assert round(100 * lo, 2) == 2.57 and round(100 * hi, 2) == 7.71


def test_pass_mark_counts():
    assert largest_k_not_contradicting(500) == cf.PASS_MARKS["RQ3"]["menu_breach_windows_max"] == 33
    assert largest_k_upper_within(500) == cf.PASS_MARKS["RQ3"]["reached_breach_windows_max"] == 16
    assert largest_k_not_contradicting(300) == 21 and largest_k_upper_within(300) == 8
    assert round(100 * upper_one_sided(25, 500), 2) == 6.91
    assert upper_one_sided(38, 1000) <= 0.05 < upper_one_sided(39, 1000)


def test_group_counts_at_24_tenants():
    ng = sum(comb(24, j) for j in (1, 2, 3))
    assert ng == 2324 and 16 * (ng + 1) == 37200


def test_kept_share_leaves_out_zero_windows():
    share, left_out = kept_share([3, 0, 2], [4, 0, 2])
    assert abs(share - 5 / 6) < 1e-12 and left_out == 1
