#!/usr/bin/env python3
"""train_bc.py — behavior-clone the OPTIMAL non-GBR throttle from the calibrated
simulator. Because the action is 1-D and the per-step allocation is a contextual
bandit (the optimal action depends only on the current offered load, not history),
the greedy-optimal action == the optimal action. We:

  1. sample many states: (scenario, oversub, schedule step, RANDOM current action),
  2. build the 7-dim UPF observation under that current action,
  3. find the OPTIMAL next action a* = argmax_a reward_shape(allocate(offered, a)),
  4. supervised-train an MLP obs -> a* (MSE).

This gives a stable, near-optimal modulating policy without PPO's corner-solution
instability. reward shape in {minmin, concave, convex} -> the design choice + ablations.

Usage: python3 train_bc.py --reward minmin --out ppo_minmin_upf.pt
"""
from __future__ import annotations
import argparse, sys
import numpy as np
sys.path.insert(0, ".")
from simulator import (Simulator, SimConfig, make_scenario_cfg, congestion_schedule,
                       action_to_mbrs, SCENARIOS, PEAK_PER_UE)

PDB = {"voice": 150.0, "gaming": 50.0}


def reward_of(m, counts, target_nongbr, mode):
    nv, ng, nn = (max(c, 1) for c in counts)

    def sat(cls, served, cnt, tgt, has_delay):
        thr = served / cnt
        s = min(thr / tgt, 1.0) if tgt > 0 else 1.0
        if has_delay and m[cls]["delay_ms"] > 0:
            s = min(s, min(PDB[cls] / m[cls]["delay_ms"], 1.0))
        return max(0.0, s)
    sv = sat("voice", m["voice"]["throughput_mbps"], nv, SimConfig().gbr_voice, True)
    sg = sat("gaming", m["gaming"]["throughput_mbps"], ng, SimConfig().gbr_gaming, True)
    sn = sat("nongbr", m["nongbr"]["throughput_mbps"], nn, target_nongbr, False)
    sats = [sv, sg, sn]
    if mode == "minmin":
        return float(min(sats))
    if mode == "concave":
        return float(np.mean([s ** 0.5 for s in sats]))
    if mode == "convex":
        return float(np.mean([s ** 2 for s in sats]))
    raise ValueError(mode)


