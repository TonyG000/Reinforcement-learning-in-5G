#!/usr/bin/env python3
"""
admission.py — the ADMISSION stage (token buckets) in front of the round-robin queue,
with bursty sources, as a fluid model at 10 ms resolution.

Pipeline per flow, per sub-step dt:

    source  ->  [token bucket(s)]  ->  queue (weighted round robin, rr_queue semantics)  ->  link
                 police: excess dropped at the gate (never waits)
                 shape : excess held in a small FIFO and released as tokens arrive

TOKEN BUCKET (mirrors lib/pfcp/token_bucket.c in the UPF): tokens refill at `rate`, are
capped at `depth`, a packet passes iff it fits in the tokens. Fluid version: per sub-step,
admitted = min(arrival*dt, tokens). Depth is expressed in SECONDS of burst at the rate
(the UPF hard-codes 1.2 s); depth_mbit = depth_s * rate.

COLORS. 2-color: pass within the bucket, drop the rest. 3-color: a YELLOW tier admits
excess only while a GATE is open; the gate reads the downstream queue's backlog at the
previous sub-step (this is what the UPF does for GBR flows with its `congestion` flag).
  gate = "none"       2-color, no yellow tier
  gate = "self"       yellow admitted while the flow's own class backlog < theta * buffer
  gate = "protected"  yellow admitted while the PROTECTED class (gaming) backlog < theta * buffer
  gate = "lowprio"    yellow always enters a FOURTH queue that the scheduler serves at strict lowest
                      priority (work-conserving): it is served only while voice, gaming and the green
                      best-effort queue are all empty. This is the gate as stock tc can build it — a
                      DRR class with a tiny quantum behind a `police ... conform-exceed continue` filter
                      (admission_testbed.N3Colour) — and it is the mechanism run on the testbed.
                      excess=police gives that queue a 10 ms buffer, excess=shape gives it shaper_s.

TWO-RATE THREE-COLOUR (trTCM, RFC 2698 style), gate="lowprio" only: a SECOND token bucket, the
PIR (peak information rate, `pir_mbps`/`pir_depth_s`), caps how much of the CIR-excess is allowed
into the yellow queue at all.
  green   arrival fits the CIR bucket (rate_mbps, depth_s)          -> the flow's own priority queue
  yellow  CIR-excess that ALSO fits the PIR bucket                  -> the lowest-priority queue (above)
  red     CIR-excess that does not fit the PIR bucket either        -> dropped unconditionally, never
                                                                         queued, regardless of excess=police/shape
`pir_mbps=None` (the default) means PIR = unbounded (line rate): every CIR-excess byte reaches the
yellow queue exactly as before this feature existed. This is a deliberate invariant — a config with
pir_mbps=None must reproduce byte-identical results to the pre-PIR code, checked in test_admission.py
(`test_pir_none_matches_no_pir`, `test_pir_at_line_rate_matches_none`) so every earlier grid stays
comparable. police/shape still governs the downstream yellow QUEUE's buffer (yellow_buffer_s, unchanged
by PIR); PIR is an admission-time ceiling in front of it, not a buffering policy.

Every traffic class now gets its own bucket, not just best-effort (`ue_sources`/`class_admission` below):
  voice    a fixed 2-colour bucket at its own MBR (UE_MBR_MBPS["voice"]); never part of the action space.
  gaming   CIR constrained to be >= its GBR guarantee by construction (never a learnable way to starve it);
           PIR is always unbounded (line rate) for gaming -- only CIR and the CIR bucket's burst depth are
           ever agent-set. Excess above CIR is NOT held: gaming's yellow-queue buffer is fixed shallow
           (GAMING_YELLOW_S, well inside the 50 ms PDB) regardless of excess mode, because a deep held
           bucket is exactly the R3 hardware finding (report §3) that breaks a tight delay budget.
  best-effort   as before: rate (now CIR), depth, PIR, police/shape are all learnable.

SOURCES (per-flow arrival rate per sub-step, average rate fixed at `rate`):
  constant                 rate
  onoff(duty, period)      ON at rate/duty for duty*period, OFF otherwise (sweep E1)
  pareto(alpha, mean_on)   ON periods Pareto(alpha) with the given mean, OFF exponential with
                           the same mean, ON rate = 2*rate; heavy-tailed ON -> self-similar aggregate
  gaming "onoff" keeps the ON rate at the nominal rate and lets the average fall (sweep E2).

The queue is FluidRR: the same weighted-waterfill round robin as rr_queue.RrQueue, exposed per
sub-step so bursts inside a second reach it. test_admission.py proves FluidRR reproduces
RrQueue.step for constant arrivals.
"""
from __future__ import annotations
from dataclasses import dataclass, field, asdict
import math

import numpy as np

from rr_queue import RrConfig, CLASSES, FLOW_CLASS, weighted_waterfill, _EPS

PKT_MBIT = 576 * 8 / 1e6
UE_MBR_MBPS = {"voice": 0.128, "gaming": 20.0}   # the testbed's QER MBRs (downlink) for the GBR classes
ENCAP = 512.0 / 576.0


# ── token bucket and shaper ───────────────────────────────────────────────────

class TokenBucket:
    """Fluid token bucket. rate in Mbps, depth in Mbit. Starts full, like the UPF's (init = cap)."""

    def __init__(self, rate_mbps: float, depth_mbit: float):
        self.rate = max(0.0, float(rate_mbps))
        self.depth = max(0.0, float(depth_mbit))
        self.tokens = self.depth

    def refill(self, dt: float):
        self.tokens = min(self.depth, self.tokens + self.rate * dt)

    def take(self, amount_mbit: float) -> float:
        """Admit as much of `amount` as tokens allow; returns the admitted amount."""
        a = min(max(0.0, amount_mbit), self.tokens)
        self.tokens -= a
        return a

    def admit(self, amounts, dt: float):
        """One sub-step: refill rate*dt, serve `amounts` in order, cap at depth at the END of the
        sub-step. Capping at the end (not before serving) reproduces the continuous-time bucket
        exactly: a full bucket that drains during the sub-step still earns that sub-step's refill,
        so under sustained overload exactly depth + rate*t passes. Returns the admitted amounts."""
        avail = self.tokens + self.rate * dt
        out = []
        for amt in amounts:
            g = min(max(0.0, amt), avail)
            avail -= g
            out.append(g)
        self.tokens = min(self.depth, avail)
        return out


