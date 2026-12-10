# Route 3a: switching cost kappa x persistence p (test schedules from the pooled test mixes; reward per decision; PPO minus the best non-learned policy with paired bootstrap 95 % CI over 50 schedules)

| kappa | p | greedy | lookahead | hysteresis | PPO | best non-learned | PPO minus best non-learned [CI] | switches/h greedy / hysteresis / PPO |
|---|---|---|---|---|---|---|---|---|
| 0.0 | 0.5 | -3.04 | -3.04 | -3.02 | -2.94 | hysteresis | +0.08 [-0.01, 0.17] | 109 / 41 / 0 |
| 0.0 | 0.9 | -3.10 | -3.10 | -2.96 | -3.20 | hysteresis | -0.24 [-0.42, -0.05] | 26 / 10 / 0 |
| 0.0 | 0.98 | -3.00 | -3.00 | -2.94 | -3.21 | hysteresis | -0.27 [-0.80, 0.27] | 12 / 5 / 0 |
| 0.5 | 0.5 | -3.20 | -3.06 | -3.08 | -2.94 | lookahead | +0.12 [0.02, 0.21] | 109 / 41 / 0 |
| 0.5 | 0.9 | -3.14 | -3.05 | -2.97 | -3.20 | hysteresis | -0.22 [-0.41, -0.02] | 26 / 10 / 0 |
| 0.5 | 0.98 | -3.02 | -3.01 | -2.94 | -3.21 | hysteresis | -0.27 [-0.77, 0.31] | 12 / 5 / 0 |
| 1.0 | 0.5 | -3.35 | -3.11 | -3.14 | -2.94 | lookahead | +0.17 [0.08, 0.26] | 109 / 41 / 0 |
| 1.0 | 0.9 | -3.18 | -3.07 | -2.99 | -3.20 | hysteresis | -0.21 [-0.40, -0.01] | 26 / 10 / 0 |
| 1.0 | 0.98 | -3.04 | -3.03 | -2.95 | -3.09 | hysteresis | -0.14 [-0.53, 0.28] | 12 / 5 / 0 |
| 2.0 | 0.5 | -3.65 | -3.15 | -3.25 | -2.94 | lookahead | +0.21 [0.13, 0.29] | 109 / 41 / 0 |
| 2.0 | 0.9 | -3.25 | -3.11 | -3.02 | -3.20 | hysteresis | -0.18 [-0.36, 0.01] | 26 / 10 / 0 |
| 2.0 | 0.98 | -3.07 | -3.05 | -2.97 | -3.09 | hysteresis | -0.12 [-0.52, 0.29] | 12 / 5 / 0 |
| 5.0 | 0.5 | -4.56 | -3.54 | -3.60 | -2.94 | lookahead | +0.59 [0.51, 0.67] | 109 / 41 / 0 |
| 5.0 | 0.9 | -3.47 | -3.17 | -3.10 | -3.20 | hysteresis | -0.10 [-0.27, 0.09] | 26 / 10 / 0 |
| 5.0 | 0.98 | -3.17 | -3.10 | -3.01 | -3.09 | hysteresis | -0.08 [-0.48, 0.36] | 12 / 5 / 0 |

H-R2: cells where PPO beats the best non-learned policy by >= 0.1 per decision with CI excluding 0: ['0.5|0.5', '1.0|0.5', '2.0|0.5', '5.0|0.5'].

Reading (written after the result): the PPO policy switches 0 times per hour in every cell, that is, it collapsed to one fixed setup and its reward (-2.94 at p = 0.5, -3.09 to -3.21 elsewhere) does not depend on kappa; it beats the switching rules only where traffic changes every other decision (p = 0.5) and switching is penalised, and loses to the hysteresis rule at p = 0.9 (CI excludes 0 for kappa <= 1). A "best fixed arm" comparator was not pre-registered; the reader should take the p = 0.5 cells as "never switching beats switching" rather than as a learned sequential policy.
