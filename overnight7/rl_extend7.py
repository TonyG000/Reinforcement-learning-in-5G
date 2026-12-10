#!/usr/bin/env python3
"""Convergence check and extension for the deep RL runs (4 Nov evening). A run is converged when its last 5 held-out
evaluations (60k decisions at 12k per evaluation) stay within 2 SLA-penalty points. If the finished run is not converged,
training continues from the saved model in further chunks until it is, or until 600k decisions. Appends to the curve, keeps
the best checkpoint, writes results/v7/ppo/<tag>_final.json with the verdict.
Usage: python3 overnight7/rl_extend7.py <tag> [n_envs=2]   (tag = ppo_upf_seed0 | ppowarm_upf_seed1 | dqn_pcf_seed2 ...)"""
import os
os.environ.setdefault("OMP_NUM_THREADS", "1"); os.environ.setdefault("MKL_NUM_THREADS", "1")   # 5 Nov 00:50: a trainer was spinning 5 cores on a two-layer MLP
import json
import sys
import time

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, ROOT)
import overnight7.rl_env7 as R                                     # noqa: E402
import overnight7.ppo7 as P7                                       # noqa: E402
import overnight7.dqn7 as D7                                       # noqa: E402

OUT = P7.OUT
WINDOW, TOL, CAP, EVAL_EVERY = 5, 2.0, 600_000, 12_288


MIN_STEPS = 100_000


def converged(curve):
    """same rule as rl_check7: >= 100k decisions, DQN exploration finished, last 5 evaluations within TOL points"""
    if len(curve) < WINDOW or curve[-1]["steps"] < MIN_STEPS or curve[-1].get("eps", 0.0) > 0.1:
        return False
    p = [c["penalty"] for c in curve[-WINDOW:]]
    return max(p) - min(p) <= TOL


