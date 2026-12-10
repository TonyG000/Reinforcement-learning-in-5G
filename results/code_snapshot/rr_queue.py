#!/usr/bin/env python3
"""
rr_queue.py — fluid three-queue ROUND-ROBIN bottleneck for the simulator.

WHAT IT MODELS
  The "rr3" queue design on the testbed's UPF n3 interface (testbed_eval.set_tc,
  queue="rr3"), as opposed to the two-queue strict-priority design in
  htb_queue.py ("strict2"). Three things differ from strict2:

  1. THREE queues instead of two: voice and gaming no longer share a buffer.
       classes: "voice" (flow voice), "gaming" (flow gaming), "be" (flow nongbr)

  2. ROUND ROBIN ACROSS CLASSES (weighted deficit round robin). The link is
     shared among the classes in turns, each class getting a slice of the link
     proportional to its weight whenever it has packets waiting. A class that
     needs less than its slice gets all it needs and the leftover goes to the
     others (work-conserving). There is no strict priority: best-effort can no
     longer take all the spare capacity before gaming gets any.

  3. ROUND ROBIN WITHIN A CLASS (per-flow deficit round robin). Each flow — one
     per UE on the testbed, identified by the UE's inner IP — gets its own
     sub-queue inside the class, and the class's slice is shared among its
     flows in turns. A light flow is fully served; a heavy flow cannot crowd it
     out, and only the heavy flow's own sub-queue overflows. The class's total
     buffer (packets) is split evenly across its flows.
     within="fifo" keeps ONE shared first-in-first-out queue per class instead
     (flows then share service and loss in proportion to what they send), so
     the effect of per-flow round robin can be isolated.

ROUND ROBIN VS FAIR SHARING
  Round robin is the MECHANISM (serve each queue in turn, a quantum of bytes at
  a time); max-min fair sharing is the RESULT it produces in steady state. The
  fluid model computes that result directly with weighted water-filling
  (`weighted_waterfill`) instead of simulating individual packet turns.

FLUID DYNAMICS (per sub-step dt, same conventions as htb_queue.py)
  want_q   = arrival_q + backlog_q / dt           what queue q could send now
  s_class  = weighted_waterfill(link, sum of want in class, class weights)
  s_q      = weighted_waterfill(s_class, want of the class's queues, equal)
  backlog_q += (arrival_q - s_q) * dt ; tail-drop anything above buffer_q
  delay_q  = prop_delay_ms + 1000 * backlog_q / s_q   (averaged over delivered traffic)
  Units: Mbps for rates, Mbit for backlog/buffer, ms for delay.

INPUT
  step(arrivals) takes the POST-QER demand per flow name ("voice", "gaming",
  "nongbr"), each value either a float (one flow) or a list of per-flow rates
  (one per UE, e.g. {"nongbr": [5.0, 40.0]}). With identical flows the result
  is exactly the same as passing their sum as one float (proven in
  test_rr_queue.py), so the simulator's aggregate traffic needs no change.

TESTBED MAPPING (testbed_eval.set_tc, queue="rr3")
  htb 1: root shapes the link  ->  drr 2: across classes (quantum ~ weight)
  ->  drr 21:/22:/23: across flows in voice/gaming/be (equal quantum)
  ->  pfifo per flow (limit = class limit / flows in class)
"""

from __future__ import annotations
from dataclasses import dataclass, field
import math

import numpy as np

CLASSES = ("voice", "gaming", "be")
FLOW_CLASS = {"voice": "voice", "gaming": "gaming", "nongbr": "be"}
_EPS = 1e-12


def weighted_waterfill(cap: float, demand: dict, weight: dict) -> dict:
    """Weighted max-min fair allocation of `cap` across `demand` — the steady-state
    result of weighted round robin. Each key with positive demand gets a share
    proportional to its weight; any key whose demand is below its share gets
    exactly its demand, and the unused remainder is re-shared among the rest.
    Work-conserving: total allocated = min(cap, total demand)."""
    alloc = {k: 0.0 for k in demand}
    active = [k for k in demand if demand[k] > _EPS and weight.get(k, 0.0) > 0.0]
    remaining = max(0.0, float(cap))
    while active and remaining > _EPS:
        wsum = sum(weight[k] for k in active)
        share = {k: remaining * weight[k] / wsum for k in active}
        satisfied = [k for k in active if demand[k] - alloc[k] <= share[k] + _EPS]
        if not satisfied:
            for k in active:
                alloc[k] += share[k]
            remaining = 0.0
            break
        for k in satisfied:
            give = max(0.0, demand[k] - alloc[k])
            alloc[k] += give
            remaining -= give
        active = [k for k in active if k not in satisfied]
    return alloc


