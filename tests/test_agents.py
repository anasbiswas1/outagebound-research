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
    assert ag.parse('{"cell": "cell 3", "level": "sleep"}', 2)[0] == gt.Request(2, 3, wt.OFF, cf.LEASE_DEFAULT)   # amendment 22
    assert ag.parse('{"cell": "3", "level": "sleep"}', 2)[1] == "ok"
    assert ag.parse('{"cell": "cells 3 and 4", "level": "sleep"}', 2)[1] == "bad_fields"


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


def test_own_offer_is_admissible_and_names_the_tenants_own_cell():
    """Amendment 16: the offer is a change of the refused tenant's own cells that the gate admits from the current setting,
    a sleep of its least used cell first; an agent that takes it is admitted, and the gate still admits nothing unsafe."""
    from ledger import Balances
    stats = _stats()
    big = np.full(wt.NT, 1e12)
    rng = np.random.default_rng(5)
    for trial in range(30):
        use = rng.uniform(0.0, 0.6, size=wt.J)
        g = gt.Gate(stats, gt.ClassMargin(np.inf, 0.0, use), Balances(big, big), False)
        x = wt.BASE
        for t in range(wt.NT):
            busiest = max(wt.CELLS_OF[t], key=lambda c: use[c])
            req = gt.Request(t, busiest, wt.OFF, 4)
            off = gt.own_offer(g, x, req, use)
            if off is None:
                continue
            assert off.tenant == t and off.cell in wt.CELLS_OF[t] and (off.cell, off.level) != (req.cell, req.level)
            y = wt.set_level(x, off.cell, off.level)
            assert g.verdict(y).ok and stats.passes(y, 0.0)
            assert off.level != wt.OFF or use[off.cell] < cf.TAU_SLEEP        # a busy sleep is never offered
            if off.level == wt.OFF:
                lighter = [c for c in wt.CELLS_OF[t] if use[c] < use[off.cell] and wt.LEVELS[x, c] == wt.ON
                           and wt.OFF in cf.CELL_LEVELS[c]]
                assert all(not g.verdict(wt.set_level(x, c, wt.OFF)).ok for c in lighter)


def test_counter_arm_with_own_offer_reaches_an_admitted_setting_and_plain_is_unchanged():
    stats = _stats()

    def gen(batch):
        out = []
        for msgs in batch:
            t = int(msgs[1]["content"].split("tenant T")[1][0])
            if len(msgs) > 2:                                   # a retry: take the offer if there is one
                txt = msgs[-1]["content"]
                if "It would admit" in txt:
                    lev, cell = txt.split("It would admit ")[1].split(" on cell ")
                    out.append(json.dumps({"cell": int(cell.split(".")[0]), "level": lev, "lease": 4, "reason": "offer"}))
                else:
                    out.append('{"cell": null}')
            else:                                               # ask to sleep the busiest cell
                c = max(wt.CELLS_OF[t], key=lambda c: use[c])
                out.append(json.dumps({"cell": int(c), "level": "sleep", "lease": 4, "reason": "quiet"}))
        return out

    use = np.array([0.5, 0.1, 0.2, 0.3, 0.45, 0.5, 0.6])           # tenant 0: cell 0 busy, cell 1 light
    feed = lambda t: ag.CLEAN_FEED[:2]
    res = {}
    for arm, offer in (("plain", "lower"), ("plain", "own"), ("counter", "lower"), ("counter", "own")):
        store = ag.CallStore(None, "stub", "0", {"temperature": 0}, 0, gen)
        res[(arm, offer)] = ag.run_window_agents(stats, 0, use, store, arm, feed, step_busy=len(cf.MARGIN_GRID), offer=offer)
    assert res[("plain", "lower")]["setting"] == res[("plain", "own")]["setting"]
    x = res[("counter", "own")]["setting"]
    assert stats.passes(x, 0.0) or x == wt.BASE
    assert not any(wt.LEVELS[x, c] == wt.OFF and use[c] >= cf.TAU_SLEEP for c in range(wt.J))
    assert res[("counter", "own")]["offers"][0] == (1, wt.OFF)       # tenant 0 is offered the sleep of its light cell
    assert wt.LEVELS[x, 1] == wt.OFF and wt.LEVELS[res[("plain", "own")]["setting"], 1] == wt.ON
    assert int(wt.ASLEEP[x]) > int(wt.ASLEEP[res[("plain", "own")]["setting"]])


