# Beta sensitivity with retraining (DQN; selection ramps of the four testbed distributions; penalty per 10-s window, lower is better)

P(beta) = sum_k V_k 1[m_k > theta_k] + beta sum_{k in K'} m_k. Learner rows: three seeds trained at beta_train, each run's checkpoint selected by the lowest mean ramp penalty at beta_score (checkpoints up to 300k decisions), seed means. Fixed = best single configuration, rule = sweep-derived threshold rule, both scored at beta_score on the same ramps. UPF minus PCF: paired block bootstrap (3 windows, 2000 resamples), pooled over the four distributions. Checkpoint decisions are listed per seed.

## Policies trained at the beta they are scored at (task 1b)

| beta trained | beta scored | fixed | rule | RL-PCF | RL-UPF | UPF minus PCF [95 % CI] | reduction | ranking (best first) | per seed RL-PCF | per seed RL-UPF | PCF checkpoints | UPF checkpoints |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 0 | 0 | 40.6 | 38.8 | 21.1 | 32.4 | +11.3 [+9.0, +13.9] | +54 % | RL-PCF > RL-UPF > rule > fixed | 20.6, 21.1, 21.6 | 29.6, 21.2, 46.5 | 208k, 172k, 245k | 294k, 159k, 294k |
| 0.2 | 0.2 | 49.4 | 47.4 | 50.0 | 43.9 | -6.1 [-7.8, -4.3] | -12 % | RL-UPF > rule > fixed > RL-PCF | 49.7, 50.0, 50.4 | 46.3, 44.7, 40.8 | 172k, 172k, 147k | 208k, 196k, 172k |
| 0.5 | 0.5 | 62.6 | 60.2 | 89.5 | 70.0 | -19.4 [-23.8, -15.1] | -22 % | rule > fixed > RL-UPF > RL-PCF | 89.9, 89.0, 89.6 | 73.4, 66.9, 69.8 | 172k, 270k, 282k | 159k, 270k, 258k |

## Policies trained at beta 0.2, re-scored at other betas (task 1a style, for contrast; checkpoint selected at the scored beta)

| beta trained | beta scored | fixed | rule | RL-PCF | RL-UPF | UPF minus PCF [95 % CI] | reduction | ranking (best first) | per seed RL-PCF | per seed RL-UPF | PCF checkpoints | UPF checkpoints |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 0.2 | 0 | 40.6 | 38.8 | 21.9 | 23.6 | +1.7 [+0.4, +3.0] | +8 % | RL-PCF > RL-UPF > rule > fixed | 21.5, 21.9, 22.2 | 25.9, 24.5, 20.4 | 233k, 159k, 147k | 208k, 196k, 172k |
| 0.2 | 0.05 | 42.8 | 40.9 | 28.9 | 28.7 | -0.3 [-1.6, +1.0] | -1 % | RL-UPF > RL-PCF > rule > fixed | 28.6, 29.0, 29.3 | 31.0, 29.5, 25.5 | 233k, 159k, 147k | 208k, 196k, 172k |
| 0.2 | 0.1 | 45.0 | 43.1 | 36.0 | 33.8 | -2.2 [-3.7, -0.8] | -6 % | RL-UPF > RL-PCF > rule > fixed | 35.6, 36.1, 36.3 | 36.1, 34.6, 30.6 | 233k, 159k, 147k | 208k, 196k, 172k |
| 0.2 | 0.2 | 49.4 | 47.4 | 50.0 | 43.9 | -6.1 [-7.8, -4.3] | -12 % | RL-UPF > rule > fixed > RL-PCF | 49.7, 50.0, 50.4 | 46.3, 44.7, 40.8 | 172k, 172k, 147k | 208k, 196k, 172k |
| 0.2 | 0.5 | 62.6 | 60.2 | 89.6 | 62.6 | -27.1 [-32.1, -22.2] | -30 % | rule > fixed > RL-UPF > RL-PCF | 90.3, 89.0, 89.7 | 62.6, 62.6, 62.6 | 258k, 110k, 270k | 12k, 61k, 49k |
| 0.2 | 1 | 84.5 | 81.6 | 151.4 | 84.5 | -66.8 [-76.2, -57.4] | -44 % | rule > fixed > RL-UPF > RL-PCF | 149.9, 151.0, 153.2 | 84.5, 84.5, 84.5 | 282k, 110k, 172k | 12k, 61k, 49k |
