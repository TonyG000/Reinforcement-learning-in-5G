#!/usr/bin/env python3
"""sim_eval.py — RL vs heuristic vs static across scenarios 3/5/30, both reward designs."""
import sys, os, numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from env import SliceEnv
from baselines import StaticNoPCF, HeuristicLadder
from evaluate import SB3Policy
from stable_baselines3 import PPO

EP = 40
MODELS = {"concave": PPO.load(os.path.join(os.path.dirname(__file__), "ppo_concave.zip")),
          "convex":  PPO.load(os.path.join(os.path.dirname(__file__), "ppo_convex.zip"))}


def run(controller, n_ue, shape, episodes=EP):
    R, SLA = [], []
    ok = {"voice": [], "gaming": [], "nongbr": []}
    g, n, v = [], [], []
    for ep in range(episodes):
        env = SliceEnv(obs_mode="realistic", n_ue=n_ue, reward_shape=shape, seed=10_000 + ep)
        out = env.reset(seed=10_000 + ep)
        obs = out[0] if isinstance(out, tuple) else out
        controller.reset(); info = {}; done = False
        nv, ng, nn = env.counts
        while not done:
            a = controller.act(obs, info, env.cfg)
            so = env.step([a]); obs, r, done, info = so[0], so[1], so[2], so[-1]
            R.append(r); o = info["per_flow_ok"]; m = info["metrics"]
            SLA.append(np.mean([o["voice"], o["gaming"], o["nongbr"]]))
            g.append(m["gaming"]["throughput_mbps"] / ng)
            n.append(m["nongbr"]["throughput_mbps"] / nn)
            v.append(m["voice"]["throughput_mbps"] / nv)
            for f in ok: ok[f].append(1.0 if o[f] else 0.0)
    return dict(reward=np.mean(R), sla=np.mean(SLA),
                g_thr=np.mean(g), n_thr=np.mean(n), v_thr=np.mean(v),
                g_ok=np.mean(ok["gaming"]), v_ok=np.mean(ok["voice"]), n_ok=np.mean(ok["nongbr"]))


for shape in ("concave", "convex"):
    print(f"\n================= REWARD DESIGN: {shape.upper()} =================")
    for n_ue in (3, 5, 30):
        print(f"\n--- Scenario {n_ue} UE (even-thirds) ---")
        ctrls = [("static", StaticNoPCF()), ("heuristic", HeuristicLadder()),
                 (f"RL-{shape}", SB3Policy(MODELS[shape]))]
        print(f"{'policy':12s}{'reward':>9s}{'SLA-sat':>9s}{'g_thr':>8s}{'g_ok':>7s}{'n_thr':>8s}{'v_ok':>7s}")
        for name, c in ctrls:
            r = run(c, n_ue, shape)
            print(f"{name:12s}{r['reward']:9.3f}{r['sla']:9.2f}{r['g_thr']:8.2f}{r['g_ok']:7.2f}{r['n_thr']:8.2f}{r['v_ok']:7.2f}")
print("\nreward=shaped reward (mean over flows); SLA-sat=frac flows meeting SLA; "
      "g_thr/n_thr=per-UE gaming/nongbr Mbps; g_ok/v_ok=gaming/voice SLA-met frac")
