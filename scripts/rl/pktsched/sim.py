"""Exact event-driven simulation of the downlink packet-scheduler pipeline (spec §1-§8).

Events: packet arrivals (from the trace), dequeue opportunities (the link is free and something is
queued), PCF control writes (set_bucket at a given time) and optional periodic controller ticks.
At equal times the order is: control writes, then arrivals, then the dequeue opportunity.
"""
from __future__ import annotations

import math
import random
from dataclasses import dataclass, field
from typing import Callable, List, Optional, Sequence, Tuple

import numpy as np

from .bucket import BucketStage, GREEN, YELLOW, RED
from .config import SimConfig, CLASSES, LATENCY_CLASSES
from .dispatch import make_dispatcher
from .inner import make_inner
from .outer import make_outer
from .queues import (make_queue, DROPPED, CAUSE_NONE, CAUSE_BUCKET, CAUSE_BUFFER, CAUSE_NAMES)
from .trace import normalize

INF = math.inf


class InvariantError(AssertionError):
    pass


@dataclass
class Result:
    """Per-packet output, in INPUT order of the trace. NaN = not applicable."""
    arrival: np.ndarray
    flow: np.ndarray
    cls: np.ndarray
    size: np.ndarray
    seq: np.ndarray
    dequeue: np.ndarray          # qdisc dequeue (transmission start) time
    departure: np.ndarray        # dequeue + 8 L / C (end of serialisation at rate C)
    drop_time: np.ndarray
    cause: np.ndarray            # 0 none, 1 bucket, 2 buffer, 3 red, 4 codel, 5 deadline
    queue: np.ndarray            # global queue id, -1 if dropped before dispatch (bucket)
    deadline: np.ndarray         # deadline used by EDF / EDF-drop (NaN if never enqueued)
    send_rank: np.ndarray        # order of transmission, -1 if not transmitted
    queue_map: List[Tuple[int, int]]   # global queue id -> (class, index within class)
    cfg: SimConfig
    t_last_event: float
    still_queued: int
    counters: dict = field(default_factory=dict)

    @property
    def delivered(self):
        return ~np.isnan(self.dequeue)

    @property
    def dropped(self):
        return self.cause > 0

    def cause_name(self, code):
        return CAUSE_NAMES.get(int(code), "none")

    def records(self):
        """List of dicts: flow, seq, size, arrival, departure or drop time, drop cause, queue id."""
        out = []
        for i in range(len(self.arrival)):
            c = int(self.cause[i])
            out.append(dict(flow=int(self.flow[i]), seq=int(self.seq[i]), size=int(self.size[i]),
                            arrival=float(self.arrival[i]),
                            departure=None if c or np.isnan(self.departure[i]) else float(self.departure[i]),
                            drop_time=float(self.drop_time[i]) if c else None,
                            drop_cause=CAUSE_NAMES.get(c), queue=int(self.queue[i])))
        return out


