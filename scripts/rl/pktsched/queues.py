"""One queue: within-queue ordering (§5) with optional AQM add-on (EDF-drop, RED, CoDel).

The spec's red-black tree keyed by (key, global arrival seq) is only ever used for insert and
extract-min, so a binary heap on the same unique (key, seq) tuple gives the identical order.
"""
from __future__ import annotations

import heapq
import math

KEY_FIFO, KEY_EDF, KEY_SPF = 0, 1, 2
KEY_MODES = {"fifo": KEY_FIFO, "edf": KEY_EDF, "spf": KEY_SPF}

# drop causes (output code)
CAUSE_NONE, CAUSE_BUCKET, CAUSE_BUFFER, CAUSE_RED, CAUSE_CODEL, CAUSE_DEADLINE = 0, 1, 2, 3, 4, 5
CAUSE_NAMES = {CAUSE_BUCKET: "bucket", CAUSE_BUFFER: "buffer", CAUSE_RED: "red",
               CAUSE_CODEL: "codel", CAUSE_DEADLINE: "deadline"}

DROPPED = -1   # dequeue() return value: one packet dropped, caller must re-select


class Queue:
    __slots__ = ("qid", "cls", "index", "cap", "key_mode", "heap", "n", "bytes",
                 "size", "t_enq", "deadline")

    def __init__(self, qid, cls, index, cap, ordering, size, t_enq, deadline):
        self.qid, self.cls, self.index, self.cap = qid, cls, index, cap
        self.key_mode = KEY_MODES[ordering]
        self.heap = []
        self.n = 0
        self.bytes = 0
        self.size, self.t_enq, self.deadline = size, t_enq, deadline

    # --- enqueue ---------------------------------------------------------
    def admit(self, idx, now, rng):
        """AQM enqueue-time decision; return a drop cause or CAUSE_NONE. Base: none."""
        return CAUSE_NONE

    def push(self, idx, seq):
        m = self.key_mode
        if m == KEY_FIFO:
            key = seq
        elif m == KEY_EDF:
            key = self.deadline[idx]
        else:
            key = self.size[idx]
        heapq.heappush(self.heap, (key, seq, idx))
        self.n += 1
        self.bytes += self.size[idx]

    # --- dequeue ---------------------------------------------------------
    def head(self):
        return self.heap[0][2] if self.heap else None

    def _pop(self):
        idx = heapq.heappop(self.heap)[2]
        self.n -= 1
        self.bytes -= self.size[idx]
        return idx

    def dequeue(self, now, drop):
        """Return the packet index to transmit, DROPPED (one packet dropped, re-select), or None (empty)."""
        if not self.heap:
            return None
        return self._pop()


class EdfDropQueue(Queue):
    """§5 EDF-drop: at dequeue a head whose deadline has passed (now > d) is dropped and the next head is
    considered (same queue)."""
    __slots__ = ()

    def dequeue(self, now, drop):
        # 2026-10-13: ONE late head is dropped per selection and the scheduler re-selects (outer rule, then inner rule),
        # exactly as the BPF qdisc does (its dequeue loop drops the head and `continue`s with outer_pick + inner_pick,
        # whose round-robin pointer has already moved past this queue). Before, the simulator dropped every late head of
        # this queue and sent the next one from the same queue; the audit replay of 13 Oct showed the difference
        # (4 queues per class + round robin + drop-late: 68 % of voice decisions agreed; 1 queue per class: 98.5 %).
        if not self.heap:
            return None
        idx = self._pop()
        if now > self.deadline[idx]:
            drop(idx, now, CAUSE_DEADLINE)
            return DROPPED
        return idx


class RedQueue(Queue):
    """§5 RED (Floyd & Jacobson 1993) with §11 details: avg updated at every arrival with the instantaneous
    queue length (no idle correction), weight 2^-9, count since last drop, p_a = p_b / (1 - count p_b)."""
    __slots__ = ("avg", "count", "wq", "max_p", "min_th", "max_th")

    def __init__(self, *a, wq, max_p, min_frac, max_frac):
        super().__init__(*a)
        self.avg = 0.0
        self.count = -1
        self.wq, self.max_p = wq, max_p
        self.min_th = min_frac * self.cap
        self.max_th = max_frac * self.cap

    def admit(self, idx, now, rng):
        self.avg = (1.0 - self.wq) * self.avg + self.wq * self.n
        avg = self.avg
        if avg >= self.max_th:
            self.count = 0
            return CAUSE_RED
        if avg >= self.min_th:
            self.count += 1
            pb = self.max_p * (avg - self.min_th) / (self.max_th - self.min_th)
            den = 1.0 - self.count * pb
            pa = 1.0 if den <= 0 else min(1.0, pb / den)
            if rng.random() < pa:
                self.count = 0
                return CAUSE_RED
            return CAUSE_NONE
        self.count = -1
        return CAUSE_NONE


