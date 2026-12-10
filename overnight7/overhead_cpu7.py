#!/usr/bin/env python3
"""Per-decision overhead of the deep RL controller on the testbed host (5 Nov 2026, for the paper's overhead figure).

Three parts, each timed as 1000 calls (mean, p50, p95, max, in ms), single BLAS thread as deployed:
  obs       the observation build from the scheduler samples of a recorded run (window_rates over the 30-s window,
            the 19 traffic features, the 21 one-hot configuration features, the 8 queued-byte sums)
  ppo       PPO policy inference (stable-baselines3 predict, deterministic) on the recorded observations
  dqn       DQN policy inference, same
  telemetry (--telemetry; touches the UPF pod, so only when the testbed is idle) the scheduler read: 1000 in-pod
            `psctl stats` calls timed inside the pod, and 100 full `kubectl exec` round trips from the host
Output: results/v7/overhead_cpu7.json and .md (appended with the host load at the time).
Usage: python3 overnight7/overhead_cpu7.py [--telemetry] [run dir of a dqn testbed run]"""
import os
os.environ.setdefault("OMP_NUM_THREADS", "1"); os.environ.setdefault("MKL_NUM_THREADS", "1")
import gzip
import json
import subprocess
import sys
import time

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
for p_ in ("scripts/rl", "scripts/rl/ps_agent", "scripts/rl/ps_theory"):
    sys.path.insert(0, os.path.join(ROOT, p_))
sys.path.insert(0, ROOT)
import ps_testbed as P                                             # noqa: E402
import live_cont as L                                              # noqa: E402
import overnight7.train7 as T7                                     # noqa: E402
import overnight7.live7 as L7                                      # noqa: E402

N = 1000
OUT = os.path.join(ROOT, "results", "v7")


def stats(ts):
    a = np.array(ts) * 1e3
    return dict(n=len(a), mean_ms=float(a.mean()), p50_ms=float(np.percentile(a, 50)), p95_ms=float(np.percentile(a, 95)), max_ms=float(a.max()))


def load_samples(d):
    out = []
    for ln in gzip.open(os.path.join(d, "monitor.txt.gz"), "rt"):
        if ln.startswith("T "):
            _, ts, js = ln.split(" ", 2)
            try:
                out.append((float(ts), json.loads(js)))
            except Exception:
                pass
    meta = json.load(open(os.path.join(d, "meta.json")))
    return out, meta


def main():
    tele = "--telemetry" in sys.argv
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    d = args[0] if args else sorted(p for p in os.listdir(os.path.join(OUT, "testbed", "runs")) if p.startswith("live7_dqn_"))[-1]
    if not os.path.isabs(d):
        d = os.path.join(OUT, "testbed", "runs", d)
    samples, meta = load_samples(d)
    flows = meta["flows"]
    mx_live = dict(flows=[dict(fid=f["fid"], cls=f["cls"], rate=0.0) for f in flows])
    res = dict(run=os.path.basename(d), load_1min=os.getloadavg()[0], when=time.strftime("%Y-%m-%d %H:%M:%S"), n_samples=len(samples))
    # observation build: for 1000 decision instants spread over the run, the same code path as live7.run_one
    cid = meta["initial_cfg"]
    ts_all = [s[0] for s in samples]
    instants = np.linspace(ts_all[0] + L7.OBS_S + 1, ts_all[-1], N)
    obs, times = [], []
    for now in instants:
        t0 = time.perf_counter()
        smp = [x for x in samples if x[0] > now - L7.OBS_S - 0.25 and x[0] <= now]
        rates, T = L.window_rates(smp, now - L7.OBS_S - 0.25, now)
        x = T7.state_feats(mx_live, rates)
        last = smp[-1][1] if smp else {}
        qb = [0.0] * 8
        for gq, b in enumerate(last.get("qlen_b", [])[:64]):
            qb[gq // 8] += float(b)
        x = list(x) + T7.setup_feats(cid) + [v / 1e5 for v in qb]
        times.append(time.perf_counter() - t0)
        obs.append(np.asarray(x, np.float32))
    res["obs_build"] = stats(times)
    sel = json.load(open(os.path.join(OUT, "ppo", "selected.json")))
    zips = {"dqn": sel["UPF"]["arm"].split(":", 1)[1]}
    for nm, pen in sel["UPF"]["ranking"]:
        if nm.startswith("PPO"):
            zips["ppo"] = os.path.join("results", "v7", "ppo", nm.replace("PPO RL-UPF ", "ppo_upf_").replace(" best", "_best.zip")); break
    from stable_baselines3 import PPO, DQN
    for algo, z in zips.items():
        model = (PPO if algo == "ppo" else DQN).load(os.path.join(ROOT, z), device="cpu")
        for o in obs[:20]:
            model.predict(o, deterministic=True)                   # warm-up
        times = []
        for o in obs:
            t0 = time.perf_counter(); model.predict(o, deterministic=True); times.append(time.perf_counter() - t0)
        res[f"{algo}_inference"] = dict(zip=z, **stats(times))
    if tele:
        upf = P.upf_pod() if hasattr(P, "upf_pod") else meta["upf"]
        sc = ("i=0; while [ $i -lt %d ]; do a=$(date +%%s%%N); /tmp/psctl %s stats > /dev/null; b=$(date +%%s%%N); echo $((b-a)); i=$((i+1)); done" % (N, P.PIN))
        o = subprocess.run(["kubectl", "exec", "-n", P.NS, upf, "-c", "upf", "--", "sh", "-c", sc], capture_output=True, text=True, timeout=600).stdout
        ns = [int(v) for v in o.split() if v.strip().isdigit()]
        res["telemetry_in_pod"] = stats([v / 1e9 for v in ns])
        times = []
        for _ in range(100):
            t0 = time.perf_counter(); P.psstats(upf); times.append(time.perf_counter() - t0)
        res["telemetry_exec_roundtrip"] = stats(times)
    json.dump(res, open(os.path.join(OUT, "overhead_cpu7.json"), "w"), indent=1)
    L_ = [f"# Per-decision overhead of the deep RL controller on the testbed host ({res['when']}, 1-min load {res['load_1min']:.1f})", "",
          f"Observations rebuilt from the scheduler samples of `{res['run']}` ({res['n_samples']} samples at 0.5 s); one BLAS thread; {N} calls each.", "",
          "| step | calls | mean ms | p50 ms | p95 ms | max ms |", "|---|---|---|---|---|---|"]
    for k, lab in (("telemetry_in_pod", "scheduler read, `psctl stats` inside the UPF pod"), ("telemetry_exec_roundtrip", "scheduler read, full kubectl exec round trip from the host"),
                   ("obs_build", "observation build (30-s window rates, 19 + 21 + 8 features)"), ("ppo_inference", "PPO inference (MlpPolicy 128x128, deterministic)"), ("dqn_inference", "DQN inference (MlpPolicy 256x256, argmax over 528)")):
        if k in res:
            s = res[k]; L_.append(f"| {lab} | {s['n']} | {s['mean_ms']:.3f} | {s['p50_ms']:.3f} | {s['p95_ms']:.3f} | {s['max_ms']:.3f} |")
    L_.append(""); L_.append("The deployed controller streams `psctl stats` every 0.5 s through one long-lived exec, so the per-decision cost is the in-pod read; the round trip is what a controller that opened a new exec per decision would pay.")
    open(os.path.join(OUT, "overhead_cpu7.md"), "w").write("\n".join(L_) + "\n")
    print("\n".join(L_))


if __name__ == "__main__":
    main()