class Simulator:
    def __init__(self, cfg, trace, deadline_override: Optional[Sequence[float]] = None):
        if isinstance(cfg, dict):
            cfg = SimConfig.from_dict(cfg)
        cfg.validate()
        self.cfg = cfg
        tr = normalize(trace)
        self.n = n = len(tr)
        order = np.argsort(tr["arrival_time_s"], kind="stable")      # global arrival sequence = position
        self.order = order
        st = tr[order]
        self.t = st["arrival_time_s"].tolist()
        self.flow = st["flow_id"].tolist()
        self.cls = st["class"].tolist()
        self.size = st["size_bytes"].tolist()
        self.seqf = st["seq_in_flow"].tolist()
        self.deadline_override = None
        if deadline_override is not None:
            d = np.asarray(deadline_override, dtype=float)[order]
            self.deadline_override = d.tolist()

        # outputs (sorted order)
        self.deq = [math.nan] * n
        self.dep = [math.nan] * n
        self.dropt = [math.nan] * n
        self.cause = [0] * n
        self.qid = [-1] * n
        self.dl = [math.nan] * n
        self.rank = [-1] * n
        self.n_sent = 0

        # stages
        self.bucket = BucketStage(cfg.bucket_placement, cfg.buckets) if cfg.bucket_placement else None
        self.queues, self.disp, self.inner, self.queue_map = [], [], [], []
        qid = 0
        nc = cfg.n_classes
        self.nc = nc
        self.gbr = set(cfg.gbr_classes)
        for c in range(nc):
            cc = cfg.classes[c]
            qs = []
            for k in range(cc.n_queues):
                qs.append(make_queue(cfg, c, k, qid, self.size, self.t, self.dl))
                self.queue_map.append((c, k))
                qid += 1
            self.queues.append(qs)
            if cc.n_queues > 1:                                   # §2: steps 3 and 6 only if N_c > 1
                self.disp.append(make_dispatcher(cfg, c, qs, self.flow))
                self.inner.append(make_inner(cfg, c, qs))
            else:
                self.disp.append(None)
                self.inner.append(None)
        flows = {}
        for f, c in zip(self.flow, self.cls):
            flows.setdefault(f, c)
        self.flows = flows
        self.gfbr_flow = {f: cfg.gfbr_flow_bps.get(f, cfg.gfbr_bps.get(c, 0.0)) for f, c in flows.items() if c in self.gbr}
        gsum = {}
        for f, g in self.gfbr_flow.items():
            gsum[flows[f]] = gsum.get(flows[f], 0.0) + g
        self.outer = make_outer(cfg, gsum)
        self.vc_last = {}
        self.class_n = [0] * nc
        self.cls_ids = tuple(range(nc))
        self.total = 0
        self.T_free = -INF
        self.now = -INF
        self.rng = random.Random(cfg.seed)
        self.credit = cfg.credit_s
        self.inv_C8 = 8.0 / cfg.C_bps
        self.pdb = [cfg.pdb_s[c] for c in range(nc)]

    # ------------------------------------------------------------- PCF interface
    def set_bucket(self, placement, target_id, cir_bps, cbs_bytes):
        """Update one bucket in place at the current simulation time; effective for the next packet."""
        if self.bucket is None:
            raise ValueError("no bucket placement configured (cfg.bucket_placement is None)")
        self.bucket.set_bucket(max(self.now, 0.0) if self.now > -INF else 0.0, placement, target_id,
                               cir_bps, cbs_bytes)

    # ------------------------------------------------------------- internals
    def _drop(self, i, now, cause):
        """Dequeue-time drop of an enqueued packet (deadline / codel)."""
        self.cause[i] = cause
        self.dropt[i] = now
        c = self.cls[i]
        self.class_n[c] -= 1
        self.total -= 1

    def _deadline(self, i, now, c):
        if self.deadline_override is not None:
            return self.deadline_override[i], None
        if self.cfg.deadline_mode == "vc" and c in self.gbr:
            f = self.flow[i]
            g = self.gfbr_flow.get(f, 0.0)
            if g <= 0:
                raise ValueError(f"EDF-VC needs a GFBR for GBR flow {f}")
            d = max(now, self.vc_last.get(f, -INF)) + self.size[i] * 8.0 / g
            return d, d
        return now + self.pdb[c], None

    def _arrive(self, i, now):
        c = self.cls[i]
        colour = GREEN
        if self.bucket is not None:
            colour = self.bucket.colour(now, self.flow[i], c, self.size[i])
            if colour == RED:
                self.cause[i] = CAUSE_BUCKET
                self.dropt[i] = now
                return
        d = self.disp[c]
        k = d.choose(now, i) if d is not None else 0
        Q = self.queues[c][k]
        self.qid[i] = Q.qid
        if colour == YELLOW:                                      # 25 Nov 2026 (trTCM): yellow is admitted only while the class backlog is below yellow_frac of its limit
            climit_y = self.cfg.class_limit.get(c, 0)
            fill = (self.class_n[c] / climit_y) if climit_y else (Q.n / Q.cap)
            if fill >= self.cfg.yellow_frac:
                self.cause[i] = CAUSE_BUCKET
                self.dropt[i] = now
                return
        dl, vc = self._deadline(i, now, c)
        cause = Q.admit(i, now, self.rng)
        climit = self.cfg.class_limit.get(c, 0)
        if cause == CAUSE_NONE and (self.class_n[c] >= climit if climit else Q.n >= Q.cap):
            cause = CAUSE_BUFFER
        if cause != CAUSE_NONE:
            self.cause[i] = cause
            self.dropt[i] = now
            return
        self.dl[i] = dl
        if vc is not None:
            self.vc_last[self.flow[i]] = vc
        Q.push(i, i)
        if Q.n > Q.cap and not self.cfg.class_limit.get(c, 0):
            raise InvariantError(f"queue {Q.qid} buffer exceeded: {Q.n} > {Q.cap}")
        # STFQ idle = nothing queued AND the link free (now >= T_free, the qdisc's own link state)
        was_empty = self.total == 0 and now >= self.T_free
        self.total += 1
        self.class_n[c] += 1
        if self.class_n[c] == 1:
            self.outer.on_backlog(c, was_empty)

    def _cand_deadline(self, c):
        inn = self.inner[c]
        k = inn.peek() if inn is not None else 0
        return self.dl[self.queues[c][k].head()]

    def _dequeue(self, now):
        class_n = self.class_n
        while self.total > 0:
            bl = [c for c in self.cls_ids if class_n[c]]
            c = self.outer.select(bl, self._cand_deadline) if len(bl) > 1 else bl[0]
            inn = self.inner[c]
            k = inn.select() if inn is not None else 0
            Q = self.queues[c][k]
            i = Q.dequeue(now, self._drop)
            if i is None or i == DROPPED:
                if i == DROPPED and inn is not None:
                    inn.dropped(k)            # 2026-10-13: as the qdisc, the inner pointer has moved past this queue
                continue                      # queue emptied by drops / one CoDel or deadline drop: re-select (§11)
            L = self.size[i]
            s = L * self.inv_C8
            tf = self.T_free
            lo = now - self.credit
            self.T_free = (tf if tf > lo else lo) + s
            self.deq[i] = now
            self.dep[i] = now + s
            self.rank[i] = self.n_sent
            self.n_sent += 1
            class_n[c] -= 1
            self.total -= 1
            if inn is not None:
                inn.served(k, L)
            self.outer.served(c, L, class_n[c] > 0)
            d = self.disp[c]
            if d is not None:
                d.on_serve(k, L, now)
            return

    # ------------------------------------------------------------- main loop
    def run(self, controls: Sequence = (), tick: Optional[Tuple[float, Callable]] = None) -> Result:
        """controls: [(t, placement, target_id, cir_bps, cbs_bytes), ...] applied at time t.
        tick: (period_s, fn) -> fn(sim, t) is called at t = period, 2 period, ... while traffic remains;
        fn may call sim.set_bucket(...)."""
        ctrl = sorted(controls, key=lambda x: x[0])
        nc = len(ctrl)
        j = 0
        tick_t = tick[0] if tick else INF
        t_end = self.cfg.t_end if self.cfg.t_end is not None else INF
        tarr = self.t
        n = self.n
        i = 0
        while True:
            ta = tarr[i] if i < n else INF
            tc = ctrl[j][0] if j < nc else INF
            if self.total > 0:
                td = self.T_free if self.T_free > self.now else self.now
            else:
                td = INF
            tt = tick_t if (i < n or self.total > 0) else INF
            t = min(ta, tc, td, tt)
            if t == INF or t > t_end:
                break
            if tc <= t:
                self.now = max(self.now, t)
                _, pl, tgt, cir, cbs = ctrl[j]
                self.set_bucket(pl, tgt, cir, cbs)
                j += 1
            elif tt <= t:
                self.now = max(self.now, t)
                tick[1](self, t)
                tick_t += tick[0]
            elif ta <= t:
                self.now = t
                self._arrive(i, t)
                i += 1
            else:
                self.now = td
                self._dequeue(td)
        self.n_arrived = i
        res = self._result()
        if self.cfg.check_invariants:
            check_invariants(res, n_arrived=i)
        return res

    def _result(self) -> Result:
        n = self.n
        inv = np.empty(n, dtype=np.int64)
        inv[self.order] = np.arange(n)                  # sorted position of input packet
        def back(lst, dt=float):
            return np.asarray(lst, dtype=dt)[inv]
        still = sum(q.n for qs in self.queues for q in qs)
        if still != self.total:
            raise InvariantError(f"backlog counter {self.total} != queued packets {still}")
        counters = {"n_arrived": getattr(self, "n_arrived", n)}
        return Result(arrival=back(self.t), flow=back(self.flow, np.int64), cls=back(self.cls, np.int64),
                      size=back(self.size, np.int64), seq=back(self.seqf, np.int64),
                      dequeue=back(self.deq), departure=back(self.dep), drop_time=back(self.dropt),
                      cause=back(self.cause, np.int64), queue=back(self.qid, np.int64),
                      deadline=back(self.dl), send_rank=back(self.rank, np.int64),
                      queue_map=list(self.queue_map), cfg=self.cfg,
                      t_last_event=self.now, still_queued=still, counters=counters)