class CodelQueue(Queue):
    """§5 CoDel (RFC 8289 state machine; target 5 ms, interval 100 ms, control law interval/sqrt(count)),
    with the §11 restriction: at most one drop per dequeue attempt, then the scheduler re-selects."""
    __slots__ = ("target", "interval", "mtu", "first_above_time", "drop_next", "count", "lastcount",
                 "dropping", "pending")

    def __init__(self, *a, target, interval, mtu):
        super().__init__(*a)
        self.target, self.interval, self.mtu = target, interval, mtu
        self.first_above_time = 0.0
        self.drop_next = 0.0
        self.count = 0
        self.lastcount = 0
        self.dropping = False
        self.pending = False

    def _control_law(self, t):
        return t + self.interval / math.sqrt(self.count)

    def _dodequeue(self, now):
        """RFC 8289 dodequeue(): pop the head and decide ok_to_drop (sojourn above target for interval)."""
        idx = self._pop()
        sojourn = now - self.t_enq[idx]
        ok = False
        if sojourn < self.target or self.bytes <= self.mtu:
            self.first_above_time = 0.0
        elif self.first_above_time == 0.0:
            self.first_above_time = now + self.interval
        elif now >= self.first_above_time:
            ok = True
        return idx, ok

    def dequeue(self, now, drop):
        """RFC 8289 dequeue() split at each drop (§11: one drop per attempt). The RFC's drop loop
            drop(p); ++count; p = dodequeue(); if (!ok) dropping = false; else drop_next = control_law(drop_next)
        is resumed at the next attempt on this queue via `pending`, so the sequence of state updates is the
        RFC's; only the time of the next dodequeue moves (the scheduler may serve other queues first)."""
        if not self.heap:
            self.first_above_time = 0.0       # RFC: dodequeue() on an empty queue -> ok_to_drop false
            self.dropping = False
            self.pending = False
            return None
        idx, ok = self._dodequeue(now)
        if self.pending == 2:                  # RFC entering branch: the packet after the first drop is
            self.pending = False               # dequeued and delivered unconditionally
            return idx
        if self.pending:                       # second half of the RFC drop-loop body
            self.pending = False
            if not ok:
                self.dropping = False
                return idx
            self.drop_next = self._control_law(self.drop_next)
            if now >= self.drop_next:          # RFC while-condition re-checked with the same packet
                return self._drop_in_loop(idx, now, drop)
            return idx
        if self.dropping:
            if not ok:
                self.dropping = False
                return idx
            if now >= self.drop_next:
                return self._drop_in_loop(idx, now, drop)
            return idx
        if ok:
            drop(idx, now, CAUSE_CODEL)
            self.dropping = True
            delta = self.count - self.lastcount
            self.count = 1
            if delta > 1 and now - self.drop_next < 16 * self.interval:
                self.count = delta
            self.drop_next = self._control_law(now)
            self.lastcount = self.count
            self.pending = 2
            return DROPPED
        return idx

    def _drop_in_loop(self, idx, now, drop):
        drop(idx, now, CAUSE_CODEL)
        self.count += 1
        self.pending = True
        return DROPPED


def make_queue(cfg, cls, index, qid, size, t_enq, deadline):
    cc = cfg.classes[cls]
    args = (qid, cls, index, cfg.queue_cap(cls), cc.ordering, size, t_enq, deadline)
    if cc.aqm is None:
        return Queue(*args)
    if cc.aqm == "edf_drop":
        return EdfDropQueue(*args)
    if cc.aqm == "red":
        return RedQueue(*args, wq=cfg.red_wq, max_p=cfg.red_max_p, min_frac=cfg.red_min_frac,
                        max_frac=cfg.red_max_frac)
    if cc.aqm == "codel":
        return CodelQueue(*args, target=cfg.codel_target_s, interval=cfg.codel_interval_s, mtu=cfg.l_max_bytes)
    raise ValueError(cc.aqm)
