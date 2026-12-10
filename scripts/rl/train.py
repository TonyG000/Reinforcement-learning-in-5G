#!/usr/bin/env python3
"""
train.py — train a PPO agent on the slice simulator, then compare vs baselines.

Requires: gymnasium, stable-baselines3, torch  (see scripts/rl/README.md).
Runs entirely on the simulator — no cluster needed.

Usage:
  python3 train.py --timesteps 200000 --obs-mode full      --out ppo_full.zip
  python3 train.py --timesteps 200000 --obs-mode realistic --out ppo_realistic.zip
"""

from __future__ import annotations
import argparse


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--timesteps", type=int, default=200_000)
    ap.add_argument("--obs-mode", default="realistic", choices=["full", "upf", "realistic"])
    ap.add_argument("--reward-shape", default="concave", choices=["concave", "convex"])
    ap.add_argument("--reward", default=None, choices=["minmin", "concave", "convex"],
                    help="EXPERIMENT reward over per-flow satisfaction: minmin=max-min fairness "
                         "(TL-DIRP), concave=mean sqrt(sat), convex=mean sat^2. Overrides --reward-shape "
                         "and disables --best-effort-beta (min-min self-modulates).")
    ap.add_argument("--nongbr-reward-target", type=float, default=3.0,
                    help="per-UE best-effort survival target (Mbps) used in the reward satisfaction")
    ap.add_argument("--best-effort-beta", type=float, default=0.3,
                    help="weight on delivered non-GBR throughput so the agent throttles only "
                         "to protect GBR (modulates with congestion) instead of always max-throttling")
    ap.add_argument("--curriculum", action="store_true",
                    help="per-episode oversubscription curriculum: sample capacity across light "
                         "(load fits -> don't throttle) and heavy (congested -> throttle) regimes so the "
                         "agent must MODULATE instead of collapsing to a constant policy")
    ap.add_argument("--oversub-lo", type=float, default=0.45)
    ap.add_argument("--oversub-hi", type=float, default=2.5)
    ap.add_argument("--horizon", type=int, default=80)
    ap.add_argument("--n-envs", type=int, default=6)
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--out", default="ppo_slice.zip")
    ap.add_argument("--eval-episodes", type=int, default=50)
    args = ap.parse_args()
    SCEN = [3, 5, 30]   # train across all scenarios (realistic obs is scale-agnostic)

    try:
        from stable_baselines3 import PPO
        from stable_baselines3.common.vec_env import SubprocVecEnv, DummyVecEnv
        from stable_baselines3.common.monitor import Monitor
    except Exception as e:
        raise SystemExit(
            f"\n[ERROR] RL libraries not installed ({e}).\n"
            "Install them (see scripts/rl/README.md):\n"
            "  python3 -m pip install 'gymnasium>=0.29' 'stable-baselines3>=2.3' torch\n")

    from simulator import SimConfig
    from env import SliceEnv

    cfg = SimConfig()

    def make_env(rank: int):
        n_ue = SCEN[rank % len(SCEN)]      # round-robin scenarios across the vec envs
        def _f():
            return Monitor(SliceEnv(obs_mode=args.obs_mode, horizon=args.horizon,
                                    seed=args.seed + rank, n_ue=n_ue,
                                    reward_shape=args.reward_shape,
                                    reward_mode=args.reward,
                                    nongbr_reward_target=args.nongbr_reward_target,
                                    best_effort_beta=(0.0 if args.reward else args.best_effort_beta),
                                    oversub_range=((args.oversub_lo, args.oversub_hi)
                                                   if args.curriculum else None)))
        return _f

    vec_cls = DummyVecEnv if args.n_envs == 1 else SubprocVecEnv
    venv = vec_cls([make_env(i) for i in range(args.n_envs)])

    model = PPO(
        "MlpPolicy", venv, seed=args.seed, verbose=1,
        n_steps=512, batch_size=512, gae_lambda=0.95, gamma=0.97,
        ent_coef=0.003, learning_rate=3e-4, n_epochs=10,
        policy_kwargs=dict(net_arch=[128, 128]),
    )
    print(f"\nTraining PPO ({args.obs_mode} obs) for {args.timesteps} steps on {args.n_envs} envs...")
    try:
        model.learn(total_timesteps=args.timesteps, progress_bar=True)
    except ImportError:
        model.learn(total_timesteps=args.timesteps)   # tqdm/rich not installed
    model.save(args.out)
    print(f"Saved model -> {args.out}")

    # Head-to-head against baselines
    print("\n=== Evaluation vs baselines ===")
    from evaluate import run_controller, SB3Policy
    from baselines import StaticNoPCF, HeuristicLadder, BestConstant, fit_best_constant
    best_a, _ = fit_best_constant(cfg)
    controllers = [StaticNoPCF(), HeuristicLadder(), BestConstant(best_a), SB3Policy(model)]
    cols = ["mean_reward", "p10_reward", "sla_rate", "voice_ok", "gaming_ok", "nongbr_ok", "mean_nongbr_mbps"]
    print(f"{'controller':18s} " + " ".join(f"{c:>10s}" for c in cols))
    print("-" * (18 + 11 * len(cols)))
    for c in controllers:
        res = run_controller(c, cfg, obs_mode=args.obs_mode, episodes=args.eval_episodes)
        print(f"{getattr(c,'name',c.__class__.__name__):18s} " + " ".join(f"{res[c2]:10.3f}" for c2 in cols))


if __name__ == "__main__":
    main()
