# Factorial view: SLA penalty per 10-s window (lower is better); reward is only the training signal

## A. Each testbed distribution, penalty against intensity

### gaming-heavy

| policy | rho 0.6 | rho 0.8 | rho 1.0 | rho 1.2 | rho 1.4 | mean |
|---|---|---|---|---|---|---|
| PPO RL-PCF seed0 best | 0.0 | 8.0 | 50.9 | 109.8 | 137.5 | 61.2 |
| PPO RL-PCF seed1 best | 0.0 | 8.0 | 51.7 | 139.5 | 157.4 | 71.3 |
| PPO RL-PCF seed2 best | 0.0 | 8.0 | 50.9 | 109.2 | 150.9 | 63.8 |
| PPO RL-UPF seed0 best | 0.0 | 0.1 | 47.9 | 104.6 | 119.7 | 54.4 |
| PPO RL-UPF seed1 best | 0.0 | 7.3 | 43.6 | 89.7 | 115.1 | 51.1 |
| PPO RL-UPF seed2 best | 0.0 | 0.1 | 49.1 | 104.3 | 119.5 | 54.6 |
| DQN RL-PCF seed0 best | 0.0 | 4.4 | 63.2 | 120.2 | 163.1 | 70.2 |
| DQN RL-PCF seed1 best | 0.0 | 7.4 | 54.2 | 113.5 | 145.6 | 64.2 |
| DQN RL-PCF seed2 best | 0.0 | 3.4 | 55.6 | 114.9 | 142.3 | 63.2 |
| DQN RL-UPF seed0 best | 0.0 | 7.3 | 32.5 | 79.9 | 115.9 | 47.1 |
| DQN RL-UPF seed1 best | 0.0 | 13.0 | 82.4 | 108.1 | 124.6 | 65.6 |
| DQN RL-UPF seed2 best | 0.0 | 0.0 | 53.8 | 105.4 | 119.1 | 55.7 |
| best single safe (fixed) | 0.0 | 0.0 | 53.9 | 101.8 | 119.2 | 55.0 |
| fixed PCF-reach 1pc|-|SP|FIFO|tail|none | 0.0 | 8.0 | 50.9 | 109.8 | 137.5 | 61.2 |
| fixed PCF-reach 1pc|-|SP|FIFO|tail|flow | 0.0 | 16.4 | 68.0 | 138.4 | 156.9 | 75.9 |
| fixed PCF-reach 1pc|-|WFQ-gbr|FIFO|tail|none | 0.0 | 9.0 | 165.6 | 210.8 | 212.3 | 119.5 |
| fixed PCF-reach 1pc|-|WFQ-gbr|FIFO|tail|flow | 0.0 | 16.7 | 148.4 | 167.6 | 173.1 | 101.2 |
| fixed PCF-reach 1pc|-|WFQ-prio|FIFO|tail|none | 0.0 | 43.9 | 76.8 | 170.5 | 184.2 | 95.1 |
| fixed PCF-reach 1pc|-|WFQ-prio|FIFO|tail|flow | 0.0 | 43.6 | 91.2 | 140.6 | 153.2 | 85.7 |
| fixed PCF-reach 1pc|-|WFQ-pdb|FIFO|tail|none | 0.0 | 0.0 | 84.8 | 141.9 | 158.0 | 76.9 |
| fixed PCF-reach 1pc|-|WFQ-pdb|FIFO|tail|flow | 0.0 | 8.5 | 96.1 | 130.3 | 137.7 | 74.5 |
| threshold rule | 0.0 | 0.0 | 55.6 | 110.4 | 119.2 | 57.0 |

### video-heavy

