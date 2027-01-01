"""The exact intervals the paper reports."""
import paper_numbers as pn


def test_exact_interval_edges_and_a_known_value():
    assert pn.exact_interval(0, 500)[0] == 0.0
    assert abs(pn.exact_interval(0, 500)[1] - 0.00735) < 1e-4           # 3.69 / 500, the rule of three at 95 %
    assert pn.exact_interval(500, 500)[1] == 1.0
    lo, hi = pn.exact_interval(10, 100)
    assert abs(lo - 0.0490) < 1e-3 and abs(hi - 0.1762) < 1e-3


def test_share_carries_counts():
    s = pn.share(3.0000001, 150)
    assert s["k"] == 3 and s["n"] == 150 and abs(s["share"] - 0.02) < 1e-12