def main(tag, n_envs=2):
    from stable_baselines3 import PPO, DQN
    from stable_baselines3.common.vec_env import SubprocVecEnv
    algo, agent, seed = tag.split("_")[0], tag.split("_")[1], int(tag.split("_")[2].replace("seed", ""))
    pcf = agent == "pcf"
    cpath = os.path.join(OUT, f"{tag}_curve.json")
    d = json.load(open(cpath))
    curve = d["curve"]
    steps = curve[-1]["steps"]
    verdict = dict(tag=tag, converged=converged(curve), steps=steps, best_penalty=float(min(c["penalty"] for c in curve)),
                   best_steps=int(min(curve, key=lambda c: c["penalty"])["steps"]), last5=[c["penalty"] for c in curve[-WINDOW:]], extended=False)
    if verdict["converged"] or steps >= CAP:
        json.dump(verdict, open(os.path.join(OUT, f"{tag}_final.json"), "w"), indent=1)
        print(f"{tag}: {'converged' if verdict['converged'] else 'cap reached'} at {steps} steps, best {verdict['best_penalty']:.1f} at {verdict['best_steps']}", flush=True)
        return
    if algo == "dqn":
        rb = os.path.join(OUT, f"{tag}_replay.pkl")
        if os.path.exists(rb):
            n_envs = int(d.get("n_envs", n_envs))                  # the saved buffer is laid out per environment
        venv = SubprocVecEnv([D7.make(seed * 100 + 900 + i, pcf) for i in range(n_envs)], start_method="spawn")
        model = DQN.load(os.path.join(OUT, tag), env=venv, device="cpu")
        if os.path.exists(rb):
            model.load_replay_buffer(rb)
            print(f"{tag}: replay buffer restored ({model.replay_buffer.size()} transitions)", flush=True)
        evaluate = D7.evaluate
        last_eps = float(curve[-1].get("eps", 0.05))
        if steps < 300_000 and last_eps > 0.05 + 1e-6:          # crash before the exploration phase ended: resume the linear schedule
            remaining = 300_000 - steps
            explore_left = max(0, int(0.3 * 300_000) - steps)

            def sched(pr, t0=steps, e0=last_eps, left=explore_left):   # pr = 1 - num_timesteps / 300k inside learn()
                t = (1.0 - pr) * 300_000
                return 0.05 if left <= 0 else max(0.05, e0 + (0.05 - e0) * (t - t0) / left)
            model.exploration_initial_eps, model.exploration_fraction = last_eps, explore_left / remaining
            model.exploration_schedule, model.exploration_rate = sched, last_eps
            model.num_timesteps = steps
            cb = D7.EvalCallback(model, pcf, R.held_out_stories(8), tag, agent, seed, n_envs).cb
            cb.curve, cb.best, cb.next = list(curve), verdict["best_penalty"], ((steps // EVAL_EVERY) + 1) * EVAL_EVERY
            cb.t0 = time.time() - curve[-1]["wall_s"]
            print(f"{tag}: resuming the DQN schedule from {steps} steps, eps {last_eps:.2f} -> 0.05 at 90k, then to 300k", flush=True)
            model.learn(total_timesteps=remaining, callback=cb, reset_num_timesteps=False)
            curve = cb.curve
            steps = model.num_timesteps
            d["curve"] = curve
            json.dump(d, open(cpath, "w"), indent=1)
            verdict["best_penalty"] = cb.best
        model.exploration_initial_eps = model.exploration_final_eps = 0.05
        model.exploration_schedule = lambda _: 0.05
    else:
        venv = SubprocVecEnv([P7.make(seed * 100 + 900 + i, pcf) for i in range(n_envs)], start_method="spawn")
        model = PPO.load(os.path.join(OUT, tag), env=venv, device="cpu")
        evaluate = P7.evaluate
    model.num_timesteps = steps
    stories = R.held_out_stories(8)
    best = verdict["best_penalty"] if os.path.exists(os.path.join(OUT, tag + "_best.zip")) else float("inf")   # a run without a best checkpoint yet gets one at its first evaluation
    t0 = time.time()
    while not converged(curve) and steps < CAP:
        model.learn(total_timesteps=EVAL_EVERY, reset_num_timesteps=False)
        steps = model.num_timesteps
        ev = evaluate(model, pcf, stories)
        curve.append(dict(steps=steps, hours_of_traffic=steps * 10 / 3600, **ev, wall_s=curve[-1]["wall_s"] + time.time() - t0, extended=True))
        model.save(os.path.join(OUT, tag))
        if algo == "dqn":
            model.save_replay_buffer(os.path.join(OUT, tag + "_replay.pkl"))   # 5 Nov 11:05: the extension loop never refreshed the buffer, so every restart restored the 06:03 one
        if ev["penalty"] < best:
            best = ev["penalty"]
            model.save(os.path.join(OUT, tag + "_best"))
            json.dump(dict(steps=steps, penalty=best), open(os.path.join(OUT, f"{tag}_best.json"), "w"))
        d["curve"] = curve
        json.dump(d, open(cpath, "w"), indent=1)
        print(f"{tag} extended to {steps} steps: held-out penalty {ev['penalty']:.1f} (best {best:.1f}) last {WINDOW}: {[round(c['penalty'], 1) for c in curve[-WINDOW:]]}", flush=True)
    venv.close()
    verdict.update(converged=converged(curve), steps=steps, best_penalty=best, best_steps=int(min(curve, key=lambda c: c["penalty"])["steps"]), last5=[c["penalty"] for c in curve[-WINDOW:]], extended=True)
    json.dump(verdict, open(os.path.join(OUT, f"{tag}_final.json"), "w"), indent=1)
    print(f"{tag}: {'converged' if verdict['converged'] else 'cap reached'} at {steps} steps, best {best:.1f}", flush=True)


if __name__ == "__main__":
    main(sys.argv[1], int(sys.argv[2]) if len(sys.argv) > 2 else 2)
