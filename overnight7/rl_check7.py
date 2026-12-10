#!/usr/bin/env python3
"""Exit 0 if the run's curve is converged (>= 100k decisions, last 5 held-out penalties within 2 points, DQN epsilon <= 0.1), else 1."""
import json, sys, os
c = json.load(open(sys.argv[1]))["curve"]
if len(c) < 5 or c[-1]["steps"] < 100_000 or c[-1].get("eps", 0.0) > 0.1:
    sys.exit(1)
p = [x["penalty"] for x in c[-5:]]
sys.exit(0 if max(p) - min(p) <= 2.0 else 1)
