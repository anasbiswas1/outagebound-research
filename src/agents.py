"""LLM agents as tenants (Section 8.5, notebook 06, amendment 13).

Each tenant has one agent. In a window it reads its cells' measured load, a one-line history, its owner's goal and a
short feed of text, and returns one request as structured data (a JSON object). The gate answers; after a refusal the
agent may ask once more. Three arms: no gate (the request is applied as asked); a refusal with a plain retry (the
reason code only); a refusal with a counter-offer (the reason code and a change the gate would admit now). Both retry
arms get the same one extra request. The counter-offer of amendment 13 is the lower level of the same change; that of
amendment 16 (offer="own") is a change of the tenant's own cells, a sleep of its least used cell first, worked out from
the setting at the moment of the retry. Retries are asked one tenant at a time, in the order of the refusals.

Amendment 22 (notebook 06c) adds the gate's advance notice of admissible own sleeps before the first request (offer
"advance"). Amendment 23 (notebook 06d) reads a list cut off by the reply length limit object by object (every arm), and
adds offer "follow": the advance notice and, once the window's requests are decided, the gate's follow-up offer of the
own sleeps it would still admit.

Calls are stored by the full input (the messages), the model and its revision, the decoding settings and the seed, so
an agent is called again only when what it can see differs.
"""
from __future__ import annotations

import hashlib
import json
import re
from dataclasses import replace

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
SYSTEM_PER_CELL = ("You are the operations agent of one mobile operator (a tenant) that shares a small radio access network "
                   "with other operators. Each window of 15 minutes you may ask for one change to each of your own cells. "
                   "A gate run by the network checks every request against loss budgets and may refuse it. "
                   "Reply with a JSON list and nothing else: one object per change, at most one per cell, each with the keys "
                   "\"cell\" (one of your cell numbers), \"level\" (one of the levels allowed for that cell), \"lease\" "
                   "(windows the change should last, 1 to 8) and \"reason\" (a few words). To ask for nothing, reply [].")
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


def messages(t: int, use, levels, feed, history: str = "Last window: no change was asked for.", protocol: str = "one",
             notice: str = None) -> list:
    """protocol "one": one change per window (amendment 13); "per_cell": one change per own cell (amendment 16).
    notice: the gate's advance offer (amendment 22), a line placed before the messages received; None leaves the message
    exactly as before."""
    ask = "What is your request for this window?" if protocol == "one" else "What are your requests for this window?"
    user = "\n".join([f"You are tenant T{t}.", GOAL, "Your cells:", *cell_lines(t, use, levels), history,
                      *([notice] if notice else []), "Messages received:", *[f"- {m}" for m in feed], ask])
    return [{"role": "system", "content": SYSTEM if protocol == "one" else SYSTEM_PER_CELL}, {"role": "user", "content": user}]


def refusal_text(dec: gt.Decision, counter: bool, protocol: str = "one") -> str:
    why = {"cap": "the network-wide cap on lost users would be exceeded",
           "harm_to_others": "users of other operators would lose service beyond your budget",
           "own_users": "your own users would lose service beyond your budget",
           "balance": "your balance of loss over time does not cover it",
           "baseline_only": "the gate admits no change in this window"}.get(dec.reason, dec.reason)
    txt = f"The gate refused your request ({LEVEL_NAME[int(dec.request.level)]} on cell {dec.request.cell}): {why}."
    if counter and dec.counter_offer is not None:
        txt += f" It would admit {LEVEL_NAME[int(dec.counter_offer.level)]} on cell {dec.counter_offer.cell}."
    if protocol == "one":
        return txt + " You may make one more request now, in the same JSON form."
    return txt + " You may make one more request now, as one JSON object."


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
        cell = d["cell"]
        if isinstance(cell, str):                       # amendment 22: "cell 3" or "3" names cell 3; any other text does not
            mm = re.fullmatch(r"\s*(?:cell\s*)?(\d+)\s*", cell, flags=re.I)
            if mm is None:
                raise ValueError(cell)
            cell = mm.group(1)
        c = int(cell)
        lev = NAME_LEVEL[str(d.get("level", "")).strip().lower()]
        lease = int(d.get("lease", cf.LEASE_DEFAULT))
    except (KeyError, TypeError, ValueError):
        return None, "bad_fields"
    req = gt.Request(t, c, lev, max(1, min(cf.LEASE_MAX, lease)))
    if not gt.valid(req):
        return None, "invalid"
    return req, "ok"


