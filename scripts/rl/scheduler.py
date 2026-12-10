#!/usr/bin/env python3
"""
scheduler.py — the SCHEDULING stage as a catalogue: which discipline serves the queues, at two levels.

    token bucket  ->  queues (one per flow, grouped by class)  ->  scheduler  ->  link

The scheduler is hierarchical, as the professor asked for: an OUTER policy across the class groups (voice / gaming /
best-effort [/ the yellow tier]) and an INNER policy across the flows of one class. Each level is one of

    fifo   one shared queue, no isolation: service in proportion to demand (a fluid FIFO drains everyone at the same
           delay), the buffer is shared and tail-drop hits every flow in proportion to its arrivals
    pq     strict priority in a fixed order: a lower priority is served only from what the higher ones leave
    wrr    weighted round robin: weighted max-min share of the capacity (DRR quanta on the testbed; in a fluid model
           this is also what WFQ/GPS converges to — the two differ only at packet scale, which is a hardware question)

The three-queue design validated so far (rr3) is outer=wrr(1,1,1) + inner=wrr; the old strict2 design is outer=pq;
the yellow tier (admission.py gate=lowprio) is a PQ step below whatever the outer policy is.

HierSched has FluidRR's interface (substep / class_backlog_frac / backlog / buf / flows / classes) so admission.run_cell
and admission_env.Pipeline take it through their `sched=` argument. Per sub-step it allocates the link with the outer
policy across classes, then within each class with the inner policy, integrates backlogs, applies the buffers and
returns per-flow (served, dropped, delay, active) exactly as FluidRR does. Buffers: per class as RrConfig.limit_pkts;
inner=fifo shares the class buffer, inner=pq/wrr splits it per flow (the testbed's per-flow pfifo).
"""
from __future__ import annotations
from dataclasses import dataclass, field

from rr_queue import RrConfig, CLASSES, weighted_waterfill, _EPS

POLICIES = ("fifo", "pq", "wrr", "wfq")
# wfq = weighted fair queueing (Linux `qfq` on the testbed). In this FLUID model it allocates exactly like wrr (weighted
# max-min = GPS, which WFQ approximates packet by packet); the two differ only in packet-level delay, which only the
# testbed can show. It is therefore NOT in the simulator grid's catalogue, only in hardware_catalogue().
YELLOW_CLASS = "be_y"
YELLOW_WEIGHT = 1e-3
DEFAULT_ORDER = ("voice", "gaming", "be")            # PQ order: the tightest SLA first


@dataclass
class SchedConfig:
    outer: str = "wrr"                                  # across classes
    inner: str = "wrr"                                  # across the flows of one class
    weight: dict = field(default_factory=lambda: {"voice": 1.0, "gaming": 1.0, "be": 1.0})   # outer wrr
    order: tuple = DEFAULT_ORDER                        # outer pq (highest first); the yellow tier is always last
    inner_weight: dict | None = None                    # inner wrr: {(flow key): weight}; None = equal
    starvation_floor: dict | None = None                # optional guaranteed share per class under pq, fraction of link
    buffer: str = "split"                               # multi-queue classes: "split" = the class buffer is divided equally among
                                                        # its queues (all results before 2026-09-27); "full" = every queue gets the
                                                        # full class buffer (spec Task S3)
    dispatch: str = "mod"                               # K < n queues: "mod" = flow i -> queue i mod K (every result before
                                                        # 2026-09-30); "balanced" = greedy: each flow (largest mean demand first)
                                                        # to the queue with the least total demand (needs flow_demand)
    flow_demand: dict | None = None                     # {flow key: mean offered Mbps} for dispatch="balanced"
    queues: int | None = None                           # queues per class for inner wrr/wfq/pq: None = one per UE; K = the
                                                        # class's UEs spread round-robin over K shared FIFO queues (the
                                                        # professor's "3 queues per category"); inner fifo = 1 queue

    def __post_init__(self):
        for p in (self.outer, self.inner):
            if p not in POLICIES:
                raise ValueError(f"policy must be one of {POLICIES}, got {p!r}")
        if set(self.order) != set(CLASSES):
            raise ValueError(f"order must be a permutation of {CLASSES}, got {self.order}")

    @property
    def label(self) -> str:
        w = "/".join(f"{self.weight[c]:g}" for c in CLASSES)
        o = "".join(c[0] for c in self.order)
        extra = f"({w})" if self.outer in ("wrr", "wfq") else f"({o})" if self.outer == "pq" else ""
        if self.starvation_floor:
            extra += "+floor"
        k = "" if self.inner == "fifo" or self.queues is None else f"x{self.queues}"
        return f"{self.outer}{extra}/{self.inner}{k}"