# ----------------------------------------------------------------- invariants
def check_invariants(res: Result, n_arrived: Optional[int] = None, tol: float = 1e-9):
    n = len(res.arrival)
    delivered = res.delivered
    dropped = res.dropped
    if np.any(delivered & dropped):
        raise InvariantError("a packet is both delivered and dropped")
    n_in = n if n_arrived is None else n_arrived
    if n_in != int(delivered.sum()) + int(dropped.sum()) + res.still_queued:
        raise InvariantError(f"conservation: in {n_in} != delivered {int(delivered.sum())} + dropped "
                             f"{int(dropped.sum())} + queued {res.still_queued}")
    if np.any(res.dequeue[delivered] < res.arrival[delivered]):
        raise InvariantError("a packet departed before it arrived")
    if np.any(res.drop_time[dropped] < res.arrival[dropped]):
        raise InvariantError("a packet was dropped before it arrived")
    # link: for consecutive transmissions i < j (by send order),
    #   sum_{k=i}^{j-1} 8 L_k / C <= d_j - d_i + B_link
    # (derived from T_free <- max(T_free, now - B) + s and d_j >= T_free); checked for ALL pairs in O(n)
    # with a running minimum of (S_i - d_i), S = exclusive prefix sum of service times.
    idx = np.where(delivered)[0]
    if len(idx):
        o = idx[np.argsort(res.send_rank[idx], kind="stable")]
        d = res.dequeue[o]
        if np.any(np.diff(d) < 0):
            raise InvariantError("dequeue times not monotone in send order")
        s = res.size[o] * 8.0 / res.cfg.C_bps
        S = np.concatenate(([0.0], np.cumsum(s)[:-1]))
        x = S - d
        excess = np.max(x - np.minimum.accumulate(x))
        bound = res.cfg.credit_s + tol * max(1.0, float(d[-1]))
        if excess > bound:
            raise InvariantError(f"link faster than C beyond credit: excess {excess} > {bound}")
    # per-queue buffer: replay occupancy over time from enqueue/leave events
    enq = (res.queue >= 0) & ~np.isin(res.cause, [1, 2, 3])      # actually enqueued
    if np.any(enq):
        leave = np.where(delivered, res.dequeue, np.where(dropped, res.drop_time, np.inf))
        qids = res.queue[enq]
        ta = res.arrival[enq]
        tl = leave[enq]
        for q in np.unique(qids):
            m = qids == q
            c, _k = res.queue_map[q]
            cap = res.cfg.class_limit.get(c, 0) or res.cfg.queue_cap(c)
            # +1 at arrival, -1 at leave; at equal times process leaves first only if leave < arrival
            # (arrivals are processed before the dequeue at the same instant, so +1 first)
            ev_t = np.concatenate((ta[m], tl[m]))
            ev_v = np.concatenate((np.ones(m.sum(), np.int64), -np.ones(m.sum(), np.int64)))
            ev_o = np.concatenate((np.zeros(m.sum(), np.int64), np.ones(m.sum(), np.int64)))
            od = np.lexsort((ev_o, ev_t))
            occ = np.cumsum(ev_v[od])
            if occ.max() > cap:
                raise InvariantError(f"queue {q} buffer exceeded in replay: {occ.max()} > {cap}")


def simulate(trace, cfg, controls=(), tick=None, deadline_override=None) -> Result:
    """Run one config on one trace. See Simulator.run for controls / tick."""
    return Simulator(cfg, trace, deadline_override=deadline_override).run(controls=controls, tick=tick)
