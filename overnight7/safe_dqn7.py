#!/usr/bin/env python3
"""Safe RL on the UPF scheduler MDP (25 Nov 2026, Tony: "check adding safe RL ... constraints not to violate SLA or some actions").

Constrained MDP (Altman 1999; Achiam et al. 2017): maximise the usual reward (1 - penalty / 315, overnight7/rl_env7.py) subject to
a cost budget. Cost of a window = fraction of the INTERACTIVE classes (gaming, conversational video: the two with the largest
SLA penalties, 50 and 30) whose late-or-lost % exceeds its threshold (2 % and 3 %); c in {0, 0.5, 1}. The voice classes never
violate in the training sweep (0 of 63,360 rows: the GBR buckets protect them), so a voice constraint would be vacuous; a
constraint on all five scored classes is infeasible above intensity 1.1 (every configuration violates about 3.5 of 7 thresholds
there), so the constraint is put on the interactive classes, which strict-priority layouts can protect at any intensity.

Two standard safe RL methods, both on top of dqn7.py's DQN (same network, hyperparameters, observation, 528 actions, budget):
  lag   Lagrangian relaxation (Tessler et al. 2019 RCPO; Stooke et al. 2020): shaped reward r - lambda * c; lambda follows dual
        ascent on the running mean cost against the budget d (LAG_D, default 0.10): lambda <- clip(lambda + eta (c_bar - d), 0, 10)
        every 500 environment steps. The replay buffer stores the shaped reward at insertion time (the usual approximation).
  mask  Shielding / action masking (Alshiekh et al. 2018; Huang & Ontanon 2022): a classifier fitted on the 528 x 120 training
        sweep (train_sweep.jsonl) predicts P(interactive violation | traffic state, configuration); at every decision the
        configurations with P > MASK_P (default 0.5) are removed from both the greedy choice and the epsilon exploration and from
        the bootstrap maximum in the Q target (at least MASK_MIN = 8 configurations are always kept: the least risky ones).
Evaluation (held-out stories as dqn7.py) adds: mean cost, share of windows with an interactive violation, per-class violation
rates. Checkpoints every 12,288 decisions to CKPT_DIR as dqn7.py, so rev_conv_eval7.py scores them on the selection ramps
(the mask variant is loaded with ShieldDQN there, so the shield is applied on the ramps too).
Usage: python3 overnight7/safe_dqn7.py shield                       (fit the shield -> results/rev_nov5/safe/shield.pt)
       python3 overnight7/safe_dqn7.py <lag|mask> <upf> <seed> [n_envs=3] [total=300000]"""
import os
os.environ.setdefault("OMP_NUM_THREADS", "1"); os.environ.setdefault("MKL_NUM_THREADS", "1")
import json
import sys
import time

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, ROOT)
import gymnasium as gym                                            # noqa: E402
from gymnasium import spaces                                       # noqa: E402
import overnight7.rl_env7 as R                                     # noqa: E402
import overnight7.dqn7 as D7                                       # noqa: E402
import overnight7.multi as M                                       # noqa: E402
import overnight7.train7 as T7                                     # noqa: E402

OUT = D7.OUT
GAMMA = D7.GAMMA
SAFE_DIR = os.path.join(ROOT, "results", "rev_nov5", "safe")
SHIELD = os.environ.get("SHIELD7", os.path.join(SAFE_DIR, "shield.pt"))
INTERACTIVE = ("gaming", "cvideo")
LAG_D = float(os.environ.get("LAG_D", "0.10"))                   # cost budget per window
LAG_ETA = float(os.environ.get("LAG_ETA", "0.2"))                # dual step
LAG_EVERY = 500                                                   # environment steps between dual updates
LAG_MAX = 10.0
MASK_P = float(os.environ.get("MASK_P", "0.5"))
MASK_MIN = 8


def cost_of(groups):
    """fraction of the interactive classes over their SLA threshold in this window"""
    v = [1.0 if (n in groups and groups[n]["lol_pct"] > M.SLA[n][0]) else 0.0 for n in INTERACTIVE]
    return float(np.mean(v))


def violations(groups):
    return {n: (1.0 if (n in groups and groups[n]["lol_pct"] > thr) else 0.0) for n, (thr, _) in M.SLA.items()}