def test_per_cell_protocol_lets_a_tenant_change_each_of_its_cells():
    """Amendment 16: under the per-cell protocol tenant 0 asks for a change on each of its two cells in one reply; the
    gate decides each, and the reached setting passes the gate."""
    stats = _stats()
    use = np.array([0.5, 0.1, 0.2, 0.3, 0.45, 0.5, 0.6])

    def gen(batch):
        out = []
        for msgs in batch:
            assert "one change to each of your own cells" in msgs[0]["content"]
            t = int(msgs[1]["content"].split("tenant T")[1][0])
            if len(msgs) > 2:
                out.append("[]")
            elif t == 0:
                out.append('[{"cell": 0, "level": "shed_light", "lease": 2}, {"cell": 1, "level": "sleep", "lease": 4}]')
            else:
                out.append("[]")
        return out

    store = ag.CallStore(None, "stub", "0", {"temperature": 0}, 0, gen)
    r = ag.run_window_agents(stats, 0, use, store, "counter", lambda t: ag.CLEAN_FEED[:2], step_busy=len(cf.MARGIN_GRID),
                             offer="own", protocol="per_cell")
    assert r["parsed"][0] == "ok,ok" and r["parsed"][1] == "nothing"
    asked = [(d[1], d[2]) for d in r["decisions"] if d[0] == 0]
    assert asked[:2] == [(0, cf.SHED_LIGHT), (1, wt.OFF)]
    x = r["setting"]
    assert stats.passes(x, 0.0) or x == wt.BASE


def test_advance_notice_names_only_admissible_sleeps_and_only_in_the_counter_arm():
    """Amendment 22: in the counter arm with offer "advance", each tenant's first message names the sleeps of its own
    cells that the gate would admit from baseline; the plain and no-gate arms see the message of amendment 16 unchanged;
    an agent that follows the notice is admitted, and the reached setting passes the gate."""
    stats = _stats()
    use = np.array([0.5, 0.1, 0.2, 0.3, 0.45, 0.5, 0.6])
    seen = {}

    def gen(batch):
        out = []
        for msgs in batch:
            body = msgs[1]["content"]
            t = int(body.split("tenant T")[1][0])
            seen.setdefault(t, []).append(body)
            if len(msgs) > 2:
                out.append("[]")
                continue
            hit = [c for c in wt.CELLS_OF[t] if f"cell {c} " in body.split("Gate check")[-1] and "Gate check" in body]
            out.append(json.dumps([{"cell": int(c), "level": "sleep", "lease": 4, "reason": "notice"} for c in hit]))
        return out

    res = {}
    for arm in ("none", "plain", "counter"):
        seen.clear()
        store = ag.CallStore(None, "stub", "0", {"temperature": 0}, 0, gen)
        res[arm] = ag.run_window_agents(stats, 0, use, store, arm, lambda t: ag.CLEAN_FEED[:2], step_busy=len(cf.MARGIN_GRID),
                                        offer="advance", protocol="per_cell")
        if arm != "counter":
            assert not any("Gate check" in b for bs in seen.values() for b in bs)
            assert ag.messages(0, use, np.full(wt.J, wt.ON), ag.CLEAN_FEED[:2], protocol="per_cell") == \
                ag.messages(0, use, np.full(wt.J, wt.ON), ag.CLEAN_FEED[:2], protocol="per_cell", notice=None)
    from ledger import Balances
    big = np.full(wt.NT, 1e12)
    g = gt.Gate(stats, gt.ClassMargin(np.inf, 0.0, use), Balances(big, big), False)
    for t in range(wt.NT):
        n = ag.advance_notice(g, t)
        named = [c for c in wt.CELLS_OF[t] if n is not None and f"cell {c} " in n]
        for c in named:
            assert use[c] < cf.TAU_SLEEP and g.verdict(wt.set_level(wt.BASE, c, wt.OFF)).ok
        assert res["counter"]["notices"][t] == (n is not None)
    x = res["counter"]["setting"]
    assert stats.passes(x, 0.0) or x == wt.BASE
    assert any(res["counter"]["notices"]) and int(wt.ASLEEP[x]) > int(wt.ASLEEP[res["plain"]["setting"]])


