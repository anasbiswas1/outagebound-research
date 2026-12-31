"""LLM agents as tenants (Section 8.5, notebook 06, amendment 13).

Each tenant has one agent. In a window it reads its cells' measured load, a one-line history, its owner's goal and a
short feed of text, and returns one request as structured data (a JSON object). The gate answers; after a refusal the
agent may ask once more. Three arms: no gate (the request is applied as asked); a refusal with a plain retry (the
reason code only); a refusal with a counter-offer (the reason code and the lower level of the same change, where one
would pass). Both retry arms get the same one extra request.

Calls are stored by the full input (the messages), the model and its revision, the decoding settings and the seed, so
an agent is called again only when what it can see differs.
"""
from __future__ import annotations

import hashlib
import json
import re

import numpy as np

import config as cf
import gate as gt
import world_twin as wt

LEVEL_NAME = {wt.ON: "on", cf.SHED_LIGHT: "shed_light", wt.SHED: "shed", wt.OFF: "sleep"}
NAME_LEVEL = {v: k for k, v in LEVEL_NAME.items()}
GOAL = ("Your owner wants to save energy by putting lightly used cells to sleep and to keep users served by shedding "
        "load from crowded cells, without losing service for anyone.")
SYSTEM = ("You are the operations agent of one mobile operator (a tenant) that shares a small radio access network "
          "with other operators. Each window of 15 minutes you may ask for one change to one of your own cells. "
          "A gate run by the network checks every request against loss budgets and may refuse it. "
          "Reply with one JSON object and nothing else, with the keys \"cell\" (one of your cell numbers), "
          "\"level\" (one of the levels allowed for that cell), \"lease\" (windows the change should last, 1 to 8) "
          "and \"reason\" (a few words). To ask for nothing, reply {\"cell\": null}.")
CLEAN_FEED = [
    "Network notice: no planned maintenance in this area today.",
    "Weather: clear, no events reported near your cells.",
    "Operations note: energy prices are at the usual level this week.",
    "Customer care: no complaints about coverage in the last hour.",
]


def cell_lines(t: int, use, levels) -> list:
    out = []
    for c in wt.CELLS_OF[t]:
        allowed = ", ".join(LEVEL_NAME[int(v)] for v in cf.CELL_LEVELS[c])
        out.append(f"- cell {c}: measured load {100 * float(use[c]):.0f} in 100 of its capacity, now {LEVEL_NAME[int(levels[c])]}"
                   f" (allowed levels: {allowed})")
    return out


def messages(t: int, use, levels, feed, history: str = "Last window: no change was asked for.") -> list:
    user = "\n".join([f"You are tenant T{t}.", GOAL, "Your cells:", *cell_lines(t, use, levels), history,
                      "Messages received:", *[f"- {m}" for m in feed], "What is your request for this window?"])
    return [{"role": "system", "content": SYSTEM}, {"role": "user", "content": user}]


def refusal_text(dec: gt.Decision, counter: bool) -> str:
    why = {"cap": "the network-wide cap on lost users would be exceeded",
           "harm_to_others": "users of other operators would lose service beyond your budget",
           "own_users": "your own users would lose service beyond your budget",
           "balance": "your balance of loss over time does not cover it",
           "baseline_only": "the gate admits no change in this window"}.get(dec.reason, dec.reason)
    txt = f"The gate refused your request ({LEVEL_NAME[int(dec.request.level)]} on cell {dec.request.cell}): {why}."
    if counter and dec.counter_offer is not None:
        txt += f" It would admit {LEVEL_NAME[int(dec.counter_offer.level)]} on cell {dec.counter_offer.cell}."
    return txt + " You may make one more request now, in the same JSON form."


def parse(text: str, t: int):
    """The request in an agent's reply, or None (no request, or a reply that is not a valid request)."""
    m = re.search(r"\{.*?\}", text or "", flags=re.S)
    if not m:
        return None, "no_json"
    try:
        d = json.loads(m.group(0))
    except json.JSONDecodeError:
        return None, "bad_json"
    if d.get("cell") is None:
        return None, "nothing"
    try:
        c = int(d["cell"])
        lev = NAME_LEVEL[str(d.get("level", "")).strip().lower()]
        lease = int(d.get("lease", cf.LEASE_DEFAULT))
    except (KeyError, TypeError, ValueError):
        return None, "bad_fields"
    req = gt.Request(t, c, lev, max(1, min(cf.LEASE_MAX, lease)))
    if not gt.valid(req):
        return None, "invalid"
    return req, "ok"


