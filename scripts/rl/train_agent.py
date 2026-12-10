#!/usr/bin/env python3
"""train_agent.py — train ONE PPO agent with a given reward mode (minmin/concave/
convex) on the testbed-calibrated simulator + light->heavy curriculum, then save."""
import sys, argparse
sys.path.insert(0, '.')

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--reward", required=True, choices=["minmin", "concave", "convex"])
    ap.add_argument("--out", required=True)
    ap.add_argument("--timesteps", type=int, default=300000)
    ap.add_argument("--nongbr-target", type=float, default=1.0)
    ap.add_argument("--obs-mode", default="realistic", choices=["realistic", "upf", "full"])
    a = ap.parse_args()
    from stable_baselines3 import PPO
    from stable_baselines3.common.vec_env import SubprocVecEnv
    from stable_baselines3.common.monitor import Monitor
    from env import SliceEnv
    SCEN = [4, 5, 7]
    def mk(rank):
        def _f():
            return Monitor(SliceEnv(obs_mode=a.obs_mode, horizon=80, seed=rank, n_ue=SCEN[rank % 3],
                                    reward_mode=a.reward, nongbr_reward_target=a.nongbr_target,
                                    oversub_range=(0.15, 0.70)))   # mostly congested + some light (modulation)
        return _f
    venv = SubprocVecEnv([mk(i) for i in range(6)])
    model = PPO("MlpPolicy", venv, seed=0, verbose=0, n_steps=512, batch_size=512,
                gae_lambda=0.95, gamma=0.97, ent_coef=0.005, learning_rate=3e-4,
                n_epochs=10, policy_kwargs=dict(net_arch=[128, 128]))
    print(f"training reward={a.reward} for {a.timesteps} steps...", flush=True)
    model.learn(total_timesteps=a.timesteps)
    model.save(a.out)
    print(f"saved {a.out}", flush=True)

if __name__ == "__main__":
    main()
