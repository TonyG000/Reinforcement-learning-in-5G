#!/usr/bin/env python3
"""make_figures.py — clean publication figures: throughput, delay, loss, QoS
satisfaction, reward (concave+convex), per-class GBR-vs-nonGBR, learning curves.
Bars labelled with their value in black; policy legend; no annotations."""
import os, sys, numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
OUT = os.path.join(HERE, "..", "..", "figures")
os.makedirs(OUT, exist_ok=True)

from env import SliceEnv
from baselines import StaticNoPCF, HeuristicLadder
from evaluate import SB3Policy
from stable_baselines3 import PPO

SCEN = [3, 5, 30]
POLICIES = ["static", "heuristic", "RL"]
COLORS = {"static": "#9e9e9e", "heuristic": "#ef8a3c", "RL": "#2e8b57"}
EP = 40
MODELS = {"concave": PPO.load(os.path.join(HERE, "ppo_concave.zip")),
          "convex":  PPO.load(os.path.join(HERE, "ppo_convex.zip"))}


def make_controller(name, shape):
    return {"static": StaticNoPCF(), "heuristic": HeuristicLadder(),
            "RL": SB3Policy(MODELS[shape])}[name]


def collect(name, n_ue, shape, episodes=EP):
    c = make_controller(name, shape)
    R = []; M = {k: [] for k in ("g_thr", "n_thr", "v_thr", "g_del", "v_del",
                                 "g_loss", "n_loss", "sla", "g_ok", "v_ok", "n_ok")}
    for ep in range(episodes):
        env = SliceEnv(obs_mode="realistic", n_ue=n_ue, reward_shape=shape, seed=10_000 + ep)
        out = env.reset(seed=10_000 + ep)
        obs = out[0] if isinstance(out, tuple) else out
        c.reset(); info = {}; done = False
        nv, ng, nn = env.counts
        while not done:
            a = c.act(obs, info, env.cfg)
            so = env.step([a]); obs, r, done, info = so[0], so[1], so[2], so[-1]
            R.append(r); o = info["per_flow_ok"]; m = info["metrics"]
            M["g_thr"].append(m["gaming"]["throughput_mbps"] / ng)
            M["n_thr"].append(m["nongbr"]["throughput_mbps"] / nn)
            M["v_thr"].append(m["voice"]["throughput_mbps"] / nv)
            M["g_del"].append(m["gaming"]["delay_ms"]); M["v_del"].append(m["voice"]["delay_ms"])
            M["g_loss"].append(m["gaming"]["loss_frac"] * 100); M["n_loss"].append(m["nongbr"]["loss_frac"] * 100)
            M["sla"].append(np.mean([o["voice"], o["gaming"], o["nongbr"]]))
            M["g_ok"].append(1.0 if o["gaming"] else 0.0); M["v_ok"].append(1.0 if o["voice"] else 0.0)
            M["n_ok"].append(1.0 if o["nongbr"] else 0.0)
    d = {"reward": float(np.mean(R))}
    d.update({k: float(np.mean(v)) for k, v in M.items()})
    return d


def grouped_bar(metric, ylabel, title, fname, shape="concave", fmt="%.2f", pct=False):
    fig, ax = plt.subplots(figsize=(7, 4.2))
    x = np.arange(len(SCEN)); w = 0.26
    for i, pol in enumerate(POLICIES):
        vals = [DATA[shape][s][pol][metric] for s in SCEN]
        if pct: vals = [v * 100 for v in vals]
        b = ax.bar(x + (i - 1) * w, vals, w, label=pol, color=COLORS[pol], edgecolor="black", linewidth=0.6)
        ax.bar_label(b, fmt=fmt, color="black", fontsize=8, padding=2)
    ax.set_xticks(x); ax.set_xticklabels([f"{s} UE" for s in SCEN])
    ax.set_ylabel(ylabel); ax.set_title(title)
    ax.legend(frameon=False, ncol=3, loc="upper center", bbox_to_anchor=(0.5, 1.0))
    ax.spines[["top", "right"]].set_visible(False)
    fig.tight_layout(); fig.savefig(os.path.join(OUT, fname), dpi=150); plt.close(fig)
    print("wrote", fname)


