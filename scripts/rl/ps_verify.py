#!/usr/bin/env python3
"""ps_verify.py — hardware verification of the pktsched qdisc before any experiment (SPEC §10).

Controlled-traffic checks, each against a closed-form expectation (rates are N3 wire rates, measured from the UE-side
kernel receive timestamps over the steady window 5..25 s, and from the qdisc's own counters):
  V1 pacing      one flow offered 30 Mbit/s into C = 20 -> delivered = C (tolerance 0.2 %)
  V2 bucket      one flow 10 Mbit/s through a flow bucket CIR 5 Mbit/s, CBS 50 ms -> green bytes = CBS + CIR*T/8
                 (tolerance: one packet + CIR x 1 ms of sender timing)
  V3 SP          gaming 15 + best-effort 10 + voice -> gaming, voice in full; best-effort = C - gaming - voice; voice p99
  V4 WFQ         gaming 15 + best-effort 25, weights 1:1 and 1:2 (gaming backlogged in both) -> gaming share 1/2, 1/3
                 (gaming stays below the UPF's 20 Mbit/s per-flow MBR, which otherwise reshapes its stream before the qdisc)
  V5 inner RR    4 best-effort flows x 10 Mbit/s, N = 4, per-flow dispatch: RR -> 5 Mbit/s each; WRR 1:2:3:4 -> 2/4/6/8
                 (tolerance 0.5 pp of C per flow)
Audit: every configuration of the grid for 8 s of overload traffic in audit mode, decision log replayed by
ps_audit_check.py (0 mismatches required).
"""
import csv
import json
import os
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import numpy as np

import ps_testbed as P
import ps_audit_check as A

OUT = os.path.join(P.ROOT, "results", "pktsched")
VDUR = 27.0
W0, W1 = 5.0, 25.0


def cbr(rate_wire, pay, t0=0.5, t1=VDUR):
    dt = P.wire(pay) * 8 / rate_wire
    return [(t0 + k * dt, pay) for k in range(int((t1 - t0) / dt))]


def setup(wait=True):
    upf, ue, gnb = P.pod("open5gs-upf2"), P.pod("ueransim-ue1"), P.pod("ueransim-gnb")
    print(P.install(upf), flush=True)
    ok, msg = P.node_ok() if wait else (True, "")
    while not ok:
        print("node not ready:", msg, flush=True)
        time.sleep(30)
        ok, msg = P.node_ok()
    rj = os.path.join(P.RAW, "roles.json")
    if os.path.exists(rj):
        flows = json.load(open(rj))["flows"]
    else:
        flows, qm = P.roles(ue, gnb)
        os.makedirs(P.RAW, exist_ok=True)
        json.dump(dict(flows=flows, qfi=qm), open(rj, "w"), indent=1)
    return upf, ue, flows


def pick(flows, cls, n):
    return [f for f in flows if f["cls"] == cls][:n]


def rx_rates(recs, fl):
    """wire Mbit/s per flow received in [W0, W1) (kernel receive time since t_start)"""
    out = {}
    for f in fl:
        a = P.parse_meter(recs[f["fid"]])
        m = (a["rx"] >= W0 * 1e9) & (a["rx"] < W1 * 1e9)
        out[f["fid"]] = float((a["len"][m].astype(np.int64) + P.OVH).sum() * 8 / (W1 - W0) / 1e6)
    return out


def vrun(upf, ue, name, fl, pk, cfg):
    sched = [dict(cls=f["cls"], j=f["j"], pkts=p) for f, p in zip(fl, pk)]
    rid = f"verify_{name}__{time.strftime('%Y%m%d_%H%M%S')}"
    info, recs = P.run_once(upf, ue, fl, cfg, sched, rid, dur=VDUR)
    return info, recs, rid


