#!/usr/bin/env python3
"""
pl_pcf_reward.py — Section B: a prototype of the RL-PCF reward (DECISIONS.md D5, D7). PPO with a LAGRANGIAN-constrained
reward acting on the admission knobs the PCF owns (per best-effort flow: CIR/CBS, PIR/PBS of an RFC 2698 trTCM), with the
scheduler frozen (one queue per flow, strict priority + 10 % best-effort floor).

Per 5 s interval:  r = B − λ·max(0, target − S) − Z_pen·Z      (B best-effort delivered share, S voice/gaming SLA pass
fraction, Z starved-second fraction; target 0.99, Z_pen 1). λ is a dual variable: after every PPO rollout
λ ← clip(λ + η·(target − mean S), 0, λ_max), η 0.5, λ_max 50. The best-effort term is present whatever S is — the gated
reward's blind spot (no best-effort signal when S < 1) is exactly what this form removes.

    python3 pl_pcf_reward.py train --seeds 0 1 ... 9     # -> scripts/rl/pl_agents_pcf/lagr_s<seed>.zip + curve JSON
    python3 pl_pcf_reward.py eval                        # -> results/csv/pcf_reward_eval.csv, pcf_reward_convergence.csv
"""
import argparse, json, os, sys
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import numpy as np

from admission import AdmissionConfig
from admission_env import Pipeline
from pl_config import CFG, ROOT, config_hash, code_version, regime_of
from pl_metrics import compute, scenario_stats
from pl_rl import window_stats, record, TRAIN_SEED0
from pl_sim import pcfg, build, scenario, pipeline_label
from traffic_model import MODELS

AGENTS = os.path.join(HERE, "pl_agents_pcf")
OUT = os.path.join(ROOT, "results", "csv")
TARGET, ETA, LAM_MAX, Z_PEN = 0.99, 0.5, 50.0, 1.0
STEPS = 150_000
SCHED = pcfg("ADM-0", "Q2", "O-SPF", "split")                # frozen scheduler for the prototype (D7)
PIR_LO, PIR_HI = 0.2, 60.0
OBS_DIM = 12 + 4


def action_to_bucket(a):
    """a in [-1, 1]^4 -> RFC 2698 bucket (same on every best-effort flow): PIR (log), CIR = PIR x frac, CBS/PBS seconds."""
    a = np.clip(np.asarray(a, float), -1, 1)
    u = (a + 1) / 2
    pir = 10 ** (np.log10(PIR_LO) + u[0] * (np.log10(PIR_HI) - np.log10(PIR_LO)))
    cir = pir * (0.05 + 0.95 * u[1])
    cbs_s = 10 ** (-2 + 2 * u[2]); pbs_s = 10 ** (-2 + 2 * u[3])
    return dict(cir_mbps=float(cir), cbs_s=float(cbs_s), pir_mbps=float(pir), pbs_s=float(pbs_s),
                cbs_bytes=float(cbs_s * cir * 1e6 / 8), pbs_bytes=float(pbs_s * pir * 1e6 / 8))


def bucket_cfg(b):
    return AdmissionConfig(rate_mbps=b["cir_mbps"], depth_s=b["cbs_s"], gate="shared", excess="police", pir_mbps=b["pir_mbps"],
                           pir_depth_s=b["pbs_s"], trtcm="rfc2698")


def observe(cell, ws, a):
    C = cell.capacity_mbps()
    nv, ng, nn = cell.mix
    if ws is None:
        off = cell.average_offered()
        ws = dict(voice_frac=1.0, gaming_frac=1.0, be_share=1.0, worst_be=1.0, starved=0.0, g_p95=CFG["propagation_floor_ms"], offered=off)
    o = [ws["offered"]["voice"] / C, ws["offered"]["gaming"] / C, ws["offered"]["nongbr"] / C, nv / 10, ng / 10, nn / 10,
         ws["voice_frac"], ws["gaming_frac"], ws["be_share"], ws["worst_be"], ws["starved"], min(ws["g_p95"], 500.0) / 100.0]
    return np.asarray(o + list(np.clip(np.asarray(a, float), -1, 1)), dtype=np.float32)


