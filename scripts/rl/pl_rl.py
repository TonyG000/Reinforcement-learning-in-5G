#!/usr/bin/env python3
"""
pl_rl.py — the adaptive controllers of spec Section 6 on the shared harness: the RL pipeline chooser (PPO) with the
gated reward of spec 6.3, its training on TRAINING traffic only, and the controller wrapper used by pl_s6.py.

MENU (the pipelines an adaptive controller may choose every 5 s): {ADM-0, ADM-2P@1.0} x {Q1, Q2 split, Q1 scaled buffer
(n_flows x class buffer), Q2 full buffer} x {O-SP, O-SPF, O-WRR, O-FIFO} = 32 (round 2; round 1 had only Q1 and Q2 split). O-WFQ is omitted from the menu because it is identical to O-WRR in the fluid model
(results/csv/paired_S4.csv shows a zero difference), so it would only duplicate actions.

REWARD (training only; spec 6.3), per 5 s decision interval:
    if every voice and gaming flow-second in the interval meets its SLA:   r = BE delivered share in the interval (0..1)
    else:                                                                  r = -P_SLA x (1 - fraction of voice/gaming
                                                                               flow-seconds in the interval meeting the SLA)
    r -= P_STARVE x (fraction of the interval's seconds in which BE received < starvation_threshold of its demand)
    P_SLA = 10, P_STARVE = 1. Any SLA shortfall therefore costs more than the largest possible BE gain (1).

OBSERVATION (what the PCF can know at a decision; all from the previous interval's per-second records):
    offered rate per class / capacity (voice, gaming, BE); flows per class / 10; fraction of voice and gaming
    flow-seconds meeting the SLA; BE delivered share; worst BE second share; starved-second fraction; gaming delay p95 /
    100 ms; gaming queue-loss fraction; one-hot of the current menu entry (16). At t = 0 the interval stats are the
    neutral values (offered rates from the flow counts, SLA 1, BE 1).

TRAINING: scenarios from pl_sim.scenario(model, seed, split="seen"), model uniformly among the 10, seeds >= 1000 (the
evaluation seeds 0-19 are never used), PPO (stable-baselines3), 3 training seeds.
"""
from __future__ import annotations
import argparse, os, sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from pl_config import CFG, ROOT                                              # noqa: E402
from pl_metrics import flow_second_ok, weighted_percentile                   # noqa: E402
from pl_sim import build, pcfg, pipeline_label, scenario                     # noqa: E402
from admission_env import Pipeline                                           # noqa: E402
from traffic_model import MODELS                                             # noqa: E402

QUEUE_OPTIONS = (("Q1", "split"), ("Q2", "split"), ("Q1", "scaled"), ("Q2", "full"))   # round 2: buffer policies added
MENU = [pcfg(a, q, o, b) for a in ("ADM-0", "ADM-2P") for q, b in QUEUE_OPTIONS for o in ("O-SP", "O-SPF", "O-WRR", "O-FIFO")]
MENU_LABELS = [pipeline_label(p) for p in MENU]
P_SLA, P_STARVE = 10.0, 1.0
OBS_DIM = 12 + len(MENU)
TRAIN_SEED0 = 1000
AGENT_DIR = os.path.join(HERE, "pl_agents")


def window_stats(window):
    """-> dict of interval statistics used by the reward and the observation."""
    n_fs = n_ok = 0
    per = {"voice": [0, 0], "gaming": [0, 0]}
    be_tx = be_srv = 0.0
    shares, gs = [], []
    g_tx = g_q = 0.0
    for r in window:
        for k, d in r["flows"].items():
            c = k.split(":")[0]
            if c in per and d["tx"] > 1e-9:
                ok = flow_second_ok(c, d)
                per[c][0] += 1; per[c][1] += ok
                n_fs += 1; n_ok += ok
            if c == "gaming":
                g_tx += d["tx"]; g_q += d["drop_q"]
        be_tx += r["be_tx"]; be_srv += r["be_srv"]
        if r["be_tx"] > 1e-9:
            shares.append(r["be_srv"] / r["be_tx"])
        gs.extend(r["gaming_delay_samples"])
    return dict(sla_frac=(n_ok / n_fs if n_fs else 1.0),
                voice_frac=(per["voice"][1] / per["voice"][0] if per["voice"][0] else 1.0),
                gaming_frac=(per["gaming"][1] / per["gaming"][0] if per["gaming"][0] else 1.0),
                be_share=(be_srv / be_tx if be_tx > 1e-9 else 1.0),
                worst_be=(min(shares) if shares else 1.0),
                starved=(float(np.mean(np.asarray(shares) < CFG["starvation_threshold"])) if shares else 0.0),
                g_p95=(weighted_percentile(gs, 95) if gs else CFG["propagation_floor_ms"]),
                g_qloss=(g_q / g_tx if g_tx > 1e-9 else 0.0),
                offered={c: sum(d["tx"] for r in window for k, d in r["flows"].items() if k.startswith(c + ":")) / max(1, len(window))
                         for c in ("voice", "gaming", "nongbr")})


def reward(ws):
    r = ws["be_share"] if ws["sla_frac"] >= 1.0 - 1e-12 else -P_SLA * (1.0 - ws["sla_frac"])
    return r - P_STARVE * ws["starved"]