def main():
    upf, ue, flows = setup()
    C = P.C_BPS / 1e6
    res = []

    def rec(name, measured, expected, tol, unit, ok, extra=""):
        res.append(dict(check=name, measured=measured, expected=expected, tolerance=tol, unit=unit, passed=ok, note=extra))
        print(f"{name}: measured {measured} expected {expected} tol {tol} {unit} -> {'PASS' if ok else 'FAIL'} {extra}", flush=True)

    # V1 pacing
    be = pick(flows, "be", 4)
    info, recs, rid = vrun(upf, ue, "V1_pacing", be[:1], [cbr(30e6, P.BE_PAY)], P.C_())
    r = rx_rates(recs, be[:1])[be[0]["fid"]]
    rec("V1 pacing: delivered wire rate", round(r, 4), C, round(0.002 * C, 4), "Mbit/s", abs(r - C) <= 0.002 * C)
    # V2 bucket (flow placement) — CIR 5 Mbit/s, CBS 50 ms, offered 10 Mbit/s
    cfg = P.C_(tb="flow")
    import ps_testbed
    keep = ps_testbed.bucket_rates
    ps_testbed.bucket_rates = lambda: ({"be": 5e6, "voice": 0, "gaming": 0}, {}, 0)
    try:
        info, recs, rid = vrun(upf, ue, "V2_bucket", be[:1], [cbr(10e6, P.BE_PAY)], cfg)
    finally:
        ps_testbed.bucket_rates = keep
    fc = info["stats_after"]["flow"][str(be[0]["fid"])]
    a = P.parse_meter(recs[be[0]["fid"]])
    T = (int(a["ns"].max()) - int(a["ns"].min())) / 1e9                  # first..last send time of delivered packets
    exp = 5e6 * 0.05 / 8 + 5e6 * T / 8
    green = fc["deq_b"]
    tol = P.wire(P.BE_PAY) + 5e6 * 0.001 / 8
    rec("V2 bucket: green bytes", green, round(exp), round(tol), "B", abs(green - exp) <= tol,
        f"drop_tb {fc['drop_tb']}, other drops {fc['drop_buf'] + fc['drop_red'] + fc['drop_codel'] + fc['drop_dl']}")
    # V3 SP (gaming offered 15 Mbit/s, below the UPF's 20 Mbit/s gaming MBR, so the qdisc sees the sender's exact stream):
    # SP + work conservation -> gaming and voice delivered in full, best-effort gets exactly the remainder of C
    g1, v1 = pick(flows, "gaming", 1), pick(flows, "voice", 1)
    fl = v1 + g1 + be[:1]
    pk = [cbr(P.voice_wire_bps(), P.VOICE_PAY), cbr(15e6, P.FRAG_PAY), cbr(10e6, P.BE_PAY)]
    info, recs, rid = vrun(upf, ue, "V3_sp", fl, pk, P.C_())
    rr = rx_rates(recs, fl)
    vw = P.voice_wire_bps() / 1e6
    rec("V3 SP: gaming delivered", round(rr[g1[0]["fid"]], 4), 15.0, round(0.005 * C, 4), "Mbit/s", abs(rr[g1[0]["fid"]] - 15.0) <= 0.005 * C)
    rec("V3 SP: best-effort = C - gaming - voice", round(rr[be[0]["fid"]], 4), round(C - 15.0 - vw, 4), round(0.005 * C, 4), "Mbit/s",
        abs(rr[be[0]["fid"]] - (C - 15.0 - vw)) <= 0.005 * C)
    a = P.parse_meter(recs[v1[0]["fid"]])
    owd = (a["rx"] - a["ns"]) / 1e6
    q = owd - owd.min()
    m = (a["ns"] >= W0 * 1e9) & (a["ns"] < W1 * 1e9)
    p99 = float(np.percentile(q[m], 99))
    bound = 2 * 1514 * 8 / P.C_BPS * 1e3                                  # non-preemptive: at most the packet in service + credit
    rec("V3 SP: voice queueing delay p99", round(p99, 3), f"<= {bound:.2f} + radio jitter", "", "ms", p99 <= bound + 2.0,
        "radio emulator jitter allowance 2 ms")
    # V4 WFQ: gaming 15 Mbit/s (below its MBR) + best-effort 25, weights gaming:best-effort = 1:1 and 1:2 -> gaming is
    # backlogged in both (share 10 and 6.67 < 15) -> shares 1/2 and 1/3
    for wname, w, share in (("eq", (1, 1, 1), 0.5), ("1to2", (1, 1, 2), 1 / 3)):
        P.WFQ_W[wname] = w
        fl = g1 + be[:1]
        pk = [cbr(15e6, P.FRAG_PAY), cbr(25e6, P.BE_PAY)]
        info, recs, rid = vrun(upf, ue, f"V4_wfq_{wname}", fl, pk, P.C_(outer="WFQ", wfq=wname))
        rr = rx_rates(recs, fl)
        tot = sum(rr.values())
        rec(f"V4 WFQ {wname}: gaming share", round(rr[g1[0]["fid"]] / tot, 4), round(share, 4), 0.005, "of link",
            abs(rr[g1[0]["fid"]] / tot - share) <= 0.005)
        rec(f"V4 WFQ {wname}: total", round(tot, 4), C, round(0.002 * C, 4), "Mbit/s", abs(tot - C) <= 0.002 * C)
    # V5 inner RR / WRR across 4 best-effort queues, per-flow dispatch; expected share from the queue each flow was
    # actually given (read back from the qdisc): RR -> C/4 each, WRR 1:2:3:4 -> quantum share of its queue
    for name, cfg, sh in (("RR", P.C_(nq=(1, 1, 4), gran="flow"), (1, 1, 1, 1)),
                          ("WRR", P.C_(nq=(1, 1, 4), gran="flow", inner="WRR", wrr=(1, 2, 3, 4)), (1, 2, 3, 4))):
        pk = [cbr(10e6, P.BE_PAY, t0=0.5 + 0.01 * k) for k in range(4)]
        info, recs, rid = vrun(upf, ue, f"V5_{name}", be, pk, cfg)
        rr = rx_rates(recs, be)
        fq = info["stats_after"]["flow_q"]
        qs = [fq[f["fid"]] - 2 * 8 for f in be]                           # queue index within the best-effort class
        rec(f"V5 inner {name}: one flow per queue", str(qs), "a permutation of 0..3", "", "", sorted(qs) == [0, 1, 2, 3])
        for k, f in enumerate(be):
            exp = C * sh[qs[k]] / sum(sh) if 0 <= qs[k] < 4 else float("nan")
            rec(f"V5 inner {name}: flow {k} (queue {qs[k]})", round(rr[f["fid"]], 4), round(exp, 4), round(0.005 * C, 4), "Mbit/s",
                abs(rr[f["fid"]] - exp) <= 0.005 * C)
    os.makedirs(OUT, exist_ok=True)
    with open(os.path.join(OUT, "verify_hw.csv"), "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(res[0]))
        w.writeheader()
        w.writerows(res)
    P.restore(P.pod("open5gs-upf2"))
    print(f"{sum(r['passed'] for r in res)}/{len(res)} checks passed", flush=True)


def audit_runs(names=None, audit_s=8.0):
    upf, ue, flows = setup(wait=False)               # decision correctness does not depend on a quiet data path
    cf = P.configs()
    sched_full = P.schedule("overload", 99)                               # rep 99: not one of the campaign's reps
    lim = P.PRE_S + audit_s + 3
    sched = [dict(s, pkts=[p for p in s["pkts"] if p[0] < lim]) for s in sched_full]
    rows = []
    for n in (names or list(cf)):
        rid = f"audit_{n}__{time.strftime('%Y%m%d_%H%M%S')}"
        info, recs = P.run_once(upf, ue, flows, cf[n], sched, rid, audit_s=audit_s, dur=lim)
        d = os.path.join(P.RAW, rid)
        rep = A.check(d, verbose=False)
        lost = info["stats_after"]["ev_lost"]
        rows.append(dict(config=n, events=rep["events"], arrivals=rep["counts"].get("arrivals", 0),
                         dequeue_decisions=rep["counts"].get("deq_decisions", 0), delivered=rep["counts"].get("delivered", 0),
                         **{k: rep["counts"].get(k, 0) for k in ("drop_tb", "drop_buf", "drop_red", "drop_codel", "drop_dl")},
                         mismatches=rep["n_errors"], ev_lost=lost,
                         errors=json.dumps(rep["errors"])[:600]))
        print(n, rows[-1]["events"], "events,", rows[-1]["mismatches"], "mismatches, lost", lost, flush=True)
        try:
            os.remove(os.path.join(d, "audit.bin"))                         # 1160 B per event; the summary is kept
        except OSError:
            pass
    with open(os.path.join(OUT, "audit_hw.csv"), "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)
    P.restore(P.pod("open5gs-upf2"))


if __name__ == "__main__":
    if len(sys.argv) > 1 and sys.argv[1] == "audit":
        audit_runs(sys.argv[2:] or None)
    else:
        main()
