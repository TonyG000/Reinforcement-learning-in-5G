# Drop-late ablation: RL-UPF against static deadline-aware dropping (penalty per 10-s window, lower is better)

The paper's 'fixed' baseline is already the best single drop-late configuration (bss = 1pf|OHOL|WFQ-pdb|FIFO|late|none). The RL-PCF reach is eight tail-drop configurations. Rows below add the tail-drop twin of bss, the best static tail-drop configuration (chosen on the 120 training mixes), and the best static PCF-reachable configuration. RL rows are seed means of the stored best checkpoints (the paper's). Paired differences: block bootstrap, 3 windows, 2000 resamples, pooled over the distributions of the table.

## A. Simulator, ramps of the four testbed distributions

| policy | balanced | gaming-heavy | video-heavy | voice-video | mean | DQN RL-UPF minus this, pooled [95 % CI] | PPO RL-UPF minus this [95 % CI] | distributions where DQN RL-UPF is lower |
|---|---|---|---|---|---|---|---|---|
| static drop-late (fixed, bss) | 72.0 | 55.0 | 34.7 | 35.8 | 49.4 | +4.3 [+3.0, +5.7] | -1.8 [-3.0, -0.5] | 1 of 4 |
| static tail-drop twin of bss | 111.9 | 76.8 | 52.6 | 56.0 | 74.3 | -20.7 [-24.0, -17.2] | -26.7 [-30.6, -22.9] | 4 of 4 |
| best static tail-drop | 51.4 | 60.7 | 51.9 | 39.2 | 50.8 | +2.9 [-0.1, +5.8] | -3.2 [-5.8, -0.6] | 2 of 4 |
| best static PCF-reach (tail-drop) | 49.9 | 61.2 | 50.5 | 39.2 | 50.2 | +3.4 [+0.6, +6.4] | -2.6 [-5.3, -0.0] | 3 of 4 |
| static strict-priority drop-late 1pc|-|SP|FIFO|late|none (PCF-reachable if the UPF default is drop-late) | 37.7 | 47.1 | 40.7 | 30.4 | 39.0 | +14.7 [+11.3, +18.4] | +8.6 [+5.6, +11.8] | 0 of 4 |
| threshold rule | 61.3 | 57.0 | 34.7 | 36.4 | 47.4 | +6.3 [+4.6, +8.2] | +0.2 [-0.9, +1.5] | 1 of 4 |
| DQN RL-UPF | 73.8 | 61.1 | 44.0 | 35.7 | 53.6 | +0.0 [+0.0, +0.0] | -6.0 [-7.7, -4.6] | 0 of 4 |
| DQN RL-PCF | 52.5 | 64.8 | 49.4 | 38.0 | 51.2 | +2.5 [-0.6, +5.5] | -3.6 [-6.4, -0.8] | 3 of 4 |
| PPO RL-UPF | 65.6 | 55.0 | 35.5 | 34.4 | 47.6 | +6.0 [+4.6, +7.7] | +0.0 [+0.0, +0.0] | 0 of 4 |
| PPO RL-PCF | 60.1 | 65.5 | 50.9 | 40.8 | 54.3 | -0.7 [-3.3, +2.1] | -6.7 [-9.0, -4.5] | 3 of 4 |
| DQN RL-UPF, fresh runs, best checkpoint per seed | 43.4 | 53.2 | 44.7 | 34.5 | 43.9 | +9.7 [+6.6, +13.0] | +3.7 [+0.8, +6.6] | 1 of 4 |
| DQN RL-PCF, fresh runs, best checkpoint per seed | 49.7 | 61.8 | 49.9 | 38.6 | 50.0 | +3.6 [+0.8, +6.6] | -2.4 [-5.1, +0.2] | 3 of 4 |

## B. Simulator, ramps of the 30 random distributions

| policy | mean | DQN RL-UPF minus this, pooled [95 % CI] | PPO RL-UPF minus this [95 % CI] | distributions where DQN RL-UPF is lower |
|---|---|---|---|---|
| static drop-late (fixed, bss) | 40.6 | +4.4 [+3.8, +4.9] | -1.3 [-1.9, -0.8] | 4 of 30 |
| static tail-drop twin of bss | 64.8 | -19.8 [-21.1, -18.5] | -25.5 [-27.0, -24.1] | 30 of 30 |
| best static tail-drop | 49.5 | -4.5 [-6.0, -3.1] | -10.2 [-11.6, -8.9] | 15 of 30 |
| best static PCF-reach (tail-drop) | 49.9 | -4.9 [-6.4, -3.5] | -10.7 [-12.1, -9.3] | 16 of 30 |
| static strict-priority drop-late 1pc|-|SP|FIFO|late|none (PCF-reachable if the UPF default is drop-late) | 37.6 | +7.4 [+6.0, +8.8] | +1.7 [+0.5, +2.9] | 10 of 30 |
| threshold rule | 38.7 | +6.3 [+5.6, +7.1] | +0.6 [-0.1, +1.3] | 3 of 30 |
| DQN RL-UPF | 45.0 | +0.0 [+0.0, +0.0] | -5.7 [-6.3, -5.1] | 0 of 30 |
| DQN RL-PCF | 46.4 | -1.4 [-2.5, -0.3] | -7.1 [-8.2, -6.0] | 19 of 30 |
| PPO RL-UPF | 39.3 | +5.7 [+5.1, +6.3] | +0.0 [+0.0, +0.0] | 5 of 30 |
| PPO RL-PCF | 50.7 | -5.6 [-7.0, -4.4] | -11.4 [-12.7, -10.1] | 18 of 30 |

Fresh-run rows: checkpoints DQN RL-UPF, fresh runs, best checkpoint per seed: s0@208896;s1@196608;s2@172032; DQN RL-PCF, fresh runs, best checkpoint per seed: s0@172032;s1@172032;s2@147456

## C. Testbed (logged runs, 110 windows per arm and distribution; the static arm is the drop-late bss)

| arm | balanced | gaming-heavy | video-heavy | voice-video | mean | minus static drop-late, pooled [95 % CI] | reduction | lower on |
|---|---|---|---|---|---|---|---|---|
| static drop-late (fixed) | 74.4 | 54.9 | 35.4 | 36.8 | 50.4 | +0.0 [+0.0, +0.0] | +0 % | 0 of 4 |
| threshold rule | 61.8 | 56.1 | 35.3 | 37.1 | 47.6 | -2.8 [-4.6, -1.1] | -5 % | 2 of 4 |
| DQN RL-UPF | 38.2 | 46.2 | 41.6 | 30.7 | 39.2 | -11.2 [-15.1, -7.4] | -22 % | 3 of 4 |
| DQN RL-PCF | 51.2 | 63.1 | 59.5 | 38.0 | 52.9 | +2.6 [-1.4, +6.7] | +5 % | 1 of 4 |
| PPO RL-UPF | 74.5 | 58.2 | 35.8 | 30.3 | 49.7 | -0.7 [-2.5, +1.2] | -1 % | 1 of 4 |
| PPO RL-PCF | 50.7 | 60.5 | 51.1 | 39.9 | 50.5 | +0.2 [-3.3, +3.4] | +0 % | 1 of 4 |
