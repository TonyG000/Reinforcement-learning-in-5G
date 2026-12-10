#!/usr/bin/env python3
"""
htb_queue.py — fluid (continuous-fluid, not packet-discrete) model of a two-class
tc HTB hierarchy, mirroring the testbed's UPF n3 queue (testbed_eval.set_tc).

WHY THIS EXISTS (NEXT_PHASE_TODO item B12 / plan rev-2 §4.2):
  The testbed's N3 bottleneck is a classful queue discipline (tc HTB) with one
  class for GBR traffic (voice+gaming) and one for best-effort, each behind its
  own bounded pfifo. Congestion there appears first as queueing delay and then
  as loss once a class's buffer saturates. The simulator's legacy delay/loss
  model (simulator.py _metrics) has none of this: delay is a formula of AGGREGATE
  utilisation, identical for every class up to a constant offset, and loss is a
  memoryless deficit unconnected to any buffer. This module is the queue model
  that plan §4.2 requires as a prerequisite for Phase 2 (per-class HTB weights as
  an RL action): "one backlog per class, served by rate, ceiling and priority
  with borrowing, queueing delay equal to backlog over service rate, loss once
  the backlog exceeds the class buffer".

MODEL
  Two classes: "gbr" (voice+gaming, matched by UE IP on the testbed) and "be"
  (everything else, the tc default). Each class c has a HTB "rate" (guaranteed),
  a "ceil" (borrowing limit, = the link rate on the testbed: `ceil {rate}`), a
  "prio" (lower number borrows spare capacity FIRST — matches tc semantics, and
  the testbed's deliberate be_prio < gbr_prio so best-effort still floods until
  throttled), and a leaf pfifo `limit` in packets (tail-drop buffer).

  Per SIMULATOR second, the queue is integrated at a finer sub-step `dt_s`
  (default 10 ms) so the backlog dynamics (fill/drain time on the order of the
  buffer-at-rate) are resolved instead of being invisible at a 1 s step:
    for each sub-step:
      want_c   = arrival_c + backlog_c / dt            (Mbps the class could
                                                          drain this sub-step)
      s_c      = min(want_c, rate_c)                   (guaranteed service)
      spare    = link - sum(s_c)
      for c in ascending prio (lower number first):     (HTB borrowing order)
        extra  = min(want_c - s_c, ceil_c - s_c, spare)
        s_c   += extra;  spare -= extra
      backlog_c += (arrival_c - s_c) * dt
      dropped   = max(0, backlog_c - buffer_c);  backlog_c -= dropped
  Delay sample (ms) for the sub-step = prop_delay_ms + 1000 * backlog_c / s_c
  (or backlog_c / rate_c when s_c ~ 0, so a fully starved class still reports a
  finite "time to drain the buffer at its guaranteed rate" instead of NaN/inf).
  The per-second `delay_ms` returned is the mean of the sub-step samples (i.e.
  the delay an arriving packet would see, averaged over the second); `jitter_ms`
  is their std. `throughput_mbps`/`loss` are the sub-step-integrated totals.

  Per-flow split: flows within a class share one FIFO, so service and loss are
  split across a class's flows in proportion to their arrival share (fluid
  mixing — this is NOT packet-accurate but matches the testbed's actual
  behaviour of voice+gaming, and any BE flows, sharing one queue per class).

UNITS: Mbps for rates/arrivals, Mbit for backlog/buffer, ms for delay/jitter,
seconds for dt_s. `pkt_bytes` converts a packet-count pfifo `limit` to Mbit:
  buffer_mbit = limit_pkts * pkt_bytes * 8 / 1e6

STATE: an HtbQueue instance carries per-class backlog across calls to `step`;
call `reset()` between episodes/scenarios (Simulator.reset() does this when
bottleneck="htb"). `step(..., commit=False)` runs the model and returns the
result WITHOUT mutating the backlog — used by callers that need a one-step
lookahead without disturbing the real trajectory (see train_bc.py's per-action
lookahead, ported here in stage 2).
"""