try:
    import gymnasium as gym
    from gymnasium import spaces

    class PcfAdmissionEnv(gym.Env):
        """One episode = one training scenario (65 s), one step = one 5 s decision of the best-effort bucket."""
        def __init__(self, seed=0, split="seen"):
            self.observation_space = spaces.Box(-5.0, 5.0, (OBS_DIM,), np.float32)
            self.action_space = spaces.Box(-1.0, 1.0, (4,), np.float32)
            self.rng = np.random.default_rng(seed)
            self.split = split
            self.lam = 1.0

        def set_lambda(self, lam):
            self.lam = float(lam)

        def reset(self, seed=None, options=None):
            m = list(MODELS)[int(self.rng.integers(len(MODELS)))]
            s = TRAIN_SEED0 + int(self.rng.integers(0, 10 ** 6))
            self.cell = scenario(m, s, self.split)
            _, sc = build(self.cell, SCHED)
            self.pipe = Pipeline(self.cell, AdmissionConfig(rate_mbps=None), seed=s, sched=sc)
            self.t = 0
            self.a = np.ones(4, np.float32)              # start: highest PIR ~ no bucket
            return observe(self.cell, None, self.a), {}

        def step(self, a):
            self.a = np.asarray(a, np.float32)
            self.pipe.set_admission(bucket_cfg(action_to_bucket(self.a)))
            win = []
            for _ in range(CFG["decision_period_s"]):
                win.append(record(self.t, self.pipe.advance(1.0), "pcf")); self.t += 1
            wm = [w for w in win if w["t"] >= CFG["warmup_seconds"]] or win
            ws = window_stats(wm)
            r = ws["be_share"] - self.lam * max(0.0, TARGET - ws["sla_frac"]) - Z_PEN * ws["starved"]
            done = self.t >= CFG["run_seconds"] - (CFG["run_seconds"] % CFG["decision_period_s"])
            return observe(self.cell, window_stats(win), self.a), float(r), done, False, dict(sla=ws["sla_frac"], be=ws["be_share"])
except ImportError:          # pragma: no cover
    pass


def train(seed):
    global STEPS
    import torch
    torch.set_num_threads(1)
    from stable_baselines3 import PPO
    from stable_baselines3.common.vec_env import SubprocVecEnv
    from stable_baselines3.common.callbacks import BaseCallback
    envs = SubprocVecEnv([(lambda i=i: PcfAdmissionEnv(seed=seed * 1000 + i)) for i in range(2)], start_method="forkserver")
    model = PPO("MlpPolicy", envs, n_steps=256, batch_size=256, gamma=0.9, learning_rate=3e-4, ent_coef=0.0,
                policy_kwargs=dict(net_arch=[128, 128]), seed=seed, verbose=0, device="cpu")

    class Dual(BaseCallback):
        """dual ascent on λ after every rollout; logs (timesteps, λ, mean SLA, mean BE, mean reward)."""
        def __init__(self):
            super().__init__(); self.lam = 1.0; self.rows = []; self.buf = []

        def _on_step(self):
            for info in self.locals.get("infos", []):
                if "sla" in info:
                    self.buf.append((info["sla"], info["be"]))
            return True

        def _on_rollout_end(self):
            if self.buf:
                s = float(np.mean([x[0] for x in self.buf])); b = float(np.mean([x[1] for x in self.buf]))
                r = float(np.mean(self.model.rollout_buffer.rewards))
                self.lam = float(np.clip(self.lam + ETA * (TARGET - s), 0.0, LAM_MAX))
                self.training_env.env_method("set_lambda", self.lam)
                self.rows.append(dict(t=int(self.num_timesteps), lam=self.lam, sla=s, be=b, reward=r))
                self.buf = []
    cb = Dual()
    model.learn(total_timesteps=STEPS, callback=cb)
    os.makedirs(AGENTS, exist_ok=True)
    model.save(os.path.join(AGENTS, f"lagr_s{seed}.zip"))
    json.dump(dict(seed=seed, steps=STEPS, target=TARGET, eta=ETA, lam_max=LAM_MAX, curve=cb.rows),
              open(os.path.join(AGENTS, f"lagr_s{seed}_train.json"), "w"), indent=1)
    envs.close()


def converged(curve):
    """D5: over the last 20 % of training the mean SLA pass fraction >= target - 0.01, AND the rolling reward changed by
    < 5 % between the last two 10 % windows."""
    n = len(curve)
    if n < 10:
        return False, {}
    last20 = curve[int(0.8 * n):]
    w1, w2 = curve[int(0.8 * n):int(0.9 * n)], curve[int(0.9 * n):]
    sla = float(np.mean([c["sla"] for c in last20]))
    r1, r2 = float(np.mean([c["reward"] for c in w1])), float(np.mean([c["reward"] for c in w2]))
    stable = abs(r2 - r1) <= 0.05 * max(1e-6, abs(r1))
    return bool(sla >= TARGET - 0.01 and stable), dict(sla_last20=sla, reward_w1=r1, reward_w2=r2, reward_stable=stable,
                                                       lam_final=curve[-1]["lam"])