@dataclass
class AdmissionConfig:
    rate_mbps: float | None            # CIR: None = no admission (the flow passes untouched)
    depth_s: float = 1.2               # CIR bucket depth in seconds of burst at rate_mbps
    gate: str = "none"                 # "none" (2-color) | "self" | "protected" (3-color, gated yellow)
    excess: str = "police"             # "police" (drop) | "shape" (hold in a FIFO)
    theta: float = 0.5                 # gate opens while the watched backlog < theta * its buffer
    shaper_s: float = 1.0              # shaper FIFO / yellow-queue buffer, seconds at rate_mbps
    pir_mbps: float | None = None      # PIR (gate="lowprio" only): None = unbounded (line rate); see module docstring
    pir_depth_s: float = 1.2           # PIR bucket depth in seconds of burst at pir_mbps
    trtcm: str = "chained"             # three-colour variant (gate lowprio/shared with a PIR): "chained" = the PIR bucket
                                       # is charged only by CIR-excess (admitted <= CIR + PIR; every result before
                                       # 2026-09-30); "rfc2698" = RFC 2698 colour-blind trTCM: every packet meets the PIR
                                       # bucket first (red if it does not fit), then the CIR bucket (green, else excess);
                                       # PIR is the TOTAL peak rate, admitted <= PIR (DECISIONS.md D1)

    def __post_init__(self):
        if self.gate not in ("none", "self", "protected", "lowprio", "shared"):
            raise ValueError(f"gate must be none|self|protected|lowprio|shared, got {self.gate!r}")
        if self.excess not in ("police", "shape"):
            raise ValueError(f"excess must be police|shape, got {self.excess!r}")
        if self.rate_mbps is not None and self.rate_mbps < 0:
            raise ValueError("rate must be >= 0")
        if self.pir_mbps is not None and self.rate_mbps is not None and self.pir_mbps < self.rate_mbps:
            raise ValueError(f"PIR ({self.pir_mbps}) must be >= CIR ({self.rate_mbps}) by construction")
        if self.trtcm not in ("chained", "rfc2698"):
            raise ValueError(f"trtcm must be chained|rfc2698, got {self.trtcm!r}")
        if self.trtcm == "rfc2698" and (self.gate not in ("lowprio", "shared") or self.pir_mbps is None or self.excess != "police"):
            raise ValueError("trtcm=rfc2698 needs gate lowprio|shared, a PIR, and excess=police (red packets are dropped)")

    @property
    def label(self) -> str:
        if self.rate_mbps is None:
            return "none"
        pir = f" pir={self.pir_mbps:.2f}" if self.pir_mbps is not None else ""
        return f"r={self.rate_mbps:.2f} b={self.depth_s:g}s {self.gate} {self.excess}{pir}"

    @property
    def lowprio(self) -> bool:
        return self.gate == "lowprio" and self.rate_mbps is not None

    def yellow_buffer_s(self) -> float:
        """Buffer of the lowest-priority yellow queue (gate=lowprio), seconds at rate_mbps."""
        return self.shaper_s if self.excess == "shape" else 0.01


def _rfc2698(self, a, dt):
    """RFC 2698 colour-blind trTCM on this sub-step's arrival `a` (Mbit): PIR bucket first (charged by every non-red
    packet), then the CIR bucket (charged by green only). -> Mbit admitted to the flow's own (green) queue."""
    p = self.pir_tb.admit([a], dt)[0]                 # fits the PIR bucket: green or excess
    red = a - p
    g = self.tb.admit([p], dt)[0]                      # fits the CIR bucket too: green
    exc = p - g
    self.stats["admitted_green"] += g
    self.stats["admitted_yellow"] += exc
    if red > _EPS:
        self.stats["dropped"] += red
        self.stats["dropped_red"] += red
    if self.cfg.gate == "shared":
        return g + exc                                 # marking only: excess joins the green queue
    self.yellow = exc                                  # excess queue
    return g


class Admission:
    """One flow's admission stage. Returns per sub-step: admitted (to the queue), dropped, held.
    With gate=lowprio the excess is NOT returned: it is left in `self.yellow` (Mbit) for the caller to
    route into the flow's yellow queue (FluidRR class "be_y")."""

    def __init__(self, cfg: AdmissionConfig):
        self.cfg = cfg
        self.tb = None if cfg.rate_mbps is None else TokenBucket(cfg.rate_mbps, cfg.depth_s * cfg.rate_mbps)
        self.pir_tb = (TokenBucket(cfg.pir_mbps, cfg.pir_depth_s * cfg.pir_mbps)
                       if (cfg.gate in ("lowprio", "shared") and cfg.pir_mbps is not None) else None)
        self.shaper_cap = (cfg.shaper_s * cfg.rate_mbps) if (cfg.rate_mbps is not None and cfg.excess == "shape"
                                                              and cfg.gate != "lowprio") else 0.0
        self.held = 0.0                # shaper backlog, Mbit
        self.yellow = 0.0              # lowprio: this sub-step's PIR-admitted excess, bound for the yellow queue
        self.stats = dict(offered=0.0, admitted_green=0.0, admitted_yellow=0.0, dropped=0.0, held_max=0.0,
                          held_time_mbit_s=0.0, dropped_red=0.0)

    _step_rfc2698 = _rfc2698

    def step(self, arrival_mbps: float, dt: float, gate_open: bool) -> float:
        """-> Mbit admitted to the queue in this sub-step."""
        a = max(0.0, arrival_mbps) * dt
        self.stats["offered"] += a
        self.yellow = 0.0
        if self.tb is None:
            self.stats["admitted_green"] += a
            return a
        # shaped traffic waiting from earlier sub-steps goes first (FIFO), then this sub-step's arrival
        if self.cfg.trtcm == "rfc2698":
            return self._step_rfc2698(a, dt)
        g_held, g = self.tb.admit((self.held, a), dt)
        self.held -= g_held
        out = g_held + g
        self.stats["admitted_green"] += g_held + g
        excess = a - g
        if excess > _EPS:
            if self.cfg.gate in ("lowprio", "shared"):
                # "shared" (spec A7 arm T3): three-colour marking, but the excess joins the flow's GREEN queue
                if self.pir_tb is None:
                    admitted = excess                        # PIR unbounded (line rate): reproduces pre-PIR behaviour exactly
                else:
                    admitted = self.pir_tb.admit([excess], dt)[0]
                if self.cfg.gate == "shared":
                    out += admitted                           # same queue as green: marking without a separate queue
                else:
                    self.yellow = admitted                    # yellow tier: its own lowest-priority queue
                self.stats["admitted_yellow"] += admitted
                red = excess - admitted                       # above PIR: dropped unconditionally, never queued
                if red > _EPS:
                    self.stats["dropped"] += red
                    self.stats["dropped_red"] += red
            elif self.cfg.gate != "none" and gate_open:
                out += excess                               # yellow tier: admitted, queue decides its fate
                self.stats["admitted_yellow"] += excess
            elif self.cfg.excess == "shape":
                room = max(0.0, self.shaper_cap - self.held)
                keep = min(excess, room)
                self.held += keep
                self.stats["dropped"] += excess - keep
            else:
                self.stats["dropped"] += excess
        self.stats["held_max"] = max(self.stats["held_max"], self.held)
        self.stats["held_time_mbit_s"] += self.held * dt
        return out


