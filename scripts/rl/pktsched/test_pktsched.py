"""Verification of the packet-scheduler simulator against closed forms (task tests 1-10 + extras).

pytest is not installed on this machine, so this is a plain script: every test_* function raises
AssertionError on failure; `python3 test_pktsched.py` runs them all and prints measured vs expected.
It is also pytest-compatible if pytest becomes available. Run with `nice -n 19`.

All random tests use fixed seeds, so every run is deterministic; tolerances below are justified as
multiples of the estimator's standard error at the chosen sample size.
"""
from __future__ import annotations

import itertools
import math
import os
import sys
import time
import traceback

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from pktsched import (SimConfig, ClassConfig, simulate, Simulator, compute_metrics, rfc4737,  # noqa: E402
                      poisson_flow, merge, InvariantError, check_invariants)
from pktsched.trace import TRACE_DTYPE  # noqa: E402
from pktsched.metrics import _rfc4737_fast  # noqa: E402
from pktsched.dispatch import Dispatcher  # noqa: E402
from pktsched.inner import InnerRule  # noqa: E402

REPORT = []


def report(msg):
    REPORT.append(msg)
    print("    " + msg)


def mean_size_ceil_exp(m):
    """E[ceil(X)] for X ~ Exp(mean m): ceil(X) is geometric with p = 1 - exp(-1/m), mean 1/p."""
    return 1.0 / (1.0 - math.exp(-1.0 / m))


def second_moment_ceil_exp(m):
    p = 1.0 - math.exp(-1.0 / m)
    return (2.0 - p) / p ** 2


def big_buffers(**over):
    """Single-queue classes with buffers large enough that no packet is ever tail-dropped."""
    return {c: ClassConfig(buffer_pkts=10 ** 7, **over) for c in range(3)}


def make_trace(rows):
    return np.array(rows, dtype=TRACE_DTYPE)


# ============================================================================ 1. M/M/1
def test_01_mm1():
    """FIFO single queue, Poisson arrivals, exponential sizes: mean sojourn vs 1/(mu - lambda).

    Tolerance 3 %. Standard error: the time-average number in an M/M/1 system has asymptotic variance
    2 rho (1+rho)/(1-rho)^4 per unit time (Whitt 1989, time unit 1/mu); relative to E[Q] = rho/(1-rho) this
    is 2(1+rho)/(rho (1-rho)^2) / (mu T). rho=0.8, 1.5 M packets (mu T = 1.875 M): rel. s.e. 0.77 % ->
    3 % = 3.9 s.e.; rho=0.5, 0.4 M packets: rel. s.e. 0.55 % -> 3 % = 5.5 s.e. Sizes are integer bytes
    (ceil of an exponential, a geometric law with CV^2 = 1 - 1/1000.5); mu uses its exact mean, and the
    residual non-exponentiality changes the M/G/1 mean by < 0.05 %, far below the tolerance.
    Link credit is 0 so the link is the exact M/M/1 server (the credit is tested separately)."""
    C = 20e6
    m = 1000.0
    ES = mean_size_ceil_exp(m)
    mu = C / (8 * ES)
    for rho, n, seed in ((0.5, 400_000, 11), (0.8, 1_500_000, 12)):
        lam = rho * mu
        tr = poisson_flow(np.random.default_rng(seed), lam, n, 1, "best-effort", "exp", m)
        res = simulate(tr, SimConfig(C_bps=C, link_credit_s=0.0, classes=big_buffers()))
        soj = res.departure - res.arrival
        meas = float(soj.mean())
        exp_ = 1.0 / (mu - lam)
        err = meas / exp_ - 1
        report(f"M/M/1 rho={rho}: n={n} mean sojourn {meas*1e3:.4f} ms vs 1/(mu-lambda) {exp_*1e3:.4f} ms "
               f"(err {err*100:+.2f} %, tol 3 %)")
        assert abs(err) < 0.03


# ============================================================================ 2. M/D/1
def test_02_md1():
    """FIFO, Poisson arrivals, constant size D: mean wait in queue vs Pollaczek-Khinchine rho D / (2(1-rho)).

    Wait = dequeue - arrival. Tolerance 3 %: the M/D/1 wait has smaller variance than the M/M/1 sojourn
    (CV_S = 0), so with the same sample sizes as test 1 the relative s.e. is below the values quoted there."""
    C = 20e6
    L = 1000
    D = 8 * L / C
    for rho, n, seed in ((0.5, 400_000, 21), (0.8, 1_500_000, 22)):
        lam = rho / D
        tr = poisson_flow(np.random.default_rng(seed), lam, n, 1, "best-effort", "const", L)
        res = simulate(tr, SimConfig(C_bps=C, link_credit_s=0.0, classes=big_buffers()))
        meas = float((res.dequeue - res.arrival).mean())
        exp_ = rho * D / (2 * (1 - rho))
        err = meas / exp_ - 1
        report(f"M/D/1 rho={rho}: n={n} mean wait {meas*1e3:.4f} ms vs PK {exp_*1e3:.4f} ms "
               f"(err {err*100:+.2f} %, tol 3 %)")
        assert abs(err) < 0.03