def per_class_bar(n_ue, shape, fname):
    fig, ax = plt.subplots(figsize=(7, 4.2))
    classes = ["gaming", "non-GBR", "voice"]; keys = ["g_thr", "n_thr", "v_thr"]
    x = np.arange(len(classes)); w = 0.26
    for i, pol in enumerate(POLICIES):
        vals = [DATA[shape][n_ue][pol][k] for k in keys]
        b = ax.bar(x + (i - 1) * w, vals, w, label=pol, color=COLORS[pol], edgecolor="black", linewidth=0.6)
        ax.bar_label(b, fmt="%.2f", color="black", fontsize=8, padding=2)
    ax.set_xticks(x); ax.set_xticklabels(classes)
    ax.set_ylabel("throughput (Mbps per UE)"); ax.set_title(f"Per-class throughput — {n_ue} UE")
    ax.legend(frameon=False, ncol=3, loc="upper center")
    ax.spines[["top", "right"]].set_visible(False)
    fig.tight_layout(); fig.savefig(os.path.join(OUT, fname), dpi=150); plt.close(fig)
    print("wrote", fname)


# ── learning curves ──────────────────────────────────────────────────────────
def learning_curves(fname, timesteps=120_000):
    from stable_baselines3.common.callbacks import BaseCallback
    from stable_baselines3.common.vec_env import DummyVecEnv
    from stable_baselines3.common.monitor import Monitor

    class Rec(BaseCallback):
        def __init__(self): super().__init__(); self.t = []; self.r = []
        def _on_step(self): return True
        def _on_rollout_end(self):
            buf = self.model.ep_info_buffer
            if buf:
                self.t.append(self.num_timesteps)
                self.r.append(float(np.mean([e["r"] for e in buf])))

    fig, ax = plt.subplots(figsize=(7, 4.2))
    for shape, col in (("concave", "#2e8b57"), ("convex", "#1f6feb")):
        venv = DummyVecEnv([(lambda sh=shape, r=rk: (lambda: Monitor(
            SliceEnv(obs_mode="realistic", n_ue=SCEN[r % 3], reward_shape=sh, seed=r))))()
            for rk in range(6)])
        model = PPO("MlpPolicy", venv, seed=0, verbose=0, n_steps=512, batch_size=512,
                    gamma=0.97, ent_coef=0.003, learning_rate=3e-4, n_epochs=10,
                    policy_kwargs=dict(net_arch=[128, 128]))
        rec = Rec(); model.learn(total_timesteps=timesteps, callback=rec)
        ax.plot(rec.t, rec.r, label=f"RL-{shape}", color=col, linewidth=2)
    ax.set_xlabel("training timesteps"); ax.set_ylabel("mean episode reward")
    ax.set_title("Learning curve"); ax.legend(frameon=False)
    ax.spines[["top", "right"]].set_visible(False)
    fig.tight_layout(); fig.savefig(os.path.join(OUT, fname), dpi=150); plt.close(fig)
    print("wrote", fname)


if __name__ == "__main__":
    print("collecting metrics...")
    DATA = {sh: {s: {p: collect(p, s, sh) for p in POLICIES} for s in SCEN} for sh in ("concave", "convex")}
    SH = "convex"   # metric figures use the RL-convex agent + convex-reward scoring
    for sh in ("concave", "convex"):
        grouped_bar("reward", "shaped reward", f"Reward ({sh})", f"fig_reward_{sh}.png", shape=sh, fmt="%.2f")
    grouped_bar("g_thr", "throughput (Mbps/UE)", "Gaming (GBR) throughput", "fig_gaming_throughput.png", shape=SH, fmt="%.1f")
    grouped_bar("n_thr", "throughput (Mbps/UE)", "Non-GBR throughput", "fig_nongbr_throughput.png", shape=SH, fmt="%.1f")
    grouped_bar("g_del", "delay (ms)", "Gaming delay", "fig_gaming_delay.png", shape=SH, fmt="%.0f")
    grouped_bar("g_loss", "packet loss (%)", "Gaming packet loss", "fig_gaming_loss.png", shape=SH, fmt="%.0f")
    grouped_bar("sla", "QoS satisfaction ratio", "QoS satisfaction", "fig_qos_satisfaction.png", shape=SH, fmt="%.2f")
    grouped_bar("g_ok", "fraction meeting SLA", "Gaming GBR SLA met", "fig_gaming_sla.png", shape=SH, fmt="%.2f")
    per_class_bar(3, SH, "fig_per_class_throughput_3UE.png")
    per_class_bar(30, SH, "fig_per_class_throughput_30UE.png")
    if os.environ.get("SKIP_LC") != "1":
        print("training for learning curves...")
        learning_curves("fig_learning_curves.png")
    print("DONE ->", os.path.abspath(OUT))
