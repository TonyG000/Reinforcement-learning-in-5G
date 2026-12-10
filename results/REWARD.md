# Reward of the RL pipeline chooser (training only; spec 6.3)

Code: `scripts/rl/pl_rl.py` (`reward`, `window_stats`). The reward is used only to train the agent. No result in
`SUMMARY.md` reports it; results are the separate metrics of `scripts/rl/pl_metrics.py`.

Every 5 s the agent picks one of 32 pipelines (round 2 menu: token bucket off / two-colour token bucket on × {one queue
per class, one queue per flow with split buffer, one queue per class with n_flows × class buffer ("Q1/scaled"), one
queue per flow with full buffer} × {strict priority, strict priority with 10 % best-effort floor, weighted round robin,
FIFO}). Round 1 used the 16-entry menu without the two buffer variants.
After the 5 s interval it receives

```
S   = fraction of voice and gaming flow-seconds in the interval that meet all three SLA targets
      (rate, delay, loss; the same test as the metric "SLA satisfaction", pl_metrics.flow_second_ok)
B   = best-effort delivered bytes / best-effort offered bytes in the interval            (0..1)
Z   = fraction of the interval's seconds in which best-effort received < 10 % of its demand (starved seconds)

reward = B                      if S = 1  (every voice and gaming flow met its SLA in every second)
       = -P_SLA * (1 - S)       otherwise
reward = reward - P_STARVE * Z

P_SLA = 10,  P_STARVE = 1
```

Why this form: the SLA acts as a gate. With S < 1 the reward is at most 0, and the best-effort term does not enter, so
the agent cannot buy best-effort with SLA; one failing flow-second out of, e.g., 40 already costs 0.25, a quarter of the
largest possible best-effort reward. The starvation term is the soft penalty the spec asks for (a hard constraint is a
"later" task). Warm-up seconds (the first 5 s) are simulated but not rewarded, as in the metrics.

Observation (44 values, `pl_rl.observe`), all from the previous 5 s interval: offered rate of voice, gaming and
best-effort divided by link capacity (3); number of voice, gaming, best-effort flows / 10 (3); fraction of voice and of
gaming flow-seconds meeting the SLA (2); best-effort delivered share, worst best-effort second, starved-second fraction
(3); gaming delay p95 / 100 ms (1); one-hot of the pipeline in use (32). At t = 0 neutral values (offered rates from the
flow counts, SLA 1, best-effort 1).

Training: PPO (stable-baselines3 2.8), MLP 128×128, γ = 0.9, learning rate 3e-4, entropy coefficient 0.01, n_steps 256
× 5 parallel environments, 400 000 decisions per training seed, training seeds 0–4 (round 2; round 1 used 3 seeds and
the 16-entry menu, archived in `scripts/rl/pl_agents_round1/`). Checkpoint SHA-256 prefixes are recorded in
`results/csv/controllers.meta.json` (`agent_sha256`). Episodes are drawn
from the ten traffic models with scenario seeds ≥ 1000 and the held-out best-effort shapes (Pareto, Amazon Prime trace)
replaced by the model's non-held-out shape (`pl_sim.scenario(..., split="seen")`). Evaluation seeds 0–19 and the
held-out shapes are never seen in training. Training curves: `results/figures/s6_training_curves.png` (backup).

**Known blind spot (documented in round 4).** When some voice/gaming flow-second misses its SLA in an interval (S < 1),
the reward is −P_SLA·(1 − S) − P_STARVE·Z: the best-effort term vanishes and only the starvation penalty still rewards
best-effort. This happens in 16 % of 5 s intervals overall and 61–63 % in infeasible (gaming-overload) scenarios
(`results/csv/s6_intervals.csv`). The two training seeds that learned the SP ↔ best-effort-floor toggling there (seeds 2
and 4) are consistent with that remaining starvation signal; a feasibility-aware gate is a candidate change for a later
round and is not evaluated here.
