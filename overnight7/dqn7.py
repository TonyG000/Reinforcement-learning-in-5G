#!/usr/bin/env python3
"""DQN (stable-baselines3) on the UPF scheduler MDP (overnight7/rl_env7.py), 4 Nov 2026 evening. Value-based deep RL: a
neural action-value network over the 48-number observation and one of 528 (UPF) or 8 (PCF) discrete actions, learned
from the reward of the installed configuration only, with experience replay and a target network; gamma 0.9 as for PPO.
It is the deep successor of the one-step bandit (same evaluative feedback, same action values, plus the sequential term).
Held-out evaluation and best-checkpoint saving as in ppo7.py. Output: results/v7/ppo/dqn_<agent>_seed<s>.zip (latest),
dqn_<agent>_seed<s>_best.zip (lowest held-out penalty), dqn_<agent>_seed<s>_curve.json.
Epsilon 1.0 -> 0.05 over the first 30 % of the budget (one learn() call; 4 Nov 21:05 fix: chunked learn() calls had reset the schedule per chunk).
Usage: python3 overnight7/dqn7.py <upf|pcf> <seed> [n_envs=4] [total_steps=300000]"""
import os
os.environ.setdefault("OMP_NUM_THREADS", "1"); os.environ.setdefault("MKL_NUM_THREADS", "1")   # 5 Nov 00:50: a trainer was spinning 5 cores on a two-layer MLP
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
import overnight7.fqi_env as E                                     # noqa: E402
import overnight7.ppo7 as P7                                       # noqa: E402

OUT = P7.OUT
GAMMA = P7.GAMMA
UPF_CIDS = sorted(E.ALL)                                           # 528 valid configurations
PCF_DROP = os.environ.get("PCF_DROP", "tail")                      # 6 Nov 16:00: PCF_DROP=late trains the RL-PCF arm whose reach uses drop-late (reviewer ablation)
PCF_BASE = os.environ.get("PCF_BASE")                              # 27 Nov 2026 (Prof. Limam fairness check): a full cid whose queues / inner rule / drop rule become the RL-PCF base pipeline
_B = PCF_BASE.split("|") if PCF_BASE else ["1pc", "-", None, None, PCF_DROP]
PCF_CIDS = [f"{_B[0]}|{_B[1]}|{o}|FIFO|{_B[4]}|{tb}" for o in ("SP", "WFQ-gbr", "WFQ-prio", "WFQ-pdb") for tb in ("none", "flow")]


class DiscreteEnv(gym.Env):
    """Discrete(n) action wrapper over rl_env7.UpfEnv: the action index is the configuration id"""
    metadata = {"render_modes": []}

    def __init__(self, seed=0, pcf=False, stories=None):
        super().__init__()
        self.inner = R.UpfEnv(seed=seed, pcf=pcf, stories=stories)
        self.cids = PCF_CIDS if pcf else UPF_CIDS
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
        return e._obs(), float(r), e.k >= e.n_steps, False, dict(penalty=info["penalty"], flushed=info["flushed"], cid=cid)


def double_dqn_cls(DQN):
  """6 Nov 19:00 (Tony: check whether double DQN is worth it): identical to DQN except the bootstrap target picks the
  next action with the online network and evaluates it with the target network (van Hasselt 2016); everything else as sb3 2.9.
  Built lazily because stable_baselines3 is imported inside main() only."""
  class DoubleDQN(DQN):
    def train(self, gradient_steps, batch_size=100):
        import torch as th
        import torch.nn.functional as F
        self.policy.set_training_mode(True)
        self._update_learning_rate(self.policy.optimizer)
        losses = []
        for _ in range(gradient_steps):
            rd = self.replay_buffer.sample(batch_size, env=self._vec_normalize_env)
            disc = rd.discounts if rd.discounts is not None else self.gamma
            with th.no_grad():
                a_star = self.q_net(rd.next_observations).argmax(dim=1, keepdim=True)
                next_q = th.gather(self.q_net_target(rd.next_observations), dim=1, index=a_star)
                target = rd.rewards + (1 - rd.dones) * disc * next_q
            cur = th.gather(self.q_net(rd.observations), dim=1, index=rd.actions.long())
            loss = F.smooth_l1_loss(cur, target); losses.append(loss.item())
            self.policy.optimizer.zero_grad(); loss.backward()
            th.nn.utils.clip_grad_norm_(self.policy.parameters(), self.max_grad_norm); self.policy.optimizer.step()
        self._n_updates += gradient_steps
        self.logger.record("train/n_updates", self._n_updates, exclude="tensorboard"); self.logger.record("train/loss", np.mean(losses))
  return DoubleDQN


DDQN = os.environ.get("DDQN") == "1"                              # DDQN=1 selects the double-Q target (variant ddqn in rev_train7.sh)


def make(seed, pcf):
    def _f():
        return DiscreteEnv(seed=seed, pcf=pcf)
    return _f


def evaluate(model, pcf, stories, seed=0):
    env = DiscreteEnv(seed=seed, pcf=pcf, stories=stories)
    rews, pens, sw = [], [], []
    for _ in range(len(stories)):
        obs, _ = env.reset()
        done, n_sw, last = False, 0, None
        while not done:
            a, _ = model.predict(obs, deterministic=True)
            obs, r, term, trunc, info = env.step(a)
            rews.append(r); pens.append(info["penalty"])
            if last is not None and info["cid"] != last:
                n_sw += 1
            last = info["cid"]
            done = term or trunc
        sw.append(n_sw)
    return dict(reward=float(np.mean(rews)), penalty=float(np.mean(pens)), switches=float(np.mean(sw)))