class Agent:
    def __init__(self, path):
        from stable_baselines3 import PPO
        self.m = PPO.load(path, device="cpu")

    def act(self, cell, ws, a):
        x, _ = self.m.predict(observe(cell, ws, a), deterministic=True)
        return x


def run_policy(model, seed, split, policy):
    """one evaluation run: policy in {'agent': Agent, 'none', 'two-colour'} on the frozen scheduler."""
    cell = scenario(model, seed, split)
    _, sc = build(cell, SCHED)
    if policy == "none":
        adm = AdmissionConfig(rate_mbps=None)
    elif policy == "two-colour":
        R = max(1e-3, max(0.0, cell.residual_mbps()) / max(1, cell.mix[2]))
        adm = AdmissionConfig(rate_mbps=R, depth_s=0.05)
    else:
        adm = AdmissionConfig(rate_mbps=None)
    pipe = Pipeline(cell, adm, seed=seed, sched=sc)
    recs, win, a, buckets = [], [], np.ones(4, np.float32), []
    for t in range(CFG["run_seconds"]):
        if not isinstance(policy, str) and t % CFG["decision_period_s"] == 0:
            a = policy.act(cell, window_stats(win) if win else None, a)
            b = action_to_bucket(a); buckets.append(b)
            pipe.set_admission(bucket_cfg(b)); win = []
        rec = record(t, pipe.advance(1.0), "pcf"); recs.append(rec); win.append(rec)
    met = compute(dict(records=recs, switches=0, cell=cell))
    st = scenario_stats(cell, recs)
    if buckets:
        for k in ("cir_mbps", "pir_mbps", "cbs_bytes", "pbs_bytes"):
            met[f"mean_{k}"] = float(np.mean([b[k] for b in buckets]))
    return met, st


def job(args):
    name, path, model, seed, split = args
    import torch
    torch.set_num_threads(1)
    pol = Agent(path) if path else name
    met, st = run_policy(model, seed, split, pol)
    return dict(policy=name, traffic_model=model, regime=regime_of(model), seed=seed, seen_or_unseen=split, **met, **st)


def evaluate():
    from multiprocessing import Pool
    import pandas as pd
    conv = []
    pols = [("none", None), ("two-colour", None)]
    for s in range(20):
        p = os.path.join(AGENTS, f"lagr_s{s}.zip")
        j = os.path.join(AGENTS, f"lagr_s{s}_train.json")
        if os.path.exists(p) and os.path.exists(j):
            ok, info = converged(json.load(open(j))["curve"])
            conv.append(dict(seed=s, converged=ok, **info))
            pols.append((f"lagrangian s{s}", p))
    seeds = list(range(60, 100))
    jobs = [(n, p, m, sd, sp) for n, p in pols for m in MODELS for sd in seeds for sp in ("seen", "unseen")]
    with Pool(24) as pool:
        rows = pool.map(job, jobs, chunksize=4)
    extra = dict(script="pl_pcf_reward.py eval", target=TARGET, eta=ETA, lam_max=LAM_MAX, steps=STEPS, sched=pipeline_label(SCHED),
                 seeds=seeds, policies=[n for n, _ in pols])
    h = config_hash(extra)
    d = pd.DataFrame(rows); d["config_hash"] = h
    for k, v in code_version().items():
        d[k] = v
    d.to_csv(os.path.join(OUT, "pcf_reward_eval.csv"), index=False)
    c = pd.DataFrame(conv); c["config_hash"] = h
    c.to_csv(os.path.join(OUT, "pcf_reward_convergence.csv"), index=False)
    print("converged", int(c.converged.sum()) if len(c) else 0, "of", len(c), "; eval rows", len(d), "config", h)


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("what", choices=["train", "eval"])
    ap.add_argument("--seeds", type=int, nargs="*", default=list(range(10)))
    ap.add_argument("--steps", type=int, default=STEPS)
    a = ap.parse_args()
    if a.what == "train":                     # one process per seed (run several in the background in parallel)
        STEPS = a.steps
        for sd in a.seeds:
            train(sd)
    else:
        evaluate()
