"""Inner rule (spec §4): pick one non-empty queue of a class with N_c > 1.

Interface: select() -> queue index (at least one queue non-empty; may update state that only depends
on the choice), peek() -> the same choice without any state change (used by EDF across classes),
served(q, length) after a packet of `length` bytes was transmitted from q.
Objects are only created for classes with N_c > 1 (instance counter used by test 8).
"""
from __future__ import annotations


class InnerRule:
    instances = 0

    def __init__(self, queues):
        InnerRule.instances += 1
        self.queues = queues
        self.N = len(queues)

    def peek(self):
        return self.select()

    def served(self, q, length):
        pass

    def dropped(self, q):
        """a dequeue-time drop from queue q (2026-10-13): the qdisc's inner_pick(commit) has already advanced its state"""
        pass


class InnerRR(InnerRule):
    """Next non-empty queue after the last served one (per-class pointer; initially before queue 0)."""

    def __init__(self, queues):
        super().__init__(queues)
        self.last = -1

    def select(self):
        N, qs = self.N, self.queues
        for k in range(1, N + 1):
            q = (self.last + k) % N
            if qs[q].n:
                return q
        raise RuntimeError("inner RR: no backlogged queue")

    def served(self, q, length):
        self.last = q

    def dropped(self, q):                                          # BPF inner_pick(commit=true) moved rr_ptr past q
        self.last = q


class InnerLQF(InnerRule):
    """Most queued bytes; ties lowest index."""

    def select(self):
        best, bv = -1, -1
        for i, q in enumerate(self.queues):
            if q.n and q.bytes > bv:
                best, bv = i, q.bytes
        return best


class InnerOHOL(InnerRule):
    """Head packet (per the queue's ordering) with the earliest enqueue time; exact time ties go to the earlier
    arrival (packet index = arrival order), as at nanosecond resolution on the testbed (SPEC §11 2026-10-05: packets
    of one gaming frame share one schedule timestamp, and "lowest queue index" scrambled their order)."""

    def select(self):
        best, bv = -1, None
        for i, q in enumerate(self.queues):
            if q.n:
                idx = q.heap[0][2]
                t = (q.t_enq[idx], idx)
                if bv is None or t < bv:
                    best, bv = i, t
        return best


class InnerDRR(InnerRule):
    """WRR as deficit round robin (Shreedhar & Varghese) with fixed weights: quantum_q = w_q * l_max bytes
    (weights normalised so the smallest is 1). A queue's deficit grows by its quantum when its turn
    starts, it sends head packets while head size <= deficit, and its deficit resets to 0 when it empties.
    Decisions are made one packet at a time, which gives the same sequence as the classic loop."""

    def __init__(self, queues, weights, l_max):
        super().__init__(queues)
        wmin = float(min(weights))
        self.quantum = [float(w) / wmin * l_max for w in weights]
        self.deficit = [0.0] * self.N
        self.ptr = 0
        self.fresh = True          # the quantum for the current turn of queue ptr has not been added yet

    def _run(self, deficit, ptr, fresh):
        qs = self.queues
        guard = 0
        while True:
            q = qs[ptr]
            if not q.n:
                deficit[ptr] = 0.0
                ptr = (ptr + 1) % self.N
                fresh = True
            else:
                if fresh:
                    deficit[ptr] += self.quantum[ptr]
                    fresh = False
                if q.size[q.heap[0][2]] <= deficit[ptr]:
                    return ptr, deficit, ptr, fresh
                ptr = (ptr + 1) % self.N
                fresh = True
            guard += 1
            if guard > 10 ** 6:
                raise RuntimeError("DRR did not terminate")

    def select(self):
        q, self.deficit, self.ptr, self.fresh = self._run(self.deficit, self.ptr, self.fresh)
        return q

    def peek(self):
        q, _, _, _ = self._run(list(self.deficit), self.ptr, self.fresh)
        return q

    def served(self, q, length):
        # q == self.ptr (select just positioned the pointer there). If an AQM dropped the head and a
        # larger packet was sent instead, the deficit can go negative; it is reset when the queue empties.
        self.deficit[q] -= length
        if not self.queues[q].n:
            self.deficit[q] = 0.0
            self.ptr = (q + 1) % self.N
            self.fresh = True


def make_inner(cfg, cls, queues):
    cc = cfg.classes[cls]
    if cc.inner == "rr":
        return InnerRR(queues)
    if cc.inner == "lqf":
        return InnerLQF(queues)
    if cc.inner == "ohol":
        return InnerOHOL(queues)
    if cc.inner == "wrr":
        return InnerDRR(queues, cc.wrr_weights, cfg.l_max_bytes)
    raise ValueError(cc.inner)