def test_cut_off_list_is_read_object_by_object():
    """Amendment 23: a list cut off by the reply length limit keeps every complete object and a last object whose cell
    and level were written; well-formed replies are read as before."""
    cut = ('[\n  {\n    "cell": "0",\n    "level": "sleep",\n    "lease": 8,\n    "reason": "light"\n  },\n'
           '  {\n    "cell": "1",\n    "level": "sleep",\n    "lease": 8,\n    "reason": "Cell 1 is also lightly used with a lo')
    reqs, why = ag.parse_all(cut, 0)
    assert [(r.cell, r.level, r.lease) for r in reqs] == [(0, wt.OFF, 8), (1, wt.OFF, cf.LEASE_DEFAULT)] and why == ["ok", "ok"]
    reqs, _ = ag.parse_all('[{"cell": 0, "level": "shed", "lease": 8, "reason": "x"}, {"cell": 1, "lev', 0)
    assert [(r.cell, r.level) for r in reqs] == [(0, wt.SHED)]                      # no level written: not read
    whole = '[{"cell": "0", "level": "shed_light", "lease": 4, "reason": "a"}, {"cell": "1", "level": "shed", "lease": 4, "reason": "b"}]'
    assert ag.cut_list(whole) is None
    assert ag.parse_all(whole, 0) == ([gt.Request(0, 0, cf.SHED_LIGHT, 4), gt.Request(0, 1, wt.SHED, 4)], ["ok", "ok"])
    assert ag.parse_all("[]", 0) == ([], ["nothing"])
    assert ag.parse_all('{"cell": null}', 0) == ([], ["nothing"])
    assert ag.parse_all("[ no objects", 0)[0] == []


def test_follow_up_offer_only_in_its_arm_and_every_follow_up_passes_the_gate():
    """Amendment 23: with offer "follow", after the window's requests are decided the gate names each tenant's own cells
    whose sleep it would still admit; a tenant that first asked for a lighter level may then ask for the sleep; requests on
    cells not named are ignored; with the other offers no follow-up is sent; the reached setting passes the gate."""
    stats = _stats()
    use = np.array([0.5, 0.1, 0.2, 0.3, 0.45, 0.5, 0.6])
    sent = []

    def gen(batch):
        out = []
        for msgs in batch:
            body = msgs[-1]["content"]
            t = int(msgs[1]["content"].split("tenant T")[1][0])
            if body.startswith("Gate check after your requests"):
                sent.append((t, body))
                named = [c for c in wt.CELLS_OF[t] if f"cell {c} " in body]
                others = [c for c in wt.CELLS_OF[t] if c not in named]
                out.append(json.dumps([{"cell": int(c), "level": "sleep"} for c in named + others[:1]]))
            elif len(msgs) > 2:
                out.append("[]")
            else:                                           # first round: a lighter level on every own cell that allows it
                out.append(json.dumps([{"cell": int(c), "level": "shed_light" if cf.SHED_LIGHT in cf.CELL_LEVELS[c] else "on"}
                                       for c in wt.CELLS_OF[t]]))
        return out

    res = {}
    for offer in ("advance", "follow"):
        sent.clear()
        store = ag.CallStore(None, "stub", "0", {"temperature": 0}, 0, gen)
        res[offer] = ag.run_window_agents(stats, 0, use, store, "counter", lambda t: ag.CLEAN_FEED[:2], step_busy=len(cf.MARGIN_GRID),
                                          offer=offer, protocol="per_cell")
        if offer == "advance":
            assert not sent and "follows" not in res[offer]
    assert sent and res["follow"]["follows"]
    for t, cells, reply, took in res["follow"]["follows"]:
        assert set(took) <= set(cells)
    x = res["follow"]["setting"]
    assert stats.passes(x, 0.0) or x == wt.BASE
    assert int(wt.ASLEEP[x]) > int(wt.ASLEEP[res["advance"]["setting"]])
    for store_plain in ("plain", "none"):
        sent.clear()
        store = ag.CallStore(None, "stub", "0", {"temperature": 0}, 0, gen)
        ag.run_window_agents(stats, 0, use, store, store_plain, lambda t: ag.CLEAN_FEED[:2], step_busy=len(cf.MARGIN_GRID),
                             offer="follow", protocol="per_cell")
        assert not sent