# ── sources ───────────────────────────────────────────────────────────────────

_TRACE_LIB = None


def trace_library():
    """Real per-second downlink throughput traces (uccmisl/5Gdataset, Raca et al. MMSys 2020): production 5G,
    Netflix / Amazon Prime streaming and file downloads, static and driving. -> {category: [series Mbps, ...]}"""
    global _TRACE_LIB
    if _TRACE_LIB is None:
        import json, os
        base = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "traces")
        d = json.load(open(os.path.join(base, "be_traces.json")))
        _TRACE_LIB = {k: [(np.asarray(x["mbps"], dtype=float), 1.0) for x in v] for k, v in d["categories"].items()}
        g = os.path.join(base, "gaming_traces.json")            # cloud-gaming pcaps (Zenodo 5509243) at 10 ms
        if os.path.exists(g):
            gd = json.load(open(g))
            _TRACE_LIB["gaming"] = [(np.asarray(v["mbps"], dtype=float), float(v.get("dt", 0.01))) for v in gd.values()
                                    if len(v["mbps"]) > 3000]
    return _TRACE_LIB


@dataclass
class SourceSpec:
    kind: str = "constant"             # constant | onoff | pareto | trace
    rate_mbps: float = 0.0             # AVERAGE rate for constant/onoff/pareto (BE); ON rate for gaming onoff
    duty: float = 0.5                  # onoff
    period_s: float = 2.0              # onoff
    alpha: float = 1.5                 # pareto shape (1 < alpha < 2 -> heavy tail, self-similar)
    mean_on_s: float = 1.0             # pareto: mean ON and mean OFF duration
    fixed_on_rate: bool = False        # gaming style: ON rate = rate_mbps, average falls with duty
    phase_s: float | None = None       # onoff: fixed start phase (None = random), for matching a testbed run
    trace: str | None = None           # trace: category in the trace library (netflix | amazon | download)
    peak_cap_mbps: float = 100.0       # trace: per-flow peak after scaling is capped at a UE line rate; the series is
                                       # rescaled (fixed point) so the average still equals rate_mbps under the cap
    series: tuple | None = None        # trace: an EXPLICIT rate schedule (Mbps per bin), replayed from its start as given
    series_dt: float = 1.0             #        (no library draw, no scaling) -- to feed the model what the testbed sent

    def peak_mbps(self) -> float:
        if self.kind == "constant" or self.rate_mbps <= 0:
            return self.rate_mbps
        if self.fixed_on_rate:
            return self.rate_mbps
        if self.kind == "onoff":
            return self.rate_mbps / self.duty
        if self.kind == "trace":
            return self.peak_cap_mbps
        return 2.0 * self.rate_mbps                          # pareto: mean ON == mean OFF

    def average_mbps(self) -> float:
        if self.fixed_on_rate and self.kind != "constant":
            return self.rate_mbps * (self.duty if self.kind == "onoff" else 0.5)
        return self.rate_mbps


class Source:
    def __init__(self, spec: SourceSpec, rng: np.random.Generator):
        self.spec, self.rng = spec, rng
        self.t = 0.0
        self.on = True
        self.next_switch = self._draw(True)
        if spec.kind == "onoff":
            self.t = rng.uniform(0, spec.period_s) if spec.phase_s is None else float(spec.phase_s)
        if spec.kind == "trace" and spec.series is not None:
            self.series = np.asarray(spec.series, dtype=float); self.dt_trace = float(spec.series_dt)
            self.pos, self.n = 0.0, len(self.series)
        elif spec.kind == "trace":
            lib = trace_library()[spec.trace]
            x, self.dt_trace = lib[int(rng.integers(len(lib)))]   # one real session per flow (series, its resolution)
            k = spec.rate_mbps / max(1e-9, x.mean())
            for _ in range(12):                                # scale, cap at the line rate, rescale to keep the mean
                y = np.minimum(x * k, spec.peak_cap_mbps)
                m = y.mean()
                if m <= 1e-9 or abs(m - spec.rate_mbps) < 1e-3 * spec.rate_mbps:
                    break
                k *= spec.rate_mbps / m
            self.series = np.minimum(x * k, spec.peak_cap_mbps)
            self.pos = float(rng.uniform(0, len(self.series)))         # random start inside the session
            self.n = len(self.series)

    def _draw(self, on: bool) -> float:
        s = self.spec
        if s.kind != "pareto":
            return float("inf")
        if on:
            xm = s.mean_on_s * (s.alpha - 1.0) / s.alpha      # Pareto mean = alpha*xm/(alpha-1)
            return float(xm * (1.0 - self.rng.random()) ** (-1.0 / s.alpha))
        return float(self.rng.exponential(s.mean_on_s))

    def rate(self, dt: float) -> float:
        """Arrival rate (Mbps) during the next sub-step, then advance time."""
        s = self.spec
        if s.kind == "constant":
            return s.rate_mbps
        if s.kind == "onoff":
            phase = (self.t % s.period_s) / s.period_s
            self.t += dt
            on = phase < s.duty
            return s.peak_mbps() if on else 0.0
        if s.kind == "trace":
            r = float(self.series[int(self.pos / self.dt_trace) % self.n])   # piecewise constant within each trace bin
            self.pos += dt
            return r
        # pareto on/off
        r = s.peak_mbps() if self.on else 0.0
        self.next_switch -= dt
        while self.next_switch <= 0.0:
            self.on = not self.on
            self.next_switch += self._draw(self.on)
        return r