| policy | rho 0.6 | rho 0.8 | rho 1.0 | rho 1.2 | rho 1.4 | mean |
|---|---|---|---|---|---|---|
| PPO RL-PCF seed0 best | 0.2 | 14.5 | 49.1 | 92.3 | 96.5 | 50.5 |
| PPO RL-PCF seed1 best | 0.2 | 14.5 | 51.0 | 89.4 | 102.6 | 51.6 |
| PPO RL-PCF seed2 best | 0.2 | 14.5 | 49.1 | 92.3 | 96.5 | 50.5 |
| PPO RL-UPF seed0 best | 0.0 | 0.7 | 42.6 | 62.8 | 70.5 | 35.3 |
| PPO RL-UPF seed1 best | 0.2 | 13.1 | 34.4 | 64.9 | 70.6 | 36.6 |
| PPO RL-UPF seed2 best | 0.0 | 0.6 | 38.6 | 62.8 | 73.5 | 35.1 |
| DQN RL-PCF seed0 best | 0.0 | 5.2 | 68.1 | 89.4 | 100.8 | 52.7 |
| DQN RL-PCF seed1 best | 0.0 | 12.3 | 64.4 | 94.5 | 115.2 | 57.3 |
| DQN RL-PCF seed2 best | 0.0 | 23.7 | 59.8 | 90.6 | 114.4 | 57.7 |
| DQN RL-UPF seed0 best | 0.2 | 13.9 | 32.7 | 72.4 | 84.5 | 40.8 |
| DQN RL-UPF seed1 best | 0.0 | 10.8 | 54.6 | 74.7 | 83.1 | 44.6 |
| DQN RL-UPF seed2 best | 0.0 | 0.1 | 39.3 | 63.4 | 70.5 | 34.7 |
| best single safe (fixed) | 0.0 | 0.1 | 39.3 | 63.4 | 70.5 | 34.7 |
| fixed PCF-reach 1pc|-|SP|FIFO|tail|none | 0.2 | 14.5 | 49.1 | 92.3 | 96.5 | 50.5 |
| fixed PCF-reach 1pc|-|SP|FIFO|tail|flow | 0.2 | 33.7 | 84.1 | 145.9 | 162.2 | 85.2 |
| fixed PCF-reach 1pc|-|WFQ-gbr|FIFO|tail|none | 0.0 | 17.9 | 149.0 | 208.2 | 213.8 | 117.8 |
| fixed PCF-reach 1pc|-|WFQ-gbr|FIFO|tail|flow | 0.0 | 25.4 | 131.8 | 165.1 | 176.1 | 99.7 |
| fixed PCF-reach 1pc|-|WFQ-prio|FIFO|tail|none | 0.0 | 40.3 | 102.7 | 118.2 | 156.4 | 83.5 |
| fixed PCF-reach 1pc|-|WFQ-prio|FIFO|tail|flow | 0.0 | 48.8 | 130.5 | 142.5 | 146.6 | 93.7 |
| fixed PCF-reach 1pc|-|WFQ-pdb|FIFO|tail|none | 0.0 | 3.7 | 69.6 | 89.1 | 100.6 | 52.6 |
| fixed PCF-reach 1pc|-|WFQ-pdb|FIFO|tail|flow | 0.0 | 21.1 | 110.8 | 126.6 | 135.1 | 78.7 |
| threshold rule | 0.0 | 0.1 | 39.4 | 63.5 | 70.6 | 34.7 |

### balanced

| policy | rho 0.6 | rho 0.8 | rho 1.0 | rho 1.2 | rho 1.4 | mean |
|---|---|---|---|---|---|---|
| PPO RL-PCF seed0 best | 0.2 | 17.7 | 48.9 | 81.7 | 101.1 | 49.9 |
| PPO RL-PCF seed1 best | 0.2 | 16.2 | 48.5 | 152.3 | 184.7 | 80.4 |
| PPO RL-PCF seed2 best | 0.2 | 17.7 | 48.9 | 81.7 | 101.1 | 49.9 |
| PPO RL-UPF seed0 best | 0.1 | 26.4 | 75.1 | 112.8 | 130.9 | 69.1 |
| PPO RL-UPF seed1 best | 0.1 | 12.6 | 39.1 | 72.8 | 126.2 | 50.2 |
| PPO RL-UPF seed2 best | 0.0 | 28.8 | 82.1 | 113.7 | 133.1 | 71.5 |
| DQN RL-PCF seed0 best | 1.0 | 34.2 | 64.3 | 106.7 | 137.6 | 68.8 |
| DQN RL-PCF seed1 best | 0.1 | 17.7 | 50.2 | 108.5 | 142.5 | 63.8 |
| DQN RL-PCF seed2 best | 0.5 | 19.5 | 48.9 | 84.2 | 112.2 | 53.1 |
| DQN RL-UPF seed0 best | 0.1 | 13.7 | 31.1 | 60.5 | 83.1 | 37.7 |
| DQN RL-UPF seed1 best | 0.6 | 43.9 | 85.7 | 125.9 | 138.5 | 78.9 |
| DQN RL-UPF seed2 best | 0.0 | 28.3 | 86.6 | 114.8 | 135.6 | 73.1 |
| best single safe (fixed) | 0.0 | 28.3 | 86.4 | 109.8 | 135.6 | 72.0 |
| fixed PCF-reach 1pc|-|SP|FIFO|tail|none | 0.2 | 17.7 | 48.9 | 81.7 | 101.1 | 49.9 |
| fixed PCF-reach 1pc|-|SP|FIFO|tail|flow | 0.1 | 29.5 | 75.8 | 137.8 | 148.2 | 78.3 |
| fixed PCF-reach 1pc|-|WFQ-gbr|FIFO|tail|none | 6.2 | 64.5 | 189.7 | 214.3 | 214.7 | 137.9 |
| fixed PCF-reach 1pc|-|WFQ-gbr|FIFO|tail|flow | 0.5 | 45.9 | 153.5 | 175.6 | 180.4 | 111.2 |
| fixed PCF-reach 1pc|-|WFQ-prio|FIFO|tail|none | 3.0 | 69.6 | 181.9 | 188.9 | 214.6 | 131.6 |
| fixed PCF-reach 1pc|-|WFQ-prio|FIFO|tail|flow | 0.0 | 48.4 | 169.1 | 181.9 | 210.2 | 121.9 |
| fixed PCF-reach 1pc|-|WFQ-pdb|FIFO|tail|none | 0.0 | 54.2 | 142.5 | 179.8 | 184.8 | 112.2 |
| fixed PCF-reach 1pc|-|WFQ-pdb|FIFO|tail|flow | 0.0 | 29.5 | 117.8 | 151.2 | 172.3 | 94.2 |
| threshold rule | 0.0 | 19.7 | 61.2 | 97.1 | 128.6 | 61.3 |

