# Revision task 1: beta sensitivity with retraining (DQN) - summary, 7 Nov 2026 03:00

Full tables: `beta_sensitivity.md` / `beta_sensitivity.csv` (built by `overnight7/rev_beta_table7.py dqn` from `conv/eval_cache.json`).
Setup exactly as asked: RL-PCF and RL-UPF retrained with DQN at beta 0 and beta 0.5 (3 seeds each, same hyperparameters as the
beta 0.2 runs, 3 environments, 294,912 decisions), the checkpoint of each run selected by the paper's rule (lowest mean SLA penalty on
the four selection ramps, scored at the training beta), seed means compared with the fixed configuration and the threshold rule scored
at the same beta on the same ramps. Nothing smoothed, no seeds dropped, no evaluation changed. Score = SLA penalty per 10-s window (lower is better).

## Headline table (mean of the four selection ramps)

| beta | fixed | rule | RL-PCF | RL-UPF | UPF minus PCF [95 % CI, paired block bootstrap] | UPF vs PCF | ranking (best first) |
|---|---|---|---|---|---|---|---|
| 0   | 40.6 | 38.8 | 21.1 | 32.4 | +11.3 [+9.0, +13.9] | UPF worse by 54 % | RL-PCF > RL-UPF > rule > fixed |
| 0.2 | 49.4 | 47.4 | 50.0 | 43.9 | -6.1 [-7.8, -4.3]   | UPF better by 12 % | RL-UPF > rule > fixed > RL-PCF |
| 0.5 | 62.6 | 60.2 | 89.5 | 70.0 | -19.4 [-23.8, -15.1] | UPF better by 22 % | rule > fixed > RL-UPF > RL-PCF |

Per-seed RL-UPF: 29.6 / 21.2 / 46.5 (beta 0), 46.3 / 44.7 / 40.8 (0.2), 73.4 / 66.9 / 69.8 (0.5). Per-seed RL-PCF: 20.6 / 21.1 / 21.6, 49.7 / 50.0 / 50.4, 89.9 / 89.0 / 89.6.

## What the table says, plainly

1. **The RL-UPF advantage over RL-PCF is not robust to beta.** It holds at beta 0.2 (-12 %, CI excludes 0) and widens at beta 0.5
   (-22 %), but at beta 0 it flips: RL-PCF is better than RL-UPF by 11 points, CI [+9.0, +13.9], on every one of the four distributions.
2. **At beta 0.5 both learners are worse than the fixed configuration and the rule.** Ranking rule > fixed > RL-UPF > RL-PCF.
   RL-UPF is 7.5 points behind fixed; RL-PCF is 27 points behind.
3. **RL-PCF beats fixed only at beta 0** (21.1 vs 40.6). At beta 0.2 and 0.5 it is behind fixed, as in the Task 2 convergence figure.
4. **The ranking changes at every beta.** No single ordering of the four arms survives across 0, 0.2 and 0.5.

## Why (from the per-class loss of the selected policies, mean of the four ramps)

| beta | arm | threshold part | linear part | total | gaming | cvideo | bvideo | tcp | igame |
|---|---|---|---|---|---|---|---|---|---|
| 0 | fixed | 40.6 | 0 | 40.6 | 7.1 | 11.3 | 23.3 | 2.2 | 0.0 |
| 0 | RL-PCF | 21.1 | 0 | 21.1 | 0.2 | 4.7 | 31.9 | 45.8 | 58.3 |
| 0 | RL-UPF | 32.4 | 0 | 32.4 | 4.4 | 7.0 | 19.6 | 31.5 | 45.2 |
| 0.5 | fixed | 40.6 | 22.0 | 62.6 | 7.1 | 11.3 | 23.3 | 2.2 | 0.0 |
| 0.5 | RL-PCF | 27.6 | 61.9 | 89.5 | 7.0 | 11.4 | 30.2 | 31.5 | 43.7 |
| 0.5 | RL-UPF | 37.6 | 32.5 | 70.0 | 5.4 | 10.0 | 21.7 | 11.0 | 16.9 |

- At beta 0 only threshold hits count. The RL-PCF reach (strict priority / WFQ orderings, tail drop) protects gaming and
  conversational video almost perfectly and dumps the loss on tcp and interactive gaming, whose thresholds are cheap (V = 5 and 10)
  and already exceeded. That is free when beta = 0, so RL-PCF wins. RL-UPF does the same less consistently (seed 2: 46.5).
- At beta 0.5 the linear term dominates. The RL-PCF reach has no deadline-aware drop, so its tcp / igame loss (31 % / 44 %) costs
  62 points of linear penalty against 22 for fixed. RL-UPF reduces that loss but still carries 11 % / 17 %, and its threshold part is
  no better than fixed, so it ends 7.5 points behind a configuration that is in its own action set.

## Cross-check on the trainers' own held-out stories (`heldout_fixed_vs_dqn.txt`)

Fixed configuration on dqn7's 8 held-out stories: 28.3 (beta 0), 35.8 (0.2), 47.2 (0.5). Best held-out penalty of any DQN RL-UPF run:
24.2-36.0 (beta 0), 34.6-50.7 (0.2), 51.4-60.3 (0.5); RL-PCF: 24.5-25.7, 45.3-47.4, 69.4-74.3. So on held-out traffic DQN RL-UPF
matches fixed at beta 0.2 for two of three seeds and is behind it for every seed at beta 0.5; the ramp result is not a ramp artefact.

## Checks made before reporting

- beta reaches the training reward (`BETA7` -> `multi.score_sla`); reward = 1 - penalty / 315, linear, no clipping; the fixed
  configuration `1pf|OHOL|WFQ-pdb|FIFO|late|none` is action index of RL-UPF's 528. No setup fault found.
- The beta 0.2 row reproduces the Task 2 numbers (RL-PCF 50.0, RL-UPF 43.9) and is below the paper's testbed numbers (57.1 / 48.7)
  only because these are simulator ramps, not testbed runs.
- Checkpoints were selected at the scored beta in every row; the lower table in `beta_sensitivity.md` re-scores the beta 0.2 policies
  at six betas for contrast (at beta >= 0.5 the selected RL-UPF checkpoints are the early "keep the fixed configuration" policies).

## What this means for the paper

The 26 % RL-UPF over RL-PCF claim is a beta 0.2 result. The paper can state the beta 0.2 comparison with its CI, and must say that the
ordering depends on the weight of the linear term: at beta 0 RL-PCF is the better learner, at beta 0.5 neither learner beats a tuned
fixed configuration. The most likely cause for the beta 0.5 losses is sample efficiency of a flat 528-action DQN in 300k decisions
(raw convergence curves in Task 2 show the same). A one-seed double-DQN check (DECISIONS7 item 37, finished 7 Nov 03:40) learned more steadily but did not improve the selected checkpoint (49.9 vs 46.3 on the ramps), so plain DQN stays.