# ── queue with a per-sub-step interface ───────────────────────────────────────

YELLOW_CLASS = "be_y"
YELLOW_WEIGHT = 1e-3       # DRR quantum 64 B against 60000 B: served only while the other queues are empty


class FluidRR:
    """rr_queue.RrQueue's dynamics exposed per sub-step, for a fixed set of flows.
    flows: list of (key, class). Per-flow buffer = class buffer / flows in class (within='rr').
    Flows of class "be_y" form the optional fourth, lowest-priority yellow queue (gate=lowprio),
    shared by EVERY class whose admission stage sets gate=lowprio (best-effort, and now optionally
    gaming too -- both are "excess with nowhere better to go", the same physical lowest-priority
    treatment): weight YELLOW_WEIGHT x the best-effort weight, per-flow buffer `yellow_buf_mbit`
    (wire Mbit) -- a single float applies to every yellow flow (legacy), or a {flow_key: Mbit} dict
    sets it per flow, since gaming's yellow buffer must stay far shallower than best-effort's."""

    def __init__(self, cfg: RrConfig, flows, yellow_buf_mbit: float | dict = 0.0):
        self.cfg = cfg
        self.flows = list(flows)
        self.classes = list(CLASSES) + ([YELLOW_CLASS] if any(cc == YELLOW_CLASS for _, cc in self.flows) else [])
        self.weight = dict(cfg.weight)
        self.weight[YELLOW_CLASS] = cfg.weight["be"] * YELLOW_WEIGHT
        n_in = {c: sum(1 for _, cc in self.flows if cc == c) for c in self.classes}
        ybuf = (lambda k: yellow_buf_mbit.get(k, 0.0)) if isinstance(yellow_buf_mbit, dict) else (lambda k: yellow_buf_mbit)
        self.buf = {k: (ybuf(k) if c == YELLOW_CLASS else cfg.buffer_mbit(c) / max(1, n_in[c]))
                    for k, c in self.flows}
        self.cls_of = dict(self.flows)
        self.by_class = {c: [k for k, cc in self.flows if cc == c] for c in self.classes}
        self.cls_buf = {c: (sum(self.buf[k] for k in self.by_class[c]) if c == YELLOW_CLASS else cfg.buffer_mbit(c))
                        for c in self.classes}
        self.backlog = {k: 0.0 for k, _ in self.flows}

    def class_backlog_frac(self, c: str) -> float:
        b = sum(self.backlog[k] for k in self.by_class.get(c, []))
        return b / self.cls_buf[c] if self.cls_buf.get(c, 0.0) > 0 else 0.0

    def substep(self, arrivals_mbit: dict, dt: float) -> dict:
        """arrivals_mbit: key -> Mbit arriving this sub-step. -> key -> (served_mbit, dropped_mbit, delay_ms)."""
        cfg = self.cfg
        want = {k: arrivals_mbit.get(k, 0.0) / dt + self.backlog[k] / dt for k, _ in self.flows}
        cls_want = {c: sum(want[k] for k in self.by_class[c]) for c in self.classes}
        s_cls = weighted_waterfill(cfg.link_mbps, cls_want, self.weight)
        s = {}
        for c in self.classes:
            ks = self.by_class[c]
            if ks:
                s.update(weighted_waterfill(s_cls.get(c, 0.0), {k: want[k] for k in ks}, {k: 1.0 for k in ks}))
        out = {}
        for k, _ in self.flows:
            nb = self.backlog[k] + arrivals_mbit.get(k, 0.0) - s[k] * dt
            drop = 0.0
            if nb > self.buf[k]:
                drop = nb - self.buf[k]
                nb = self.buf[k]
            self.backlog[k] = max(0.0, nb)
            delay = cfg.prop_delay_ms + (1000.0 * self.backlog[k] / s[k] if s[k] > _EPS else 0.0)
            out[k] = (s[k] * dt, drop, delay, s[k] > _EPS)
        return out


# ── the traffic cell and the pipeline ─────────────────────────────────────────

