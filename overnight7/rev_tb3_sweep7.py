#!/usr/bin/env python3
"""25 Nov 2026 (Tony: investigate a two-rate three-colour token bucket). Point sweep of the trTCM configurations (tb = flow3 / class3,
352 ids) on the four evaluation distributions x the five intensities x two seeds, over a grid of peak-rate multiples (PIR / GFBR) and
yellow admission thresholds; plus the 528 two-colour / no-bucket baseline on voice-video (the other three are in results/v7/sweep.jsonl).
Output rows as results/v7/sweep.jsonl plus pir, yf. Usage: python3 overnight7/rev_tb3_sweep7.py sweep <procs> | table"""
import json
import os
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, ROOT)
import overnight7.multi as M                                       # noqa: E402

OUT = os.path.join(ROOT, "results", "rev_nov5", "tb3")
RAW = os.path.join(OUT, "sweep_tb3.jsonl")
DISTS = ["balanced", "gaming-heavy", "video-heavy", "voice-video"]
PIRS = [float(x) for x in os.environ.get("TB3_PIRS", "1.5,2.0").split(",")]   # 25 Nov 15:05: grid cut (host hard-resets under load; 9 combos = 12 h); 1.25 and other yellow thresholds in a second pass if promising
YFS = [float(x) for x in os.environ.get("TB3_YFS", "0.5").split(",")]
REPS = (1, 2)
BASE = sorted(M.S.SETUPS) if hasattr(M.S, "SETUPS") and isinstance(M.S.SETUPS, (list, tuple, set)) else None
_G = {}


def all_cids():
    import overnight7.fqi_env as E
    base = sorted(E.ALL)
    new = sorted({c[:-len(c.split("|")[-1])] + c.split("|")[-1] + "3" for c in base if c.endswith("|flow") or c.endswith("|class")})
    return base, new


def _init(mx, rep):
    _G["mx"], _G["sched"] = mx, M.schedule(mx, rep)
    M.depths(mx, rep)


def _job(a):
    cid, pir, yf, rep = a
    M.TB3_PIR, M.TB3_YF = pir, yf
    try:
        g = M.sim_one(_G["mx"], rep, cid, _G["sched"])
        return dict(mix=_G["mx"]["label"], dist=_G["mx"]["dist"], rho=_G["mx"]["rho"], rep=rep, cid=cid, pir=pir, yf=yf, groups=g, viol=M.voice_violation(g))
    except Exception as e:                                         # noqa: BLE001
        return dict(mix=_G["mx"]["label"], dist=_G["mx"]["dist"], rho=_G["mx"]["rho"], rep=rep, cid=cid, pir=pir, yf=yf, error=repr(e))


def sweep(procs):
    import multiprocessing as mp
    os.makedirs(OUT, exist_ok=True)
    base, new = all_cids()
    done = set()
    if os.path.exists(RAW):
        for ln in open(RAW):
            r = json.loads(ln)
            done.add((r["mix"], r["rep"], r["cid"], r["pir"], r["yf"]))
    for dist in DISTS:
        for rho in M.RHOS:
            mx = M.mix_named(dist, rho)
            for rep in REPS:
                todo = [(c, p, y, rep) for c in new for p in PIRS for y in YFS]
                if dist == "voice-video":
                    todo += [(c, 0.0, 0.0, rep) for c in base]
                todo = [t for t in todo if (mx["label"], rep, t[0], t[1], t[2]) not in done]
                if not todo:
                    continue
                t = time.time()
                with mp.Pool(procs, initializer=_init, initargs=(mx, rep)) as pool, open(RAW, "a") as fh:
                    for r in pool.imap_unordered(_job, todo, chunksize=8):
                        fh.write(json.dumps(r) + "\n")
                print(f"{mx['label']} rep {rep}: {len(todo)} runs in {time.time() - t:.0f} s", flush=True)


if __name__ == "__main__":
    if sys.argv[1] == "sweep":
        sweep(int(sys.argv[2]) if len(sys.argv) > 2 else 28)