def allocate(policy: str, cap: float, want: dict, weight: dict | None, order=None, floor: dict | None = None) -> dict:
    """Fluid allocation of `cap` across keys with demands `want` (rate units) under one policy.
    fifo: proportional to demand (a shared FIFO serves in arrival order, so long-run shares follow arrivals).
    pq:   in `order`, each takes min(want, what is left); an optional floor first reserves floor*cap to each key.
    wrr:  weighted max-min (weighted_waterfill)."""
    keys = [k for k in want]
    if cap <= _EPS or not keys:
        return {k: 0.0 for k in keys}
    total = sum(max(0.0, want[k]) for k in keys)
    if policy == "fifo":
        if total <= cap + _EPS:
            return {k: max(0.0, want[k]) for k in keys}
        return {k: cap * max(0.0, want[k]) / total for k in keys}
    if policy in ("wrr", "wfq"):
        return weighted_waterfill(cap, want, weight or {k: 1.0 for k in keys})
    # pq
    alloc = {k: 0.0 for k in keys}
    remaining = cap
    if floor:
        for k in keys:                                  # reserved share first, never more than the demand
            g = min(max(0.0, want[k]), floor.get(k, 0.0) * cap, remaining)
            alloc[k] += g; remaining -= g
    for k in (order or keys):
        if k not in want:
            continue
        g = min(max(0.0, want[k]) - alloc[k], remaining)
        if g > 0:
            alloc[k] += g; remaining -= g
    return alloc