class SafeEnv(gym.Env):
    """dqn7.DiscreteEnv plus the window cost in info"""
    metadata = {"render_modes": []}

    def __init__(self, seed=0, stories=None):
        super().__init__()
        self.inner = R.UpfEnv(seed=seed, pcf=False, stories=stories)
        self.cids = D7.UPF_CIDS
        self.action_space = spaces.Discrete(len(self.cids))
        self.observation_space = self.inner.observation_space

    def reset(self, seed=None, options=None):
        return self.inner.reset(seed=seed, options=options)

    def step(self, a):
        cid = self.cids[int(a)]
        e = self.inner
        r, s, done_seg, info = e.env.step(cid)
        e.k += 1
        e.rates = e.env._last_rates
        g = info["groups"]
        return e._obs(), float(r), e.k >= e.n_steps, False, dict(penalty=info["penalty"], flushed=info["flushed"], cid=cid, cost=cost_of(g), viol=violations(g))


# ------------------------------------------------------------------------------------------------ shield
SF = np.array([T7.setup_feats(c) for c in D7.UPF_CIDS], np.float32)   # 528 x 21


def shield_net():
    import torch.nn as nn
    return nn.Sequential(nn.Linear(19 + SF.shape[1], 128), nn.ReLU(), nn.Linear(128, 128), nn.ReLU(), nn.Linear(128, 1))


def fit_shield(epochs=30):
    """P(interactive violation | 19 traffic features, 21 setup features) from the training sweep; 20 of the 120 mixes held out"""
    import torch
    torch.set_num_threads(4)
    mixes = {m["label"]: m for m in T7.load_mixes()}
    X, y, lab = [], [], []
    feats = {}
    for ln in open(T7.TRAIN_SWEEP):
        r = json.loads(ln)
        if "error" in r:
            continue
        if r["mix"] not in feats:
            feats[r["mix"]] = T7.state_feats(mixes[r["mix"]])
        X.append(feats[r["mix"]] + T7.setup_feats(r["cid"])); y.append(cost_of(r["groups"]) > 0); lab.append(r["mix"])
    X, y, lab = np.array(X, np.float32), np.array(y, np.float32), np.array(lab)
    rng = np.random.default_rng(7)
    held = set(rng.choice(sorted(set(lab)), 20, replace=False).tolist())
    te = np.array([l in held for l in lab]); tr = ~te
    net = shield_net()
    opt = torch.optim.Adam(net.parameters(), 1e-3)
    Xt, yt = torch.tensor(X[tr]), torch.tensor(y[tr])
    for ep in range(epochs):
        perm = torch.randperm(len(Xt))
        for i in range(0, len(Xt), 512):
            b = perm[i:i + 512]
            loss = torch.nn.functional.binary_cross_entropy_with_logits(net(Xt[b]).squeeze(1), yt[b])
            opt.zero_grad(); loss.backward(); opt.step()
    with torch.no_grad():
        p = torch.sigmoid(net(torch.tensor(X[te])).squeeze(1)).numpy()
    acc = float(np.mean((p > 0.5) == (y[te] > 0.5)))
    fn = float(np.mean(p[y[te] > 0.5] <= 0.5)) if (y[te] > 0.5).any() else float("nan")   # violations the shield lets through
    fp = float(np.mean(p[y[te] < 0.5] > 0.5)) if (y[te] < 0.5).any() else float("nan")   # safe configurations it removes
    allowed = []
    for mx in held:
        m = (lab == mx) & te
        allowed.append(int((p[m[te]] <= MASK_P).sum()) if m.any() else 0)
    os.makedirs(SAFE_DIR, exist_ok=True)
    torch.save(net.state_dict(), SHIELD)
    info = dict(rows=int(len(X)), held_out_mixes=sorted(held), accuracy=acc, miss_rate=fn, false_block_rate=fp, base_rate=float(y.mean()),
                allowed_per_held_out_mix=dict(min=int(min(allowed)), median=float(np.median(allowed)), max=int(max(allowed))), mask_p=MASK_P, min_allowed=MASK_MIN)
    json.dump(info, open(os.path.join(SAFE_DIR, "shield.json"), "w"), indent=1)
    print(json.dumps(info, indent=1))
    return info


def load_shield():
    import torch
    net = shield_net()
    net.load_state_dict(torch.load(SHIELD, map_location="cpu"))
    net.eval()
    return net


def allowed_mask(net, obs):
    """obs (B, 48) numpy/tensor -> bool tensor (B, 528): configurations the shield allows"""
    import torch
    o = torch.as_tensor(np.asarray(obs, np.float32))
    B = o.shape[0]
    s = o[:, :19].unsqueeze(1).expand(B, SF.shape[0], 19)
    x = torch.cat([s, torch.as_tensor(SF).unsqueeze(0).expand(B, -1, -1)], 2)
    with torch.no_grad():
        p = torch.sigmoid(net(x.reshape(B * SF.shape[0], -1))).reshape(B, SF.shape[0])
    ok = p <= MASK_P
    few = ok.sum(1) < MASK_MIN
    if few.any():                                                  # keep the MASK_MIN least risky
        idx = torch.topk(-p[few], MASK_MIN, dim=1).indices
        fill = torch.zeros_like(ok[few]); fill.scatter_(1, idx, True)
        ok[few] = fill
    return ok