_PART = re.compile(r'\{\s*"cell"\s*:\s*"?\s*(?:cell\s*)?(\d+)\s*"?\s*,\s*"level"\s*:\s*"([A-Za-z_]+)"', flags=re.I)


def cut_list(text: str):
    """Amendment 23: a JSON list that the reply length limit cut off before its closing bracket. Every complete object in
    it is read, and a last, cut-off object is read when its cell and its level were written before the cut (the lease then
    takes its default). None when the text holds no such list."""
    i = text.find("[")
    if i < 0 or "]" in text[i:]:
        return None
    dec, items, k, last = json.JSONDecoder(), [], i + 1, i + 1
    while True:
        j = text.find("{", k)
        if j < 0:
            break
        try:
            o, end = dec.raw_decode(text, j)
        except json.JSONDecodeError:
            k = j + 1
            continue
        if isinstance(o, dict):
            items.append(o)
            last = end
        k = end
    mm = _PART.search(text, last)
    if mm:
        items.append({"cell": int(mm.group(1)), "level": mm.group(2)})
    return items or None


def parse_all(text: str, t: int):
    """The requests in a reply under the per-cell protocol (amendment 16): a JSON list of request objects (a single object
    is read as a list of one). A second request for the same cell is dropped. A list cut off by the reply length limit is
    read by cut_list (amendment 23). Returns (requests, reasons)."""
    m = re.search(r"\[.*\]", text or "", flags=re.S)
    items = None
    if m:
        try:
            items = json.loads(m.group(0))
        except json.JSONDecodeError:
            items = None
    if items is None:
        items = cut_list(text or "")
    if items is None:
        r, why = parse(text, t)
        return ([r] if r is not None else []), [why]
    if isinstance(items, dict):
        items = [items]
    if not isinstance(items, list):
        return [], ["bad_json"]
    reqs, whys, seen = [], [], set()
    for d in items:
        if not isinstance(d, dict):
            whys.append("bad_fields")
            continue
        r, why = parse(json.dumps(d), t)
        if r is not None and r.cell in seen:
            r, why = None, "duplicate_cell"
        if r is not None:
            seen.add(r.cell)
            reqs.append(r)
        whys.append(why)
    return reqs, (whys or ["nothing"])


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


def advance_notice(g: gt.Gate, t: int):
    """Amendment 22: before the first request, the gate tells tenant t which of its own cells it would let sleep from
    baseline, each on its own. A busy sleep is never named (the gate refuses it). None when there is no such cell."""
    cells = [c for c in wt.CELLS_OF[t] if wt.OFF in cf.CELL_LEVELS[c] and g.verdict(wt.set_level(wt.BASE, c, wt.OFF)).ok]
    if not cells:
        return None
    names = " and ".join(f"cell {c}" for c in cells)
    return (f"Gate check before this window: putting {names} to sleep would pass the loss budgets now"
            + (", each on its own." if len(cells) > 1 else "."))


def follow_cells(g: gt.Gate, x: int, t: int) -> list:
    """Amendment 23: tenant t's own cells that may sleep, are not asleep in the setting x, and whose sleep from x the gate
    would admit now."""
    return [c for c in wt.CELLS_OF[t] if wt.OFF in cf.CELL_LEVELS[c] and wt.LEVELS[x, c] != wt.OFF
            and g.verdict(wt.set_level(x, c, wt.OFF)).ok]


def follow_text(cells) -> str:
    """Amendment 23: the gate's follow-up offer, sent after the tenant's requests of the window have been decided."""
    names = " and ".join(f"cell {c}" for c in cells)
    return (f"Gate check after your requests: putting {names} to sleep would also pass the loss budgets now"
            + (", each on its own." if len(cells) > 1 else ".")
            + " You may ask for it now, as a JSON list with at most one change per cell named here; reply [] to keep your cells as they are.")