class HierSched:
    """Two-level fluid scheduler with FluidRR's interface. flows: list of (key, class)."""

    def __init__(self, cfg: RrConfig, flows, sched: SchedConfig, yellow_buf_mbit: float | dict = 0.0):
        self.cfg, self.sched = cfg, sched
        ydict = yellow_buf_mbit if isinstance(yellow_buf_mbit, dict) else None   # admission.multi_yellow_flows gives {flow: Mbit}
        if ydict is not None:
            yellow_buf_mbit = next(iter(ydict.values()), 0.0)
        self.flows = list(flows)
        self.classes = list(CLASSES) + ([YELLOW_CLASS] if any(cc == YELLOW_CLASS for _, cc in self.flows) else [])
        self.weight = dict(sched.weight)
        self.weight[YELLOW_CLASS] = sched.weight["be"] * YELLOW_WEIGHT
        self.order = [c for c in sched.order] + ([YELLOW_CLASS] if YELLOW_CLASS in self.classes else [])
        n_in = {c: sum(1 for _, cc in self.flows if cc == c) for c in self.classes}
        self.by_class = {c: [k for k, cc in self.flows if cc == c] for c in self.classes}
        self.cls_of = dict(self.flows)
        # buffers: inner fifo shares the class buffer, otherwise split per flow (testbed per-flow pfifo)
        self.cls_buf = {c: (yellow_buf_mbit * n_in[c] if c == YELLOW_CLASS else cfg.buffer_mbit(c)) for c in self.classes}
        self.shared = sched.inner == "fifo"
        full = getattr(sched, "buffer", "split") == "full"
        bp = getattr(sched, "buffer", "split")
        if bp.startswith("x"):                       # memory sweep: class buffer x M, then split among the class's queues
            M = float(bp[1:])
            self.cls_buf = {c: (b * M if c != YELLOW_CLASS else b) for c, b in self.cls_buf.items()}
        if getattr(sched, "buffer", "split") == "scaled":
            # control for the buffer-memory confound: ONE shared class queue whose buffer is n_flows x the class buffer,
            # i.e. the same total memory that one-queue-per-flow with full buffers ("full") gets
            self.cls_buf = {c: (b * max(1, n_in[c]) if c != YELLOW_CLASS else b) for c, b in self.cls_buf.items()}
        self.buf = {k: (self.cls_buf[c] if (self.shared or (full and c != YELLOW_CLASS)) else self.cls_buf[c] / max(1, n_in[c]))
                    for k, c in self.flows}
        if ydict is not None:
            for k, c in self.flows:
                if c == YELLOW_CLASS:
                    self.buf[k] = ydict.get(k, yellow_buf_mbit)
            self.cls_buf[YELLOW_CLASS] = sum(self.buf[k] for k in self.by_class.get(YELLOW_CLASS, [])) if YELLOW_CLASS in self.classes else 0.0
        self.backlog = {k: 0.0 for k, _ in self.flows}
        self.inner_weight = sched.inner_weight or {}
        # K shared queues per class: UE i of a class goes to queue i mod K; each queue is a FIFO with 1/K of the buffer
        self.grouped = sched.queues is not None and sched.inner != "fifo"
        self.groups = {}
        if self.grouped:
            for c in self.classes:
                ks = self.by_class[c]
                if not ks:
                    continue
                if c == YELLOW_CLASS:
                    self.groups[c] = [[k] for k in ks]          # the yellow tier keeps one queue per UE
                    continue
                K = max(1, min(sched.queues, len(ks)))
                if getattr(sched, "dispatch", "mod") == "balanced" and sched.flow_demand:
                    load, grp = [0.0] * K, [[] for _ in range(K)]
                    for k in sorted(ks, key=lambda x: -sched.flow_demand.get(x, 0.0)):
                        j = min(range(K), key=load.__getitem__); grp[j].append(k); load[j] += sched.flow_demand.get(k, 0.0)
                    self.groups[c] = [g for g in grp if g]
                else:
                    self.groups[c] = [[k for i, k in enumerate(ks) if i % K == j] for j in range(K)]
                for g in self.groups[c]:
                    for k in g:
                        self.buf[k] = self.cls_buf[c] if full else self.cls_buf[c] / K

    def class_backlog_frac(self, c: str) -> float:
        b = sum(self.backlog[k] for k in self.by_class.get(c, []))
        return b / self.cls_buf[c] if self.cls_buf.get(c, 0.0) > 0 else 0.0

    def substep(self, arrivals_mbit: dict, dt: float) -> dict:
        cfg, sc = self.cfg, self.sched
        want = {k: arrivals_mbit.get(k, 0.0) / dt + self.backlog[k] / dt for k, _ in self.flows}
        cls_want = {c: sum(want[k] for k in self.by_class[c]) for c in self.classes}
        if sc.outer == "fifo" and YELLOW_CLASS in self.classes:
            # a FIFO across the three classes, then the yellow tier from what is left (it is a priority step by definition)
            base = {c: cls_want[c] for c in CLASSES}
            s_cls = allocate("fifo", cfg.link_mbps, base, None)
            left = cfg.link_mbps - sum(s_cls.values())
            s_cls[YELLOW_CLASS] = min(cls_want[YELLOW_CLASS], max(0.0, left))
        else:
            s_cls = allocate(sc.outer, cfg.link_mbps, cls_want, self.weight, order=self.order, floor=sc.starvation_floor)
        if self.grouped:
            return self._grouped_substep(arrivals_mbit, dt, want, s_cls)
        s = {}
        for c in self.classes:
            ks = self.by_class[c]
            if not ks:
                continue
            w = {k: self.inner_weight.get(k, 1.0) for k in ks}
            s.update(allocate(sc.inner, s_cls.get(c, 0.0), {k: want[k] for k in ks}, w, order=ks))
        out = {}
        if sc.outer == "fifo" and sc.inner == "fifo":
            # ONE shared FIFO across every class (as the testbed's single pfifo): pooled buffer, one delay for all,
            # tail drop in proportion to arrivals; the yellow tier (if any) keeps its own queue below it
            main = [k for k, c in self.flows if c != YELLOW_CLASS]
            pool = sum(self.cls_buf[c] for c in CLASSES)
            nb = {k: self.backlog[k] + arrivals_mbit.get(k, 0.0) - s[k] * dt for k in main}
            over = max(0.0, sum(max(0.0, v) for v in nb.values()) - pool)
            arr_tot = sum(arrivals_mbit.get(k, 0.0) for k in main)
            srv_tot = sum(s[k] for k in main)
            for k in main:
                drop = over * (arrivals_mbit.get(k, 0.0) / arr_tot if arr_tot > _EPS else 1.0 / len(main))
                self.backlog[k] = max(0.0, nb[k] - drop)
            tb = sum(self.backlog[k] for k in main)
            for k in main:
                delay = cfg.prop_delay_ms + (1000.0 * tb / srv_tot if srv_tot > _EPS else 0.0)
                out[k] = (s[k] * dt, max(0.0, nb[k] - self.backlog[k]) if nb[k] > self.backlog[k] else 0.0, delay, s[k] > _EPS)
            for k, c in self.flows:
                if c == YELLOW_CLASS:
                    nbk = self.backlog[k] + arrivals_mbit.get(k, 0.0) - s[k] * dt
                    drop = max(0.0, nbk - self.buf[k]); self.backlog[k] = max(0.0, nbk - drop)
                    out[k] = (s[k] * dt, drop, cfg.prop_delay_ms + (1000.0 * self.backlog[k] / s[k] if s[k] > _EPS else 0.0), s[k] > _EPS)
            return out
        if self.shared:
            # shared class buffer: overflow dropped in proportion to each flow's arrivals (tail drop is flow-blind)
            for c in self.classes:
                ks = self.by_class[c]
                nb = {k: self.backlog[k] + arrivals_mbit.get(k, 0.0) - s[k] * dt for k in ks}
                tot = sum(max(0.0, v) for v in nb.values())
                over = max(0.0, tot - self.cls_buf[c])
                arr_tot = sum(arrivals_mbit.get(k, 0.0) for k in ks)
                srv_c = sum(s[k] for k in ks)
                for k in ks:
                    drop = over * (arrivals_mbit.get(k, 0.0) / arr_tot if arr_tot > _EPS else 1.0 / len(ks))
                    self.backlog[k] = max(0.0, nb[k] - drop)
                    # one shared queue: everybody sees the same delay = class backlog / class service
                    cb = sum(self.backlog[kk] for kk in ks)
                    delay = cfg.prop_delay_ms + (1000.0 * cb / srv_c if srv_c > _EPS else 0.0)
                    out[k] = (s[k] * dt, drop, delay, s[k] > _EPS)
            return out
        for k, _ in self.flows:
            nb = self.backlog[k] + arrivals_mbit.get(k, 0.0) - s[k] * dt
            drop = 0.0
            if nb > self.buf[k]:
                drop = nb - self.buf[k]; nb = self.buf[k]
            self.backlog[k] = max(0.0, nb)
            delay = cfg.prop_delay_ms + (1000.0 * self.backlog[k] / s[k] if s[k] > _EPS else 0.0)
            out[k] = (s[k] * dt, drop, delay, s[k] > _EPS)
        return out


