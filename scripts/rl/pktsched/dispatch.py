"""Dispatch (spec §3): choose one of a class's N_c > 1 queues for an arriving packet.

Objects of this module are only ever created for classes with N_c > 1 (instance counter used by
the N=1 test).
"""
from __future__ import annotations


class Dispatcher:
    instances = 0          # number of dispatcher objects ever created (test 8)

    def __init__(self, queues):
        Dispatcher.instances += 1
        self.queues = queues
        self.N = len(queues)

    def choose(self, now, idx):
        raise NotImplementedError

    def on_serve(self, q, length, now):
        pass


class RRDispatch(Dispatcher):
    """Per-class counter: packet k of the class goes to queue k mod N_c."""

    def __init__(self, queues):
        super().__init__(queues)
        self.k = 0

    def choose(self, now, idx, nflows=None):
        q = self.k % self.N
        self.k += 1
        return q


def _argmin(vals, nflows):
    """lowest value; ties -> fewest flows assigned (per-flow granularity only, SPEC §11), then lowest index"""
    best = 0
    for i in range(1, len(vals)):
        if vals[i] < vals[best] or (nflows is not None and vals[i] == vals[best] and nflows[i] < nflows[best]):
            best = i
    return best


class JSQPackets(Dispatcher):
    def choose(self, now, idx, nflows=None):
        return _argmin([q.n for q in self.queues], nflows)


class JSQBytes(Dispatcher):
    def choose(self, now, idx, nflows=None):
        return _argmin([q.bytes for q in self.queues], nflows)


class LEW(Dispatcher):
    """Least expected wait: argmin queued_bytes / r_q, ties lowest index.

    mode 'ewma' (spec §3 as amended in §11): per queue, on every packet served from it
        svc_B <- svc_B * max(0, 1 - dt/tau) + L   (dt since that queue's last service)
    and at comparison time svc_B is decayed to now by the same factor; r_q = max(svc_B / tau, floor),
    floor = 1 % of C in bytes/s.
    mode 'nominal' (NOT in the spec; reference only): r_q = C/8 * the queue's configured inner-rule
    share (w_q / sum w for WRR, 1/N otherwise). Used to show LEW == JSQ-b exactly at equal rates.
    """

    def __init__(self, queues, C_bps, tau, floor_frac, mode, shares=None):
        super().__init__(queues)
        self.tau = tau
        self.floor = floor_frac * C_bps / 8.0
        self.mode = mode
        self.svc = [0.0] * self.N
        self.last = [0.0] * self.N
        if mode == "nominal":
            sh = shares if shares is not None else [1.0] * self.N
            tot = float(sum(sh))
            self.nominal = [C_bps / 8.0 * s / tot for s in sh]

    def rate(self, q, now):
        if self.mode == "nominal":
            return self.nominal[q]
        f = 1.0 - (now - self.last[q]) / self.tau
        s = self.svc[q] * f if f > 0.0 else 0.0
        r = s / self.tau
        return r if r > self.floor else self.floor

    def choose(self, now, idx, nflows=None):
        qs = self.queues
        return _argmin([qs[i].bytes / self.rate(i, now) for i in range(self.N)], nflows)

    def on_serve(self, q, length, now):
        f = 1.0 - (now - self.last[q]) / self.tau
        self.svc[q] = (self.svc[q] * f if f > 0.0 else 0.0) + length
        self.last[q] = now


class PerFlow:
    """Per-flow granularity: a flow chooses once (by the wrapped rule, at its first dispatched packet)
    and keeps that queue. Ties of the wrapped rule go to the queue with the fewest flows assigned (SPEC §11)."""

    def __init__(self, inner_dispatcher, flow_of):
        self.d = inner_dispatcher
        self.flow_of = flow_of
        self.assign = {}
        self.nflows = [0] * inner_dispatcher.N        # flows assigned per queue: tie-break (SPEC §11)

    def choose(self, now, idx):
        f = self.flow_of[idx]
        q = self.assign.get(f)
        if q is None:
            q = self.d.choose(now, idx, self.nflows)
            self.assign[f] = q
            self.nflows[q] += 1
        return q

    def on_serve(self, q, length, now):
        self.d.on_serve(q, length, now)


def make_dispatcher(cfg, cls, queues, flow_of):
    cc = cfg.classes[cls]
    name = cc.dispatch
    if name == "rr":
        d = RRDispatch(queues)
    elif name == "jsq_p":
        d = JSQPackets(queues)
    elif name == "jsq_b":
        d = JSQBytes(queues)
    elif name == "lew":
        shares = list(cc.wrr_weights) if cc.inner == "wrr" else None
        d = LEW(queues, cfg.C_bps, cfg.lew_tau_s, cfg.lew_floor_frac, cfg.lew_rate, shares)
    else:
        raise ValueError(name)
    if cc.granularity == "flow":
        return PerFlow(d, flow_of)
    return d