@dataclass
class RrConfig:
    link_mbps: float
    # Round-robin weight per class. The testbed turns this into DRR quantum bytes
    # (quantum ~ 1514 * weight), so a class gets a share of the link proportional
    # to its weight whenever it is backlogged. Must be > 0.
    weight: dict = field(default_factory=lambda: {"voice": 1.0, "gaming": 1.0, "be": 1.0})
    # TOTAL buffer per class in packets, split evenly across the class's flows
    # when within="rr" (each flow's sub-queue gets limit / n_flows).
    limit_pkts: dict = field(default_factory=lambda: {"voice": 128, "gaming": 128, "be": 1500})
    within: str = "rr"                # "rr" per-flow round robin | "fifo" one shared queue per class
    pkt_bytes: float = 576.0          # 512B iperf payload + IP/UDP/GTP-U, as htb_queue.py
    dt_s: float = 0.01
    prop_delay_ms: float = 1.5

    def __post_init__(self):
        for c in CLASSES:
            if self.weight.get(c, 0.0) <= 0.0:
                raise ValueError(f"round-robin weight for class {c!r} must be > 0, got {self.weight.get(c)}")
        if self.within not in ("rr", "fifo"):
            raise ValueError(f"within must be 'rr' or 'fifo', got {self.within!r}")

    def buffer_mbit(self, cls: str) -> float:
        return self.limit_pkts[cls] * self.pkt_bytes * 8.0 / 1e6


def preset(name: str, link_mbps: float) -> RrConfig:
    """'rr3' — the testbed's round-robin design with default settings: equal
    weights, today's total buffers (voice 128 / gaming 128 / best-effort 1500
    packets), per-flow round robin inside every class."""
    if name.lower() == "rr3":
        return RrConfig(link_mbps=link_mbps)
    raise ValueError(f"unknown rr profile {name!r}; choose 'rr3'")