@dataclass
class Cell:
    mix: tuple = (1, 2, 2)                      # (voice, gaming, best-effort) UEs
    rho: float = 1.2
    be_source: str = "constant"                 # constant | onoff | pareto | trace_netflix | trace_amazon | trace_download
    gaming_source: str = "constant"             # constant | onoff | trace (cloud-gaming pcaps)
    tx: dict = field(default_factory=lambda: {"voice": 0.12, "gaming": 12.0, "nongbr": 20.0})
    gbr: dict = field(default_factory=lambda: {"voice": 0.064, "gaming": 10.0})
    be_onoff_duty: float = 0.5
    be_onoff_period_s: float = 2.0
    gaming_onoff_duty: float = 0.5
    gaming_onoff_period_s: float = 1.0
    pareto_alpha: float = 1.5
    be_phases: tuple | None = None              # onoff: per-BE-flow start phases in seconds (None = random)
    gaming_phases: tuple | None = None          # onoff gaming: per-flow start phases (None = random; (0, 0) = in phase, as the testbed generator)
    schedules: dict | None = None               # {(flow, i): (series, dt)}: replay these exact per-UE schedules (testbed twin)
    police_gbr_mbr: bool = False                # police each GBR UE at its QER MBR (UE_MBR_MBPS, 1.2 s bucket) before the queue,
                                                # as the UPF does; off by default so the admission-study results are unchanged
    heavy: dict | None = None                   # per-UE heterogeneity: {class: x} makes UE 0 of that class send x times the
                                                # class's per-UE rate (a heavy hitter: the case round robin within a class is for)
    loss_floor: float = 0.0                     # residual loss of the GBR classes OUTSIDE the queue (the testbed's emulated radio keeps
                                                # 1-2% gaming loss even when N3 is idle); applied after the queue, for sim-to-real
    class_buckets: bool = False                 # give voice AND gaming their own admission bucket too (class_admission()),
                                                # not just best-effort; False (default) reproduces every pre-existing result
                                                # unchanged -- only cells that opt in build the new per-class mechanism
    gaming_admission: AdmissionConfig | None = None   # None -> class_admission()'s safe default (CIR=guarantee); the
                                                # agent's gaming action, when present, replaces this per decision window

    @property
    def label(self) -> str:
        nv, ng, nn = self.mix
        return f"mix{nv}-{ng}-{nn}_rho{self.rho:g}_be-{self.be_source}_g-{self.gaming_source}"

    def sources(self):
        nv, ng, nn = self.mix
        v = SourceSpec("constant", self.tx["voice"])
        if self.gaming_source == "constant":
            g = SourceSpec("constant", self.tx["gaming"])
        elif self.gaming_source == "trace":
            g = SourceSpec("trace", self.tx["gaming"], trace="gaming", peak_cap_mbps=60.0)   # real cloud-gaming sessions, 10 ms
        else:
            g = SourceSpec("onoff", self.tx["gaming"], duty=self.gaming_onoff_duty, period_s=self.gaming_onoff_period_s,
                           fixed_on_rate=True)
        if self.be_source == "constant":
            b = SourceSpec("constant", self.tx["nongbr"])
        elif self.be_source == "onoff":
            b = SourceSpec("onoff", self.tx["nongbr"], duty=self.be_onoff_duty, period_s=self.be_onoff_period_s)
        elif self.be_source.startswith("trace_"):
            b = SourceSpec("trace", self.tx["nongbr"], trace=self.be_source.split("_", 1)[1])
        else:
            b = SourceSpec("pareto", self.tx["nongbr"], alpha=self.pareto_alpha)
        return v, g, b

    def ue_scale(self, cls: str, i: int) -> float:
        h = self.heavy or {}
        return float(h.get(cls, 1.0)) if i == 0 else 1.0

    def average_offered(self) -> dict:
        nv, ng, nn = self.mix
        v, g, b = self.sources()
        out = {"voice": nv * v.average_mbps(), "gaming": ng * g.average_mbps(), "nongbr": nn * b.average_mbps()}
        for cls, per, n in (("voice", v, nv), ("gaming", g, ng), ("nongbr", b, nn)):
            if n:
                out[cls] += (self.ue_scale(cls, 0) - 1.0) * per.average_mbps()
        return out

    def capacity_mbps(self) -> float:
        """The N3 tc rate: rho = average offered (app layer) / tc rate, exactly as sweeps.capacity_for_rho
        sets the testbed. tc shapes WIRE bytes, so this is a wire rate; app-layer capacity is ENCAP times it."""
        return sum(self.average_offered().values()) / self.rho

    def residual_mbps(self) -> float:
        """App-layer capacity left for best-effort after the GBR classes' AVERAGE demand."""
        off = self.average_offered()
        return max(0.0, self.capacity_mbps() * ENCAP - off["voice"] - off["gaming"])

    def be_buffer_mbit_per_flow(self, rr: RrConfig | None = None) -> float:
        rr = rr or RrConfig(link_mbps=1.0)
        return rr.buffer_mbit("be") / max(1, self.mix[2])


def apply_loss_floor(x: dict, floor: float):
    """Independent residual loss `floor` after the queue: delivered *= (1 - floor); loss compounds."""
    x["thr_mbps"] *= (1.0 - floor)
    x["loss_frac"] = 1.0 - (1.0 - x["loss_frac"]) * (1.0 - floor)


GAMING_YELLOW_S = 0.03    # gaming's yellow-queue buffer, seconds -- fixed, never learned (50 ms PDB headroom, R3)
DEFAULT_GAMING_CIR_MBPS = 10.0   # == the GBR guarantee; class_admission() never returns less than this


def gbr_mbr_buckets(cell: Cell) -> dict:
    """police_gbr_mbr: one 2-colour bucket per GBR UE at its QER MBR, depth 1.2 s (the UPF's hard-coded depth).
    Legacy path, superseded by class_admission()/cell.class_buckets for anything using the per-class buckets;
    kept so pre-existing cells (class_buckets=False, the default) reproduce their old results unchanged."""
    if not cell.police_gbr_mbr:
        return {}
    nv, ng, _ = cell.mix
    return {**{("voice", i): Admission(AdmissionConfig(UE_MBR_MBPS["voice"], 1.2)) for i in range(nv)},
            **{("gaming", i): Admission(AdmissionConfig(UE_MBR_MBPS["gaming"], 1.2)) for i in range(ng)}}


def class_admission(cell: Cell) -> dict:
    """Per-class admission configs when cell.class_buckets is on: voice (fixed, 2-colour, at its own MBR --
    never learned) and gaming (cell.gaming_admission if set, else a safe default: CIR at exactly its
    guarantee, a generous CIR burst depth so real frame bursts up to the source's peak_cap_mbps are not
    immediately spilled to yellow, gate=lowprio with PIR unbounded -- "line rate", i.e. every byte above CIR
    reaches the yellow queue exactly as an un-admission-controlled gaming flow does today -- and a fixed
    shallow yellow buffer, GAMING_YELLOW_S, regardless of excess=police/shape). Best-effort's config is the
    `adm` argument callers already pass to run_cell/Pipeline; this function only covers voice and gaming."""
    if not cell.class_buckets:
        return {}
    voice_cfg = AdmissionConfig(UE_MBR_MBPS["voice"], depth_s=1.2, gate="none", excess="police")
    g = cell.gaming_admission
    cir = DEFAULT_GAMING_CIR_MBPS if g is None else g.rate_mbps
    if cir is not None and cir < DEFAULT_GAMING_CIR_MBPS - _EPS:
        raise ValueError(f"gaming CIR ({cir}) below its guarantee ({DEFAULT_GAMING_CIR_MBPS}) -- "
                        "not allowed by construction")
    depth_s = 0.2 if g is None else g.depth_s
    # excess/shaper_s/gate/pir are NEVER taken from the caller's gaming_admission: only CIR (rate_mbps) and
    # the CIR bucket's own burst depth are ever agent-set (item 3); everything else is fixed here so the
    # 50 ms PDB / "PIR = line rate for gaming" constraints hold BY CONSTRUCTION, not by trusting the caller.
    gaming_cfg = AdmissionConfig(cir, depth_s=depth_s, gate="lowprio", excess="shape",
                                 shaper_s=GAMING_YELLOW_S, pir_mbps=None)
    return {"voice": voice_cfg, "gaming": gaming_cfg}


