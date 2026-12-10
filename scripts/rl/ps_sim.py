#!/usr/bin/env python3
"""ps_sim.py — the simulator side of the packet scheduler study (secondary evidence; the testbed is primary).

Runs scripts/rl/pktsched (the discrete-event simulator of SPEC.md) on EXACTLY the testbed's inputs: the same per-(regime,
rep) packet schedules (ps_testbed.schedule), the same configurations (ps_testbed.configs), the same rates, buffers,
weights and bucket parameters, and computes the same metrics with the same definitions (queueing delay = dequeue -
arrival, measured window = packets sent in [PRE + WARM, DUR)). Two uses:
  differential : simulator prediction for the testbed's own reps, compared with the testbed per configuration
  sweep        : more reps (schedules) than the testbed can run, for the same grid

  ps_sim.py sweep [--reps 20] [--procs 8]      -> results/pktsched/sim_runs.csv
"""
import argparse
import csv
import os
import sys
from multiprocessing import Pool

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import numpy as np

import ps_testbed as P
from pktsched.config import SimConfig, ClassConfig
from pktsched.sim import simulate

OUT = os.path.join(P.ROOT, "results", "pktsched")
T0 = 1.0                                         # schedule time 0 -> simulator time T0 (no meaning, avoids t = 0 edge cases)


def flows_default():
    fl, fid = [], 1
    for c in P.CLS:
        for j in range(P.N_FLOWS[c]):
            fl.append(dict(fid=fid, cls=c, j=j))
            fid += 1
    return fl


def to_simcfg(cfg):
    ci = {"FIFO": "fifo", "EDF": "edf", "EDFVC": "edf", "SPF": "spf"}[cfg["order"]]
    classes = {}
    for c in range(3):
        aqm = None
        if "EDFDROP" in cfg["addons"] and c in (0, 1):
            aqm = "edf_drop"
        elif "RED" in cfg["addons"]:
            aqm = "red"
        elif "CODEL" in cfg["addons"]:
            aqm = "codel"
        n = cfg["nq"][c]
        classes[c] = ClassConfig(n_queues=n, buffer_pkts=P.BUF[P.CLS[c]], ordering=ci, aqm=aqm,
                                 dispatch={"RR": "rr", "JSQP": "jsq_p", "JSQB": "jsq_b", "LEW": "lew"}[cfg["dispatch"]],
                                 granularity={"pkt": "packet", "flow": "flow"}[cfg["gran"]],
                                 inner={"RR": "rr", "LQF": "lqf", "OHOL": "ohol", "WRR": "wrr"}[cfg["inner"]],
                                 wrr_weights=tuple(cfg["wrr"][q % len(cfg["wrr"])] for q in range(n)) if cfg["wrr"] and n > 1 else None)
    if cfg["wfq"] == "gbr":
        w = P.wgbr_weights()
    elif cfg["wfq"]:
        w = P.WFQ_W[cfg["wfq"]]
    else:
        w = (1, 1, 1)
    rf, rc, rl = P.bucket_rates()
    bk, pl = {}, None
    if cfg["tb"] == "flow":
        pl = "flow"
        for f in flows_default():
            r = rf[f["cls"]]
            bk[f["fid"]] = (int(r), int(r * P.CBS_S / 8))
    elif cfg["tb"] == "class":
        pl = "class"
        for k, c in enumerate(P.CLS):
            bk[k] = (int(rc[c]), int(rc[c] * P.CBS_S / 8))
    elif cfg["tb"] == "link":
        pl = "link"
        bk["link"] = (int(rl), int(rl * P.CBS_S / 8))
    return SimConfig(C_bps=float(P.C_BPS), l_max_bytes=1514, classes=classes,
                     outer={"SP": "sp", "WFQ": "wfq", "EDF": "edf"}[cfg["outer"]],
                     wfq_weights={0: float(w[0]), 1: float(w[1]), 2: float(w[2])},
                     deadline_mode="vc" if cfg["order"] == "EDFVC" else "pdb",
                     pdb_s={k: P.PDB_MS[c] / 1000 for k, c in enumerate(P.CLS)},
                     gfbr_bps={0: float(P.GFBR["voice"]), 1: float(P.GFBR["gaming"])},
                     bucket_placement=pl, buckets=bk, seed=0)


def to_trace(sched, flows):
    rows = []
    for f, s in zip(flows, sched):
        ci = P.CLS.index(f["cls"])
        for k, (tt, pay) in enumerate(s["pkts"]):
            rows.append((T0 + tt, f["fid"], ci, P.wire(pay), k))
    rows.sort(key=lambda r: (r[0], r[1], r[4]))
    return rows