class EvalCallback:
    """evaluate every `chunk` decisions inside one learn() call (so the epsilon schedule spans the whole budget)"""

    def __init__(self, model, pcf, stories, tag, agent, seed, n_envs, chunk=12_288, start=0):
        from stable_baselines3.common.callbacks import BaseCallback

        class _CB(BaseCallback):
            def __init__(cb):
                super().__init__()
                cb.next = chunk * (start // chunk + 1)
                cb.curve, cb.t0, cb.best = [], time.time(), float("inf")
                if start:                                                          # 29 Nov 2026: resume after the PC2 reboot; keep the curve and the best so far
                    cp = os.path.join(OUT, f"{tag}_curve.json"); bp = os.path.join(OUT, f"{tag}_best.json")
                    if os.path.exists(cp):
                        cb.curve = [c for c in json.load(open(cp))["curve"] if c["steps"] <= start]; cb.t0 -= cb.curve[-1]["wall_s"] if cb.curve else 0
                    if os.path.exists(bp):
                        cb.best = json.load(open(bp))["penalty"]

            def _on_step(cb):
                if cb.model.num_timesteps >= cb.next:
                    cb.next += chunk
                    done_steps = cb.model.num_timesteps
                    ev = evaluate(cb.model, pcf, stories)
                    cb.curve.append(dict(steps=done_steps, hours_of_traffic=done_steps * 10 / 3600, eps=float(cb.model.exploration_rate), **ev, wall_s=time.time() - cb.t0))
                    cb.model.save(os.path.join(OUT, tag))
                    cb.model.save_replay_buffer(os.path.join(OUT, tag + "_replay.pkl"))   # 5 Nov: lossless resume after a crash
                    if os.environ.get("CKPT_DIR"):                                     # 5 Nov 17:05 (revision task 2): keep every evaluation's checkpoint
                        os.makedirs(os.environ["CKPT_DIR"], exist_ok=True); cb.model.save(os.path.join(os.environ["CKPT_DIR"], f"{tag}_{done_steps}"))
                    if ev["penalty"] < cb.best:
                        cb.best = ev["penalty"]
                        cb.model.save(os.path.join(OUT, tag + "_best"))
                        json.dump(dict(steps=done_steps, penalty=cb.best), open(os.path.join(OUT, f"{tag}_best.json"), "w"))
                    json.dump(dict(agent=agent, seed=seed, gamma=GAMMA, n_envs=n_envs, algorithm="DQN", curve=cb.curve), open(os.path.join(OUT, f"{tag}_curve.json"), "w"), indent=1)
                    print(f"{tag} steps {done_steps} ({done_steps * 10 / 3600:.1f} h of traffic) eps {cb.model.exploration_rate:.2f} held-out reward {ev['reward']:.3f} penalty {ev['penalty']:.1f} (best {cb.best:.1f}) switches/episode {ev['switches']:.1f} wall {time.time() - cb.t0:.0f}s", flush=True)
                return True
        self.cb = _CB()


def main(agent, seed, n_envs=4, total=300_000):
    from stable_baselines3 import DQN
    ALGO_CLS = double_dqn_cls(DQN) if DDQN else DQN
    from stable_baselines3.common.vec_env import SubprocVecEnv
    os.makedirs(OUT, exist_ok=True)
    pcf = agent == "pcf"
    tag = f"dqn_{agent}_seed{seed}"
    venv = SubprocVecEnv([make(seed * 100 + i + 31, pcf) for i in range(n_envs)], start_method="spawn")
    model = ALGO_CLS("MlpPolicy", venv, learning_rate=3e-4, buffer_size=200_000, learning_starts=2_000, batch_size=256, gamma=GAMMA,
                train_freq=(4, "step"), gradient_steps=1, target_update_interval=2_000, exploration_fraction=0.3,
                exploration_initial_eps=1.0, exploration_final_eps=0.05, policy_kwargs=dict(net_arch=[256, 256]), seed=seed, verbose=0, device="cpu")
    stories = R.held_out_stories(8)
    done = 0
    if os.environ.get("RL_RESUME7") == "1" and os.path.exists(os.path.join(OUT, tag + ".zip")) and os.path.exists(os.path.join(OUT, tag + "_replay.pkl")):
        # 29 Nov 2026 (PC2 rebooted 28 Nov 17:49 with 12 trainers at 49k steps): continue from the last saved model + replay buffer.
        # Weights, optimiser, step count, epsilon schedule (progress is num_timesteps / 300k as in a fresh run) and replay continue; only the RNG state is fresh.
        model = ALGO_CLS.load(os.path.join(OUT, tag), env=venv, device="cpu"); model.load_replay_buffer(os.path.join(OUT, tag + "_replay.pkl"))
        done = int(model.num_timesteps); print(f"{tag} resuming at step {done} with {model.replay_buffer.size()} replay transitions", flush=True)
    cb = EvalCallback(model, pcf, stories, tag, agent, seed, n_envs, start=done).cb
    model.learn(total_timesteps=total - done, callback=cb, reset_num_timesteps=(done == 0))   # one call: epsilon decays over 30 % of the whole budget
    venv.close()


if __name__ == "__main__":
    main(sys.argv[1], int(sys.argv[2]), int(sys.argv[3]) if len(sys.argv) > 3 else 4, int(sys.argv[4]) if len(sys.argv) > 4 else 300_000)