def gen_dataset(reward, n_states, target_nongbr, seed=0):
    rng = np.random.default_rng(seed)
    base = SimConfig()
    NORM = base.capacity_mbps
    A_GRID = np.linspace(0.0, 1.0, 26)           # candidate actions a0
    X, Y = [], []
    scen_keys = list(SCENARIOS.keys())
    from simulator import SCENARIO_PEAK, PEAK_PER_UE
    while len(X) < n_states:
        nue = int(rng.choice(scen_keys))
        # link/offered ratio. MOSTLY congested (0.15-0.75, the eval regime where the
        # throttle must be sharp), plus a MINORITY uncongested (1.0-1.8, NO bottleneck ->
        # optimal action is no-throttle) so the agent is robust when there's no tc
        # bottleneck WITHOUT diluting the congested states that need hard throttling.
        ov = float(rng.uniform(0.15, 0.75)) if rng.random() < 0.8 else float(rng.uniform(1.0, 1.8))
        cfg, counts = make_scenario_cfg(nue, oversub=ov, base=base, seed=int(rng.integers(1 << 30)))
        sim = Simulator(cfg)
        # sample offered load from THIS scenario's per-UE peak (covers S7's reduced
        # rates + the multi-gaming mixes), spanning light->peak so the agent sees the
        # full range of per-flow states it will meet at deployment.
        pk = SCENARIO_PEAK.get(nue, PEAK_PER_UE)
        nv, ng, nn = counts
        gf = float(rng.uniform(0.5, 1.05))            # gaming load factor
        nf = float(rng.uniform(0.3, 1.05))            # non-GBR load factor
        off = {"voice": nv * pk["voice"], "gaming": ng * pk["gaming"] * gf,
               "nongbr": nn * pk["nongbr"] * nf}
        # QoS-CORRECT best-effort target = the RESIDUAL link capacity after the GBR
        # flows get their guaranteed rate (non-GBR is 5QI-9, GBR=0 -> entitled only to
        # what's left). Per-UE: (cap - voice_GBR - gaming_GBR)/n_BE. So the agent gives
        # gaming its GBR and hands best-effort exactly the leftover (and crushes it only
        # where gaming's GBR already exceeds the link). Pass --nongbr-target>0 to force a
        # fixed value instead.
        if target_nongbr and target_nongbr > 0:
            tgt = target_nongbr
        else:
            residual = cfg.capacity_mbps - cfg.gbr_voice - cfg.gbr_gaming
            tgt = max(0.3, residual / max(nn, 1))
        # optimal next action for THIS offered load (independent of a_prev)
        best_a, best_r = 0.0, -1e9
        for a in A_GRID:
            nb2, gm2, vo2 = action_to_mbrs(float(a), cfg)
            m2 = sim._metrics(sim._allocate(off, nb2, gm2, vo2))
            r = reward_of(m2, counts, tgt, reward)
            if r > best_r + 1e-4 or (abs(r - best_r) <= 1e-4 and a > best_a):
                best_r, best_a = r, float(a)
        # Build the obs under a current action a_prev. Half the time a_prev is RANDOM
        # (cover the whole obs space); half the time a_prev == the OPTIMAL (DAgger: the
        # held-optimal states the closed loop actually visits, where the target is to
        # HOLD a*). This teaches the agent to keep the right throttle, not oscillate.
        a_prev = best_a if rng.random() < 0.5 else float(rng.uniform(0.0, 1.0))
        nb, gm, vo = action_to_mbrs(a_prev, cfg)
        m_prev = sim._metrics(sim._allocate(off, nb, gm, vo))
        v, g, n = m_prev["voice"], m_prev["gaming"], m_prev["nongbr"]
        obs = [m_prev["congestion_level"] / 100.0,
               v["throughput_mbps"] / NORM, g["throughput_mbps"] / NORM, n["throughput_mbps"] / NORM,
               v["delay_ms"] / 200.0, g["delay_ms"] / 200.0, n["delay_ms"] / 200.0, a_prev]
        X.append(obs); Y.append([best_a])
    return np.asarray(X, dtype=np.float32), np.asarray(Y, dtype=np.float32)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--reward", required=True, choices=["minmin", "concave", "convex"])
    ap.add_argument("--out", required=True)
    ap.add_argument("--states", type=int, default=40000)
    ap.add_argument("--epochs", type=int, default=60)
    ap.add_argument("--nongbr-target", type=float, default=0.0,
                    help="0 = use per-scenario RESIDUAL (cap - GBR) as the best-effort target (QoS-correct); >0 = fixed")
    a = ap.parse_args()
    import torch
    from bc_model import BCPolicy
    print(f"generating {a.states} optimal demos (reward={a.reward}, nongbr_target={a.nongbr_target})...", flush=True)
    X, Y = gen_dataset(a.reward, a.states, a.nongbr_target)
    print(f"  dataset {X.shape} | target action mean={Y.mean():.2f} std={Y.std():.2f} "
          f"(low=throttle, high=no-throttle)", flush=True)
    Xt, Yt = torch.as_tensor(X), torch.as_tensor(Y)
    model = BCPolicy()
    opt = torch.optim.Adam(model.parameters(), lr=1e-3)
    lossf = torch.nn.MSELoss()
    n = len(Xt); bs = 512
    for ep in range(a.epochs):
        perm = torch.randperm(n)
        tot = 0.0
        for i in range(0, n, bs):
            idx = perm[i:i + bs]
            opt.zero_grad()
            loss = lossf(model(Xt[idx]), Yt[idx])
            loss.backward(); opt.step(); tot += loss.item() * len(idx)
        if ep % 10 == 0 or ep == a.epochs - 1:
            print(f"  epoch {ep}: mse={tot / n:.4f}", flush=True)
    torch.save(model.state_dict(), a.out)
    print(f"saved {a.out}", flush=True)


if __name__ == "__main__":
    main()