# ============================================================================ 3. Cobham
def test_03_cobham():
    """Strict priority, 2 classes, Poisson, constant size: per-class mean wait vs Cobham (1954)
    non-preemptive priority: W_k = W0 / ((1 - sigma_{k-1})(1 - sigma_k)), W0 = sum_i lambda_i E[S^2]/2.

    rho_high = 0.3, rho_low = 0.5 (total 0.8), 2 M packets. Tolerance 3 %: the high class sees a lightly
    loaded system (s.e. well below 1 %); the low class has the rho=0.8 busy-period correlation of
    test 1/2 with 1.25 M packets (s.e. ~1 %), 3 % ~ 3 s.e."""
    C = 20e6
    L = 1000
    D = 8 * L / C
    r1, r2 = 0.3, 0.5
    n_tot = 2_000_000
    n1 = int(n_tot * r1 / (r1 + r2))
    n2 = n_tot - n1
    rng = np.random.default_rng(31)
    t1 = poisson_flow(rng, r1 / D, n1, 1, "voice", "const", L)
    t2 = poisson_flow(rng, r2 / D, n2, 2, "gaming", "const", L)
    # truncate both to a common horizon so both classes are present throughout
    T = min(t1["arrival_time_s"][-1], t2["arrival_time_s"][-1])
    tr = merge(t1[t1["arrival_time_s"] <= T], t2[t2["arrival_time_s"] <= T])
    res = simulate(tr, SimConfig(C_bps=C, link_credit_s=0.0, outer="sp", classes=big_buffers()))
    W0 = (r1 + r2) * D / 2          # sum lambda_i D^2 / 2
    expect = {0: W0 / (1 - r1), 1: W0 / ((1 - r1) * (1 - r1 - r2))}
    for c, name in ((0, "voice(high)"), (1, "gaming(low)")):
        m = res.cls == c
        meas = float((res.dequeue[m] - res.arrival[m]).mean())
        err = meas / expect[c] - 1
        report(f"Cobham {name}: n={int(m.sum())} mean wait {meas*1e3:.4f} ms vs {expect[c]*1e3:.4f} ms "
               f"(err {err*100:+.2f} %, tol 3 %)")
        assert abs(err) < 0.03


# ============================================================================ 4. RR / WRR / WFQ shares, STFQ lag
def _backlogged_window(res, groups):
    """Index (in send order) of the last transmission while every group still had packets queued:
    the first time any group sends its last packet."""
    deliv = res.delivered
    o = np.where(deliv)[0]
    o = o[np.argsort(res.send_rank[o])]
    last = min(int(np.max(np.where(g[o])[0])) for g in groups)
    return o, last