# ------------------------------------------------------------------------------------------------ the two learners
def make_classes():
    import torch as th
    import torch.nn.functional as F
    from stable_baselines3 import DQN

    class ShieldDQN(DQN):
        """DQN whose greedy action, exploration and bootstrap target are restricted to the shield's allowed configurations"""
        _shield = None

        @property
        def shield(self):
            if ShieldDQN._shield is None:
                ShieldDQN._shield = load_shield()
            return ShieldDQN._shield

        def predict(self, observation, state=None, episode_start=None, deterministic=False):
            obs = np.asarray(observation, np.float32)
            single = obs.ndim == 1
            if single:
                obs = obs[None]
            ok = allowed_mask(self.shield, obs)
            if not deterministic and np.random.rand() < self.exploration_rate:
                a = np.array([int(np.random.choice(np.flatnonzero(row.numpy()))) for row in ok])
            else:
                with th.no_grad():
                    q = self.q_net(th.as_tensor(obs, device=self.device))
                q = q.masked_fill(~ok.to(q.device), -1e9)
                a = q.argmax(1).cpu().numpy()
            return (a[0] if single else a), state

        def _sample_action(self, learning_starts, action_noise=None, n_envs=1):
            if self.num_timesteps < learning_starts and not (self.use_sde and self.use_sde_at_warmup):
                ok = allowed_mask(self.shield, self._last_obs)
                a = np.array([int(np.random.choice(np.flatnonzero(row.numpy()))) for row in ok])
            else:
                a, _ = self.predict(self._last_obs, deterministic=False)
                a = np.asarray(a).reshape(n_envs)
            return a, a

        def train(self, gradient_steps, batch_size=100):
            self.policy.set_training_mode(True)
            self._update_learning_rate(self.policy.optimizer)
            losses = []
            for _ in range(gradient_steps):
                rd = self.replay_buffer.sample(batch_size, env=self._vec_normalize_env)
                disc = rd.discounts if getattr(rd, "discounts", None) is not None else self.gamma
                with th.no_grad():
                    nq = self.q_net_target(rd.next_observations)
                    ok = allowed_mask(self.shield, rd.next_observations.cpu().numpy()).to(nq.device)
                    nq = nq.masked_fill(~ok, -1e9).max(dim=1).values.reshape(-1, 1)
                    target = rd.rewards + (1 - rd.dones) * disc * nq
                cur = th.gather(self.q_net(rd.observations), dim=1, index=rd.actions.long())
                loss = F.smooth_l1_loss(cur, target); losses.append(loss.item())
                self.policy.optimizer.zero_grad(); loss.backward()
                th.nn.utils.clip_grad_norm_(self.policy.parameters(), self.max_grad_norm); self.policy.optimizer.step()
            self._n_updates += gradient_steps
            self.logger.record("train/n_updates", self._n_updates, exclude="tensorboard"); self.logger.record("train/loss", np.mean(losses))

    class LagDQN(DQN):
        """DQN on the Lagrangian reward r - lambda c with dual ascent on lambda"""
        lam = 0.0
        lam_hist = []
        _costs = []

        def _store_transition(self, replay_buffer, buffer_action, new_obs, reward, dones, infos):
            c = np.array([float(i.get("cost", 0.0)) for i in infos], np.float32)
            LagDQN._costs.extend(c.tolist())
            shaped = np.asarray(reward, np.float32) - LagDQN.lam * c
            if len(LagDQN._costs) >= LAG_EVERY:
                cbar = float(np.mean(LagDQN._costs)); LagDQN._costs = []
                LagDQN.lam = float(np.clip(LagDQN.lam + LAG_ETA * (cbar - LAG_D), 0.0, LAG_MAX))
                LagDQN.lam_hist.append(dict(steps=int(self.num_timesteps), cost=cbar, lam=LagDQN.lam))
            super()._store_transition(replay_buffer, buffer_action, new_obs, shaped, dones, infos)

    return ShieldDQN, LagDQN


