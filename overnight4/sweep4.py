#!/usr/bin/env python3
"""Overnight 4 sweep: sharded, resumable, core20 profile, with (a) the T-B traffic wrapper (heterogeneity fields of a
scenario, DECISIONS4 5) and (b) successive halving for test sets (DECISIONS4 2): stage 1 runs seed A1 on all 528 setups
(+ shared queue), keeps the top 60 by score plus the best of every structure plus the mandatory set, stage 2 runs the kept
set on seeds A2..A5 and B1..B5. Shards: results/v4/<table>/<mix>__r<seed>.csv.gz (same columns as run 1) and
results/v4/<table>/<mix>__kept.json for halving.
Usage: python3 overnight4/sweep4.py <table> [procs] [--full]   (table = a part of data/v4_mixes.json)"""
import csv
import gzip
import json
import os
import sys
import time
from multiprocessing import Pool

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
for p in ("scripts/rl", "scripts/rl/ps_agent", "scripts/rl/ps_theory"):
    sys.path.insert(0, os.path.join(ROOT, p))
sys.path.insert(0, ROOT)
import ps_study3 as S                                              # noqa: E402
import overnight.sla as sla                                        # noqa: E402
import overnight.sweep as SW                                       # noqa: E402
import overnight4.gen4 as G4                                       # noqa: E402

OUT = os.path.join(ROOT, "results", "v4")
A_SEEDS, B_SEEDS, TRAIN_SEEDS = [1, 2, 3, 4, 5], [6, 7, 8, 9, 10], [11, 12, 13, 14, 15]
KEEP_TOP = 60


def structure(c):
    d = S.parse_cid(c)
    return (d["outer"], d["wfq"], d["drop"], d["tb"], d["setup"])


def mandatory():
    import overnight2.rules as RU
    m = set(c for c in sla.all_setups() if S.parse_cid(c)["setup"] == "1pc")
    m |= set(sla.PCF_STRICT) | set(sla.PCF_GENEROUS)
    for v in RU.PCF_VARIANTS.values():
        m |= set(v)
    gates = json.load(open(os.path.join(ROOT, "results", "grid_sweep", "gates.json")))
    m.add(gates["best_single_safe"])
    m.add(sla.SHARED_QUEUE)
    return m


def kept_set(rows):
    """rows of stage 1 (one seed) -> kept setups"""
    sc = {}
    for r in rows:
        if r[-1]:
            continue
        v, g = float(r[7]), float(r[12])
        be_share = float(r[18])
        be_bps = be_share * sla.C_BPS if be_share == be_share else float("nan")
        sc[r[1]] = sla.score(g, v, be_bps, be_backlogged=(be_share == be_share), be_offered_bps=float(r[17]) * 1e6)
    ranked = sorted(sc, key=lambda c: -sc[c])
    keep = set(ranked[:KEEP_TOP]) | mandatory()
    best_of = {}
    for c in ranked:
        if c == sla.SHARED_QUEUE:
            continue
        st = structure(c)
        if st not in best_of:
            best_of[st] = c
    keep |= set(best_of.values())
    return sorted(keep & set(sc)), {c: sc[c] for c in sc}


def _init():
    SW._init_worker()
    G4.install_schedule_wrapper()