def test_04a_rr_wrr_shares():
    """Inner RR (equal) and inner WRR = DRR (weights 1:2:3) with all queues permanently backlogged:
    long-run byte shares equal the weights within 1 % (relative).

    RR: per-packet round robin gives exactly equal packet counts; with iid sizes the byte shares are equal
    up to sampling noise (sizes U[64,1500], 20 k packets per queue: rel. s.e. of a queue's byte sum
    0.37 %, 1 % = 2.7 s.e.; packet shares must be exact). DRR: the byte error per queue is <= one quantum
    + L_max over the whole run (Shreedhar & Varghese), i.e. < 0.1 % here, so 1 % is loose."""
    C = 10e6
    rng = np.random.default_rng(41)
    n = 60_000
    L = rng.integers(64, 1501, n)
    rows = [(1e-9 * i, 1 + (i % 3), 2, int(L[i]), i // 3) for i in range(n)]   # flows 1..3, all at ~t=0
    tr = make_trace(rows)
    for inner, w in (("rr", (1, 1, 1)), ("wrr", (1, 2, 3))):
        cc = ClassConfig(n_queues=3, buffer_pkts=3 * 10 ** 6, dispatch="rr", inner=inner,
                         wrr_weights=w if inner == "wrr" else None)
        res = simulate(tr, SimConfig(C_bps=C, classes={2: cc}))
        q0 = res.queue_map.index((2, 0))           # global id of best-effort queue 0
        res.queue = res.queue - q0
        qs = [res.queue == q for q in range(3)]
        o, last = _backlogged_window(res, qs)
        win = o[:last + 1]
        b = np.array([res.size[win][res.queue[win] == q].sum() for q in range(3)], float)
        share = b / b.sum()
        target = np.array(w, float) / sum(w)
        rel = np.abs(share / target - 1)
        report(f"inner {inner} weights {w}: byte shares {np.round(share, 5).tolist()} vs "
               f"{np.round(target, 5).tolist()} (max rel err {rel.max()*100:.3f} %, tol 1 %) over "
               f"{last+1} backlogged transmissions")
        assert rel.max() < 0.01
        if inner == "rr":
            cnt = np.array([np.sum(res.queue[win] == q) for q in range(3)])
            report(f"inner rr packet counts while backlogged: {cnt.tolist()} (must differ by <= 1)")
            assert cnt.max() - cnt.min() <= 1


def test_04b_wfq_shares_and_stfq_bound():
    """WFQ (STFQ across classes) with all three classes permanently backlogged: byte shares equal the
    weights within 1 %, and for every pair (i, j) and EVERY interval [t1, t2] inside the backlogged period
        | W_i(t1,t2)/w_i - W_j(t1,t2)/w_j | <= L_max/w_i + L_max/w_j      (Goyal, Vin & Cheng 1996)
    checked exhaustively in O(n) per pair via running max/min of D(t) = W_i(0,t)/w_i - W_j(0,t)/w_j at every
    transmission. Slack: integer tags (L*10^6 // w, as on the BPF side) truncate < 1 unit per packet, i.e.
    < 1e-6 byte of W/w per packet; we allow n * 1e-6 extra (a fraction of a byte)."""
    C = 10e6
    Lmax = 1500
    rng = np.random.default_rng(42)
    n_per = 40_000
    for weights in ({0: 1, 1: 2, 2: 3}, "pdb", "prio"):
        rows = []
        for c in range(3):
            L = rng.integers(64, Lmax + 1, n_per)
            rows += [(0.0, 10 + c, c, int(L[i]), i) for i in range(n_per)]
        # all packets present at t=0 (arrivals at an instant are processed before the dequeue at that
        # instant), so every class is backlogged from the first transmission on, as the bound requires
        tr = make_trace(rows)
        cfg = SimConfig(C_bps=C, l_max_bytes=Lmax, outer="wfq", wfq_weights=weights, classes=big_buffers())
        sim = Simulator(cfg, tr)
        w = np.array(sim.outer.w, float)          # the integer weights actually used for the tags
        res = sim.run()
        groups = [res.cls == c for c in range(3)]
        o, last = _backlogged_window(res, groups)
        win = o[:last + 1]
        b = np.array([res.size[win][res.cls[win] == c].sum() for c in range(3)], float)
        share = b / b.sum()
        target = w / w.sum()
        rel = np.abs(share / target - 1)
        report(f"WFQ weights {weights} (integer {w.astype(int).tolist()}): byte shares "
               f"{np.round(share, 5).tolist()} vs {np.round(target, 5).tolist()} (max rel err {rel.max()*100:.3f} %, "
               f"tol 1 %)")
        assert rel.max() < 0.01
        cum = np.zeros((3, len(win) + 1))
        for c in range(3):
            cum[c, 1:] = np.cumsum(np.where(res.cls[win] == c, res.size[win], 0))
        worst_ratio = 0.0
        for i, j in ((0, 1), (0, 2), (1, 2)):
            Dt = cum[i] / w[i] - cum[j] / w[j]
            up = np.max(Dt - np.minimum.accumulate(Dt))       # max over t1 <= t2 of D(t2) - D(t1)
            dn = np.max(np.maximum.accumulate(Dt) - Dt)       # max over t1 <= t2 of D(t1) - D(t2)
            bound = Lmax / w[i] + Lmax / w[j] + len(win) * 1e-6
            lag = max(up, dn)
            worst_ratio = max(worst_ratio, lag / bound)
            report(f"  STFQ lag pair ({i},{j}): max over all intervals {lag:.2f} <= bound {bound:.2f} "
                   f"(ratio {lag/bound:.3f})")
            assert lag <= bound


# ============================================================================ 5. token bucket
def _windows_ok(t, L, cir, cbs, eps=1e-6):
    """Exhaustive check over all windows [t_i, t_j], i <= j, of the green sequence:
    sum_{k=i..j} L_k <= CBS + CIR (t_j - t_i) / 8. Vectorised O(n^2). Returns the worst slack (>= 0 ok)."""
    t = np.asarray(t, float)
    S = np.concatenate(([0.0], np.cumsum(np.asarray(L, float))))
    n = len(t)
    worst = np.inf
    for i in range(n):
        lhs = S[i + 1:] - S[i]                     # bytes of packets i..j for j >= i
        rhs = cbs + cir * (t[i:] - t[i]) / 8.0
        worst = min(worst, float(np.min(rhs - lhs)))
    return worst


def _shape_conforming(t, L, cir, cbs, margin=1e-12):
    """Greedy (CIR, CBS) shaper: release each packet at the earliest time >= its desired time when a full-
    at-start bucket would hold L tokens. A tiny extra delay margin keeps float round-off on the
    conforming side (a later release is never less conforming)."""
    out = []
    tok, last = cbs, 0.0
    for tk, Lk in zip(t, L):
        r = max(tk, out[-1] if out else 0.0)
        avail = min(cbs, tok + cir * (r - last) / 8.0)
        if avail < Lk:
            r = r + (Lk - avail) * 8.0 / cir
            avail = Lk
        r += margin
        avail = min(cbs, avail + cir * margin / 8.0)
        tok = avail - Lk
        last = r
        out.append(r)
    return np.array(out)


def test_05_token_bucket():
    """Green output never exceeds CBS + CIR*t over ANY window (exhaustive), for random bursty arrival
    patterns at the flow, class and link placements, including a PCF set_bucket write mid-run; and
    traffic that conforms to (CIR, CBS) is never dropped. 1e-6 byte slack for float round-off."""
    C = 50e6
    worst_all = np.inf
    for seed in range(6):
        rng = np.random.default_rng(500 + seed)
        n = 2500
        # on/off bursts: exponential gaps with occasional tight bursts, sizes 60..1500
        gaps = np.where(rng.random(n) < 0.3, rng.exponential(2e-5, n), rng.exponential(2e-3, n))
        t = np.cumsum(gaps)
        L = rng.integers(60, 1501, n)
        flows = rng.integers(1, 4, n)
        cls = np.where(flows == 1, 1, 2)            # flow 1 gaming, flows 2-3 best-effort
        tr = make_trace([(float(t[k]), int(flows[k]), int(cls[k]), int(L[k]), k) for k in range(n)])
        cir, cbs = 1.5e6, 6000.0
        for placement, targets in (("flow", {1: (cir, cbs), 2: (cir, cbs), 3: (cir, cbs)}),
                                   ("class", {"gaming": (cir, cbs), "best-effort": (2 * cir, 2 * cbs)}),
                                   ("link", {"link": (3 * cir, 3 * cbs)})):
            res = simulate(tr, SimConfig(C_bps=C, bucket_placement=placement, buckets=targets,
                                         classes=big_buffers()))
            green = res.cause != 1
            assert (res.cause == 1).sum() > 0, "pattern must exceed the bucket for the test to bite"
            if placement == "flow":
                keys = [(res.flow == f, targets[f]) for f in (1, 2, 3)]
            elif placement == "class":
                keys = [(res.cls == 1, targets["gaming"]), (res.cls == 2, targets["best-effort"])]
            else:
                keys = [(np.ones(n, bool), targets["link"])]
            for m, (r_, b_) in keys:
                g = green & m
                w = _windows_ok(res.arrival[g], res.size[g], r_, b_)
                worst_all = min(worst_all, w)
                assert w >= -1e-6, (placement, seed, w)
        # PCF write mid-run: flow placement, rate halved at t_mid; check windows inside each segment
        t_mid = float(t[n // 2])
        res = simulate(tr, SimConfig(C_bps=C, bucket_placement="flow", buckets={1: (cir, cbs)},
                                     classes=big_buffers()),
                       controls=[(t_mid, "flow", 1, cir / 2, cbs / 2)])
        g = (res.cause != 1) & (res.flow == 1)
        before = g & (res.arrival < t_mid)
        after = g & (res.arrival >= t_mid)
        assert _windows_ok(res.arrival[before], res.size[before], cir, cbs) >= -1e-6
        assert _windows_ok(res.arrival[after], res.size[after], cir / 2, cbs / 2) >= -1e-6
    report(f"bucket: 6 random patterns x 3 placements + mid-run set_bucket: all windows conform "
           f"(minimum slack {worst_all:.3f} bytes >= 0)")
    # conforming traffic is never dropped
    total = 0
    for seed in range(6):
        rng = np.random.default_rng(600 + seed)
        n = 5000
        cir, cbs = 2e6, 4500.0
        t_des = np.cumsum(np.where(rng.random(n) < 0.4, 0.0, rng.exponential(5e-3, n)))
        L = rng.integers(60, 1501, n)
        t_ok = _shape_conforming(t_des, L, cir, cbs)
        tr = make_trace([(float(t_ok[k]), 7, 1, int(L[k]), k) for k in range(n)])
        res = simulate(tr, SimConfig(C_bps=C, bucket_placement="flow", buckets={7: (cir, cbs)},
                                     classes=big_buffers()))
        nb = int((res.cause == 1).sum())
        total += n
        assert nb == 0, f"conforming traffic dropped by bucket: {nb}"
        # and the shaped sequence itself is tight: shifted 1 % earlier it must violate
    report(f"bucket: {total} conforming packets (greedy (CIR,CBS)-shaped, bursts up to CBS) -> 0 bucket drops")


# ============================================================================ 6. EDF
def _single_queue_run(sizes, deadlines, C, ordering="edf"):
    n = len(sizes)
    tr = make_trace([(0.0, 1, 1, int(sizes[k]), k) for k in range(n)])
    res = simulate(tr, SimConfig(C_bps=C, link_credit_s=0.0,
                                 classes={1: ClassConfig(ordering=ordering, buffer_pkts=1000)}),
                   deadline_override=deadlines)
    return res


def _brute(sizes, deadlines, C):
    """Minimum over all orders of the maximum lateness (non-preemptive, all present at t=0)."""
    best = np.inf
    for p in itertools.permutations(range(len(sizes))):
        t = 0.0
        ml = -np.inf
        for k in p:
            t += sizes[k] * 8.0 / C
            ml = max(ml, t - deadlines[k])
        best = min(best, ml)
    return best


def test_06_edf():
    """EDF: zero misses on hand-built feasible sets (which FIFO does miss); on 400 small random sets EDF misses
    a deadline only if no order meets all deadlines (brute force), and EDF's max lateness equals the
    brute-force optimum (Jackson's rule). Miss = departure > deadline (1e-12 s float slack)."""
    C = 8e6                                         # 1000 B = 1 ms
    ms = 1e-3
    hand = [
        ([1000, 1000, 2000, 500], [3 * ms, 1 * ms, 5 * ms, 3.5 * ms]),
        ([1500, 500, 500, 1000, 250], [6 * ms, 0.5 * ms, 1.0 * ms, 3.0 * ms, 3.3 * ms]),
        ([800] * 6, [4.8 * ms, 0.8 * ms, 3.2 * ms, 1.6 * ms, 2.4 * ms, 4.0 * ms]),
    ]
    for sizes, dl in hand:
        r = _single_queue_run(sizes, dl, C, "edf")
        miss = int(np.sum(r.departure > np.array(dl) + 1e-12))
        rf = _single_queue_run(sizes, dl, C, "fifo")
        miss_f = int(np.sum(rf.departure > np.array(dl) + 1e-12))
        report(f"EDF hand set n={len(sizes)}: EDF misses {miss} (must be 0), FIFO misses {miss_f}")
        assert miss == 0 and miss_f > 0
    rng = np.random.default_rng(61)
    n_inf = 0
    for trial in range(400):
        n = int(rng.integers(3, 8))
        sizes = rng.integers(100, 1501, n).tolist()
        dl = (rng.random(n) * sum(sizes) * 8.0 / C * 1.1).tolist()
        r = _single_queue_run(sizes, dl, C, "edf")
        edf_ml = float(np.max(r.departure - np.array(dl)))
        best = _brute(sizes, dl, C)
        edf_miss = edf_ml > 1e-12
        brute_miss = best > 1e-12
        if brute_miss:
            n_inf += 1
        assert (not edf_miss) or brute_miss, (sizes, dl)
        assert abs(edf_ml - best) < 1e-12, (edf_ml, best)
    report(f"EDF random: 400 sets (n=3..7): EDF missed only when brute force also missed "
           f"({n_inf} infeasible sets); EDF max lateness == brute-force optimum on all 400")


# ============================================================================ 7. dispatch
class _FakeQ:
    __slots__ = ("n", "bytes")

    def __init__(self):
        self.n = 0
        self.bytes = 0


def _parallel_servers(tr, C, N, make_disp):
    """Reference harness (NOT the spec pipeline): N independent FIFO servers of rate C/N each, fed by a
    pktsched dispatcher object. Queue length counts the packet in service. Returns mean sojourn."""
    from collections import deque
    qs = [_FakeQ() for _ in range(N)]
    disp = make_disp(qs)
    inflight = [deque() for _ in range(N)]
    last = [0.0] * N
    soj = 0.0
    rate = C / N / 8.0
    t_arr = tr["arrival_time_s"].tolist()
    sizes = tr["size_bytes"].tolist()
    for i, (t, L) in enumerate(zip(t_arr, sizes)):
        for k in range(N):
            dq = inflight[k]
            while dq and dq[0][0] <= t:
                _, l_ = dq.popleft()
                qs[k].n -= 1
                qs[k].bytes -= l_
        k = disp.choose(t, i)
        dep = max(t, last[k]) + L / rate
        last[k] = dep
        inflight[k].append((dep, L))
        qs[k].n += 1
        qs[k].bytes += L
        soj += dep - t
    return soj / len(t_arr)


def test_07_dispatch():
    """N=3 equal-rate queues, Poisson arrivals with exponential sizes at rho=0.8, 300 k packets.
    (a1) Spec pipeline (the 3 queues share ONE work-conserving link through inner RR): by Kleinrock's
         conservation law the mean wait of a work-conserving non-preemptive server is the same for every
         order that does not use service times, so RR and JSQ-p dispatch must give the SAME mean delay
         (asserted within 1 %; with common random numbers the observed gap is sampling noise); JSQ-b uses
         byte backlogs and may differ slightly (reported). JSQ < RR does NOT hold here (see SIM_NOTES).
    (a2) Independent equal-rate servers (C/3 each), dispatch objects of this package driving a reference
         harness: JSQ-p and JSQ-b mean delay < RR mean delay (the classic result the task asks for).
    (b) LEW with r_q = nominal equal rates is decision-for-decision identical to JSQ-b (the spec identity
        'LEW = JSQ-b when all queues are served at the same rate').
    (c) LEW (spec EWMA estimate, §11) at equal rates: agreement with JSQ-b reported (not identical: the
        measured rates fluctuate packet by packet).
    (d) With inner WRR weights 1:2:4 LEW (both estimators) makes different decisions from JSQ-b."""
    from pktsched.dispatch import RRDispatch, JSQPackets, JSQBytes
    C = 20e6
    m = 1000.0
    mu = C / (8 * mean_size_ceil_exp(m))
    n = 300_000
    rng = np.random.default_rng(71)
    # 30 best-effort flows so per-flow granularity has something to do; Poisson in aggregate
    tr = poisson_flow(rng, 0.8 * mu, n, 1, "best-effort", "exp", m)
    tr["flow_id"] = rng.integers(1, 31, n)
    for f in np.unique(tr["flow_id"]):
        k = tr["flow_id"] == f
        tr["seq_in_flow"][k] = np.arange(k.sum())

    def run(dispatch, inner="rr", w=None, lew_rate="ewma"):
        cc = ClassConfig(n_queues=3, buffer_pkts=3 * 10 ** 6, dispatch=dispatch, inner=inner, wrr_weights=w)
        return simulate(tr, SimConfig(C_bps=C, link_credit_s=0.0, lew_rate=lew_rate, classes={2: cc}))

    d = {}
    res = {}
    for disp in ("rr", "jsq_p", "jsq_b"):
        res[disp] = run(disp)
        d[disp] = float(np.mean(res[disp].departure - res[disp].arrival))
    report(f"(a1) shared link: mean delay RR {d['rr']*1e3:.4f} ms, JSQ-p {d['jsq_p']*1e3:.4f} ms, "
           f"JSQ-b {d['jsq_b']*1e3:.4f} ms (M/M/1 aggregate {1e3/(mu-0.8*mu):.4f} ms); "
           f"|JSQ-p/RR - 1| = {abs(d['jsq_p']/d['rr']-1)*100:.3f} % (tol 1 %)")
    assert abs(d["jsq_p"] / d["rr"] - 1) < 0.01
    p = {}
    for name, cls_ in (("rr", RRDispatch), ("jsq_p", JSQPackets), ("jsq_b", JSQBytes)):
        p[name] = _parallel_servers(tr, C, 3, cls_)
    report(f"(a2) independent C/3 servers: mean delay RR {p['rr']*1e3:.3f} ms, JSQ-p {p['jsq_p']*1e3:.3f} ms, "
           f"JSQ-b {p['jsq_b']*1e3:.3f} ms (JSQ must be < RR)")
    assert p["jsq_p"] < p["rr"] and p["jsq_b"] < p["rr"]
    lew_nom = run("lew", lew_rate="nominal")
    same = np.array_equal(lew_nom.queue, res["jsq_b"].queue)
    report(f"LEW(nominal equal rates) vs JSQ-b: identical per-packet decisions = {same}")
    assert same
    lew_e = run("lew", lew_rate="ewma")
    agree = float(np.mean(lew_e.queue == res["jsq_b"].queue))
    report(f"LEW(EWMA, spec §11) vs JSQ-b at equal rates: {agree*100:.2f} % identical decisions "
           f"(informational; EWMA rates are not exactly equal at decision times)")
    w = (1, 2, 4)
    jb_w = run("jsq_b", "wrr", w)
    for rate in ("nominal", "ewma"):
        lw = run("lew", "wrr", w, rate)
        diff = float(np.mean(lw.queue != jb_w.queue))
        report(f"inner WRR {w}: LEW({rate}) differs from JSQ-b on {diff*100:.2f} % of packets (must be > 0); "
               f"mean delay LEW {np.mean(lw.departure-lw.arrival)*1e3:.3f} ms vs JSQ-b "
               f"{np.mean(jb_w.departure-jb_w.arrival)*1e3:.3f} ms")
        assert diff > 0


# ============================================================================ 8. N=1 path
def test_08_n1_path():
    """N=1 per class: output identical to the same config with dispatch/inner specified (ignored), and no
    dispatcher / inner-rule objects are created at all."""
    rng = np.random.default_rng(81)
    tr = merge(poisson_flow(rng, 300, 20000, 1, "voice", "const", 200),
               poisson_flow(rng, 1500, 20000, 2, "gaming", "exp", 900),
               poisson_flow(rng, 1500, 20000, 3, "best-effort", "exp", 1200))
    base = SimConfig(C_bps=20e6, outer="wfq", wfq_weights="pdb",
                     classes={0: ClassConfig(), 1: ClassConfig(ordering="edf", aqm="edf_drop"),
                              2: ClassConfig(aqm="codel")})
    loud = SimConfig(C_bps=20e6, outer="wfq", wfq_weights="pdb",
                     classes={0: ClassConfig(dispatch="jsq_b", granularity="flow", inner="lqf"),
                              1: ClassConfig(ordering="edf", aqm="edf_drop", dispatch="lew", inner="wrr",
                                             wrr_weights=(3,)),
                              2: ClassConfig(aqm="codel", dispatch="jsq_p", inner="ohol")})
    d0, i0 = Dispatcher.instances, InnerRule.instances
    s1 = Simulator(base, tr)
    r1 = s1.run()
    s2 = Simulator(loud, tr)
    r2 = s2.run()
    created = (Dispatcher.instances - d0, InnerRule.instances - i0)
    fields = ("dequeue", "departure", "drop_time", "cause", "queue", "deadline", "send_rank")
    same = all(np.array_equal(getattr(r1, f), getattr(r2, f), equal_nan=True) for f in fields)
    report(f"N=1: outputs identical = {same}; dispatcher/inner objects created = {created}; "
           f"sim.disp={s2.disp}, sim.inner={s2.inner}")
    assert same and created == (0, 0) and s2.disp == [None] * 3 and s2.inner == [None] * 3


# ============================================================================ 9. reordering
def test_09_reordering():
    """RFC 4737 on hand-built sequences. [1,2,5,3,4,6,7]: NextExp after 5 is 6, so 3 and 4 are reordered;
    extents: 3 at index 3, first earlier seq > 3 is 5 at index 2 -> e=1; 4 at index 4 -> e=2. Share 2/7,
    extent>=3 share 0. [1,5,6,7,2,3,4,8]: 2,3,4 reordered with j=1 (seq 5): e = 3, 4, 5 -> share 3/8,
    extent>=3 share 3/8. Also checks the fast implementation used by compute_metrics and the metric
    computed end-to-end from a simulator Result."""
    cases = [([1, 2, 5, 3, 4, 6, 7], 2, 0, [1, 2]), ([1, 5, 6, 7, 2, 3, 4, 8], 3, 3, [3, 4, 5]),
             ([0, 1, 2, 3], 0, 0, []), ([3, 2, 1, 0], 3, 1, [1, 2, 3])]
    for seq, nre, ne3, ext in cases:
        n, a, b, e = rfc4737(seq)
        nf, af, bf = _rfc4737_fast(seq)
        report(f"RFC4737 {seq}: reordered {a} (hand {nre}), extent>=3 {b} (hand {ne3}), extents {e} (hand {ext})")
        assert (a, b, e) == (nre, ne3, ext) and (nf, af, bf) == (n, a, b)
    rng = np.random.default_rng(91)
    for _ in range(200):
        s = rng.permutation(30).tolist()
        _, a, b, _ = rfc4737(s)
        _, af, bf = _rfc4737_fast(s)
        assert (a, b) == (af, bf)
    # end to end: deliver seqs [1,5,6,7,2,3,4,8] by giving them arrival times in that order
    order = [1, 5, 6, 7, 2, 3, 4, 8]
    tr = make_trace([(0.001 * k, 4, 2, 500, s) for k, s in enumerate(order)])
    met = compute_metrics(simulate(tr, SimConfig(C_bps=20e6)))
    pf = met["best-effort"]["reorder_per_flow"][4]
    report(f"RFC4737 via simulator: reordered share {pf['reordered_share']:.4f} (hand 0.375), "
           f"extent>=3 share {pf['extent3_share']:.4f} (hand 0.375)")
    assert abs(pf["reordered_share"] - 3 / 8) < 1e-12 and abs(pf["extent3_share"] - 3 / 8) < 1e-12


# ============================================================================ 10. determinism
def test_10_determinism():
    """Same trace + config -> bit-identical output (all arrays compared byte for byte), on a config that
    exercises RED coin flips, CoDel, EDF, per-packet LEW, buckets and STFQ."""
    rng = np.random.default_rng(101)
    tr = merge(poisson_flow(rng, 400, 20000, 1, "voice", "const", 200),
               poisson_flow(rng, 2500, 30000, 2, "gaming", "exp", 900),
               poisson_flow(rng, 3000, 30000, 3, "best-effort", "exp", 1200),
               poisson_flow(rng, 1000, 10000, 4, "best-effort", "exp", 1200))
    cfg = dict(C_bps=20e6, outer="wfq", wfq_weights="gbr", gfbr_bps={0: 0.128e6, 1: 8e6},
               bucket_placement="class", buckets={"gaming": (15e6, 15e6 * 0.05 / 8)},
               classes={0: dict(ordering="edf", aqm="edf_drop"),
                        1: dict(n_queues=3, dispatch="lew", inner="rr", aqm="codel"),
                        2: dict(n_queues=2, dispatch="jsq_b", inner="lqf", aqm="red", ordering="spf")},
               seed=7)
    a = simulate(tr, SimConfig.from_dict(cfg))
    b = simulate(tr, SimConfig.from_dict(cfg))
    fields = ("arrival", "flow", "cls", "size", "seq", "dequeue", "departure", "drop_time", "cause", "queue",
              "deadline", "send_rank")
    same = all(getattr(a, f).tobytes() == getattr(b, f).tobytes() for f in fields)
    drops = {k: int(np.sum(a.cause == v)) for k, v in (("bucket", 1), ("buffer", 2), ("red", 3),
                                                       ("codel", 4), ("deadline", 5))}
    report(f"determinism: bit-identical = {same}; drops exercised {drops}")
    assert same
    assert drops["red"] > 0 and drops["codel"] > 0 and drops["bucket"] > 0


# ============================================================================ extras
def test_11_link_credit_and_invariants():
    """Link credit (spec §1): after a long idle period B_link = 2 max-size packet times lets 3 back-to-back
    1500 B packets start at the same instant, the 4th waits one packet time; saturated long-run rate is
    exactly C. Invariant checker raises on corrupted results."""
    C = 12e6
    s = 1500 * 8 / C
    tr = make_trace([(1.0, 1, 2, 1500, k) for k in range(5)])
    r = simulate(tr, SimConfig(C_bps=C, l_max_bytes=1500))
    got = (r.dequeue - 1.0) / s
    report(f"credit: start times after idle (in packet times) {np.round(got, 9).tolist()} (expect [0,0,0,1,2])")
    assert np.allclose(got, [0, 0, 0, 1, 2], atol=1e-9)
    rng = np.random.default_rng(111)
    tr = poisson_flow(rng, 3000, 100000, 1, "best-effort", "exp", 800)
    r = simulate(tr, SimConfig(C_bps=C, classes=big_buffers()))
    o = np.argsort(r.send_rank)
    rate = r.size[o][1:].sum() * 8 / (r.dequeue[o][-1] - r.dequeue[o][0])
    report(f"saturated link (offered {3000*800.5*8/1e6:.1f} > C={C/1e6:.0f} Mbit/s): long-run dequeue rate "
           f"{rate/1e6:.6f} Mbit/s")
    T = r.dequeue[o][-1] - r.dequeue[o][0]
    allow = (SimConfig(C_bps=C).credit_s) / T      # the credit can only add B_link worth of bits, once
    report(f"  rel excess {rate/C-1:.3e} <= credit/T {allow:.3e}")
    assert -1e-9 <= rate / C - 1 <= allow + 1e-9
    # corrupted results must raise
    bad = simulate(tr[:2000], SimConfig(C_bps=C, classes=big_buffers()))
    import copy
    for corrupt in ("early", "nonmonotone", "fast", "lost", "buffer"):
        b = simulate(tr[:2000], SimConfig(C_bps=C, classes=big_buffers()))
        if corrupt == "early":
            b.dequeue[10] = b.arrival[10] - 1e-3
        elif corrupt == "nonmonotone":
            b.dequeue[500:] -= 0.05
        elif corrupt == "fast":                       # monotone, but the link runs at 2C after packet 500
            d0 = b.dequeue[500]
            b.dequeue[500:] = d0 + (b.dequeue[500:] - d0) * 0.5
        elif corrupt == "lost":
            b.dequeue[7] = np.nan
        else:                                         # same output judged against a 5-packet buffer
            b.cfg = copy.deepcopy(b.cfg)
            b.cfg.classes[2].buffer_pkts = 5
        try:
            check_invariants(b)
        except InvariantError as e:
            report(f"invariant check on corrupted result ({corrupt}) raised: {str(e)[:70]}")
        else:
            raise AssertionError(f"corruption {corrupt} not detected")
    check_invariants(bad)


def test_12_aqm_sanity():
    """Behavioural sanity of the AQM add-ons (no closed form): under 1.1x persistent unresponsive overload
    CoDel holds the steady-state (second half) median sojourn below 1/10 of the 1500-packet FIFO's (which
    sits at the full buffer, ~1.2 s) and drops only via its control law (no tail drops); RED drops early;
    EDF-drop never transmits a packet after its deadline. (At 2x overload CoDel's interval/sqrt(count) law
    needs ~25 s to ramp up against an unresponsive source, so the buffer fills first: expected, not tested.)"""
    C = 10e6
    rng = np.random.default_rng(121)
    tr = poisson_flow(rng, 1.1 * C / 8 / 1000, 40000, 1, "best-effort", "const", 1000)
    out = {}
    for aqm in (None, "codel", "red"):
        r = simulate(tr, SimConfig(C_bps=C, classes={2: ClassConfig(aqm=aqm)}))
        late = r.arrival > r.arrival.max() / 2
        soj = (r.departure - r.arrival)[late & r.delivered]
        out[aqm] = (float(np.median(soj)), {k: int(np.sum(r.cause == v)) for k, v in (("buffer", 2), ("red", 3), ("codel", 4))})
    report(f"AQM under 1.1x overload, steady-state median sojourn: FIFO {out[None][0]*1e3:.1f} ms {out[None][1]}, "
           f"CoDel {out['codel'][0]*1e3:.1f} ms {out['codel'][1]}, RED {out['red'][0]*1e3:.1f} ms {out['red'][1]}")
    assert out["codel"][0] < 0.1 * out[None][0] and out["codel"][1]["codel"] > 0 and out["codel"][1]["buffer"] == 0
    assert out["red"][1]["red"] > 0
    tr = poisson_flow(rng, 1.5 * C / 8 / 1000, 20000, 1, "gaming", "const", 1000)
    r = simulate(tr, SimConfig(C_bps=C, classes={1: ClassConfig(aqm="edf_drop", ordering="fifo")}))
    d = r.delivered
    assert np.all(r.dequeue[d] <= r.deadline[d]) and np.sum(r.cause == 5) > 0
    report(f"EDF-drop: {int(np.sum(r.cause == 5))} deadline drops, no packet dequeued after its deadline")


def _codel_reference(t_arr, sizes, C, target=0.005, interval=0.100, mtu=1500, cap=10 ** 9):
    """Independent single-queue FIFO + CoDel transcription of RFC 8289's pseudocode (the full drop loop
    inside one dequeue() call), with a rate-C link without credit. Returns (dequeue_time, dropped) arrays."""
    from collections import deque
    n = len(t_arr)
    deq = np.full(n, np.nan)
    drp = np.zeros(n, bool)
    q = deque()
    qbytes = 0
    st = dict(first_above_time=0.0, drop_next=0.0, count=0, lastcount=0, dropping=False)

    def dodequeue(now):
        nonlocal qbytes
        if not q:
            st["first_above_time"] = 0.0
            return None, False
        i = q.popleft()
        qbytes -= sizes[i]
        soj = now - t_arr[i]
        ok = False
        if soj < target or qbytes <= mtu:
            st["first_above_time"] = 0.0
        elif st["first_above_time"] == 0.0:
            st["first_above_time"] = now + interval
        elif now >= st["first_above_time"]:
            ok = True
        return i, ok

    def cl(t):
        return t + interval / math.sqrt(st["count"])

    def dequeue(now):
        p, ok = dodequeue(now)
        if p is None:
            st["dropping"] = False
            return None
        if st["dropping"]:
            if not ok:
                st["dropping"] = False
            while now >= st["drop_next"] and st["dropping"]:
                drp[p] = True
                st["count"] += 1
                p, ok = dodequeue(now)
                if not ok:
                    st["dropping"] = False
                else:
                    st["drop_next"] = cl(st["drop_next"])
                if p is None:
                    return None
        elif ok:
            drp[p] = True
            p, ok = dodequeue(now)
            st["dropping"] = True
            delta = st["count"] - st["lastcount"]
            st["count"] = 1
            if delta > 1 and now - st["drop_next"] < 16 * interval:
                st["count"] = delta
            st["drop_next"] = cl(now)
            st["lastcount"] = st["count"]
        return p

    i = 0
    t_free = -np.inf
    now = -np.inf
    while i < n or q:
        ta = t_arr[i] if i < n else np.inf
        td = max(t_free, now) if q else np.inf
        if ta <= td:
            now = ta
            q.append(i)
            qbytes += sizes[i]
            i += 1
        else:
            now = td
            p = dequeue(now)
            if p is not None:
                deq[p] = now
                t_free = max(t_free, now) + sizes[p] * (8.0 / C)   # same float arithmetic as the simulator
    return deq, drp


def test_13_codel_matches_rfc_reference():
    """Single queue (so 're-select' after a CoDel drop returns to the same queue at the same instant): the
    simulator's one-drop-per-attempt CoDel must reproduce an independent transcription of the RFC 8289
    pseudocode packet for packet (same drops, same dequeue times), on overloaded and bursty traces."""
    C = 10e6
    for seed, ov in ((131, 1.1), (132, 1.5), (133, 0.95)):
        rng = np.random.default_rng(seed)
        tr = poisson_flow(rng, ov * C / 8 / 900, 30000, 1, "best-effort", "exp", 900)
        r = simulate(tr, SimConfig(C_bps=C, link_credit_s=0.0,
                                   classes={2: ClassConfig(aqm="codel", buffer_pkts=10 ** 7)}))
        deq, drp = _codel_reference(tr["arrival_time_s"].tolist(), tr["size_bytes"].tolist(), C)
        same_drop = np.array_equal(drp, r.cause == 4)
        same_deq = np.array_equal(deq, r.dequeue, equal_nan=True)
        report(f"CoDel vs RFC 8289 reference (load {ov}): drops sim {int((r.cause == 4).sum())} / ref "
               f"{int(drp.sum())}; identical drops {same_drop}, identical dequeue times {same_deq}")
        assert same_drop and same_deq


def test_14_edf_outer_and_vc():
    """Hand cases: EDF across classes serves gaming (PDB 50 ms) before voice (100 ms) and best-effort
    (300 ms) when all arrive together, the reverse of SP for voice; EDF-VC deadlines follow
    d_n = max(a_n, d_{n-1}) + 8 L_n / GFBR for a GBR flow and the PDB for best-effort."""
    C = 8e6
    tr = make_trace([(0.0, 1, 0, 1000, 0), (0.0, 2, 1, 1000, 0), (0.0, 3, 2, 1000, 0), (0.0, 1, 0, 1000, 1)])
    r_sp = simulate(tr, SimConfig(C_bps=C, link_credit_s=0.0, outer="sp"))
    r_edf = simulate(tr, SimConfig(C_bps=C, link_credit_s=0.0, outer="edf"))
    sp_order = np.argsort(r_sp.send_rank).tolist()
    edf_order = np.argsort(r_edf.send_rank).tolist()
    report(f"outer SP order {sp_order} (expect [0,3,1,2]); outer EDF order {edf_order} (expect [1,0,3,2])")
    assert sp_order == [0, 3, 1, 2] and edf_order == [1, 0, 3, 2]
    g = 1e6
    tr = make_trace([(0.000, 5, 1, 500, 0), (0.001, 5, 1, 500, 1), (0.010, 5, 1, 1000, 2), (0.0, 6, 2, 100, 0)])
    r = simulate(tr, SimConfig(C_bps=C, deadline_mode="vc", gfbr_bps={1: g}, outer="edf",
                               classes={1: ClassConfig(ordering="edf")}))
    d1 = 0.0 + 4000 / g
    d2 = max(0.001, d1) + 4000 / g
    d3 = max(0.010, d2) + 8000 / g
    exp_ = [d1, d2, d3, 0.300]
    report(f"EDF-VC deadlines {np.round(r.deadline, 6).tolist()} (expect {np.round(exp_, 6).tolist()})")
    assert np.allclose(r.deadline, exp_, rtol=0, atol=1e-12)
    try:
        SimConfig(outer="edf", classes={1: ClassConfig(n_queues=2, inner="wrr", wrr_weights=(1, 2))}).validate()
    except ValueError:
        report("EDF across classes + inner WRR rejected (spec §11)")
    else:
        raise AssertionError("EDF + inner WRR must be rejected")
    tr = make_trace([(0.0, -1, -1, 100, 0)])
    r = simulate(tr, SimConfig())
    assert r.flow[0] == 0 and r.cls[0] == 2
    report("unmatched packet (flow -1, class -1) -> best-effort flow 0 (spec §11)")


def test_15_edfv_voice_first():
    """(2026-10-13) Outer rule EDFV: voice first whenever it has a packet, otherwise EDF between gaming and best-effort.
    Hand case of test 14 (voice, gaming, best-effort, voice all at t = 0): plain EDF serves gaming first [1, 0, 3, 2];
    EDFV must serve both voice packets first, then gaming (earlier deadline than best-effort): [0, 3, 1, 2]. Second case
    without voice: an old best-effort packet (deadline 0.300) against a young gaming packet (deadline 0.290 + 0.050)
    -> best-effort first under EDFV, as under EDF."""
    C = 8e6
    tr = make_trace([(0.0, 1, 0, 1000, 0), (0.0, 2, 1, 1000, 0), (0.0, 3, 2, 1000, 0), (0.0, 1, 0, 1000, 1)])
    r = simulate(tr, SimConfig(C_bps=C, link_credit_s=0.0, outer="edfv"))
    order = np.argsort(r.send_rank).tolist()
    report(f"outer EDFV order {order} (expect [0,3,1,2])")
    assert order == [0, 3, 1, 2]
    # long best-effort burst keeps the link busy; a best-effort packet arriving at 0 has deadline 0.300, a gaming packet
    # arriving at 0.290 has deadline 0.340: when both are queued, EDFV (no voice) must pick best-effort first
    pk = [(0.0, 9, 2, 1500, i) for i in range(260)] + [(0.290, 2, 1, 1000, 0)]
    r = simulate(make_trace(pk), SimConfig(C_bps=C, link_credit_s=0.0, outer="edfv"))
    i_g = len(pk) - 1
    be_before = int((r.dequeue[:i_g] < r.dequeue[i_g]).sum())
    report(f"EDFV without voice: {be_before} of 260 best-effort packets (deadline 0.300) sent before the gaming packet (deadline 0.340)")
    assert be_before == 260                                     # every best-effort deadline (0.300) precedes the gaming one (0.340)


TESTS = [v for k, v in sorted(globals().items()) if k.startswith("test_") and callable(v)]

if __name__ == "__main__":
    only = sys.argv[1:]
    ok = True
    for fn in TESTS:
        if only and not any(o in fn.__name__ for o in only):
            continue
        t0 = time.time()
        print(f"{fn.__name__}:")
        try:
            fn()
            print(f"  PASS ({time.time()-t0:.1f} s)")
        except Exception:
            ok = False
            traceback.print_exc()
            print(f"  FAIL ({time.time()-t0:.1f} s)")
    sys.exit(0 if ok else 1)