def _grouped_substep_impl(self, arrivals_mbit, dt, want, s_cls):
    """K shared queues per class: the inner policy splits the class's service across its queues (queue demand = sum of
    its UEs' demand); inside a queue the UEs share it as a FIFO (proportional to demand, one delay, one buffer,
    tail drop in proportion to arrivals)."""
    cfg, sc = self.cfg, self.sched
    out = {}
    for c, groups in self.groups.items():
        gw = {j: sum(want[k] for k in g) for j, g in enumerate(groups)}
        sg = allocate(sc.inner, s_cls.get(c, 0.0), gw, {j: 1.0 for j in gw}, order=list(gw))
        for j, g in enumerate(groups):
            s_k = allocate("fifo", sg.get(j, 0.0), {k: want[k] for k in g}, None)
            nb = {k: self.backlog[k] + arrivals_mbit.get(k, 0.0) - s_k[k] * dt for k in g}
            over = max(0.0, sum(max(0.0, v) for v in nb.values()) - self.buf[g[0]])     # the queue's buffer
            arr_tot = sum(arrivals_mbit.get(k, 0.0) for k in g)
            for k in g:
                drop = over * (arrivals_mbit.get(k, 0.0) / arr_tot if arr_tot > _EPS else 1.0 / len(g))
                self.backlog[k] = max(0.0, nb[k] - drop)
            qb, qs = sum(self.backlog[k] for k in g), sum(s_k.values())
            for k in g:
                delay = cfg.prop_delay_ms + (1000.0 * qb / qs if qs > _EPS else 0.0)
                out[k] = (s_k[k] * dt, max(0.0, nb[k] - self.backlog[k]), delay, s_k[k] > _EPS)
    return out