def observe(cell, ws, action_idx):
    C = cell.capacity_mbps()
    if ws is None:
        off = cell.average_offered()
        ws = dict(sla_frac=1.0, voice_frac=1.0, gaming_frac=1.0, be_share=1.0, worst_be=1.0, starved=0.0,
                  g_p95=CFG["propagation_floor_ms"], g_qloss=0.0, offered=off)
    nv, ng, nn = cell.mix
    o = [ws["offered"]["voice"] / C, ws["offered"]["gaming"] / C, ws["offered"]["nongbr"] / C, nv / 10, ng / 10, nn / 10,
         ws["voice_frac"], ws["gaming_frac"], ws["be_share"], ws["worst_be"], ws["starved"], min(ws["g_p95"], 500.0) / 100.0]
    oh = [0.0] * len(MENU)
    if action_idx is not None:
        oh[action_idx] = 1.0
    return np.asarray(o + oh, dtype=np.float32)


def record(t, row, label):
    from pl_sim import second_record
    return second_record(t, row, label)


try:
    import gymnasium as gym
    from gymnasium import spaces

    class PipelineChooserEnv(gym.Env):
        """One episode = one scenario (65 s); one step = one 5 s decision."""
        def __init__(self, seed=0, split="seen"):
            self.observation_space = spaces.Box(-5.0, 5.0, (OBS_DIM,), np.float32)
            self.action_space = spaces.Discrete(len(MENU))
            self.rng = np.random.default_rng(seed)
            self.split = split
            self.models = list(MODELS)

        def reset(self, seed=None, options=None):
            m = self.models[int(self.rng.integers(len(self.models)))]
            s = TRAIN_SEED0 + int(self.rng.integers(0, 10 ** 6))
            self.cell = scenario(m, s, self.split)
            self.pipe = None
            self.cur = None
            self.t = 0
            self.seed_ = s
            return observe(self.cell, None, None), {}

        def step(self, a):
            a = int(a)
            if self.pipe is None:
                adm, sc = build(self.cell, MENU[a])
                self.pipe = Pipeline(self.cell, adm, seed=self.seed_, sched=sc)
            elif a != self.cur:
                adm, sc = build(self.cell, MENU[a])
                self.pipe.set_sched(sc); self.pipe.set_admission(adm)
            self.cur = a
            win = []
            for _ in range(CFG["decision_period_s"]):
                win.append(record(self.t, self.pipe.advance(1.0), MENU_LABELS[a])); self.t += 1
            # warm-up seconds are simulated but not rewarded (as in the metrics)
            wm = [w for w in win if w["t"] >= CFG["warmup_seconds"]] or win
            ws = window_stats(wm)
            done = self.t >= CFG["run_seconds"] - (CFG["run_seconds"] % CFG["decision_period_s"])
            return observe(self.cell, window_stats(win), a), float(reward(ws)), done, False, {}
except ImportError:          # pragma: no cover
    pass


class AgentController:
    def __init__(self, path, name=None):
        from stable_baselines3 import PPO
        self.model = PPO.load(path, device="cpu")
        self.name = name or "rl:" + os.path.basename(path)

    def reset(self, cell):
        self.cur = None

    def act(self, cell, window):
        obs = observe(cell, window_stats(window) if window else None, self.cur)
        a, _ = self.model.predict(obs, deterministic=True)
        self.cur = int(a)
        return MENU[self.cur]


def train(seed, steps, n_envs, out):
    import torch
    torch.set_num_threads(1)
    from stable_baselines3 import PPO
    from stable_baselines3.common.vec_env import SubprocVecEnv
    from stable_baselines3.common.monitor import Monitor
    envs = SubprocVecEnv([(lambda i=i: Monitor(PipelineChooserEnv(seed=seed * 1000 + i))) for i in range(n_envs)],
                         start_method="forkserver")
    model = PPO("MlpPolicy", envs, n_steps=256, batch_size=512, gamma=0.9, learning_rate=3e-4, ent_coef=0.01,
                policy_kwargs=dict(net_arch=[128, 128]), seed=seed, verbose=0, device="cpu")
    from stable_baselines3.common.callbacks import BaseCallback

    class Curve(BaseCallback):
        def __init__(self):
            super().__init__(); self.rows = []

        def _on_step(self):
            for info in self.locals.get("infos", []):
                if "episode" in info:
                    self.rows.append((self.num_timesteps, info["episode"]["r"]))
            return True
    cb = Curve()
    model.learn(total_timesteps=steps, callback=cb)
    os.makedirs(AGENT_DIR, exist_ok=True)
    model.save(out)
    import csv
    with open(out.replace(".zip", "") + "_curve.csv", "w", newline="") as f:
        w = csv.writer(f); w.writerow(["timesteps", "episode_reward"]); w.writerows(cb.rows)
    envs.close()


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--steps", type=int, default=300_000)
    ap.add_argument("--envs", type=int, default=10)
    a = ap.parse_args()
    train(a.seed, a.steps, a.envs, os.path.join(AGENT_DIR, f"ppo_chooser_s{a.seed}.zip"))
    print("saved", os.path.join(AGENT_DIR, f"ppo_chooser_s{a.seed}.zip"))
