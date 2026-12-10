#!/usr/bin/env python3
"""Sharded, resumable simulator sweep under the core20 profile (T3 grid table, T4 training table).
Every run records late-or-lost at the core20 thresholds (the simulator ran with 20 ms budgets for voice and gaming, so
drop-late dropped at 20 ms) AND rescored at the legacy thresholds (100 / 50 ms) from the same per-packet delays
(exact for drop-when-full setups, approximate for drop-late ones; DECISIONS 5).
Usage: python3 overnight/sweep.py grid|train [procs] [--seeds 1-10] [--cids all|pcf]
Output: results/grid_sweep/<table>/<scn>__r<rep>.csv.gz, one shard per (mix, seed), skipped if present."""
import csv
import gzip
import os
import sys
import time
from multiprocessing import Pool

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
for p in ("scripts/rl", "scripts/rl/ps_agent", "scripts/rl/ps_theory"):
    sys.path.insert(0, os.path.join(ROOT, p))
sys.path.insert(0, HERE)
sys.path.insert(0, ROOT)
import ps_study3 as S                                              # noqa: E402
import grid as G                                                   # noqa: E402
import overnight.sla as sla

OUT = os.path.join(ROOT, "results", "grid_sweep")
COLS = ["scn", "cfg", "rep", "profile",
        "voice_sent", "voice_lost_pct", "voice_late_pct", "voice_lol_pct", "voice_lol_legacy_pct",
        "gaming_sent", "gaming_lost_pct", "gaming_late_pct", "gaming_lol_pct", "gaming_lol_legacy_pct", "gaming_d_p99_ms", "gaming_flow_worst_pct",
        "be_thr_mbps", "be_off_mbps", "be_share_median", "gaming_heavy_lol_pct", "fill_median", "error"]
PROFILE = "core20"
_orig_group_metrics = S.group_metrics


def _group_metrics_both(per_flow, flows, scn):
    """legacy group_metrics plus late-or-lost at the legacy thresholds, from the same delays"""
    g = _orig_group_metrics(per_flow, flows, scn)
    legacy = sla.PROFILES["legacy"]
    cls_of = {f["fid"]: f["cls"] for f in flows}
    for gname, r in g.items():
        fids = [f["fid"] for f in flows if (gname == f["cls"]) or (gname == "gaming_normal" and f["cls"] == "gaming" and not f["heavy"]) or (gname == "gaming_heavy" and f["heavy"])]
        fs = [per_flow[x] for x in fids if x in per_flow]
        sent = sum(x["sent"] for x in fs)
        recv = sum(x["recv"] for x in fs)
        late_l = sum(int((x["d"] + S.SCORE_OFFSET_MS > legacy[cls_of[fid]]).sum()) for fid, x in zip(fids, fs))
        r["lol_legacy_pct"] = 100.0 * (sent - recv + late_l) / sent if sent else float("nan")
    return g


def _init_worker():
    S.PDB_MS = dict(S.PDB_MS)
    S.PDB_MS.update({k: int(v) for k, v in sla.PROFILES[PROFILE].items()})
    S.group_metrics = _group_metrics_both


def run_one(scn, rep, cid, sched):
    try:
        g, lf = S.sim_one(scn, rep, cid, sched)
    except Exception as e:                                         # a configuration the simulator refuses: recorded, not fatal
        return [scn, cid, rep, PROFILE] + [""] * (len(COLS) - 5) + [repr(e)[:80]]
    v, gm, be = g.get("voice", {}), g.get("gaming_normal", g.get("gaming", {})), g.get("be", {})   # compliant flows when a heavy flow exists
    hv = g.get("gaming_heavy", {})
    return [scn, cid, rep, PROFILE,
            v.get("sent", 0), f'{v.get("lost_pct", float("nan")):.4f}', f'{v.get("late_pct", float("nan")):.4f}', f'{v.get("miss_pct", float("nan")):.4f}', f'{v.get("lol_legacy_pct", float("nan")):.4f}',
            gm.get("sent", 0), f'{gm.get("lost_pct", float("nan")):.4f}', f'{gm.get("late_pct", float("nan")):.4f}', f'{gm.get("miss_pct", float("nan")):.4f}', f'{gm.get("lol_legacy_pct", float("nan")):.4f}',
            f'{gm.get("d_p99", float("nan")):.3f}', f'{gm.get("flow_miss_worst", float("nan")):.3f}',
            f'{be.get("thr_mbps", 0.0):.4f}', f'{be.get("offered_mbps", 0.0):.4f}', f'{lf["be_share_median"]:.5f}', f'{hv.get("miss_pct", float("nan")):.4f}', f'{lf["fill_median"]:.5f}', ""]


