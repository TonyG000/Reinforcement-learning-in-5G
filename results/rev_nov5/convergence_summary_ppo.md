# Revision task 2 backup: PPO convergence on the selection ramps (beta 0.2), 7 Nov 2026 16:30

Figures: `fig_convergence_ppo.{pdf,png}` (raw checkpoint curves) and `fig_convergence_ppo_bestsofar.{pdf,png}` (cumulative best per seed);
points in `convergence_points.csv` (algorithm = PPO rows). Same style, axes, selection ramps, 3 seeds thin + mean solid, no bands,
convergence mark = first checkpoint after which the seed mean stays within 5 % of its final value. Checkpoints every 16,384 decisions,
18 per run up to 294,912 (each run overshoots to 311,296; the figure stops at 300k). Baselines on these ramps: fixed 49.4, rule 47.4.
PPO used 8 environments per run (DQN used 3), so decisions per wall-clock hour differ; the x axis is decisions, not time.

| curve | agent | final (295k) | min | at | converged at |
|---|---|---|---|---|---|
| raw | RL-PCF | 50.3 | 50.2 | 246k | 115k |
| raw | RL-UPF | 42.5 | 42.5 | 295k | 213k |
| best-so-far | RL-PCF | 50.2 | 50.2 | 295k | 115k |
| best-so-far | RL-UPF | 40.5 | 40.5 | 295k | 180k |

Per-seed best (selection rule): RL-PCF 50.0 / 50.2 / 50.2 (at 295k / 65k / 49k); RL-UPF 38.9 / 42.7 / 39.9 (at 180k / 295k / 82k).

## What it shows

- **PPO tells the paper's story more cleanly than DQN.** The raw RL-UPF curve converges (213k) and ends at 42.5, below fixed (49.4)
  and rule (47.4); the DQN raw curve never converged and ended above fixed. RL-PCF converges early (115k) to 50.3.
- **RL-PCF is still not better than fixed** (50.2 vs 49.4). Seeds 1 and 2 collapsed to a single configuration from ~65k on
  (zero switches on the ramps, constant 50.2); seed 0 keeps switching and ends at 50.0. The PPO RL-PCF result is in effect
  "one static PCF-reachable configuration", which is why the curve is flat.
- **PPO beta table (`beta_sensitivity_ppo.md`):** RL-UPF 40.5 vs RL-PCF 50.2, UPF minus PCF -9.7 [-11.2, -8.2], -19 %,
  ranking RL-UPF > rule > fixed > RL-PCF. Only beta 0.2 is trained for PPO; the other betas are re-scored rows for contrast.
- **Contradictions with the paper's text, unchanged from the DQN note:** absolute numbers are simulator ramps, not the testbed
  (paper 57.1 / 48.7); RL-PCF never beats fixed on these ramps; RL-UPF's per-seed spread (38.9-42.7) is wider than RL-PCF's.
