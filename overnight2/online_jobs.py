#!/usr/bin/env python3
"""T4 job lists. Usage: python3 overnight2/online_jobs.py main|long|ablate  -> results/online/jobs_<name>.json
  main   M1, M2, M3, M4, M5, M6, M7a (0.05), M7b (0.1) x 5 gap levels x 20 schedules x 3 learner seeds, H = 360
  long   M2, M3 at G1:1.8 and G2:1.0, H = 1080
  ablate M3 without the mask, M3 with kappa = 1, at G1:1.8 and G2:1.0"""
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
OUT = os.path.join(ROOT, "results", "online")
GAPS = ["G0", "G1:0.5", "G1:1.8", "G2:0.5", "G2:1.0"]
SCHEDULES = list(range(20))
SEEDS = [0, 1, 2]


def alpha_for(gap):
    p = os.path.join(OUT, "linucb_alpha.json")
    if os.path.exists(p):
        return json.load(open(p)).get(f"{gap}|best", 0.5)
    return 0.5


def main():
    which = sys.argv[1]
    jobs = []
    if which == "main":
        for gap in GAPS:
            for sch in SCHEDULES:
                for sd in SEEDS:
                    base = dict(gap=gap, schedule=sch, seed=sd, H=360)
                    jobs.append(dict(method="M1", **base))
                    jobs.append(dict(method="M2", **base))
                    jobs.append(dict(method="M3", **base))
                    jobs.append(dict(method="M4", fallback=True, **base))
                    jobs.append(dict(method="M5", **base))
                    jobs.append(dict(method="M6", alpha=alpha_for(gap), **base))
                    jobs.append(dict(method="M7a", eps=0.05, **base))
                    jobs.append(dict(method="M7b", eps=0.1, **base))
    elif which == "long":
        for gap in ("G1:1.8", "G2:1.0"):
            for sch in SCHEDULES:
                for sd in SEEDS:
                    base = dict(gap=gap, schedule=sch, seed=sd, H=1080)
                    jobs.append(dict(method="M2", **base))
                    jobs.append(dict(method="M3", **base))
    elif which == "ablate":
        for gap in ("G1:1.8", "G2:1.0"):
            for sch in SCHEDULES:
                for sd in SEEDS:
                    base = dict(gap=gap, schedule=sch, seed=sd, H=360)
                    jobs.append(dict(method="M3nomask", mask=False, **base))
                    jobs.append(dict(method="M3kappa1", kappa=1.0, **base))
                    jobs.append(dict(method="M3lag1", lag=1, **base))
    p = os.path.join(OUT, f"jobs_{which}.json")
    json.dump(jobs, open(p, "w"))
    print(p, len(jobs), "sessions")


if __name__ == "__main__":
    main()