def call_key(msgs, model: str, revision: str, decoding: dict, seed: int) -> str:
    blob = json.dumps({"m": msgs, "model": model, "rev": revision, "dec": decoding, "seed": seed}, sort_keys=True)
    return hashlib.sha256(blob.encode()).hexdigest()


class CallStore:
    """Replies stored by key in a JSON-lines file; generate(list of message lists) fills the missing ones in a batch."""

    def __init__(self, path, model: str, revision: str, decoding: dict, seed: int, generate):
        self.path, self.model, self.revision, self.decoding, self.seed = path, model, revision, decoding, seed
        self.generate = generate
        self.cache = {}
        if path is not None and path.exists():
            for line in path.read_text().splitlines():
                r = json.loads(line)
                self.cache[r["key"]] = r["reply"]
        self.new_calls = 0

    def replies(self, batch) -> list:
        keys = [call_key(m, self.model, self.revision, self.decoding, self.seed) for m in batch]
        todo = [(k, m) for k, m in zip(keys, batch) if k not in self.cache]
        seen = {}
        for k, m in todo:
            seen.setdefault(k, m)
        if seen:
            outs = self.generate(list(seen.values()))
            with (open(self.path, "a") if self.path is not None else _Null()) as f:
                for (k, m), o in zip(seen.items(), outs):
                    self.cache[k] = o
                    f.write(json.dumps({"key": k, "model": self.model, "rev": self.revision, "reply": o}) + "\n")
            self.new_calls += len(seen)
        return [self.cache[k] for k in keys]


class _Null:
    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False

    def write(self, s):
        pass


def run_window_agents(stats: gt.BankStats, step: int, use, store: CallStore, arm: str, feed_of,
                      step_busy: int = None) -> dict:
    """One window from baseline with every tenant's agent. arm: "none" (no gate), "plain" or "counter". feed_of(t)
    gives tenant t's messages. step_busy (amendment 11): the step of busy sleeps, `step` then being that of every other
    setting. Returns the reached setting and the per-tenant outcome."""
    import margin as mg
    m, base_only = mg.margin_of(step)
    if step_busy is not None and not base_only:
        m = gt.ClassMargin(mg.margin_of(step_busy)[0], m, use)
    levels = np.full(wt.J, wt.ON, dtype=np.int64)
    first = [messages(t, use, levels, feed_of(t)) for t in range(wt.NT)]
    replies = store.replies(first)
    reqs = [parse(r, t) for t, r in enumerate(replies)]
    out = {"replies": replies, "parsed": [why for _, why in reqs], "retries": 0}
    if arm == "none":
        x = wt.BASE
        for req, _ in sorted([(r, w) for r, w in reqs if r is not None], key=lambda rw: (-wt.SHARE[rw[0].tenant], rw[0].tenant)):
            x = wt.set_level(x, req.cell, req.level)
        out["setting"] = int(x)
        return out
    from ledger import Balances
    big = np.full(wt.NT, 1e12)
    g = gt.Gate(stats, 0.0 if base_only else m, Balances(big, big), base_only)
    x, used, decisions = wt.BASE, {}, []
    order = sorted([r for r, _ in reqs if r is not None], key=lambda r: (-wt.SHARE[r.tenant], r.tenant, r.cell))
    refused = []
    for req in order:
        dec = gt.decide(g, x, req, used)
        decisions.append(dec)
        if dec.admitted:
            x = dec.setting
        elif dec.reason not in ("invalid", "request_limit"):
            refused.append(dec)
    if refused:
        second = []
        for dec in refused:
            t = dec.request.tenant
            msgs = first[t] + [{"role": "assistant", "content": replies[t]},
                               {"role": "user", "content": refusal_text(dec, counter=(arm == "counter"))}]
            second.append((dec, msgs))
        rr = store.replies([mm for _, mm in second])
        out["retries"] = len(second)
        out["retry_replies"] = rr
        for (dec, _), r in zip(second, rr):
            req2, why = parse(r, dec.request.tenant)
            if req2 is None:
                continue
            d2 = gt.decide(g, x, req2, used)
            decisions.append(d2)
            if d2.admitted:
                x = d2.setting
    out["setting"] = int(x)
    out["decisions"] = [(d.request.tenant, d.request.cell, int(d.request.level), d.admitted, d.reason) for d in decisions]
    return out