HierSched._grouped_substep = _grouped_substep_impl


def queue_catalogue(Ks=(2, 3, 4, None)):
    """The professor's structure: every outer policy x inner policy in {fifo (1 queue), wrr, pq} x queues per class in Ks
    (None = one per UE). Outer settings as catalogue(). -> list of (name, SchedConfig)."""
    outers = []
    outers.append(("fifo", dict(outer="fifo")))
    for w in ((1, 1, 1), (1, 2, 1), (1, 4, 1), (2, 4, 1)):
        outers.append((f"wrr{w[0]}-{w[1]}-{w[2]}", dict(outer="wrr", weight={"voice": float(w[0]), "gaming": float(w[1]), "be": float(w[2])})))
    for o in (DEFAULT_ORDER, ("gaming", "voice", "be")):
        for fl in (None, {"be": 0.1}):
            outers.append((f"pq-{''.join(c[0] for c in o)}{'-floor' if fl else ''}", dict(outer="pq", order=tuple(o), starvation_floor=fl)))
    out = []
    for oname, okw in outers:
        out.append((f"{oname}/fifo", SchedConfig(inner="fifo", **okw)))
        for inner in ("wrr", "pq"):
            for K in Ks:
                out.append((f"{oname}/{inner}{'x' + str(K) if K else ''}", SchedConfig(inner=inner, queues=K, **okw)))
    return out


def hardware_catalogue():
    """Testbed-only entries: WFQ (qfq) next to the WRR (drr) entries with the same weights, so the hardware can show the
    packet-level difference the fluid model cannot."""
    out = []
    for w in ((1, 1, 1), (1, 4, 1)):
        wd = {"voice": float(w[0]), "gaming": float(w[1]), "be": float(w[2])}
        for inner in ("fifo", "wfq"):
            out.append((f"wfq{w[0]}-{w[1]}-{w[2]}/{inner}", SchedConfig("wfq", inner, weight=wd)))
    out.append(("pq-vgb/wfq", SchedConfig("pq", "wfq")))
    return out


def catalogue(weights=((1, 1, 1), (1, 2, 1), (1, 4, 1), (2, 4, 1)), orders=(DEFAULT_ORDER, ("gaming", "voice", "be")),
              floors=(None, {"be": 0.1})):
    """The bounded search space: outer x inner x its parameters. -> list of (name, SchedConfig)."""
    out = []
    for inner in ("fifo", "pq", "wrr"):      # wfq = wrr in the fluid model: hardware_catalogue() only
        out.append((f"fifo/{inner}", SchedConfig("fifo", inner)))
        for w in weights:
            wd = {"voice": float(w[0]), "gaming": float(w[1]), "be": float(w[2])}
            out.append((f"wrr{w[0]}-{w[1]}-{w[2]}/{inner}", SchedConfig("wrr", inner, weight=wd)))
        for o in orders:
            for fl in floors:
                nm = f"pq-{''.join(c[0] for c in o)}{'-floor' if fl else ''}/{inner}"
                out.append((nm, SchedConfig("pq", inner, order=tuple(o), starvation_floor=fl)))
    return out


if __name__ == "__main__":
    for n, c in catalogue():
        print(f"{n:22s} {c.label}")
    print(len(catalogue()), "schedulers")
