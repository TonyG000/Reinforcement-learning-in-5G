#!/usr/bin/env python3
"""STEP 0 - fix the load definition.

  * actual offered gaming rate on the wire (Mbit/s) and voice rate per call for the nominal gaming loads 0.6-1.1
    of the v3 study scenarios (g0.60 ... g1.10), seeds 1-10, measured window 5-35 s;
  * delivered gaming + voice + best effort at the 1.1 point (wire and payload) under four configurations;
  * the Table 1 multipliers (0.68, 0.80, 0.91, 1.25 x guarantee) against the nominal loads;
  * L, the largest packet, read from the simulator.

usage: nice -n 19 python3 step0_load.py [--reps 1 2 ...]
"""
import argparse
import csv
import os

import numpy as np

import common as Q

S, P = Q.S, Q.P


def sim_job(a):
    scn, rep, cfg = a
    r = Q.run_sim(scn, rep, cfg)
    r.pop("gaming_flows")
    return r


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--reps", type=int, nargs="*", default=list(range(1, 11)))
    a = ap.parse_args()
    print("seeds:", a.reps)
    Q.log("STEP0 start")
    rows = []
    for g in (0.60, 0.70, 0.80, 0.85, 0.90, 1.00, 1.10):
        scn = f"g{g:.2f}"
        for rep in a.reps:
            sc = S.schedule(scn, rep)
            off, per_flow = Q.offered(sc, scn)
            fl = S.flows_of(scn)
            gpf = [x for x, f in zip(per_flow, fl) if f["cls"] == "gaming"]
            vpf = [x for x, f in zip(per_flow, fl) if f["cls"] == "voice"]
            pay_g = sum(sum(p for t, p in s["pkts"] if Q.T_LO <= t < Q.T_HI) for s, f in zip(sc, fl) if f["cls"] == "gaming") * 8 / Q.MEAS / 1e6
            rows.append(dict(scn=scn, nominal=g, rep=rep, gaming_wire=off["gaming"], gaming_payload=pay_g,
                             gaming_per_flow_mean=float(np.mean(gpf)), gaming_per_flow_min=min(gpf), gaming_per_flow_max=max(gpf),
                             voice_total=off["voice"], voice_per_call=float(np.mean(vpf)), be_wire=off["be"],
                             total_wire=sum(off.values())))
    path = os.path.join(Q.OUT, "step0_offered.csv")
    with open(path, "w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)
    print(f"\n{'nominal':>8} {'gaming wire':>12} {'gaming payload':>15} {'per flow':>9} {'x 2.2':>6} {'voice/call':>10} {'BE':>6} {'total':>6}")
    summ = {}
    for g in sorted(set(r["nominal"] for r in rows)):
        rr = [r for r in rows if r["nominal"] == g]
        m = {k: float(np.mean([r[k] for r in rr])) for k in rr[0] if k not in ("scn", "rep")}
        summ[f"{g:.2f}"] = m
        print(f"{g:8.2f} {m['gaming_wire']:12.3f} {m['gaming_payload']:15.3f} {m['gaming_per_flow_mean']:9.3f} "
              f"{m['gaming_per_flow_mean'] / 2.2:6.3f} {m['voice_per_call'] * 1000:8.1f} k {m['be_wire']:6.3f} {m['total_wire']:6.2f}")
    # Table 1 multipliers
    print("\nTable 1 multipliers (0.68, 0.80, 0.91, 1.25 x guarantee) vs nominal loads:")
    for mult in (0.68, 0.80, 0.91, 1.25):
        best = min(summ, key=lambda k: abs(summ[k]["gaming_per_flow_mean"] / 2.2 - mult))
        print(f"  {mult:.2f} x 2.2 = {mult * 2.2:.3f} Mbit/s per flow = {mult * 17.6:.2f} total -> nominal load {best} "
              f"(measured {summ[best]['gaming_per_flow_mean'] / 2.2:.3f} x)")

    # prediction for the 1.1 accounting, saved before the simulation
    v = summ["1.10"]
    pred = dict(
        statement="at the 1.1 point every work-conserving rule delivers at most C = 20 Mbit/s on the wire in total; the "
                  "link is always busy (offered > C), so delivered voice + gaming + best effort = 20.00 Mbit/s (wire) "
                  "within the link catch-up credit (2 x 1514 B per idle period, < 0.001 Mbit/s over 30 s)",
        offered_wire_mbps=dict(gaming=v["gaming_wire"], voice=v["voice_total"], be=v["be_wire"], total=v["total_wire"]),
        predicted_delivered_total_wire_mbps=20.0, tolerance_mbps=0.01,
        predicted_payload_total_mbps="< 20: payload rate = wire rate x payload/(payload+86) per packet, about 0.94 for 1300 B packets",
        note="the nominal 1.1 point offers gaming alone 1.1 C = 22 Mbit/s; best effort is held at its 0.1 C minimum, so the "
             "total offered is about 24.46 Mbit/s (1.22 C), not 1.1 C",
    )
    Q.save_prediction("STEP0", pred)
    S.MAXFRAME["g1.10"] = S.max_frame_pkts("g1.10", range(1, 11))
    cfgs = [Q.SP_1PC, Q.WFQ_1PC, Q.REC_SP, Q.REC_WFQ]
    jobs = [("g1.10", r, c) for c in cfgs for r in a.reps]
    res = Q.pool_run(sim_job, jobs)
    path2 = os.path.join(Q.OUT, "step0_accounting_g110.csv")
    keys = list(res[0])
    with open(path2, "w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=keys)
        w.writeheader()
        w.writerows(sorted(res, key=lambda r: (r["cfg"], r["rep"])))
    print(f"\n1.1 point, delivered (Mbit/s, transmitted in the measured window), mean of {len(a.reps)} seeds:")
    print(f"{'configuration':60s} {'voice':>6} {'gaming':>7} {'BE':>6} {'sum wire':>8}   gaming miss %  BE share median")
    for c in cfgs:
        rr = [r for r in res if r["cfg"] == c]
        m = {k: float(np.mean([r[k] for r in rr])) for k in ("voice_tx", "gaming_tx", "be_tx", "gaming_miss_pct", "be_share_median")}
        print(f"{c:60s} {m['voice_tx']:6.3f} {m['gaming_tx']:7.3f} {m['be_tx']:6.3f} {m['voice_tx'] + m['gaming_tx'] + m['be_tx']:8.3f}"
              f"   {m['gaming_miss_pct']:6.2f}        {m['be_share_median'] * 20:.3f}")
        print("    =", S.full_name(c))
    print("\nL (largest packet the simulator saw, wire bytes):", max(r["L_max_bytes_seen"] for r in res),
          "; simulator l_max_bytes setting (link catch-up credit only):", res[0]["l_max_bytes_cfg"])
    print("voice packet on the wire:", P.wire(P.VOICE_PAY), "B; per call", S.VOICE_WIRE / 1e3, "kbit/s")
    Q.log("STEP0 done")


if __name__ == "__main__":
    main()
