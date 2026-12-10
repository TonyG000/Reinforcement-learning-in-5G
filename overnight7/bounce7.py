#!/usr/bin/env python3
"""Clean gNB-then-UE restart (the documented remedy when the tunnels stop passing traffic), then force a fresh tunnel-role
probe. Usage: python3 overnight7/bounce7.py"""
import os
import subprocess
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
for p_ in ("scripts/rl", "scripts/rl/ps_agent", "scripts/rl/ps_theory"):
    sys.path.insert(0, os.path.join(ROOT, p_))
import pl_testbed as PL                                            # noqa: E402

t = time.time()
ue = PL.clean_bounce()
print("bounced; new UE pod", ue, f"{time.time() - t:.0f} s")
rp = os.path.join(ROOT, "results", "pktsched", "testbed2", "roles.json")
os.utime(rp, (time.time() - 7 * 3600, time.time() - 7 * 3600))
time.sleep(60)
subprocess.run([sys.executable, os.path.join(HERE, "tunnels7.py")])