class RrQueue:
    """Three-class weighted round robin with per-flow round robin inside each class."""

    def __init__(self, cfg: RrConfig):
        self.cfg = cfg
        self.backlog = {}                 # queue key -> Mbit

    def reset(self):
        self.backlog = {}

    def set_weights(self, weights: dict):
        """Change the round-robin weights between steps WITHOUT touching queued
        traffic — the Phase-2 action. Mirrors `tc class change ... drr quantum`
        on the testbed (testbed_eval.set_rr_weights), which also keeps queued packets."""
        new = dict(self.cfg.weight)
        new.update({c: float(w) for c, w in weights.items()})
        for c in CLASSES:
            if new.get(c, 0.0) <= 0.0:
                raise ValueError(f"round-robin weight for class {c!r} must be > 0, got {new.get(c)}")
        self.cfg.weight = new

    def step(self, arrivals_mbps: dict, seconds: float = 1.0, commit: bool = True) -> dict:
        cfg = self.cfg

        # 1. expand to individual flows: (flow name, index) -> rate
        subflows = []
        for f, v in arrivals_mbps.items():
            if f not in FLOW_CLASS:
                raise KeyError(f"unknown flow {f!r}; expected one of {sorted(FLOW_CLASS)}")
            rates = list(v) if isinstance(v, (list, tuple, np.ndarray)) else [v]
            for i, r in enumerate(rates):
                subflows.append(((f, i), f, FLOW_CLASS[f], max(0.0, float(r))))

        # 2. queues: one per flow (rr) or one per class (fifo)
        queues = {}
        for key, f, c, r in subflows:
            qk = key if cfg.within == "rr" else ("class", c)
            q = queues.setdefault(qk, dict(cls=c, arrival=0.0, members=[]))
            q["arrival"] += r
            q["members"].append((key, f, r))
        n_in_class = {c: sum(1 for q in queues.values() if q["cls"] == c) for c in CLASSES}
        buf = {k: cfg.buffer_mbit(q["cls"]) / max(1, n_in_class[q["cls"]]) for k, q in queues.items()}
        backlog = {k: float(self.backlog.get(k, 0.0)) for k in queues}
        by_class = {c: [k for k, q in queues.items() if q["cls"] == c] for c in CLASSES}

        n = max(1, int(round(seconds / cfg.dt_s)))
        dt = seconds / n
        served = {k: 0.0 for k in queues}
        dropped = {k: 0.0 for k in queues}
        dsum = {k: 0.0 for k in queues}
        d2sum = {k: 0.0 for k in queues}
        wsum = {k: 0.0 for k in queues}

        for _ in range(n):
            want = {k: q["arrival"] + backlog[k] / dt for k, q in queues.items()}
            cls_want = {c: sum(want[k] for k in by_class[c]) for c in CLASSES}
            s_cls = weighted_waterfill(cfg.link_mbps, cls_want, cfg.weight)
            s = {}
            for c in CLASSES:
                ks = by_class[c]
                if ks:
                    s.update(weighted_waterfill(s_cls.get(c, 0.0), {k: want[k] for k in ks},
                                                {k: 1.0 for k in ks}))
            for k, q in queues.items():
                nb = backlog[k] + (q["arrival"] - s[k]) * dt
                if nb > buf[k]:
                    dropped[k] += nb - buf[k]
                    nb = buf[k]
                backlog[k] = max(0.0, nb)
                served[k] += s[k] * dt
                if s[k] > _EPS:            # delay is averaged over DELIVERED traffic
                    d = cfg.prop_delay_ms + 1000.0 * backlog[k] / s[k]
                    w = s[k] * dt
                    dsum[k] += d * w
                    d2sum[k] += d * d * w
                    wsum[k] += w

        if commit:
            self.backlog = backlog

        def _qstats(k):
            q = queues[k]
            mean_d = dsum[k] / wsum[k] if wsum[k] > _EPS else cfg.prop_delay_ms
            var = d2sum[k] / wsum[k] - mean_d * mean_d if wsum[k] > _EPS else 0.0
            return dict(arrival_mbps=q["arrival"], served_mbps=served[k] / seconds,
                        dropped_mbps=dropped[k] / seconds,
                        loss_frac=dropped[k] / (q["arrival"] * seconds) if q["arrival"] > _EPS else 0.0,
                        delay_ms=mean_d, jitter_ms=math.sqrt(max(0.0, var)),
                        backlog_mbit=backlog[k], buffer_mbit=buf[k])

        qstats = {k: _qstats(k) for k in queues}

        # 3. per individual flow (in fifo mode a flow takes its arrival share of its class queue)
        per_sub = {}
        for qk, q in queues.items():
            st = qstats[qk]
            for key, f, r in q["members"]:
                share = (r / q["arrival"]) if q["arrival"] > _EPS else 0.0
                per_sub[key] = dict(flow=f, index=key[1], arrival_mbps=r,
                                    throughput_mbps=st["served_mbps"] * share,
                                    dropped_mbps=st["dropped_mbps"] * share,
                                    loss_frac=st["loss_frac"], delay_ms=st["delay_ms"],
                                    jitter_ms=st["jitter_ms"], backlog_mbit=st["backlog_mbit"] * share)

        def _combine(items):
            arr = sum(it["arrival_mbps"] for it in items)
            thr = sum(it["throughput_mbps"] for it in items)
            drp = sum(it["dropped_mbps"] for it in items)
            wts = [it["throughput_mbps"] for it in items]
            if sum(wts) > _EPS:
                delay = sum(w * it["delay_ms"] for w, it in zip(wts, items)) / sum(wts)
                jitter = math.sqrt(sum(w * it["jitter_ms"] ** 2 for w, it in zip(wts, items)) / sum(wts))
            else:
                delay, jitter = cfg.prop_delay_ms, 0.0
            return dict(arrival_mbps=arr, throughput_mbps=thr, dropped_mbps=drp,
                        loss_frac=drp / arr if arr > _EPS else 0.0,
                        delay_ms=delay, jitter_ms=jitter)

        out_flow = {}
        for f in arrivals_mbps:
            items = sorted((v for v in per_sub.values() if v["flow"] == f), key=lambda v: v["index"])
            out_flow[f] = dict(_combine(items), backlog_ms=0.0, subflows=items)

        out_cls = {}
        for c in CLASSES:
            items = [dict(arrival_mbps=qstats[k]["arrival_mbps"], throughput_mbps=qstats[k]["served_mbps"],
                          dropped_mbps=qstats[k]["dropped_mbps"], delay_ms=qstats[k]["delay_ms"],
                          jitter_ms=qstats[k]["jitter_ms"]) for k in by_class[c]]
            comb = _combine(items) if items else dict(arrival_mbps=0.0, throughput_mbps=0.0, dropped_mbps=0.0,
                                                      loss_frac=0.0, delay_ms=cfg.prop_delay_ms, jitter_ms=0.0)
            comb["served_mbps"] = comb.pop("throughput_mbps")
            comb["backlog_mbit"] = sum(qstats[k]["backlog_mbit"] for k in by_class[c])
            comb["weight"] = cfg.weight[c]
            out_cls[c] = comb
        return {"flows": out_flow, "classes": out_cls}


if __name__ == "__main__":
    # Same load that crushes gaming under strict priority (Sweep A, rho 1.4, wire rates):
    # voice 0.135, gaming 27.0, best-effort 45.0 Mbps into a 45.8 Mbps link.
    from htb_queue import HtbQueue, preset as htb_preset
    load = {"voice": 0.135, "gaming": 27.0, "nongbr": 45.0}
    strict = HtbQueue(htb_preset("current", 45.8))
    rr = RrQueue(preset("rr3", 45.8))
    for _ in range(8):
        a = strict.step(load)
        b = rr.step(load)
    print("rho 1.4 load, steady state          served Mbps   loss   delay ms")
    for name, r in (("strict priority (today)", a), ("round robin (rr3)", b)):
        for f in ("voice", "gaming", "nongbr"):
            x = r["flows"][f]
            print(f"  {name:24s} {f:7s} {x['throughput_mbps']:8.2f}   {x['loss_frac']:5.2f}   {x['delay_ms']:7.1f}")