### voice-video

| policy | rho 0.6 | rho 0.8 | rho 1.0 | rho 1.2 | rho 1.4 | mean |
|---|---|---|---|---|---|---|
| PPO RL-PCF seed0 best | 0.0 | 11.1 | 27.8 | 63.1 | 94.1 | 39.2 |
| PPO RL-PCF seed1 best | 0.0 | 11.1 | 27.8 | 66.5 | 114.9 | 44.1 |
| PPO RL-PCF seed2 best | 0.0 | 11.1 | 27.8 | 63.1 | 94.1 | 39.2 |
| PPO RL-UPF seed0 best | 0.0 | 1.0 | 37.9 | 63.6 | 75.6 | 35.6 |
| PPO RL-UPF seed1 best | 0.0 | 10.0 | 21.3 | 46.6 | 75.9 | 30.8 |
| PPO RL-UPF seed2 best | 0.0 | 1.5 | 40.7 | 63.5 | 75.6 | 36.3 |
| DQN RL-PCF seed0 best | 0.0 | 5.1 | 50.0 | 69.2 | 104.0 | 45.7 |
| DQN RL-PCF seed1 best | 0.0 | 11.1 | 29.5 | 74.0 | 101.8 | 43.3 |
| DQN RL-PCF seed2 best | 0.0 | 9.5 | 34.4 | 71.2 | 109.9 | 45.0 |
| DQN RL-UPF seed0 best | 0.0 | 10.8 | 20.1 | 43.5 | 77.7 | 30.4 |
| DQN RL-UPF seed1 best | 0.0 | 3.8 | 50.8 | 70.6 | 76.5 | 40.3 |
| DQN RL-UPF seed2 best | 0.0 | 0.0 | 39.7 | 63.6 | 75.5 | 35.8 |
| best single safe (fixed) | 0.0 | 0.0 | 39.7 | 63.6 | 75.5 | 35.8 |
| fixed PCF-reach 1pc|-|SP|FIFO|tail|none | 0.0 | 11.1 | 27.8 | 63.1 | 94.1 | 39.2 |
| fixed PCF-reach 1pc|-|SP|FIFO|tail|flow | 0.0 | 11.1 | 70.3 | 128.6 | 147.8 | 71.6 |
| fixed PCF-reach 1pc|-|WFQ-gbr|FIFO|tail|none | 0.0 | 10.1 | 171.9 | 200.6 | 212.4 | 119.0 |
| fixed PCF-reach 1pc|-|WFQ-gbr|FIFO|tail|flow | 0.0 | 10.1 | 141.9 | 163.5 | 181.3 | 99.4 |
| fixed PCF-reach 1pc|-|WFQ-prio|FIFO|tail|none | 0.0 | 6.7 | 110.0 | 122.7 | 165.2 | 80.9 |
| fixed PCF-reach 1pc|-|WFQ-prio|FIFO|tail|flow | 0.0 | 6.7 | 146.8 | 157.6 | 176.3 | 97.5 |
| fixed PCF-reach 1pc|-|WFQ-pdb|FIFO|tail|none | 0.0 | 0.0 | 74.5 | 90.8 | 114.4 | 56.0 |
| fixed PCF-reach 1pc|-|WFQ-pdb|FIFO|tail|flow | 0.0 | 0.0 | 108.1 | 127.1 | 159.7 | 79.0 |
| threshold rule | 0.0 | 0.0 | 42.4 | 63.6 | 75.8 | 36.4 |