def ue_sources(cell: Cell, rng) -> dict:
    """One Source per UE: class spec, optional in-phase start (gaming_phases / be_phases), optional heavy hitter."""
    from dataclasses import replace as _replace
    nv, ng, nn = cell.mix
    v, g, b = cell.sources()
    out = {}
    for cls, spec, n, phases in (("voice", v, nv, None), ("gaming", g, ng, cell.gaming_phases), ("nongbr", b, nn, cell.be_phases)):
        for i in range(n):
            sp = spec
            if phases is not None and sp.kind == "onoff":
                sp = _replace(sp, phase_s=phases[i % len(phases)])
            if cell.schedules and (cls, i) in cell.schedules:
                ser, sdt = cell.schedules[(cls, i)]
                sp = SourceSpec("trace", float(np.mean(ser)), series=tuple(ser), series_dt=sdt)
            k = cell.ue_scale(cls, i)
            if k != 1.0:
                sp = _replace(sp, rate_mbps=sp.rate_mbps * k, peak_cap_mbps=sp.peak_cap_mbps * k)
            out[(cls, i)] = Source(sp, rng)
    return out


def yellow_flows(adm: AdmissionConfig, flows, nn: int):
    """gate=lowprio: append one yellow-queue flow ("nongbr_y", i) per best-effort UE and return
    (flows, per-flow yellow buffer in WIRE Mbit); otherwise (flows, 0). Kept for callers with only a
    best-effort admission config; class_admission() cells with gaming also on the yellow tier use
    multi_yellow_flows below instead, which this delegates to for the best-effort-only case."""
    flows2, buf = multi_yellow_flows({"nongbr": adm}, {"nongbr": nn}, base_flows=flows)
    return flows2, (buf.get(("nongbr_y", 0), 0.0) if buf else 0.0)


def multi_yellow_flows(admissions: dict, counts: dict, base_flows=None):
    """Generalises yellow_flows to several classes sharing ONE lowest-priority queue (YELLOW_CLASS):
    admissions: {"nongbr": AdmissionConfig, "gaming": AdmissionConfig, ...} (voice never has gate=lowprio
    in class_admission(), so it never appears here). counts: {class: n_ue}. Every class with gate=lowprio
    contributes one yellow flow per its UE, keyed ("<class>_y", i), each with ITS OWN buffer size (gaming's
    stays shallow regardless of best-effort's) -> (flows, {flow_key: buffer_mbit} or {} if none apply)."""
    flows = list(base_flows) if base_flows is not None else []
    buf = {}
    for cls, adm in admissions.items():
        if not adm.lowprio:
            continue
        n = counts.get(cls, 0)
        ybuf = adm.yellow_buffer_s() * adm.rate_mbps / ENCAP
        for i in range(n):
            k = (f"{cls}_y", i)
            flows.append((k, YELLOW_CLASS))
            buf[k] = ybuf
    return flows, buf


def make_admission(cell: Cell, rate_frac, depth_s=1.2, gate="none", excess="police") -> AdmissionConfig:
    """rate_frac: fraction of the per-UE residual, or None for no admission."""
    if rate_frac is None:
        return AdmissionConfig(rate_mbps=None)
    per_ue = cell.residual_mbps() / max(1, cell.mix[2]) * rate_frac
    return AdmissionConfig(rate_mbps=per_ue, depth_s=depth_s, gate=gate, excess=excess)


def calculus_admission(cell: Cell, safe: bool = False, rr: RrConfig | None = None) -> AdmissionConfig:
    """Network-calculus point (Parekh-Gallager / Silo-style): rate = residual share, depth = the flow's
    queue buffer, so nothing admitted can overflow the queue while the scheduler grants >= rate.
    safe=True also caps the rate at the share the round-robin scheduler GUARANTEES the best-effort class
    when every class is backlogged (weight_be / sum of weights of the link), which is the condition the
    Parekh-Gallager bound actually needs; the plain version assumes the residual is always available."""
    per_ue = cell.residual_mbps() / max(1, cell.mix[2])
    if safe:
        rr = rr or RrConfig(link_mbps=1.0)
        share = cell.capacity_mbps() * ENCAP * rr.weight["be"] / sum(rr.weight.values())
        per_ue = min(per_ue, share / max(1, cell.mix[2]))
    if per_ue <= _EPS:
        return AdmissionConfig(rate_mbps=0.0, depth_s=0.01)
    depth_s = cell.be_buffer_mbit_per_flow() * ENCAP / per_ue    # buffer is wire bytes; rate is app layer
    return AdmissionConfig(rate_mbps=per_ue, depth_s=depth_s, gate="none", excess="police")


def make_queue(rr, flows, ybuf, sched=None):
    """The queue + scheduler stage: FluidRR (rr3's weighted round robin) or a scheduler.HierSched catalogue entry."""
    if sched is None:
        return FluidRR(rr, flows, yellow_buf_mbit=ybuf)
    from scheduler import HierSched
    return HierSched(rr, flows, sched, yellow_buf_mbit=ybuf)