def job(a):
    table, scn, rep, cids = a
    path = os.path.join(OUT, table, f"{scn}__r{rep}.csv.gz")
    if os.path.exists(path):
        return path, 0, 0.0
    base = os.path.join(OUT, "train", f"{scn}__r{rep}.csv.gz")           # train96 / train144 reuse the run 1 training shards
    if table.startswith("train") and table != "train" and os.path.exists(base):
        os.symlink(os.path.abspath(base), path)
        return path, 0, 0.0
    t0 = time.time()
    if scn not in S.MAXFRAME:
        S.MAXFRAME[scn] = S.max_frame_pkts(scn, range(1, 11))
    sched = S.schedule(scn, rep)
    rows = [run_one(scn, rep, c, sched) for c in cids]
    tmp = path + f".part{os.getpid()}"
    with gzip.open(tmp, "wt", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(COLS)
        w.writerows(rows)
    os.replace(tmp, path)
    return path, len(rows), time.time() - t0


def cids_for(which):
    base = sla.all_setups()
    if which == "pcf":
        return sorted(set(sla.PCF_GENEROUS))
    return base + [sla.SHARED_QUEUE]


def main():
    table = sys.argv[1]
    procs = int(sys.argv[2]) if len(sys.argv) > 2 and sys.argv[2].isdigit() else 31
    seeds = None
    which = "all"
    for i, a in enumerate(sys.argv):
        if a == "--seeds":
            lo, hi = sys.argv[i + 1].split("-")
            seeds = list(range(int(lo), int(hi) + 1))
        if a == "--cids":
            which = sys.argv[i + 1]
    J = G.register_all()
    mixes = list(J[table])
    seeds = seeds or J.get(f"{table}_seeds", J["grid_seeds"])
    cids = cids_for(which)
    os.makedirs(os.path.join(OUT, table), exist_ok=True)
    S.bucket_depths()
    for m in mixes:                                                # frame cache in the parent, inherited by the workers
        if m not in S.MAXFRAME:
            S.MAXFRAME[m] = S.max_frame_pkts(m, range(1, 11))
    jobs = [(table, m, r, cids) for m in mixes for r in seeds]
    todo = [j for j in jobs if not os.path.exists(os.path.join(OUT, table, f"{j[1]}__r{j[2]}.csv.gz"))]
    if table.startswith("train") and table != "train":
        for j in list(todo):
            base = os.path.join(OUT, "train", f"{j[1]}__r{j[2]}.csv.gz")
            if os.path.exists(base):
                os.symlink(os.path.abspath(base), os.path.join(OUT, table, f"{j[1]}__r{j[2]}.csv.gz"))
                todo.remove(j)
    print(f"{table}: {len(mixes)} mixes x {len(seeds)} seeds x {len(cids)} setups; {len(todo)} of {len(jobs)} shards to run on {procs} procs", flush=True)
    t0 = time.time()
    done = 0
    with Pool(procs, initializer=_init_worker) as pool:
        for k, (path, n, dt) in enumerate(pool.imap_unordered(job, todo)):
            done += 1
            if k % 5 == 0 or done == len(todo):
                el = time.time() - t0
                print(f"{table}: shard {done}/{len(todo)} ({os.path.basename(path)}, {n} runs in {dt:.0f} s); elapsed {el / 60:.1f} min, "
                      f"projected total {el / done * len(todo) / 60:.1f} min", flush=True)
    print(f"{table}: DONE in {(time.time() - t0) / 60:.1f} min", flush=True)


if __name__ == "__main__":
    main()
