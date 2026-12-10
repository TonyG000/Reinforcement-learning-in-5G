#!/usr/bin/env python3
"""Re-detect the UE tunnel roles with the runner's own probe (testbed2.check_tunnels re-runs the QFI probe when roles.json
is older than 5.5 h) and print the usable tunnels. Usage: python3 overnight7/tunnels7.py"""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
for p_ in ("scripts/rl", "scripts/rl/ps_agent", "scripts/rl/ps_theory"):
    sys.path.insert(0, os.path.join(ROOT, p_))
import testbed2 as T2                                              # noqa: E402

R = T2.check_tunnels()
print("ok", R["ok"], "rest", R["rest"], "dead", R.get("dead_at_check"), "usable", len(R["ok"]) + len(R["rest"]))
