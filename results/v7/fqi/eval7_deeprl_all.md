# FQI evaluation in the sequential simulator (continuous ramps, flush on; 4 testbed distributions and 30 random ones)

excess = penalty per 10-s window above the static oracle of the point (lower is better); switches and flushed packets per 20-min ramp; convergence from the training curves (within 1 point of the final value, learn7's rule). Per-seed range in brackets where 3 seeds exist.

| policy | excess, 4 testbed dists | excess, 30 random dists | switches / ramp | packets flushed / ramp | rollouts to converge (per seed) | hours of traffic | converged |
|---|---|---|---|---|---|---|---|
| PPO RL-UPF (best checkpoints, seeds) | 13.00 [10.24, 14.76] | 12.67 [10.91, 13.95] | 60.5 | 27758 | - | - | - |
| PPO RL-PCF (best checkpoints, seeds) | 19.69 [15.61, 27.22] | 24.05 [23.20, 25.62] | 4.1 | 4112 | - | - | - |
| DQN RL-UPF (best checkpoints, seeds) | 19.03 [15.18, 23.83] | 18.41 [14.32, 22.69] | 15.0 | 7026 | - | - | - |
| DQN RL-PCF (best checkpoints, seeds) | 16.58 [15.25, 18.17] | 19.80 [19.76, 19.86] | 25.4 | 24020 | - | - | - |
| best single safe (fixed) | 14.75 [14.75, 14.75] | 14.02 [14.02, 14.02] | 0.0 | 0 | - | - | - |
| fixed PCF-reach 1pc|-|SP|FIFO|tail|none | 15.61 [15.61, 15.61] | 23.33 [23.33, 23.33] | 0.0 | 0 | - | - | - |
| fixed PCF-reach 1pc|-|SP|FIFO|tail|flow | 43.14 [43.14, 43.14] | 53.12 [53.12, 53.12] | 0.0 | 0 | - | - | - |
| fixed PCF-reach 1pc|-|WFQ-gbr|FIFO|tail|none | 88.93 [88.93, 88.93] | 88.22 [88.22, 88.22] | 0.0 | 0 | - | - | - |
| fixed PCF-reach 1pc|-|WFQ-gbr|FIFO|tail|flow | 68.23 [68.23, 68.23] | 69.18 [69.18, 69.18] | 0.0 | 0 | - | - | - |
| fixed PCF-reach 1pc|-|WFQ-prio|FIFO|tail|none | 63.17 [63.17, 63.17] | 53.13 [53.13, 53.13] | 0.0 | 0 | - | - | - |
| fixed PCF-reach 1pc|-|WFQ-prio|FIFO|tail|flow | 65.08 [65.08, 65.08] | 66.68 [66.68, 66.68] | 0.0 | 0 | - | - | - |
| fixed PCF-reach 1pc|-|WFQ-pdb|FIFO|tail|none | 39.83 [39.83, 39.83] | 38.28 [38.28, 38.28] | 0.0 | 0 | - | - | - |
| fixed PCF-reach 1pc|-|WFQ-pdb|FIFO|tail|flow | 46.98 [46.98, 46.98] | 53.34 [53.34, 53.34] | 0.0 | 0 | - | - | - |
| threshold rule | 12.75 [12.75, 12.75] | 12.07 [12.07, 12.07] | 10.2 | 5170 | - | - | - |

Per distribution (excess, testbed four):

| policy | gaming-heavy | video-heavy | balanced | voice-video |
|---|---|---|---|---|
| PPO RL-UPF (best checkpoints, seeds) | 9.6 | 3.0 | 30.8 | 8.6 |
| PPO RL-PCF (best checkpoints, seeds) | 20.1 | 18.4 | 25.3 | 15.1 |
| DQN RL-UPF (best checkpoints, seeds) | 15.7 | 11.5 | 39.0 | 10.0 |
| DQN RL-PCF (best checkpoints, seeds) | 19.4 | 16.9 | 17.8 | 12.2 |
| best single safe (fixed) | 9.6 | 2.2 | 37.2 | 10.0 |
| fixed PCF-reach 1pc|-|SP|FIFO|tail|none | 15.8 | 18.0 | 15.1 | 13.5 |
| fixed PCF-reach 1pc|-|SP|FIFO|tail|flow | 30.5 | 52.8 | 43.5 | 45.8 |
| fixed PCF-reach 1pc|-|WFQ-gbr|FIFO|tail|none | 74.1 | 85.3 | 103.1 | 93.2 |
| fixed PCF-reach 1pc|-|WFQ-gbr|FIFO|tail|flow | 55.8 | 67.2 | 76.4 | 73.6 |
| fixed PCF-reach 1pc|-|WFQ-prio|FIFO|tail|none | 49.7 | 51.0 | 96.8 | 55.2 |
| fixed PCF-reach 1pc|-|WFQ-prio|FIFO|tail|flow | 40.3 | 61.2 | 87.1 | 71.7 |
| fixed PCF-reach 1pc|-|WFQ-pdb|FIFO|tail|none | 31.5 | 20.1 | 77.5 | 30.2 |
| fixed PCF-reach 1pc|-|WFQ-pdb|FIFO|tail|flow | 29.1 | 46.2 | 59.4 | 53.2 |
| threshold rule | 11.6 | 2.2 | 26.5 | 10.6 |

Checkpoints: the `*_best.zip` files as they stood when the evaluation started (5 Nov 14:50, the six spawn workers load the policies once): PPO RL-UPF seeds 0/1/2 at 86,016 / 425,984 / 535,552 decisions (held-out 35.9 / 29.0 / 34.5); PPO RL-PCF 86,016 / 36,864 / 110,592 (62.1 / 54.5 / 61.9); DQN RL-UPF 356,500 / 282,624 / 135,168 (42.0 / 48.7 / 36.6); DQN RL-PCF 344,064 / 349,152 / 336,864 (46.0 / 45.7 / 46.1). Per-policy, per-distribution values for the CDF figure: results/v7/export/sim_factorial_34dists.csv (748 rows = 22 policies x 34 distributions); per-intensity tables: eval7_factorial_deeprl_all.md; raw ramps: eval7_raw_deeprl_all.json. The summary step crashed on the first pass (hard-coded dm7 group absent under EVAL_ONLY) and was re-run from the raw file at 16:46 (fqi_eval7.py EVAL_FROM_RAW / EVAL_SUFFIX).
