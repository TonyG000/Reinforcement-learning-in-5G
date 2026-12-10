# Sensitivity of the simulator result to beta (checkpoint-selection ramps of the four testbed distributions, re-scored; one ramp per policy and distribution)

Same penalty definition as the testbed table. Learner rows are the mean over the three seeds' current best checkpoints (the files as they stand at run time, see the checkpoint list); 'testbed' rows are the frozen checkpoints that ran on the testbed. CI = paired block bootstrap (3 windows, 2000 resamples) of the per-window seed-mean difference UPF minus PCF, pooled over the four distributions.

## DQN (seeds: UPF seed0, seed1, seed2; PCF seed0, seed1, seed2)

| beta | fixed | rule | RL-PCF | RL-UPF | UPF minus PCF | pooled 95 % CI | reduction UPF vs PCF | ranking (best first) | per seed RL-PCF | per seed RL-UPF | testbed checkpoints (PCF / UPF) |
|---|---|---|---|---|---|---|---|---|---|---|---|
| 0.0 | 40.6 | 38.8 | 24.6 | 42.9 | +18.4 | [+15.4, +21.6] | +75 % | RL-PCF > rule > fixed > RL-UPF | 23.6, 27.7, 22.4 | 42.5, 45.3, 41.0 | 26.6 |
| 0.05 | 42.8 | 40.9 | 31.2 | 45.6 | +14.4 | [+11.7, +17.4] | +46 % | RL-PCF > rule > fixed > RL-UPF | 30.4, 34.0, 29.3 | 45.0, 48.6, 43.2 | 33.1 |
| 0.1 | 45.0 | 43.1 | 37.9 | 48.3 | +10.4 | [+7.7, +13.4] | +27 % | RL-PCF > rule > fixed > RL-UPF | 37.3, 40.3, 36.1 | 47.6, 51.9, 45.4 | 39.7 |
| 0.2 | 49.4 | 47.4 | 51.2 | 53.6 | +2.5 | [-0.6, +5.5] | +5 % | rule > fixed > RL-PCF > RL-UPF | 50.9, 52.8, 49.9 | 52.7, 58.4, 49.8 | 52.8 |
| 0.5 | 62.6 | 60.2 | 91.1 | 69.7 | -21.4 | [-26.5, -16.2] | -23 % | rule > fixed > RL-UPF > RL-PCF | 91.9, 90.4, 91.1 | 68.0, 78.1, 63.0 | 92.1 |
| 1.0 | 84.5 | 81.6 | 157.7 | 96.5 | -61.2 | [-71.5, -51.0] | -39 % | rule > fixed > RL-UPF > RL-PCF | 160.3, 153.0, 159.8 | 93.6, 110.9, 85.0 | 157.5 |

## PPO (seeds: UPF seed0, seed1, seed2; PCF seed0, seed1, seed2)

| beta | fixed | rule | RL-PCF | RL-UPF | UPF minus PCF | pooled 95 % CI | reduction UPF vs PCF | ranking (best first) | per seed RL-PCF | per seed RL-UPF | testbed checkpoints (PCF / UPF) |
|---|---|---|---|---|---|---|---|---|---|---|---|
| 0.0 | 40.6 | 38.8 | 26.1 | 35.5 | +9.3 | [+7.4, +11.4] | +36 % | RL-PCF > RL-UPF > rule > fixed | 21.7, 34.3, 22.4 | 39.1, 34.0, 33.3 | 34.0 |
| 0.05 | 42.8 | 40.9 | 33.2 | 38.2 | +5.0 | [+3.4, +6.9] | +15 % | RL-PCF > RL-UPF > rule > fixed | 28.8, 41.2, 29.6 | 41.5, 36.7, 36.5 | 36.7 |
| 0.1 | 45.0 | 43.1 | 40.2 | 41.0 | +0.7 | [-0.9, +2.4] | +2 % | RL-PCF > RL-UPF > rule > fixed | 36.0, 48.1, 36.7 | 43.9, 39.4, 39.6 | 39.4 |
| 0.2 | 49.4 | 47.4 | 54.3 | 46.4 | -7.9 | [-10.0, -5.8] | -15 % | RL-UPF > rule > fixed > RL-PCF | 50.2, 61.8, 50.9 | 48.6, 44.9, 45.8 | 44.9 |
| 0.5 | 62.6 | 60.2 | 96.6 | 62.8 | -33.7 | [-38.8, -28.7] | -35 % | rule > fixed > RL-UPF > RL-PCF | 93.0, 103.2, 93.5 | 62.9, 61.1, 64.6 | 61.1 |
| 1.0 | 84.5 | 81.6 | 167.0 | 90.2 | -76.8 | [-87.6, -65.6] | -46 % | rule > fixed > RL-UPF > RL-PCF | 164.2, 172.1, 164.5 | 86.7, 88.1, 95.8 | 88.1 |

Checkpoints (frozen copies in results/rev_nov5/ckpt; decisions trained and held-out penalty from the matching json):

- dqn_pcf_seed0_best.zip: 344064 decisions, held-out 46.0
- dqn_pcf_seed1_best.zip: 349152 decisions, held-out 45.7
- dqn_pcf_seed2_best.zip: 373728 decisions, held-out 45.9
- dqn_pcf_seed2_best_testbed.zip: 282624 decisions, held-out 46.3
- dqn_upf_seed0_best.zip: 356500 decisions, held-out 42.0
- dqn_upf_seed1_best.zip: 282624 decisions, held-out 48.7
- dqn_upf_seed2_best.zip: 135168 decisions, held-out 36.6
- ppo_pcf_seed0_best.zip: 86016 decisions, held-out 62.1
- ppo_pcf_seed1_best.zip: 36864 decisions, held-out 54.5
- ppo_pcf_seed2_best.zip: 110592 decisions, held-out 61.9
- ppo_upf_seed0_best.zip: 86016 decisions, held-out 35.9
- ppo_upf_seed1_best.zip: 425984 decisions, held-out 29.0
- ppo_upf_seed1_best_testbed_1036.zip: 425984 decisions, held-out 29.0
- ppo_upf_seed2_best.zip: 561152 decisions, held-out 33.4
