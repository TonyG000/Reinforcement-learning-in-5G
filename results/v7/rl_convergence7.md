# Deep RL convergence (held-out stories; penalty per window, lower is better)

Fixed setup 35.8, threshold rule 31.5 on the same stories. Converged = within 2.0 points of the final level (mean of the last 5 evaluations) from that point on.

| algorithm | agent | seed | decisions trained | decisions to converge | rollouts to converge | hours of traffic | final penalty | best penalty | status |
|---|---|---|---|---|---|---|---|---|---|
| PPO | PCF | 0 | 122880 | 73728 | 1536.0 | 204.8 | 62.2 | 62.1 | converged |
| PPO | PCF | 1 | 122880 | 73728 | 1536.0 | 204.8 | 62.0 | 54.5 | converged |
| PPO | PCF | 2 | 110592 | 4096 | 85.3 | 11.4 | 62.0 | 61.9 | converged |
| PPO | UPF | 0 | 186368 | 135168 | 2816.0 | 375.5 | 46.7 | 35.9 | converged |
| PPO | UPF | 1 | 352256 | - | - | - | 40.6 | 33.2 | running |
| PPO | UPF | 2 | 266752 | 202752 | 4224.0 | 563.2 | 40.3 | 37.2 | running |
| DQN | PCF | 0 | 172032 | 147456 | 3072.0 | 409.6 | 52.9 | 47.2 | running |
| DQN | PCF | 1 | 159744 | 86016 | 1792.0 | 238.9 | 50.5 | 48.4 | running |
| DQN | PCF | 2 | 159744 | - | - | - | 52.3 | 48.5 | running |
| DQN | UPF | 0 | 221200 | - | - | - | 70.9 | 46.5 | running |
| DQN | UPF | 1 | 172032 | - | - | - | 62.4 | 51.3 | running |
| DQN | UPF | 2 | 184320 | - | - | - | 58.9 | 36.6 | running |

PPO RL-UPF: decisions to converge 168960 (seeds: 135168, 202752) = 3520 rollouts = 469 h of traffic

PPO RL-PCF: decisions to converge 50517 (seeds: 73728, 73728, 4096) = 1052 rollouts = 140 h of traffic

DQN RL-PCF: decisions to converge 116736 (seeds: 147456, 86016) = 2432 rollouts = 324 h of traffic