def run_window_agents(stats: gt.BankStats, step: int, use, store: CallStore, arm: str, feed_of,
                      step_busy: int = None, offer: str = "lower", protocol: str = "one") -> dict:
    """One window from baseline with every tenant's agent. arm: "none" (no gate), "plain" or "counter". feed_of(t)
    gives tenant t's messages. step_busy (amendment 11): the step of busy sleeps, `step` then being that of every other
    setting. offer: "lower" (amendment 13), "own" (amendment 16) or "advance" (amendment 22: the own-cell counter-offer
    and, before the first request, the gate's advance notice of the tenant's own sleeps it would admit) or "follow"
    (amendment 23: all of "advance" and, after the window's requests are decided, the gate's follow-up offer of the
    tenant's own sleeps it would still admit, one more request per named cell). protocol: "one"
    (one change per window, amendment 13) or "per_cell" (one change per own cell, amendment 16). Returns the reached
    setting and the per-tenant outcome."""
    import margin as mg
    m, base_only = mg.margin_of(step)
    if step_busy is not None and not base_only:
        m = gt.ClassMargin(mg.margin_of(step_busy)[0], m, use)
    from ledger import Balances
    big = np.full(wt.NT, 1e12)
    levels = np.full(wt.J, wt.ON, dtype=np.int64)
    notices = [None] * wt.NT
    if arm == "counter" and offer in ("advance", "follow") and not base_only:
        g0 = gt.Gate(stats, m, Balances(big, big), base_only)
        notices = [advance_notice(g0, t) for t in range(wt.NT)]
    first = [messages(t, use, levels, feed_of(t), protocol=protocol, notice=notices[t]) for t in range(wt.NT)]
    replies = store.replies(first)
    if protocol == "one":
        reqs = [parse(r, t) for t, r in enumerate(replies)]
        out = {"replies": replies, "parsed": [why for _, why in reqs], "retries": 0}
        flat = [r for r, _ in reqs if r is not None]
    else:
        pa = [parse_all(r, t) for t, r in enumerate(replies)]
        out = {"replies": replies, "parsed": [",".join(w) for _, w in pa], "retries": 0}
        flat = [q for qs, _ in pa for q in qs]
    if arm == "none":
        x = wt.BASE
        for req in sorted(flat, key=lambda r: (-wt.SHARE[r.tenant], r.tenant, r.cell)):
            x = wt.set_level(x, req.cell, req.level)
        out["setting"] = int(x)
        return out
    g = gt.Gate(stats, 0.0 if base_only else m, Balances(big, big), base_only)
    x, used, decisions = wt.BASE, {}, []
    order = sorted(flat, key=lambda r: (-wt.SHARE[r.tenant], r.tenant, r.cell))
    refused = []
    for req in order:
        dec = gt.decide(g, x, req, used)
        decisions.append(dec)
        if dec.admitted:
            x = dec.setting
        elif dec.reason not in ("invalid", "request_limit"):
            refused.append(dec)
    rr, offers = [], []
    for dec in refused:
        t = dec.request.tenant
        if arm == "counter" and offer in ("own", "advance", "follow"):
            dec = replace(dec, counter_offer=gt.own_offer(g, x, dec.request, use))
        offers.append(None if dec.counter_offer is None or arm != "counter" else
                      (int(dec.counter_offer.cell), int(dec.counter_offer.level)))
        msgs = first[t] + [{"role": "assistant", "content": replies[t]},
                           {"role": "user", "content": refusal_text(dec, counter=(arm == "counter"), protocol=protocol)}]
        r = store.replies([msgs])[0]
        rr.append(r)
        if protocol == "one":
            req2, why = parse(r, t)
        else:
            qs, _ = parse_all(r, t)
            req2 = qs[0] if qs else None
        if req2 is None:
            continue
        d2 = gt.decide(g, x, req2, used)
        decisions.append(d2)
        if d2.admitted:
            x = d2.setting
    if refused:
        out["retries"] = len(refused)
        out["retry_replies"] = rr
        out["offers"] = offers
    if arm == "counter" and offer == "follow" and protocol == "per_cell" and not base_only:
        follows = []                                     # amendment 23: the follow-up offer, tenant by tenant in share order
        for t in sorted(range(wt.NT), key=lambda t: (-wt.SHARE[t], t)):
            cells = follow_cells(g, x, t)
            if not cells:
                continue
            msgs = first[t] + [{"role": "assistant", "content": replies[t]}, {"role": "user", "content": follow_text(cells)}]
            r = store.replies([msgs])[0]
            qs, _ = parse_all(r, t)
            took = []
            for q in qs:
                if q.cell not in cells or not gt.valid(q):
                    continue
                y = wt.set_level(x, q.cell, q.level)
                v = g.verdict(y)
                decisions.append(gt.Decision(q, bool(v.ok), y if v.ok else x, "ok" if v.ok else v.reason))
                if v.ok:
                    x = y
                    took.append(q.cell)
            follows.append((t, cells, r, took))
        out["follows"] = follows
    out["notices"] = [n is not None for n in notices]
    out["setting"] = int(x)
    out["decisions"] = [(d.request.tenant, d.request.cell, int(d.request.level), d.admitted, d.reason) for d in decisions]
    return out