def metrics(res, sched, flows):
    """the testbed's per-class metric definitions (ps_testbed.analyse) on the simulator's per-packet result"""
    t_lo, t_hi = T0 + P.PRE_S + P.WARM_S, T0 + P.DUR_S
    fid = res.flow.astype(int)
    out = {}
    for ci, c in enumerate(P.CLS):
        m = (res.cls == ci) & (res.arrival >= t_lo) & (res.arrival < t_hi)
        dlv = m & res.delivered
        dlv[dlv] = (res.dequeue[dlv] - res.arrival[dlv]) * 1e3 <= P.LOSS_TIMEOUT_MS   # same loss timeout as the testbed
        pay = res.size - P.OVH
        d = (res.dequeue[dlv] - res.arrival[dlv]) * 1e3
        w = pay[dlv].astype(float)
        sent, recv = int(m.sum()), int(dlv.sum())
        r = dict(sent=sent, recv=recv, lost=sent - recv, loss_pct=100.0 * (sent - recv) / sent if sent else float("nan"),
                 thr_mbps=float(pay[dlv].sum()) * 8 / P.MEAS_S / 1e6, offered_mbps=float(pay[m].sum()) * 8 / P.MEAS_S / 1e6)
        if len(d):
            r.update(d_mean=float(d.mean()), d_p50=float(np.percentile(d, 50)), d_p95=float(np.percentile(d, 95)),
                     d_p99=float(np.percentile(d, 99)), d_max=float(d.max()), d_bw_mean=float((d * w).sum() / w.sum()),
                     d_bw_p95=P.wq(d, w, 0.95), d_bw_p99=P.wq(d, w, 0.99))
        late = int((d > P.PDB_MS[c]).sum())
        r.update(late=late, late_pct=100.0 * late / sent if sent else float("nan"),
                 miss_pct=100.0 * (late + sent - recv) / sent if sent else float("nan"))
        reo, fl = [], []
        for f in flows:
            if f["cls"] != c:
                continue
            mf = m & (fid == f["fid"])
            df = mf & dlv
            o = np.argsort(res.dequeue[df], kind="stable")                  # arrival order at the UE = transmission order
            sq = res.seq[df][o]
            if len(sq):
                mx = np.maximum.accumulate(sq)
                behind = np.concatenate([[False], sq[1:] < mx[:-1]])
                ext = np.concatenate([[0], mx[:-1] - sq[1:]])
                reo.append((int(behind.sum()), len(sq), int((behind & (ext >= 3)).sum())))
            dd = (res.dequeue[df] - res.arrival[df]) * 1e3
            fl.append(dict(p95=float(np.percentile(dd, 95)) if len(dd) else float("nan"),
                           ratio=float(pay[df].sum()) / max(1.0, float(pay[mf].sum()))))
        r["reorder_pct_mean"] = float(np.mean([100.0 * x[0] / max(1, x[1]) for x in reo])) if reo else 0.0
        r["reorder_pct_worst"] = float(max([100.0 * x[0] / max(1, x[1]) for x in reo])) if reo else 0.0
        r["reorder3_pct_worst"] = float(max([100.0 * x[2] / max(1, x[1]) for x in reo])) if reo else 0.0
        r["flow_p95_worst"] = float(np.nanmax([x["p95"] for x in fl])) if fl else float("nan")
        r["flow_ratio_min"] = float(min(x["ratio"] for x in fl)) if fl else float("nan")
        sq = sum(x["ratio"] ** 2 for x in fl)
        r["flow_ratio_jain"] = (sum(x["ratio"] for x in fl) ** 2 / (len(fl) * sq)) if fl and sq > 0 else float("nan")
        for k, cause in (("drop_tb", 1), ("drop_buf", 2), ("drop_red", 3), ("drop_codel", 4), ("drop_dl", 5)):
            r[k] = int(((res.cls == ci) & (res.cause == cause)).sum())
        out[c] = r
    return out


COLS = ["config", "regime", "rep", "cls", "sent", "recv", "lost", "loss_pct", "thr_mbps", "offered_mbps", "d_mean", "d_p50", "d_p95",
        "d_p99", "d_max", "d_bw_mean", "d_bw_p95", "d_bw_p99", "late", "late_pct", "miss_pct", "reorder_pct_mean", "reorder_pct_worst",
        "reorder3_pct_worst", "flow_p95_worst", "flow_ratio_min", "flow_ratio_jain", "drop_tb", "drop_buf", "drop_red", "drop_codel",
        "drop_dl"]


def job(args):
    regime, rep, names = args
    flows = flows_default()
    sched = P.schedule(regime, rep)
    tr = to_trace(sched, flows)
    cf = P.configs()
    rows = []
    for n in names:
        res = simulate(tr, to_simcfg(cf[n]))
        m = metrics(res, sched, flows)
        for c in P.CLS:
            rows.append([n, regime, rep, c] + [m[c].get(k, "") for k in COLS[4:]])
    return rows


def sweep(reps, procs, rep0=1, names=None):
    names = names or list(P.configs())
    jobs = [(rg, r, names) for r in range(rep0, rep0 + reps) for rg in P.RHO]
    os.makedirs(OUT, exist_ok=True)
    path = os.path.join(OUT, "sim_runs.csv")
    with open(path, "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(COLS)
        with Pool(procs) as pool:
            for rows in pool.imap_unordered(job, jobs):
                w.writerows(rows)
                f.flush()
                print(rows[0][1], rows[0][2], "done", flush=True)
    return path


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("cmd", choices=["sweep", "one"])
    ap.add_argument("--reps", type=int, default=20)
    ap.add_argument("--rep0", type=int, default=1)
    ap.add_argument("--procs", type=int, default=8)
    ap.add_argument("--only", nargs="*")
    a = ap.parse_args()
    if a.cmd == "one":
        import time
        t0 = time.time()
        rows = job(("overload", 1, a.only or ["BASE"]))
        for r in rows:
            print(r[:4], [round(x, 3) if isinstance(x, float) else x for x in r[4:20]])
        print(f"{time.time() - t0:.1f} s")
    else:
        sweep(a.reps, a.procs, a.rep0, a.only)