from __future__ import annotations
from dataclasses import dataclass, field
import copy
import math
import numpy as np

CLASSES = ("gbr", "be")
CLASS_OF = {"voice": "gbr", "gaming": "gbr", "nongbr": "be"}


@dataclass
class HtbConfig:
    link_mbps: float                              # root class rate = ceil (scenario tc rate)
    rate_mbps: dict = field(default_factory=lambda: {"gbr": 4.0, "be": 1.0})
    ceil_mbps: dict | None = None                 # None -> link_mbps for both classes (tc `ceil {rate}`)
    prio: dict = field(default_factory=lambda: {"gbr": 1, "be": 0})   # lower borrows FIRST
    limit_pkts: dict = field(default_factory=lambda: {"gbr": 128, "be": 1500})
    pkt_bytes: float = 576.0                      # 512B iperf payload + IP/UDP/GTP-U (testbed_eval ENCAP)
    dt_s: float = 0.01                            # sub-step inside one simulator second
    prop_delay_ms: float = 1.5                    # constant floor (min one-way seen on the testbed)

    def ceil_for(self, cls: str) -> float:
        if self.ceil_mbps and cls in self.ceil_mbps:
            return self.ceil_mbps[cls]
        return self.link_mbps

    def buffer_mbit(self, cls: str) -> float:
        return self.limit_pkts[cls] * self.pkt_bytes * 8.0 / 1e6


# Two named tc profiles observed/assumed for the testbed's UPF n3 (set_tc):
#   "current" — the configuration in testbed_eval.py today (GBR rate 4mbit / pfifo 128).
#   "june"    — the earlier configuration believed (NOT CONFIRMED — see NEXT_PHASE_TODO
#               and validate_queue.py) to have been in effect when the 30 Jun 2026
#               sla_compare_testbed/testbed_results.json campaign ran (GBR rate 1mbit /
#               pfifo 16). Treat this as a labelled assumption, not measured fact.
def preset(name: str, link_mbps: float) -> HtbConfig:
    name = name.lower()
    if name == "current":
        return HtbConfig(link_mbps=link_mbps, rate_mbps={"gbr": 4.0, "be": 1.0},
                          prio={"gbr": 1, "be": 0}, limit_pkts={"gbr": 128, "be": 1500})
    if name == "june":
        return HtbConfig(link_mbps=link_mbps, rate_mbps={"gbr": 1.0, "be": 1.0},
                          prio={"gbr": 1, "be": 0}, limit_pkts={"gbr": 16, "be": 1500})
    raise ValueError(f"unknown htb profile {name!r}; choose 'current' or 'june'")