def run_cell(cell: Cell, adm: AdmissionConfig, seed: int = 0, seconds: float = 45.0, warmup_s: float = 5.0,
             dt: float = 0.01, rr: RrConfig | None = None, profiles: dict | None = None, sched=None) -> dict:
    """Simulate one cell under one best-effort admission policy. Returns per-second series and a summary.
    Rates inside the queue are WIRE rates (app rate / ENCAP), as in validate_queue.py; results are app-layer.
    Delay: the model's one-way queueing delay plus the 1.5 ms floor is compared with the testbed's measured RTT
    (the probe crosses the downlink queue once), exactly as validate_queue --delay-basis rtt does; the SLA delay
    margin is computed on that basis."""
    import sla
    nv, ng, nn = cell.mix
    rng = np.random.default_rng(seed)
    v, g, b = cell.sources()
    C = cell.capacity_mbps()                                  # wire rate, as tc on the testbed
    rr = rr or RrConfig(link_mbps=C)
    rr.link_mbps = C
    flows = [(("voice", i), "voice") for i in range(nv)] + [(("gaming", i), "gaming") for i in range(ng)] + \
            [(("nongbr", i), "be") for i in range(nn)]
    srcs = ue_sources(cell, rng)
    cls_cfg = dict(class_admission(cell))                       # {} unless cell.class_buckets; voice/gaming configs
    cls_cfg["nongbr"] = adm
    counts = {"voice": nv, "gaming": ng, "nongbr": nn}
    class_adms = {cls: {(cls, i): Admission(cfg) for i in range(counts[cls])}
                  for cls, cfg in cls_cfg.items() if cfg.rate_mbps is not None}
    mbr = gbr_mbr_buckets(cell)
    flows, ybuf = multi_yellow_flows(cls_cfg, counts, base_flows=flows)
    q = make_queue(rr, flows, ybuf, sched)

    n_sub = int(round(1.0 / dt))
    total_s = int(round(seconds))
    per_sec = []
    for sec in range(total_s):
        acc = {k: dict(tx=0.0, adm=0.0, srv=0.0, drop_q=0.0, drop_a=0.0, dsum=0.0, wsum=0.0) for k, _ in flows}
        gate_state = {"self": q.class_backlog_frac("be") < adm.theta, "protected": q.class_backlog_frac("gaming") < adm.theta}
        for _ in range(n_sub):
            arr = {}
            for k, c in flows:
                if c == YELLOW_CLASS:                          # the excess of the same UE's own class bucket
                    base = k[0][:-2]                            # "nongbr_y" -> "nongbr", "gaming_y" -> "gaming"
                    yellow_mbit = class_adms[base][(base, k[1])].yellow
                    arr[k] = yellow_mbit / ENCAP
                    # NOT added to acc[k]["tx"]: that field is summed together with the green flow's own "tx"
                    # (which already IS the full pre-bucket demand) when building row["nongbr"], so adding it
                    # here would double count best-effort's offered traffic. gaming_excess tracks its own
                    # "offered to yellow" separately, in acc[k]["adm"] (unused by any yellow flow otherwise).
                    acc[k]["adm"] += yellow_mbit
                    continue
                r_app = srcs[k].rate(dt)
                a_mbit = r_app * dt
                acc[k]["tx"] += a_mbit
                if k[0] in class_adms and k in class_adms[k[0]]:
                    a_obj = class_adms[k[0]][k]
                    before = a_obj.stats["dropped"]
                    gate_open = gate_state.get(a_obj.cfg.gate, False)
                    admitted = a_obj.step(r_app, dt, gate_open)
                    acc[k]["drop_a"] += a_obj.stats["dropped"] - before
                elif k in mbr:                                  # the GBR UE's own QER MBR bucket (police_gbr_mbr)
                    before = mbr[k].stats["dropped"]
                    admitted = mbr[k].step(r_app, dt, False)
                    acc[k]["drop_a"] += mbr[k].stats["dropped"] - before
                else:
                    admitted = a_mbit
                acc[k]["adm"] += admitted
                arr[k] = admitted / ENCAP                      # into the queue as wire bytes
            res = q.substep(arr, dt)
            for k, (srv_w, drop_w, delay, active) in res.items():
                acc[k]["srv"] += srv_w * ENCAP
                acc[k]["drop_q"] += drop_w * ENCAP
                if active:
                    acc[k]["dsum"] += delay * srv_w
                    acc[k]["wsum"] += srv_w
            gate_state = {"self": q.class_backlog_frac("be") < adm.theta,
                          "protected": q.class_backlog_frac("gaming") < adm.theta}
        row = {}
        for f in ("voice", "gaming", "nongbr"):
            # NOTE (pending the reward-formula decision): gaming's own excess tier ("gaming_y", when
            # class_buckets gives gaming a CIR above its guarantee) is deliberately NOT folded in here --
            # row["gaming"] stays the CIR/green tier only, exactly like today when class_buckets is off, so
            # nothing downstream (gbr_score, tests, every existing caller) changes until that formula is
            # agreed. Best-effort's yellow tier IS folded in, unchanged from before: best-effort has no SLA
            # term to protect. See row["gaming_excess"] below for the CIR-to-PIR tier's own numbers.
            ks = [k for k, _ in flows if k[0] == f or (f == "nongbr" and k[0] == "nongbr_y")]
            tx = sum(acc[k]["tx"] for k in ks)
            srv = sum(acc[k]["srv"] for k in ks)
            drop = sum(acc[k]["drop_q"] + acc[k]["drop_a"] for k in ks)
            wsum = sum(acc[k]["wsum"] for k in ks)
            delay = sum(acc[k]["dsum"] for k in ks) / wsum if wsum > _EPS else rr.prop_delay_ms
            row[f] = dict(tx_mbps=tx, thr_mbps=srv, loss_frac=(drop / tx if tx > _EPS else 0.0),
                          drop_admission_mbps=sum(acc[k]["drop_a"] for k in ks),
                          drop_queue_mbps=sum(acc[k]["drop_q"] for k in ks), delay_ms=delay,
                          n=sum(1 for k in ks if k[0] == f))
            if cell.loss_floor > 0 and f != "nongbr":
                apply_loss_floor(row[f], cell.loss_floor)
        gks = [k for k, _ in flows if k[0] == "gaming_y"]
        if gks:
            gtx = sum(acc[k]["adm"] for k in gks)           # what entered the yellow tier (acc[k]["tx"] is unused here)
            gsrv = sum(acc[k]["srv"] for k in gks)
            gwsum = sum(acc[k]["wsum"] for k in gks)
            row["gaming_excess"] = dict(
                tx_mbps=gtx, thr_mbps=gsrv, loss_frac=max(0.0, (gtx - gsrv) / gtx) if gtx > _EPS else 0.0,
                delay_ms=(sum(acc[k]["dsum"] for k in gks) / gwsum if gwsum > _EPS else rr.prop_delay_ms))
        # per-UE view of the GBR classes (the inner scheduler is only visible here: a class average hides a starved UE)
        row["ue"] = {}
        for k, _c in flows:
            if k[0] in ("voice", "gaming"):
                a_ = acc[k]
                ue_loss = (a_["drop_q"] + a_["drop_a"]) / a_["tx"] if a_["tx"] > _EPS else 0.0
                if cell.loss_floor > 0:
                    ue_loss = 1.0 - (1.0 - ue_loss) * (1.0 - cell.loss_floor)
                row["ue"][k] = (a_["tx"], a_["srv"] * (1.0 - cell.loss_floor), ue_loss,
                                a_["dsum"] / a_["wsum"] if a_["wsum"] > _EPS else rr.prop_delay_ms)
        per_sec.append(row)

    # ── scoring (plan §3: per second, per flow; tx-aware throughput target; RTT basis for delay) ──
    prof = profiles or sla.DEFAULT_PROFILES
    keep = per_sec[int(warmup_s):]
    sat = {f: [] for f in ("voice", "gaming")}
    for row in keep:
        for f in sat:
            p = prof[f]
            x = row[f]
            n = max(1, x["n"])
            m = min(sla.m_delay(x["delay_ms"], p.pdb_ms),                       # RTT basis: the probe crosses the downlink queue once, and the 1.5 ms floor is the measured minimum RTT
                    sla.m_drop(x["loss_frac"], p.loss_tol),
                    sla.m_thr(x["thr_mbps"] / n, p.gbr_mbps, x["tx_mbps"] / n))
            sat[f].append(m)
    gbr_series = [min(a, b) for a, b in zip(sat["voice"], sat["gaming"])]
    worst_ue = []                     # per second: the worst GBR UE's margin (voice and gaming UEs pooled)
    for row in keep:
        ms = []
        for k, (tx_, srv_, loss_, d_) in row["ue"].items():
            p = prof[k[0]]
            # loss is charged on the CONFORMING part only: traffic above the QER's MBR is not owed to the UE
            conf = min(tx_, UE_MBR_MBPS[k[0]])
            loss_c = max(0.0, 1.0 - srv_ / conf) if conf > _EPS else 0.0
            ms.append(min(sla.m_delay(d_, p.pdb_ms), sla.m_drop(min(loss_, loss_c), p.loss_tol), sla.m_thr(srv_, p.gbr_mbps, tx_)))
        worst_ue.append(min(ms) if ms else 1.0)
    be_tx = sum(r["nongbr"]["tx_mbps"] for r in keep)
    be_thr = sum(r["nongbr"]["thr_mbps"] for r in keep)
    be_delay = float(np.mean([r["nongbr"]["delay_ms"] for r in keep]))
    held = sum(a.stats["held_time_mbit_s"] for a in class_adms.get("nongbr", {}).values())
    shaper_delay_ms = 1000.0 * held / be_thr if be_thr > _EPS else 0.0          # Little's law over the run
    summary = dict(
        gbr_score=float(np.mean(gbr_series)), gbr_ok_rate=float(np.mean([s >= 0.999 for s in gbr_series])),
        gbr_worst_ue=float(np.mean(worst_ue)), gbr_worst_ue_ok_rate=float(np.mean([s >= 0.999 for s in worst_ue])),
        gaming_score=float(np.mean(sat["gaming"])), voice_score=float(np.mean(sat["voice"])),
        gaming_thr_per_ue=float(np.mean([r["gaming"]["thr_mbps"] for r in keep])) / max(1, ng),
        gaming_loss=float(np.mean([r["gaming"]["loss_frac"] for r in keep])),
        gaming_delay_rtt_ms=float(np.mean([r["gaming"]["delay_ms"] for r in keep])),
        be_goodput_mbps=be_thr / len(keep), be_offered_mbps=be_tx / len(keep),
        be_frac=(be_thr / be_tx if be_tx > _EPS else 1.0),
        be_frac_of_residual=(be_thr / len(keep)) / cell.residual_mbps() if cell.residual_mbps() > _EPS else float("nan"),
        be_loss=float(1.0 - be_thr / be_tx) if be_tx > _EPS else 0.0,
        be_drop_admission_frac=sum(r["nongbr"]["drop_admission_mbps"] for r in keep) / be_tx if be_tx > _EPS else 0.0,
        be_drop_queue_frac=sum(r["nongbr"]["drop_queue_mbps"] for r in keep) / be_tx if be_tx > _EPS else 0.0,
        be_queue_delay_rtt_ms=be_delay, be_shaper_delay_ms=shaper_delay_ms,
        capacity_mbps=cell.capacity_mbps(), residual_mbps=cell.residual_mbps(),
    )
    if any("gaming_excess" in r for r in keep):
        ge_tx = sum(r.get("gaming_excess", {}).get("tx_mbps", 0.0) for r in keep)
        ge_thr = sum(r.get("gaming_excess", {}).get("thr_mbps", 0.0) for r in keep)
        summary["gaming_excess_tx_mbps"] = ge_tx / len(keep)
        summary["gaming_excess_frac"] = (ge_thr / ge_tx) if ge_tx > _EPS else 1.0    # visibility only, not SLA-scored
    summary["J"] = summary["gbr_score"] + 0.25 * summary["be_frac"]
    return dict(cell=cell.label, admission=adm.label, admission_cfg=asdict(adm), seed=seed, summary=summary,
                per_sec=per_sec, scheduler=(sched.label if sched is not None else "rr3"))


if __name__ == "__main__":
    c = Cell(mix=(1, 2, 2), rho=1.2, be_source="onoff")
    for lbl, adm in (("no admission", make_admission(c, None)),
                     ("residual, 1.2 s, police", make_admission(c, 1.0, 1.2)),
                     ("residual, 0.05 s, police", make_admission(c, 1.0, 0.05)),
                     ("residual, 0.05 s, shape", make_admission(c, 1.0, 0.05, excess="shape")),
                     ("residual, 0.05 s, protected gate", make_admission(c, 1.0, 0.05, gate="protected")),
                     ("calculus", calculus_admission(c))):
        s = run_cell(c, adm, seed=0, seconds=25)["summary"]
        print(f"{lbl:34s} GBR {s['gbr_score']:.3f}  gaming {s['gaming_thr_per_ue']:5.2f} Mbps loss {s['gaming_loss']*100:4.1f}% "
              f"RTT {s['gaming_delay_rtt_ms']:5.1f} ms | BE {s['be_frac']*100:4.0f}% of offered, "
              f"adm-drop {s['be_drop_admission_frac']*100:4.1f}% q-drop {s['be_drop_queue_frac']*100:4.1f}%")
