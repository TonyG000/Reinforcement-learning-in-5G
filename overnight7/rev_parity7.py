#!/usr/bin/env python3
"""11 Nov 2026 (reviewer parity): score all 528 configurations as static policies on the four checkpoint-selection ramps
(continuous 0.6..1.4, 5 x 240 s, same call as rev_conv_eval7 / pick_deeprl7, rep 1) and pick the best fixed configuration
and the best per-regime threshold rule under the same criterion the RL checkpoints are selected with (mean SLA penalty at
beta 0.2 over the four ramps). Raw per-window records cached in results/rev_nov5/parity/ramps_528.jsonl (one line per
config x dist, resumable). Usage: OMP_NUM_THREADS=1 python3 overnight7/rev_parity7.py sweep <workers> | table"""
import json
import os
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE)
sys.path.insert(0, ROOT); sys.path.insert(0, HERE)
import overnight7.fqi_env as E                                     # noqa: E402
import overnight7.fqi_eval7 as FE                                  # noqa: E402
import overnight7.multi as M                                       # noqa: E402

OUT = os.path.join(ROOT, "results", "rev_nov5", "parity"); RAW = os.path.join(OUT, "ramps_528.jsonl")
DISTS = ["balanced", "gaming-heavy", "video-heavy", "voice-video"]
CLS = ["ptt", "voice", "gaming", "cvideo", "bvideo", "tcp", "igame", "be"]


def job(task):
    cid, dist = task
    os.environ["OMP_NUM_THREADS"] = "1"
    FE.gen_dists()
    recs = E.ramp_episode(dist, lambda s, c, mx: cid, rep=1, cid0=cid)
    return dict(cid=cid, dist=dist, rho=[r["rho"] for r in recs], penalty=[float(r["penalty"]) for r in recs], flushed=int(sum(r["flushed"] for r in recs)),
                lol=[[float(r["groups"][c]["lol_pct"]) if c in r["groups"] else None for c in CLS] for r in recs])


def load():
    return [json.loads(l) for l in open(RAW)] if os.path.exists(RAW) else []


def sweep(workers):
    import multiprocessing as mp
    os.makedirs(OUT, exist_ok=True)
    done = {(r["cid"], r["dist"]) for r in load()}
    todo = [(c, d) for c in E.ALL for d in DISTS if (c, d) not in done]
    print(len(done), "done,", len(todo), "to run", flush=True)
    with mp.get_context("spawn").Pool(workers) as pool, open(RAW, "a") as f:
        for i, r in enumerate(pool.imap_unordered(job, todo)):
            f.write(json.dumps(r) + "\n"); f.flush()
            if i % 50 == 0:
                print(i, r["cid"], r["dist"], round(float(np.mean(r["penalty"])), 2), flush=True)


if __name__ == "__main__":
    if sys.argv[1] == "sweep":
        sweep(int(sys.argv[2]))