class HtbQueue:
    """Two-class fluid HTB queue with per-flow arrival/service/loss split."""

    def __init__(self, cfg: HtbConfig):
        self.cfg = cfg
        self.backlog = {c: 0.0 for c in CLASSES}     # Mbit

    def reset(self):
        self.backlog = {c: 0.0 for c in CLASSES}

    def step(self, arrivals_mbps: dict, seconds: float = 1.0, commit: bool = True) -> dict:
        """
        arrivals_mbps: {"voice": .., "gaming": .., "nongbr": ..} POST-QER demand
        (i.e. min(offered, per-flow MBR) — the same quantity simulator._allocate
        already computes before deciding how the bottleneck shares capacity).

        Returns a dict with per-flow and per-class results for this `seconds`
        window (normally 1.0, one simulator step). If commit=False the instance's
        backlog is left unchanged (restored after computing) — for lookahead use.
        """
        cfg = self.cfg
        backlog = dict(self.backlog) if commit else copy.copy(self.backlog)
        arr_flow = {f: max(0.0, float(v)) for f, v in arrivals_mbps.items()}
        arr_cls = {c: 0.0 for c in CLASSES}
        for f, v in arr_flow.items():
            arr_cls[CLASS_OF[f]] += v

        n = max(1, int(round(seconds / cfg.dt_s)))
        dt = seconds / n
        buf = {c: cfg.buffer_mbit(c) for c in CLASSES}
        ceil_ = {c: cfg.ceil_for(c) for c in CLASSES}
        served_sum = {c: 0.0 for c in CLASSES}
        dropped_sum = {c: 0.0 for c in CLASSES}
        delay_samples = {c: [] for c in CLASSES}

        for _ in range(n):
            want = {c: arr_cls[c] + backlog[c] / dt for c in CLASSES}
            s = {c: min(want[c], cfg.rate_mbps[c]) for c in CLASSES}
            spare = max(0.0, cfg.link_mbps - sum(s.values()))
            for c in sorted(CLASSES, key=lambda c: cfg.prio[c]):
                extra = min(max(0.0, want[c] - s[c]), max(0.0, ceil_[c] - s[c]), spare)
                s[c] += extra
                spare -= extra
            for c in CLASSES:
                nb = backlog[c] + (arr_cls[c] - s[c]) * dt
                if nb > buf[c]:
                    dropped_sum[c] += nb - buf[c]
                    nb = buf[c]
                backlog[c] = max(0.0, nb)
                served_sum[c] += s[c] * dt
                delay_samples[c].append(
                    cfg.prop_delay_ms + 1000.0 * backlog[c] / s[c] if s[c] > 1e-9
                    else cfg.prop_delay_ms + 1000.0 * backlog[c] / max(cfg.rate_mbps[c], 1e-9))

        if commit:
            self.backlog = backlog

        out_cls = {}
        for c in CLASSES:
            samples = np.asarray(delay_samples[c], dtype=float)
            out_cls[c] = dict(
                arrival_mbps=arr_cls[c],
                served_mbps=served_sum[c] / seconds,
                dropped_mbps=dropped_sum[c] / seconds,
                loss_frac=(dropped_sum[c] / (arr_cls[c] * seconds)) if arr_cls[c] > 1e-9 else 0.0,
                delay_ms=float(np.mean(samples)) if samples.size else cfg.prop_delay_ms,
                jitter_ms=float(np.std(samples)) if samples.size else 0.0,
                backlog_ms=1000.0 * backlog[c] / max(cfg.rate_mbps[c], 1e-9),
                backlog_mbit=backlog[c],
            )

        out_flow = {}
        for f, a_f in arr_flow.items():
            c = CLASS_OF[f]
            share = (a_f / arr_cls[c]) if arr_cls[c] > 1e-9 else 0.0
            out_flow[f] = dict(
                throughput_mbps=out_cls[c]["served_mbps"] * share,
                dropped_mbps=out_cls[c]["dropped_mbps"] * share,
                loss_frac=out_cls[c]["loss_frac"],
                delay_ms=out_cls[c]["delay_ms"],
                jitter_ms=out_cls[c]["jitter_ms"],
                backlog_ms=out_cls[c]["backlog_ms"],
            )
        return {"flows": out_flow, "classes": out_cls}


if __name__ == "__main__":
    # Smoke test: reproduce the "starved GBR class" anchor (16-pkt buffer at
    # 1 Mbit guaranteed rate -> ~73.7 ms one-way when fully backlogged).
    q = HtbQueue(preset("june", link_mbps=14.0))
    for _ in range(5):
        r = q.step({"voice": 0.12, "gaming": 12.0, "nongbr": 20.0})
    print("June profile, S1-like load, steady state:")
    for c, v in r["classes"].items():
        print(f"  {c:4s} served={v['served_mbps']:6.2f} Mbps delay={v['delay_ms']:7.2f} ms "
              f"loss={v['loss_frac']:.3f} backlog={v['backlog_ms']:.1f} ms")
    print("  expected: gbr delay ~= 16*576*8/1e6/1.0*1000 = "
          f"{16*576*8/1e6/1.0*1000:.1f} ms (+ prop_delay_ms)")
