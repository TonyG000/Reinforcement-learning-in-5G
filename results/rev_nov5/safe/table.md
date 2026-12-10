# Safe RL on the selection ramps (27 Nov 2026)

RL-UPF, beta 0.2, 300,000 decisions, 3 seeds. Penalty = mean SLA penalty per window over the four ramps (lower is better). Cost = share of ramp windows where gaming late-or-lost exceeds 2 % or conversational video exceeds 3 % (the constraint; the Lagrangian target was 0.10 per training window).

| variant | seed | selected checkpoint | penalty | cost | last checkpoint penalty | last cost |
|---|---|---|---|---|---|---|
| plain DQN | 0 | 208,896 | 46.3 | 0.183 | 88.5 | 0.517 |
| plain DQN | 1 | 196,608 | 44.7 | 0.150 | 79.5 | 0.613 |
| plain DQN | 2 | 172,032 | 40.8 | 0.108 | 53.5 | 0.385 |
| **plain DQN** | mean | | **43.9** | **0.147** | 73.8 | 0.505 |
| Lagrangian DQN | 0 | 245,760 | 39.1 | 0.067 | 41.4 | 0.067 |
| Lagrangian DQN | 1 | 233,472 | 39.8 | 0.075 | 43.0 | 0.073 |
| Lagrangian DQN | 2 | 221,184 | 39.0 | 0.075 | 40.9 | 0.073 |
| **Lagrangian DQN** | mean | | **39.3** | **0.072** | 41.8 | 0.071 |
| shielded DQN | 0 | 135,168 | 43.1 | 0.121 | 45.2 | 0.123 |
| shielded DQN | 1 | 245,760 | 43.0 | 0.127 | 50.2 | 0.150 |
| shielded DQN | 2 | 159,744 | 47.6 | 0.148 | 48.2 | 0.150 |
| **shielded DQN** | mean | | **44.5** | **0.132** | 47.9 | 0.141 |

## per distribution, selected checkpoints, mean of 3 seeds

| variant | balanced penalty / cost | gaming-heavy penalty / cost | video-heavy penalty / cost | voice-video penalty / cost |
|---|---|---|---|---|
| plain DQN | 43.4 / 0.122 | 53.2 / 0.342 | 44.7 / 0.072 | 34.5 / 0.053 |
| Lagrangian DQN | 38.2 / 0.017 | 48.2 / 0.244 | 40.7 / 0.017 | 30.1 / 0.011 |
| shielded DQN | 43.7 / 0.075 | 56.8 / 0.319 | 45.4 / 0.086 | 32.3 / 0.047 |
