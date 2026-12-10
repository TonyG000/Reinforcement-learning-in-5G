#!/bin/bash
# Keep the best checkpoint of every PPO run: ppo7.py/ppo_warm7.py overwrite <tag>.zip after each evaluation; this loop
# copies it to <tag>_best.zip whenever the curve's last point is a new minimum of the held-out penalty (4 Nov evening).
cd "$(dirname "$0")/.." || exit 1
while true; do
  for c in results/v7/ppo/ppo_*_curve.json results/v7/ppo/ppowarm_*_curve.json; do
    [ -f "$c" ] || continue
    tag=$(basename "$c" _curve.json); case "$tag" in *_a) continue;; esac
    python3 - "$c" "$tag" <<'PY'
import json, os, shutil, sys
c, tag = sys.argv[1], sys.argv[2]
d = json.load(open(c)); cur = d["curve"]
if not cur: sys.exit()
pens = [p["penalty"] for p in cur]
z = f"results/v7/ppo/{tag}.zip"; b = f"results/v7/ppo/{tag}_best.zip"; m = f"results/v7/ppo/{tag}_best.json"
seen = json.load(open(m)) if os.path.exists(m) else {"steps": -1, "penalty": float("inf")}
last = cur[-1]
if last["penalty"] <= min(pens) and last["penalty"] < seen["penalty"] and last["steps"] != seen["steps"] and os.path.exists(z) and os.path.getmtime(z) >= os.path.getmtime(c) - 120:
    shutil.copy(z, b); json.dump(dict(steps=last["steps"], penalty=last["penalty"]), open(m, "w"))
    print(f"{tag}: best checkpoint at {last['steps']} steps, penalty {last['penalty']:.1f}", flush=True)
PY
  done
  sleep 120
done
