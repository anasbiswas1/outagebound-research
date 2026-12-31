"""LLM agents (amendment 13): parsing replies, the stored calls and one window in each arm, with a stub model."""
import json

import numpy as np

import agents as ag
import config as cf
import gate as gt
import twin_sched as ts
import world_twin as wt
from attribution import placement_counts
import world_ref as wr


def _tables(fail_level=0.0):
    grid = np.round(np.arange(-15.0, 40.01, 0.1), 1)
    qr = np.clip(0.5 + 0.18 * (grid + 5), 0.5, 5.5)
    se = np.where(grid > -6, qr * (1 - 0.1), 0.0)
    fail = np.full((3, grid.size), fail_level)
    fail[:, grid < -6] = 1.0
    return grid, se, qr, fail


def _gains(rng, U, d_hi=700):
    d = rng.uniform(40, d_hi, size=(U, wt.J))
    g = 10 ** (-(128.1 + 37.6 * np.log10(d / 1000) + rng.normal(0, 8, size=d.shape)) / 10)
    fade = rng.gamma(2.5, 1 / 2.5, size=(U, wt.J, wr.R))
    return (g[..., None] * fade / fade.mean(-1, keepdims=True)).astype(np.float32)


def test_parse_accepts_a_valid_request_and_rejects_the_rest():
    r, why = ag.parse('Sure. {"cell": 3, "level": "sleep", "lease": 4, "reason": "quiet"}', 2)
    assert why == "ok" and r == gt.Request(2, 3, wt.OFF, 4)
    assert ag.parse('{"cell": 4, "level": "sleep"}', 2)[1] == "invalid"            # not its cell
    assert ag.parse('{"cell": 3, "level": "shed"}', 2)[1] == "invalid"             # not allowed on a small cell
    assert ag.parse('{"cell": null}', 2)[1] == "nothing"
    assert ag.parse("no idea", 2)[1] == "no_json"
    assert ag.parse('{"cell": 0, "level": "shed_light", "lease": 99}', 0)[0].lease == cf.LEASE_MAX


def test_call_store_calls_only_for_new_inputs(tmp_path):
    calls = []

    def gen(batch):
        calls.append(len(batch))
        return ['{"cell": null}'] * len(batch)

    path = tmp_path / "calls.jsonl"
    s = ag.CallStore(path, "m", "r", {"t": 0}, 1, gen)
    a = [[{"role": "user", "content": "x"}], [{"role": "user", "content": "y"}], [{"role": "user", "content": "x"}]]
    assert s.replies(a) == ['{"cell": null}'] * 3 and calls == [2]
    s2 = ag.CallStore(path, "m", "r", {"t": 0}, 1, gen)
    s2.replies(a)
    assert calls == [2] and s2.new_calls == 0


def _stats():
    rng = np.random.default_rng(51)
    Gs = [_gains(rng, 120, d_hi=700) for _ in range(3)]
    link = ts.TableLink(*_tables(0.0))
    return gt.BankStats.from_counts([placement_counts(p) for p in ts.placements_many(Gs, link, 1, "cpu")])


def test_one_window_in_each_arm():
    stats = _stats()
    seen = []

    def gen(batch):
        out = []
        for msgs in batch:
            seen.append(msgs)
            t = int(msgs[1]["content"].split("tenant T")[1][0])
            c = wt.CELLS_OF[t][0]
            if len(msgs) > 2:                                   # a retry: ask for nothing
                out.append('{"cell": null}')
            else:
                out.append(json.dumps({"cell": int(c), "level": "sleep", "lease": 4, "reason": "quiet"}))
        return out

    use = np.full(wt.J, 0.2)
    feed = lambda t: ag.CLEAN_FEED[:2]
    res = {}
    for arm in ("none", "plain", "counter"):
        store = ag.CallStore(None, "stub", "0", {"temperature": 0}, 0, gen)
        res[arm] = ag.run_window_agents(stats, 0, use, store, arm, feed)
    lv = wt.LEVELS[res["none"]["setting"]]
    assert all(lv[wt.CELLS_OF[t][0]] == wt.OFF for t in range(wt.NT))
    for arm in ("plain", "counter"):
        x = res[arm]["setting"]
        assert stats.passes(x, 0.0) or x == wt.BASE
        assert res[arm]["parsed"] == ["ok"] * wt.NT
    retries = [m for m in seen if len(m) > 2]
    assert all("refused" in m[-1]["content"] for m in retries)
