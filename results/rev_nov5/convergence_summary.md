# Task 2: convergence of DQN RL-PCF and RL-UPF (fresh runs, beta 0.2), written 6 Nov 06:50

Figures: `fig_convergence_dqn.{pdf,png}` (raw per-checkpoint curves), `fig_convergence_dqn_bestsofar.{pdf,png}` (best checkpoint so far per seed = the checkpoint-selection rule). Numbers: `convergence_points.csv`. PPO versions follow when the PPO backup runs finish (queued behind the DQN runs).

## What was run
- Three fresh DQN runs per agent (seeds 0, 1, 2), beta 0.2, 300k decisions, the paper's hyperparameters (lr 3e-4, buffer 200k, batch 256, gamma 0.9, train every 4 steps, target 2000, epsilon 1 -> 0.05 over 30 %, 256x256), 3 parallel environments, checkpoint every 12,288 decisions (24 checkpoints, last at 294,912). Trained 5 Nov 17:40 to 6 Nov 06:30 on the host (`results/rev_nov5/train/beta0.2/`, logs in `results/rev_nov5/logs/`).
- Every checkpoint evaluated once on the four selection ramps (balanced, gaming-heavy, video-heavy, voice-video; continuous 0.6 -> 1.4, flush on switch, 120 windows each), i.e. the ramps that produced the paper's 57.1 / 48.7, not the held-out set. y = mean SLA penalty per 10-s window over the four ramps (beta 0.2). Nothing smoothed, no seeds dropped, evaluation unchanged (`overnight7/rev_conv_eval7.py`, cache `conv/eval_cache.json`).
- Baselines on the same ramps: fixed (best single safe configuration) 49.4, sweep-derived threshold rule 47.4.
- Convergence mark: first checkpoint after which the curve stays within 5 % of its final value (final = checkpoint 294,912). Hollow circle on the seed-mean curve.
- Caveat: the original RL-UPF runs used 4-5 parallel environments, the original RL-PCF runs 3; the fresh runs use 3 for both (slightly more gradient updates per transition for RL-UPF than before). Everything else is identical.

## Results (seed means; per seed in the CSV)

| curve | agent | final penalty (295k) | lowest mean | converged at | fixed / rule |
|---|---|---|---|---|---|
| raw | RL-PCF | 55.2 | 50.8 (233k) | 283k (only the last two checkpoints within 5 %) | 49.4 / 47.4 |
| raw | RL-UPF | 73.8 | 61.4 (233k) | never (mark falls on the last checkpoint) | 49.4 / 47.4 |
| best-so-far | RL-PCF | 50.0 | 50.0 | 111k | 49.4 / 47.4 |
| best-so-far | RL-UPF | 43.9 | 43.9 | 197k | 49.4 / 47.4 |

Per seed, raw final: RL-PCF 51.7 / 62.7 / 51.2; RL-UPF 88.5 / 79.5 / 53.5. Per seed, best checkpoint: RL-PCF 49.7 (172k) / 50.0 (172k) / 50.4 (147k); RL-UPF 46.3 (209k) / 44.7 (197k) / 40.8 (172k).

## What the figures show, plainly
1. Raw curves: RL-PCF descends from ~62 to ~51-55 and flattens after ~150k; its seeds agree within a few points. RL-UPF never settles: every seed swings between ~41 and ~108 from one checkpoint to the next for the whole 300k, and the seed mean ends at 73.8, above RL-PCF and well above the fixed baseline. On the raw curves RL-UPF is the worse agent and does not converge by the 5 % rule.
2. Best-so-far curves (the selection rule actually used for the paper's checkpoints): RL-PCF reaches its floor early (111k, 50.0) and RL-UPF keeps finding lower checkpoints until ~200k (43.9). This is the paper's qualitative story (RL-PCF converges earlier, RL-UPF ends lower), but it holds only for the selected checkpoints, not for the policy at a given training step.
3. RL-PCF does not beat the fixed configuration on these ramps in the fresh runs: its best checkpoints (49.7-50.4) sit at the fixed baseline (49.4) and above the rule (47.4). RL-UPF's best checkpoints (40.8-46.3) do beat both.

## What contradicts the paper
- The paper's ramp numbers (RL-PCF 57.1, RL-UPF 48.7, from the original runs' selected checkpoints) are not reproduced in absolute terms: fresh selected checkpoints give 50.0 and 43.9. The ordering (UPF below PCF by ~6) is reproduced under best-so-far selection only.
- Any sentence implying that the RL-UPF policy converges, or that RL-UPF is better than RL-PCF at the end of training, is contradicted by the raw curves: at 295k the seed-mean RL-UPF policy is 18.6 points worse than RL-PCF and 24 points worse than fixed.
- A convergence claim for RL-PCF holds for the best-so-far curve (111k) and loosely for the raw curve (flat after ~150k); the 5 % rule on the raw mean is met only from 283k.
- The paper should say that the deployed RL-UPF policy is a selected checkpoint (lowest ramp penalty among the 24 checkpoints), that DQN RL-UPF is unstable across checkpoints in this action space (528 configurations with a flush on every switch), and that RL-PCF's advantage is stability, not a lower floor.
