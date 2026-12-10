#!/usr/bin/env python3
"""27 Nov 2026 (Prof. Limam, same-start + traffic-shift fairness check, step 2): 528-configuration sweep at each pre- and post-shift
condition of scenarios S1-S4, as static policies in the window-chained simulator (fqi_env.Env, the same engine as the ramps):
10 min of traffic per run = 60 windows of 10 s, 5 traffic seeds, scored on windows 3..60 (first 20 s dropped, as on the ramp).
One JSON line per (condition, cid, seed) in results/shift_exp/sweep/sweep.jsonl (resumable). Usage:
OMP_NUM_THREADS=1 python3 overnight7/rev_shift_sweep7.py sweep <workers> | table"""
import json
import os
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE)
sys.path.insert(0, ROOT); sys.path.insert(0, HERE)
import overnight7.fqi_env as E                                     # noqa: E402
import overnight7.multi as M                                       # noqa: E402

OUT = os.environ.get("SWEEP_OUT", os.path.join(ROOT, "results", "shift_exp", "sweep")); RAW = os.path.join(OUT, "sweep.jsonl")   # 2 Dec: SWEEP_OUT / SWEEP_CIDS for side sweeps
SCENARIOS = {"S1": (("balanced", 0.8), ("balanced", 1.2)), "S2": (("gaming-heavy", 1.2), ("video-heavy", 1.2)),
             "S3": (("voice-video", 0.8), ("gaming-heavy", 1.2)), "S4": (("video-heavy", 1.2), ("voice-video", 0.8))}
# 2 Dec 2026 (Prof. Limam TODO l.451): C-set cells. Composition-only shifts at constant load 0.8 and one load-only shift; same start as T.
C_SCEN = {"C0": (("voice-video", 0.8), ("voice-video", 1.2)), "C1": (("voice-video", 0.8), ("balanced", 0.8)),
          "C2": (("voice-video", 0.8), ("gaming-heavy", 0.8)), "C3": (("voice-video", 0.8), ("video-heavy", 0.8))}
if os.environ.get("SHIFT_SCEN_SET") == "C":
    SCENARIOS = C_SCEN
CONDS = sorted({c for pr in SCENARIOS.values() for c in pr})
if os.environ.get("SWEEP_CELLS"):                                   # 2 Dec: explicit cells "dist:rho,dist:rho" (stress diagnostics)
    CONDS = [(d, float(r)) for d, r in (x.split(":") for x in os.environ["SWEEP_CELLS"].split(","))]
SEEDS = (1, 2, 3, 4, 5)
RUN_S = 600.0; SKIP = 2                                            # 60 windows, score windows 3..60
CLS = ["ptt", "voice", "gaming", "cvideo", "bvideo", "tcp", "igame", "be"]


def long_schedule(mx, rep, run_s, seg_s=E.SEG_S, seg0=0):
    """run_s of traffic as chained 240-s segments (the generators fill at most one segment; same seeding as the ramp segments)"""
    import overnight7.live7 as V
    out = []
    for f in mx["flows"]:
        pk = []
        for i in range(int(np.ceil(run_s / seg_s))):
            pk += V.seg_schedule(f, i * seg_s, min((i + 1) * seg_s, run_s), rep, seg0 + i)
        out.append(pk)
    return out


def run_static(dist, rho, cid, rep, run_s=RUN_S):
    """returns per-window penalty list and per-window per-class late-or-lost %"""
    mx = M.mix_named(dist, rho)
    sched = long_schedule(mx, rep, run_s)
    env = E.Env(mx, sched, rep, rows=E.rows_of(mx, sched, 0.0, run_s))   # rows_of defaults to one 240-s segment
    env.reset(cid)
    pens, lol = [], []
    for _ in range(int(run_s / E.DECIDE_S)):
        _, _, _, info = env.step(cid)
        pens.append(float(info["penalty"])); lol.append([float(info["groups"][c]["lol_pct"]) if c in info["groups"] else None for c in CLS])
    return pens, lol


def job(task):
    os.environ["OMP_NUM_THREADS"] = "1"
    (dist, rho), cid, rep = task
    pens, lol = run_static(dist, rho, cid, rep)
    return dict(dist=dist, rho=rho, cid=cid, rep=rep, penalty=pens, lol=lol, mean=float(np.mean(pens[SKIP:])))


def load():
    return [json.loads(l) for l in open(RAW)] if os.path.exists(RAW) else []


def sweep(workers):
    import multiprocessing as mp
    os.makedirs(OUT, exist_ok=True)
    done = {(r["dist"], r["rho"], r["cid"], r["rep"]) for r in load()}
    cids = os.environ["SWEEP_CIDS"].split(",") if os.environ.get("SWEEP_CIDS") else sorted(E.ALL)
    todo = [(c, cid, s) for c in CONDS for s in SEEDS for cid in cids if (c[0], c[1], cid, s) not in done]
    print(len(done), "done,", len(todo), "to run", flush=True)
    with mp.get_context("spawn").Pool(workers) as pool, open(RAW, "a") as f:
        for i, r in enumerate(pool.imap_unordered(job, todo, chunksize=4)):
            f.write(json.dumps(r) + "\n"); f.flush()
            if i % 100 == 0:
                print(i, r["dist"], r["rho"], r["rep"], r["cid"], round(r["mean"], 2), flush=True)


def table():
    rows = load(); by = {}
    for r in rows:
        by.setdefault((r["dist"], r["rho"]), {}).setdefault(r["cid"], []).append(r["mean"])
    best = {}
    md = ["# Step 2: best fixed configuration per condition (mean penalty per window, windows 3-60, mean over seeds)", "", "| condition | seeds | B* | penalty | runner-up | penalty |", "|---|---|---|---|---|---|"]
    for c in sorted(by):                                           # every condition present in the rows (S and C cells)
        m = {cid: float(np.mean(v)) for cid, v in by[c].items()}; n = min(len(v) for v in by[c].values())
        o = sorted(m, key=m.get); best[c] = dict(cid=o[0], penalty=m[o[0]], n_seeds=n, all=m)
        md.append(f"| {c[0]} {c[1]} | {n} | `{o[0]}` | {m[o[0]]:.2f} | `{o[1]}` | {m[o[1]]:.2f} |")
    md += ["", "## per scenario", "", "| scenario | B*(pre) | pen@pre | pen@post | B*(post) | pen@post | pen@pre | same queues/inner/drop? |", "|---|---|---|---|---|---|---|---|"]
    for s, (pre, post) in SCENARIOS.items():
        if pre in best and post in best:
            bp, bq = best[pre]["cid"], best[post]["cid"]
            same = bp.split("|")[:2] + [bp.split("|")[4]] == bq.split("|")[:2] + [bq.split("|")[4]]
            md.append(f"| {s} | `{bp}` | {best[pre]['all'][bp]:.2f} | {best[post]['all'][bp]:.2f} | `{bq}` | {best[post]['all'][bq]:.2f} | {best[pre]['all'][bq]:.2f} | {'YES (flag)' if same else 'no'} |")
    open(os.path.join(OUT, "table.md"), "w").write("\n".join(md) + "\n")
    json.dump({f"{c[0]}|{c[1]}": {k: v for k, v in b.items() if k != "all"} for c, b in best.items()}, open(os.path.join(OUT, "best.json"), "w"), indent=1)
    print("\n".join(md))


if __name__ == "__main__":
    if sys.argv[1] == "sweep":
        sweep(int(sys.argv[2]))
    elif sys.argv[1] == "table":
        table()
