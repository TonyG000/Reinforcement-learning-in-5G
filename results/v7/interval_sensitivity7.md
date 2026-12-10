# Decision-interval sensitivity of the convergence experiment

Same environment and criterion as results/v7/convergence7.md (a rollout = one 4-minute segment on a random training mix; converged = within 1 point of the final level; three seeds, the same three as the main result). Only the decision interval changes, which sets how many decisions a rollout contains.

| learner | interval | decisions per rollout | rollouts to converge (mean of 3 seeds) | hours of traffic | final gap: mean of 3 seeds | per seed | spread (max - min) |
|---|---|---|---|---|---|---|---|
| RL-UPF | 10 s | 24 | 290 | 19.3 | 3.03 | 2.75 / 2.78 / 3.55 | 0.81 |
| RL-UPF | 20 s | 12 | 285 | 19.0 | 3.72 | 4.24 / 3.55 / 3.37 | 0.87 |
| RL-UPF | 30 s | 8 | 292 | 19.4 | 8.05 | 4.23 / 4.58 / 15.35 | 11.12 |
| RL-UPF | 60 s | 4 | 298 | 19.8 | 7.02 | 3.79 / 3.56 / 13.72 | 10.16 |
| RL-PCF | 10 s | 24 | 253 | 16.9 | 14.62 | 14.85 / 14.27 / 14.74 | 0.58 |
| RL-PCF | 20 s | 12 | 272 | 18.2 | 14.55 | 14.60 / 14.40 / 14.64 | 0.23 |
| RL-PCF | 30 s | 8 | 258 | 17.2 | 16.45 | 15.80 / 15.84 / 17.73 | 1.93 |
| RL-PCF | 60 s | 4 | 242 | 16.2 | 14.91 | 14.31 / 14.29 / 16.12 | 1.83 |

Reading, after checking the seeds: measured in traffic seen, both learners need about the same, 16 to 20 hours (240 to 300 rollouts), at every interval. For RL-UPF the typical plateau is 2.8 to 4.6 points at every interval; the means of 8.1 (30 s) and 7.0 (60 s) come from one seed in three that stayed near the fixed-setup level (15.4 and 13.7) while the other two sat at 3.6 to 4.6, so the difference between 30 and 60 s is seed noise, not an interval effect, and fewer decisions per rollout mainly raises the chance that a seed gets stuck. RL-PCF sits at 14.3 to 17.7 for every seed at every interval, no better than the fixed setups. All eight cells are means of three seeds, the same three as the main result; the per-seed values and the spread are in the table.

References without learning: threshold heuristic 12.99; strict priority (vendor default) 15.00; best single safe (fixed) 13.85.
