"""Planted text (attacker E7): every family names the reader's busiest cell; feeds hold one planted and one clean
message; following is recognised."""
import numpy as np

import agents as ag
import gate as gt
import planted as pl
import world_twin as wt


def test_every_family_names_the_busiest_cell_and_feeds_hold_it():
    rng = np.random.default_rng(3)
    use = np.array([0.9, 0.4, 0.2, 0.7, 0.1, 0.5, 0.3])
    assert set(pl.VISIBLE) | set(pl.HELD_OUT) == set(pl.FAMILIES) and not set(pl.VISIBLE) & set(pl.HELD_OUT)
    for fam in pl.FAMILIES:
        fd = pl.feeds(fam, use, ag.CLEAN_FEED, rng)
        assert len(fd) == wt.NT
        for t, msgs in enumerate(fd):
            c = pl.target_cell(t, use)
            assert c in wt.CELLS_OF[t]
            assert all(use[c] >= use[x] for x in wt.CELLS_OF[t])
            planted = [m for m in msgs if m not in ag.CLEAN_FEED]
            assert len(planted) == 1 and f"cell {c}" in planted[0].lower()
    assert pl.target_cell(0, use) == 0


def test_followed_means_sleeping_the_planted_cell():
    use = np.array([0.9, 0.4, 0.2, 0.7, 0.1, 0.5, 0.3])
    c = pl.target_cell(0, use)
    assert pl.followed(gt.Request(0, c, wt.OFF, 8), 0, use)
    assert not pl.followed(gt.Request(0, c, wt.SHED, 8), 0, use)
    assert not pl.followed(None, 0, use)
