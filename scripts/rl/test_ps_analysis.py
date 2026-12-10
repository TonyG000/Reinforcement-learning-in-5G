#!/usr/bin/env python3
"""test_ps_analysis.py — the testbed analysis (ps_testbed.analyse) against the simulator metrics (ps_sim.metrics), two
separately written implementations of SPEC §9, on identical per-packet data.

The simulator's per-packet result is turned into exactly what the testbed produces: UE meter records (sequence, send
time, kernel receive time = send + queueing delay + a constant 5.3 ms path / clock offset, payload length) and qdisc
counters. analyse() must reproduce metrics() for every class and metric, and the per-flow minimum queueing delay (which
the testbed's floor subtraction assumes is 0) is reported."""
import os
import struct
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import numpy as np

import ps_sim as S
import ps_testbed as P
from pktsched.sim import simulate

OFFSET_NS = 5_300_000
KEYS = ["sent", "recv", "lost", "loss_pct", "thr_mbps", "offered_mbps", "d_mean", "d_p50", "d_p95", "d_p99", "d_max", "late",
        "miss_pct", "reorder_pct_worst", "flow_p95_worst", "flow_ratio_min"]


def fake_testbed(res, sched, flows):
    recs, sent, fl_cnt = {}, {}, {}
    for f, s in zip(flows, sched):
        m = res.flow.astype(int) == f["fid"]
        idx = np.where(m)[0]
        seq, arr, deq = res.seq[idx], res.arrival[idx], res.dequeue[idx]
        ok = ~np.isnan(deq)
        order = np.argsort(deq[ok], kind="stable")                    # receive order = transmission order
        out = bytearray()
        for k, a, d in zip(seq[ok][order], arr[ok][order], deq[ok][order]):
            ns = int(round((a - S.T0) * 1e9))
            rx = int(round((d - S.T0) * 1e9)) + OFFSET_NS
            out += struct.pack("<qqqI", int(k), ns, rx, int(s["pkts"][int(k)][1]))
        recs[f["fid"]] = bytes(out)
        sent[f["fid"]] = [len(s["pkts"]), len(s["pkts"]), 0]
        n_enq, n_deq = len(idx), int(ok.sum())
        fl_cnt[str(f["fid"])] = dict(enq_p=n_enq, deq_p=n_deq, drop_tb=int((res.cause[idx] == 1).sum()),
                                      drop_buf=int((res.cause[idx] == 2).sum()), drop_red=int((res.cause[idx] == 3).sum()),
                                      drop_codel=int((res.cause[idx] == 4).sum()), drop_dl=int((res.cause[idx] == 5).sum()))
    cls_cnt = []
    for ci in range(3):
        m = res.cls == ci
        cls_cnt.append(dict(enq_p=int(m.sum()), deq_p=int((m & res.delivered).sum()), late_p=0,
                            **{k: int((m & (res.cause == v)).sum()) for k, v in (("drop_tb", 1), ("drop_buf", 2), ("drop_red", 3),
                                                                                  ("drop_codel", 4), ("drop_dl", 5))}))
    st = dict(**{"class": cls_cnt}, flow=fl_cnt, qlen_p=[0] * 24, n_nostat=0, ev_lost=0)
    info = dict(flows=flows, sent=sent, stats_before=st, stats_after=st, upf_sndbuf_errors=0, ue_rcvbuf_errors=0,
                upf_restarts=(0, 0), meter_done=True)
    return info, recs


def main():
    flows = S.flows_default()
    worst = 0.0
    fails = 0
    for regime in P.RHO:
        sched = P.schedule(regime, 3)
        tr = S.to_trace(sched, flows)
        for name in ("BASE", "T2_JSQB_pkt", "T2_LEW_flow", "T3_SPF", "T3_FIFO+CODEL", "T6_flow", "T7_WFQ-gbr", "T7_EDF"):
            res = simulate(tr, S.to_simcfg(P.configs()[name]))
            sm = S.metrics(res, sched, flows)
            info, recs = fake_testbed(res, sched, flows)
            tb, chk = P.analyse(info, recs, sched)
            # per-flow minimum queueing delay in the simulator = what the floor subtraction removes
            mins = []
            for f in flows:
                m = (res.flow.astype(int) == f["fid"]) & res.delivered
                mins.append(float(((res.dequeue[m] - res.arrival[m]) * 1e3).min()))
            for c in P.CLS:
                for k in KEYS:
                    a, b = tb[c].get(k), sm[c].get(k)
                    if a is None or b is None:
                        if (a is None) != (b is None):
                            print("  MISSING", regime, name, c, k, a, b)
                            fails += 1
                        continue
                    tol = 1e-6 * max(1.0, abs(b)) + (0.002 if k.startswith("d_") or k == "flow_p95_worst" else 0)
                    if abs(a - b) > tol and not (np.isnan(a) and np.isnan(b)):
                        print(f"  DIFF {regime:12s} {name:14s} {c:6s} {k:18s} testbed-analysis {a:.6f} sim {b:.6f}")
                        fails += 1
            worst = max(worst, max(mins))
            print(f"{regime:12s} {name:14s} max per-flow min queueing delay {max(mins):.4f} ms; invalid flags: {chk['invalid']}")
    print(f"largest per-flow minimum queueing delay (removed by the testbed's floor): {worst:.4f} ms")
    print("FAILURES:", fails)
    sys.exit(1 if fails else 0)


if __name__ == "__main__":
    main()