def job(a):
    table, scn, rep, cids = a
    path = os.path.join(OUT, table, f"{scn}__r{rep}.csv.gz")
    if os.path.exists(path):
        return path, 0, 0.0
    t0 = time.time()
    if scn not in S.MAXFRAME:
        S.MAXFRAME[scn] = S.max_frame_pkts(scn, range(1, 11))
    sched = S.schedule(scn, rep)
    rows = [SW.run_one(scn, rep, c, sched) for c in cids]
    tmp = path + f".part{os.getpid()}"
    with gzip.open(tmp, "wt", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(SW.COLS)
        w.writerows(rows)
    os.replace(tmp, path)
    return path, len(rows), time.time() - t0


def stage1_job(a):
    table, scn, cids = a
    path, n, dt = job((table, scn, A_SEEDS[0], cids))
    kp = os.path.join(OUT, table, f"{scn}__kept.json")
    if not os.path.exists(kp):
        rows = list(csv.reader(gzip.open(path, "rt")))[1:]
        keep, sc = kept_set(rows)
        json.dump(dict(kept=keep, n_kept=len(keep), stage1_scores=sc), open(kp, "w"))
    return path, n, dt


def run(table, procs=30, full=False, seeds=None):
    J = G4.register_all()
    mixes = list(J[table])
    cids = sla.all_setups() + [sla.SHARED_QUEUE]
    os.makedirs(os.path.join(OUT, table), exist_ok=True)
    S.bucket_depths()
    G4.install_schedule_wrapper()
    for m in mixes:
        if m not in S.MAXFRAME:
            S.MAXFRAME[m] = S.max_frame_pkts(m, range(1, 11))
    t0 = time.time()
    with Pool(procs, initializer=_init) as pool:
        if full:
            seeds = seeds or TRAIN_SEEDS
            todo = [(table, m, r, cids) for m in mixes for r in seeds if not os.path.exists(os.path.join(OUT, table, f"{m}__r{r}.csv.gz"))]
            print(f"{table}: full protocol, {len(todo)} shards on {procs} procs", flush=True)
            for k, (path, n, dt) in enumerate(pool.imap_unordered(job, todo)):
                if k % 10 == 0 or k == len(todo) - 1:
                    el = time.time() - t0
                    print(f"{table}: {k + 1}/{len(todo)} elapsed {el / 60:.1f} min, projected {el / (k + 1) * len(todo) / 60:.1f} min", flush=True)
        else:
            todo1 = [(table, m, cids) for m in mixes if not os.path.exists(os.path.join(OUT, table, f"{m}__kept.json"))]
            print(f"{table}: halving stage 1, {len(todo1)} mixes on {procs} procs", flush=True)
            for k, (path, n, dt) in enumerate(pool.imap_unordered(stage1_job, todo1)):
                if k % 10 == 0 or k == len(todo1) - 1:
                    el = time.time() - t0
                    print(f"{table} stage 1: {k + 1}/{len(todo1)} elapsed {el / 60:.1f} min", flush=True)
            todo2 = []
            for m in mixes:
                keep = json.load(open(os.path.join(OUT, table, f"{m}__kept.json")))["kept"]
                for r in A_SEEDS[1:] + B_SEEDS:
                    if not os.path.exists(os.path.join(OUT, table, f"{m}__r{r}.csv.gz")):
                        todo2.append((table, m, r, keep))
            print(f"{table}: halving stage 2, {len(todo2)} shards (kept sets {np.mean([len(j[3]) for j in todo2]) if todo2 else 0:.0f} setups on average)", flush=True)
            t1 = time.time()
            for k, (path, n, dt) in enumerate(pool.imap_unordered(job, todo2)):
                if k % 20 == 0 or k == len(todo2) - 1:
                    el = time.time() - t1
                    print(f"{table} stage 2: {k + 1}/{len(todo2)} elapsed {el / 60:.1f} min, projected {el / (k + 1) * len(todo2) / 60:.1f} min", flush=True)
    print(f"{table}: DONE in {(time.time() - t0) / 60:.1f} min", flush=True)


if __name__ == "__main__":
    table = sys.argv[1]
    procs = int(sys.argv[2]) if len(sys.argv) > 2 and sys.argv[2].isdigit() else 30
    seeds = None
    for i, a in enumerate(sys.argv):
        if a == "--seeds":
            lo, hi = sys.argv[i + 1].split("-")
            seeds = list(range(int(lo), int(hi) + 1))
    run(table, procs, full="--full" in sys.argv, seeds=seeds)
