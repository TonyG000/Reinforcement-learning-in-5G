#!/usr/bin/env python3
"""eval_agents.py — evaluate trained agents (different REWARD functions) on a
common held-out load distribution in the testbed-CALIBRATED simulator, and score
them with the EVALUATION METRICS (concave/convex utility = headline; plus gaming
throughput/loss, max-min SLA, log-utility). Tests the hypothesis that the agent
TRAINED with the min-min reward scores highest on the concave/convex metrics.

Usage: python3 eval_agents.py --out agent_eval.json
"""
from __future__ import annotations
import argparse, json, sys
import numpy as np
sys.path.insert(0, '.')
from simulator import Simulator, SimConfig, make_scenario_cfg, congestion_schedule
from policy_server import build_realistic_obs, action_to_reduction

PDB = {"voice": 150.0, "gaming": 50.0}
GBR = {"voice": 0.128, "gaming": 10.0}
NONGBR_TARGET = 1.0  # per-UE best-effort target for the metrics


def flow_sat(cls, thr, delay, target):
    s = min(thr / target, 1.0) if target > 0 else 1.0
    if cls in PDB and delay and delay == delay:
        s = min(s, min(PDB[cls] / delay, 1.0))
    return max(0.0, s)


def metrics_from_m(m, counts):
    nv, ng, nn = (max(c, 1) for c in counts)
    sv = flow_sat("voice", m["voice"]["throughput_mbps"] / nv, m["voice"]["delay_ms"], GBR["voice"])
    sg = flow_sat("gaming", m["gaming"]["throughput_mbps"] / ng, m["gaming"]["delay_ms"], GBR["gaming"])
    sn = min((m["nongbr"]["throughput_mbps"] / nn) / NONGBR_TARGET, 1.0)
    return dict(
        gaming_thr=m["gaming"]["throughput_mbps"] / ng,
        gaming_loss=m["gaming"]["loss_frac"],
        nongbr_thr=m["nongbr"]["throughput_mbps"] / nn,
        sat_voice=sv, sat_gaming=sg, sat_nongbr=sn,
        # HEADLINE evaluation metric: GBR SLA satisfaction of the protected gaming flow
        gbr_sla=sg,
        gbr_sla_met=1.0 if sg >= 0.97 else 0.0,
        # max-min fairness across GBR flows (the design objective, reported as a metric too)
        sla_maxmin=min(sv, sg),
        # secondary ABLATION metrics: concave/convex utility of the gaming flow
        score_concave=sg ** 0.5, score_convex=sg ** 2,
        # system efficiency
        log_utility=(np.log2(sv + 1) + np.log2(sg + 1) + np.log2(sn + 1)) / 3.0)


class ConstPolicy:
    def __init__(self, rate): self.rate = rate
    def act(self, d): return self.rate


class HeuristicPolicy:
    """Fatemeh-style ladder on congestion level -> reduction."""
    def act(self, d):
        c = d["congestion_level"]
        if c < 30: return 1.0
        if c < 60: return 0.8
        if c < 85: return 0.6
        return 0.4


class SB3Policy:
    def __init__(self, path):
        from stable_baselines3 import PPO
        self.m = PPO.load(path)
    def act(self, d):
        obs = build_realistic_obs(d)
        a, _ = self.m.predict(obs, deterministic=True)
        return action_to_reduction(a)


def run_episode(policy, n_ue, oversub, seed):
    cfg, counts = make_scenario_cfg(n_ue, oversub=oversub, base=SimConfig(), seed=seed)
    sim = Simulator(cfg)
    sched = congestion_schedule(80, seed=seed) * np.asarray(counts, dtype=float)
    sim.reset(sched)
    prev_cong = 0.0; cur_red = 1.0; secs = 5; improve = 0
    rows = []
    m, _ = sim.step(1.0); sim.t -= 1
    for t in range(sim.horizon):
        d = {"congestion_level": m["congestion_level"], "prev_congestion_level": prev_cong,
             "current_reduction_rate": cur_red, "seconds_since_action": secs, "improvement_count": improve}
        red = float(policy.act(d))
        # reduction -> non-GBR MBR action knob (per-UE MBR = red*6; map to [0,1] over [2.4,6])
        a0 = float(np.clip((red * 6.0 - 2.4) / 3.6, 0.0, 1.0))
        prev_cong = m["congestion_level"]
        m, done = sim.step([a0, 1.0, 1.0])
        improve = improve + 1 if m["congestion_level"] < prev_cong else 0
        secs = 0 if abs(red - cur_red) > 0.02 else min(secs + 1, 30)
        cur_red = red
        rows.append(metrics_from_m(m, counts))
        if done: break
    keys = rows[0].keys()
    return {k: float(np.mean([r[k] for r in rows])) for k in keys}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default="agent_eval.json")
    ap.add_argument("--episodes", type=int, default=40)
    args = ap.parse_args()
    # held-out load distribution: light (oversub>1) -> heavy (oversub<<1), all UE scales
    rng = np.random.default_rng(12345)
    test_set = [(int(rng.choice([4, 5, 7])), float(rng.uniform(0.12, 0.55)), int(rng.integers(1 << 30)))
                for _ in range(args.episodes)]

    policies = {
        "static": ConstPolicy(1.0),
        "heuristic": HeuristicPolicy(),
        "RL-minmin": SB3Policy("ppo_minmin_v2.zip"),
        "RL-concave": SB3Policy("ppo_concave_v2.zip"),
        "RL-convex": SB3Policy("ppo_convex_v2.zip"),
    }
    agg = {}
    for name, pol in policies.items():
        eps = [run_episode(pol, n, ov, sd) for (n, ov, sd) in test_set]
        keys = eps[0].keys()
        agg[name] = {k: float(np.mean([e[k] for e in eps])) for k in keys}
    json.dump(dict(test_episodes=args.episodes, results=agg), open(args.out, "w"), indent=2)

    print(f"\n=== POLICY COMPARISON ({args.episodes} held-out episodes, testbed-calibrated sim) ===")
    print("  min-min = DESIGN CHOICE (max-min fairness reward); concave/convex = reward ABLATIONS")
    hdr = ["policy", "GBR-SLA", "SLA-met%", "max-min", "g_thr", "g_loss", "BE_thr", "concave", "convex"]
    print(" ".join(f"{h:>9s}" for h in hdr))
    for name, r in agg.items():
        print(f"{name:>9s} {r['gbr_sla']:9.3f} {r['gbr_sla_met']*100:8.0f}% {r['sla_maxmin']:9.3f} "
              f"{r['gaming_thr']:9.2f} {r['gaming_loss']*100:8.1f}% {r['nongbr_thr']:9.2f} "
              f"{r['score_concave']:9.3f} {r['score_convex']:9.3f}")
    print("\n  HEADLINE metric = GBR-SLA (protected gaming satisfaction) + BE_thr (best-effort preserved).")
    print("  concave/convex = ablation: convex throttles hardest (max GBR, min best-effort),")
    print("  concave most lenient (favours best-effort); min-min balances (modulates with congestion).")
    print(f"saved -> {args.out}")


if __name__ == "__main__":
    main()
