# Beta sensitivity with retraining (PPO; selection ramps of the four testbed distributions; penalty per 10-s window, lower is better)

P(beta) = sum_k V_k 1[m_k > theta_k] + beta sum_{k in K'} m_k. Learner rows: three seeds trained at beta_train, each run's checkpoint selected by the lowest mean ramp penalty at beta_score (checkpoints up to 300k decisions), seed means. Fixed = best single configuration, rule = sweep-derived threshold rule, both scored at beta_score on the same ramps. UPF minus PCF: paired block bootstrap (3 windows, 2000 resamples), pooled over the four distributions. Checkpoint decisions are listed per seed.

## Policies trained at the beta they are scored at (task 1b)

| beta trained | beta scored | fixed | rule | RL-PCF | RL-UPF | UPF minus PCF [95 % CI] | reduction | ranking (best first) | per seed RL-PCF | per seed RL-UPF | PCF checkpoints | UPF checkpoints |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 0.2 | 0.2 | 49.4 | 47.4 | 50.2 | 40.5 | -9.7 [-11.2, -8.2] | -19 % | RL-UPF > rule > fixed > RL-PCF | 50.0, 50.2, 50.2 | 38.9, 42.7, 39.9 | 294k, 65k, 49k | 180k, 294k, 81k |

## Policies trained at beta 0.2, re-scored at other betas (task 1a style, for contrast; checkpoint selected at the scored beta)

| beta trained | beta scored | fixed | rule | RL-PCF | RL-UPF | UPF minus PCF [95 % CI] | reduction | ranking (best first) | per seed RL-PCF | per seed RL-UPF | PCF checkpoints | UPF checkpoints |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 0.2 | 0 | 40.6 | 38.8 | 21.7 | 22.0 | +0.3 [-0.6, +1.1] | +1 % | RL-PCF > RL-UPF > rule > fixed | 21.7, 21.7, 21.7 | 19.3, 26.9, 19.8 | 294k, 65k, 16k | 294k, 245k, 81k |
| 0.2 | 0.05 | 42.8 | 40.9 | 28.8 | 26.7 | -2.1 [-3.0, -1.2] | -7 % | RL-UPF > RL-PCF > rule > fixed | 28.8, 28.8, 28.8 | 24.3, 31.1, 24.8 | 294k, 65k, 49k | 294k, 245k, 81k |
| 0.2 | 0.1 | 45.0 | 43.1 | 35.9 | 31.4 | -4.5 [-5.6, -3.5] | -13 % | RL-UPF > RL-PCF > rule > fixed | 35.9, 36.0, 36.0 | 29.4, 35.0, 29.8 | 294k, 65k, 49k | 180k, 294k, 81k |
| 0.2 | 0.2 | 49.4 | 47.4 | 50.2 | 40.5 | -9.7 [-11.2, -8.2] | -19 % | RL-UPF > rule > fixed > RL-PCF | 50.0, 50.2, 50.2 | 38.9, 42.7, 39.9 | 294k, 65k, 49k | 180k, 294k, 81k |
| 0.2 | 0.5 | 62.6 | 60.2 | 92.8 | 65.8 | -26.9 [-31.0, -23.1] | -29 % | rule > fixed > RL-UPF > RL-PCF | 92.6, 92.8, 92.9 | 67.5, 62.2, 67.9 | 294k, 294k, 49k | 180k, 131k, 163k |
| 0.2 | 1 | 84.5 | 81.6 | 162.2 | 96.8 | -65.5 [-75.7, -55.7] | -40 % | rule > fixed > RL-UPF > RL-PCF | 163.5, 163.1, 160.1 | 96.6, 84.0, 109.7 | 294k, 294k, 196k | 81k, 131k, 196k |
