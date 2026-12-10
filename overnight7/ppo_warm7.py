#!/usr/bin/env python3
"""PPO with a warm start from the bandit-trained policy (4 Nov). The warm start imitates a policy that was itself learned
by reinforcement learning from partial feedback (results/v7/bandit_rl_upf_seed0.pkl), never the labelled sweep: states are
collected by running the bandit policy (with the two-in-a-row rule) in the story environment, the PPO policy network is
fitted by cross-entropy on the factorised action the bandit chose at each state, then PPO training continues as in
overnight7/ppo7.py. Usage: python3 overnight7/ppo_warm7.py <upf|pcf> <seed> [n_envs=6] [total_steps=300000] [bc_episodes=40]
Outputs: results/v7/ppo/ppowarm_<agent>_seed<seed>.zip, _curve.json"""
import json
import os
import pickle
import sys
import time

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, ROOT)
import overnight7.rl_env7 as R                                     # noqa: E402
import overnight7.ppo7 as P7                                       # noqa: E402
import overnight7.multi as M                                       # noqa: E402
import overnight7.train7 as T7                                     # noqa: E402
import overnight7.fqi_eval7 as X                                   # noqa: E402

OUT = P7.OUT
LAYOUTS, INNERS, OUTERS, DROPS, TBS = T7.LAYOUTS, T7.INNERS, T7.OUTERS, T7.DROPS, T7.TBS


def action_of(cid, pcf):
    d = M.S.parse_cid(cid)
    o = d["outer"] + (f"-{d['wfq']}" if d["wfq"] else "")
    if pcf:
        return [OUTERS.index(o), 0 if d["tb"] == "none" else 1]
    return [LAYOUTS.index(d["setup"]), INNERS.index(d["inner"]), OUTERS.index(o), DROPS.index(d["drop"]), TBS.index(d["tb"])]


def collect(pcf, episodes, seed):
    """(obs, action) pairs from the bandit policy with the two-in-a-row rule in the story environment"""
    pol7 = json.load(open(os.path.join(M.OUT, "policy7.json")))
    q = pickle.load(open(os.path.join(M.OUT, "bandit_rl_pcf_seed1.pkl" if pcf else "bandit_rl_upf_seed0.pkl"), "rb"))
    pol = X.Pol("dm7", q["model"], q["setups"], rule=True)
    pol.start = pol7["bss"]
    env = R.UpfEnv(seed=seed + 500, pcf=pcf)
    Xs, As = [], []
    for _ in range(episodes):
        obs, _ = env.reset()
        pol.pending = [None, 0]
        done = False
        while not done:
            s = env.env.observe(env.rates)
            cid = pol(s, env.env.cid, env.env.mx)
            if pcf and M.S.parse_cid(cid)["setup"] != "1pc":
                cid = pol7["bss"] if False else "1pc|-|SP|FIFO|tail|none"
            Xs.append(np.asarray(list(s[:19]) + T7.setup_feats(env.env.cid) + list(s[24:]), dtype=np.float32))
            As.append(action_of(cid, pcf))
            obs, r, term, trunc, info = env.step(np.array(As[-1]))
            done = term or trunc
    return np.array(Xs), np.array(As)


def behaviour_clone(model, Xs, As, epochs=30, lr=1e-3):
    import torch
    pol = model.policy
    opt = torch.optim.Adam(pol.parameters(), lr=lr)
    X = torch.as_tensor(Xs); A = torch.as_tensor(As)
    n = len(X)
    for ep in range(epochs):
        perm = torch.randperm(n)
        tot = 0.0
        for i in range(0, n, 256):
            idx = perm[i:i + 256]
            dist = pol.get_distribution(X[idx])
            logp = dist.log_prob(A[idx])
            loss = -logp.mean()
            opt.zero_grad(); loss.backward(); opt.step()
            tot += float(loss) * len(idx)
        if ep % 10 == 0 or ep == epochs - 1:
            print(f"  bc epoch {ep} nll {tot / n:.3f}", flush=True)
    return model


def main(agent, seed, n_envs=6, total=300_000, bc_episodes=40):
    from stable_baselines3 import PPO
    from stable_baselines3.common.vec_env import SubprocVecEnv
    os.makedirs(OUT, exist_ok=True)
    pcf = agent == "pcf"
    tag = f"ppowarm_{agent}_seed{seed}"
    t0 = time.time()
    Xs, As = collect(pcf, bc_episodes, seed)
    print(f"{tag}: {len(Xs)} bandit decisions collected in {time.time() - t0:.0f} s", flush=True)
    venv = SubprocVecEnv([P7.make(seed * 100 + i + 7, pcf) for i in range(n_envs)], start_method="spawn")
    model = PPO("MlpPolicy", venv, n_steps=256, batch_size=512, n_epochs=10, learning_rate=1e-4, gamma=P7.GAMMA, gae_lambda=0.95, ent_coef=0.005,
                clip_range=0.1, policy_kwargs=dict(net_arch=[128, 128]), seed=seed, verbose=0, device="cpu")
    model = behaviour_clone(model, Xs, As)
    stories = R.held_out_stories(8)
    ev = P7.evaluate(model, pcf, stories)
    curve = [dict(steps=0, hours_of_traffic=0.0, **ev, wall_s=time.time() - t0)]
    print(f"{tag} after warm start: held-out reward {ev['reward']:.3f} penalty {ev['penalty']:.1f} switches/episode {ev['switches']:.1f}", flush=True)
    model.save(os.path.join(OUT, tag))
    chunk = n_envs * 256 * 8
    done_steps = 0
    while done_steps < total:
        model.learn(total_timesteps=chunk, reset_num_timesteps=False)
        done_steps = model.num_timesteps
        ev = P7.evaluate(model, pcf, stories)
        curve.append(dict(steps=done_steps, hours_of_traffic=done_steps * 10 / 3600, **ev, wall_s=time.time() - t0))
        model.save(os.path.join(OUT, tag))
        json.dump(dict(agent=agent, seed=seed, gamma=P7.GAMMA, warm_start="bandit_rl (partial feedback)", bc_episodes=bc_episodes, curve=curve), open(os.path.join(OUT, f"{tag}_curve.json"), "w"), indent=1)
        print(f"{tag} steps {done_steps} ({done_steps * 10 / 3600:.1f} h of traffic) held-out reward {ev['reward']:.3f} penalty {ev['penalty']:.1f} switches/episode {ev['switches']:.1f} wall {time.time() - t0:.0f}s", flush=True)
    venv.close()


if __name__ == "__main__":
    main(sys.argv[1], int(sys.argv[2]), int(sys.argv[3]) if len(sys.argv) > 3 else 6, int(sys.argv[4]) if len(sys.argv) > 4 else 300_000, int(sys.argv[5]) if len(sys.argv) > 5 else 40)