# ------------------------------------------------------------------------------------------------ evaluation
def evaluate(model, stories, seed=0):
    env = SafeEnv(seed=seed, stories=stories)
    rews, pens, costs, sw, viol = [], [], [], [], {n: [] for n in M.SLA}
    for _ in range(len(stories)):
        obs, _ = env.reset()
        done, n_sw, last = False, 0, None
        while not done:
            a, _ = model.predict(obs, deterministic=True)
            obs, r, term, trunc, info = env.step(a)
            rews.append(r); pens.append(info["penalty"]); costs.append(info["cost"])
            for n, v in info["viol"].items():
                viol[n].append(v)
            if last is not None and info["cid"] != last:
                n_sw += 1
            last = info["cid"]
            done = term or trunc
        sw.append(n_sw)
    return dict(reward=float(np.mean(rews)), penalty=float(np.mean(pens)), cost=float(np.mean(costs)), unsafe_windows=float(np.mean(np.array(costs) > 0)),
                switches=float(np.mean(sw)), viol={n: float(np.mean(v)) for n, v in viol.items()})


def make(seed):
    def _f():
        return SafeEnv(seed=seed)
    return _f


def main(variant, agent, seed, n_envs=3, total=300_000):
    assert agent == "upf", "safe RL is studied for the RL-UPF arm (528 actions); the 8-action PCF reach has no room for a shield"
    from stable_baselines3.common.callbacks import BaseCallback
    from stable_baselines3.common.vec_env import SubprocVecEnv
    ShieldDQN, LagDQN = make_classes()
    ALGO = ShieldDQN if variant == "mask" else LagDQN
    if variant == "mask" and not os.path.exists(SHIELD):
        fit_shield()
    os.makedirs(OUT, exist_ok=True)
    tag = f"dqn_{agent}_seed{seed}"
    venv = SubprocVecEnv([make(seed * 100 + i + 31) for i in range(n_envs)], start_method="spawn")
    model = ALGO("MlpPolicy", venv, learning_rate=3e-4, buffer_size=200_000, learning_starts=2_000, batch_size=256, gamma=GAMMA,
                 train_freq=(4, "step"), gradient_steps=1, target_update_interval=2_000, exploration_fraction=0.3,
                 exploration_initial_eps=1.0, exploration_final_eps=0.05, policy_kwargs=dict(net_arch=[256, 256]), seed=seed, verbose=0, device="cpu")
    stories = R.held_out_stories(8)
    chunk = 12_288

    class CB(BaseCallback):
        def __init__(cb):
            super().__init__(); cb.next = chunk; cb.curve, cb.t0, cb.best = [], time.time(), float("inf")

        def _on_step(cb):
            if cb.model.num_timesteps >= cb.next:
                cb.next += chunk
                n = cb.model.num_timesteps
                ev = evaluate(cb.model, stories)
                cb.curve.append(dict(steps=n, hours_of_traffic=n * 10 / 3600, eps=float(cb.model.exploration_rate), lam=(LagDQN.lam if variant == "lag" else None), **ev, wall_s=time.time() - cb.t0))
                cb.model.save(os.path.join(OUT, tag))
                if os.environ.get("CKPT_DIR"):
                    os.makedirs(os.environ["CKPT_DIR"], exist_ok=True); cb.model.save(os.path.join(os.environ["CKPT_DIR"], f"{tag}_{n}"))
                if ev["penalty"] < cb.best:
                    cb.best = ev["penalty"]; cb.model.save(os.path.join(OUT, tag + "_best"))
                    json.dump(dict(steps=n, penalty=cb.best, cost=ev["cost"]), open(os.path.join(OUT, f"{tag}_best.json"), "w"))
                json.dump(dict(agent=agent, seed=seed, gamma=GAMMA, n_envs=n_envs, algorithm=f"DQN-{variant}", budget=LAG_D, mask_p=MASK_P, curve=cb.curve,
                               lam_hist=(LagDQN.lam_hist if variant == "lag" else None)), open(os.path.join(OUT, f"{tag}_curve.json"), "w"), indent=1)
                print(f"{tag} {variant} steps {n} eps {cb.model.exploration_rate:.2f} lam {LagDQN.lam:.2f} held-out penalty {ev['penalty']:.1f} (best {cb.best:.1f}) cost {ev['cost']:.3f} unsafe windows {ev['unsafe_windows']:.3f} switches {ev['switches']:.1f} wall {time.time() - cb.t0:.0f}s", flush=True)
            return True
    model.learn(total_timesteps=total, callback=CB())
    venv.close()


if __name__ == "__main__":
    if sys.argv[1] == "shield":
        fit_shield()
    else:
        main(sys.argv[1], sys.argv[2], int(sys.argv[3]), int(sys.argv[4]) if len(sys.argv) > 4 else 3, int(sys.argv[5]) if len(sys.argv) > 5 else 300_000)
