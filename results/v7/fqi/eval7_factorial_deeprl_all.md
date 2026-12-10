# Factorial view: SLA penalty per 10-s window (lower is better); reward is only the training signal

## A. Each testbed distribution, penalty against intensity

### gaming-heavy

| policy | rho 0.6 | rho 0.8 | rho 1.0 | rho 1.2 | rho 1.4 | mean |
|---|---|---|---|---|---|---|
| PPO RL-PCF seed0 best | 0.0 | 8.0 | 50.9 | 109.8 | 137.5 | 61.2 |
| PPO RL-PCF seed1 best | 0.0 | 8.0 | 51.7 | 139.5 | 157.4 | 71.3 |
| PPO RL-PCF seed2 best | 0.0 | 8.0 | 50.9 | 109.2 | 150.9 | 63.8 |
| PPO RL-UPF seed0 best | 0.0 | 0.1 | 47.9 | 104.6 | 119.7 | 54.4 |
| PPO RL-UPF seed1 best | 0.0 | 0.0 | 53.8 | 107.0 | 119.3 | 56.0 |
| PPO RL-UPF seed2 best | 0.0 | 0.1 | 49.1 | 104.3 | 119.5 | 54.6 |
| DQN RL-PCF seed0 best | 0.0 | 0.0 | 55.3 | 113.6 | 158.3 | 65.4 |
| DQN RL-PCF seed1 best | 0.0 | 0.1 | 56.3 | 126.2 | 149.3 | 66.4 |
| DQN RL-PCF seed2 best | 0.0 | 3.3 | 51.7 | 110.5 | 147.9 | 62.7 |
| DQN RL-UPF seed0 best | 0.0 | 12.2 | 55.1 | 111.5 | 120.5 | 59.9 |
| DQN RL-UPF seed1 best | 0.0 | 15.7 | 72.0 | 117.8 | 133.0 | 67.7 |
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
| PPO RL-UPF seed1 best | 0.0 | 6.7 | 39.3 | 63.4 | 70.5 | 36.0 |
| PPO RL-UPF seed2 best | 0.0 | 0.6 | 38.6 | 62.8 | 73.5 | 35.1 |
| DQN RL-PCF seed0 best | 0.0 | 5.5 | 52.5 | 90.7 | 95.6 | 48.9 |
| DQN RL-PCF seed1 best | 0.0 | 3.4 | 60.4 | 89.1 | 99.9 | 50.6 |
| DQN RL-PCF seed2 best | 0.0 | 4.1 | 49.1 | 92.1 | 98.9 | 48.8 |
| DQN RL-UPF seed0 best | 0.0 | 0.8 | 44.6 | 63.0 | 71.3 | 35.9 |
| DQN RL-UPF seed1 best | 0.0 | 30.6 | 84.1 | 112.9 | 79.0 | 61.3 |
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
| PPO RL-UPF seed1 best | 0.1 | 28.6 | 31.1 | 99.6 | 121.3 | 56.1 |
| PPO RL-UPF seed2 best | 0.0 | 28.8 | 82.1 | 113.7 | 133.1 | 71.5 |
| DQN RL-PCF seed0 best | 0.5 | 28.5 | 48.9 | 81.7 | 101.1 | 52.1 |
| DQN RL-PCF seed1 best | 0.0 | 22.8 | 47.3 | 85.4 | 122.6 | 55.6 |
| DQN RL-PCF seed2 best | 0.0 | 17.6 | 48.9 | 81.7 | 101.1 | 49.9 |
| DQN RL-UPF seed0 best | 0.0 | 34.0 | 100.4 | 118.1 | 133.0 | 77.1 |
| DQN RL-UPF seed1 best | 0.5 | 26.4 | 92.9 | 116.0 | 120.5 | 71.2 |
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
| PPO RL-UPF seed1 best | 0.0 | 0.0 | 36.4 | 44.2 | 75.5 | 31.2 |
| PPO RL-UPF seed2 best | 0.0 | 1.5 | 40.7 | 63.5 | 75.6 | 36.3 |
| DQN RL-PCF seed0 best | 0.0 | 1.1 | 27.8 | 63.1 | 94.4 | 37.3 |
| DQN RL-PCF seed1 best | 0.0 | 0.5 | 27.8 | 63.1 | 101.6 | 38.6 |
| DQN RL-PCF seed2 best | 0.0 | 5.6 | 27.8 | 63.1 | 94.1 | 38.1 |
| DQN RL-UPF seed0 best | 0.0 | 0.6 | 49.0 | 64.0 | 75.9 | 37.9 |
| DQN RL-UPF seed1 best | 0.0 | 3.0 | 23.9 | 60.8 | 79.7 | 33.5 |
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

## B. Each intensity, across the 30 random distributions: mean penalty, and the number of distributions where the policy is the best of all

### rho 0.6

| policy | mean penalty over 30 distributions | best on (of 30) |
|---|---|---|
| PPO RL-PCF seed0 best | 2.5 | 0 |
| PPO RL-PCF seed1 best | 1.7 | 0 |
| PPO RL-PCF seed2 best | 2.5 | 0 |
| PPO RL-UPF seed0 best | 1.0 | 3 |
| PPO RL-UPF seed1 best | 1.6 | 1 |
| PPO RL-UPF seed2 best | 0.9 | 1 |
| DQN RL-PCF seed0 best | 3.2 | 1 |
| DQN RL-PCF seed1 best | 1.2 | 3 |
| DQN RL-PCF seed2 best | 2.9 | 0 |
| DQN RL-UPF seed0 best | 1.0 | 2 |
| DQN RL-UPF seed1 best | 2.6 | 0 |
| DQN RL-UPF seed2 best | 0.8 | 2 |
| best single safe (fixed) | 0.7 | 6 |
| fixed PCF-reach 1pc|-|SP|FIFO|tail|none | 2.5 | 0 |
| fixed PCF-reach 1pc|-|SP|FIFO|tail|flow | 1.4 | 1 |
| fixed PCF-reach 1pc|-|WFQ-gbr|FIFO|tail|none | 11.7 | 0 |
| fixed PCF-reach 1pc|-|WFQ-gbr|FIFO|tail|flow | 3.3 | 0 |
| fixed PCF-reach 1pc|-|WFQ-prio|FIFO|tail|none | 10.5 | 0 |
| fixed PCF-reach 1pc|-|WFQ-prio|FIFO|tail|flow | 3.4 | 0 |
| fixed PCF-reach 1pc|-|WFQ-pdb|FIFO|tail|none | 3.4 | 0 |
| fixed PCF-reach 1pc|-|WFQ-pdb|FIFO|tail|flow | 0.6 | 8 |
| threshold rule | 0.9 | 2 |

### rho 0.8

| policy | mean penalty over 30 distributions | best on (of 30) |
|---|---|---|
| PPO RL-PCF seed0 best | 15.8 | 2 |
| PPO RL-PCF seed1 best | 14.1 | 0 |
| PPO RL-PCF seed2 best | 15.8 | 0 |
| PPO RL-UPF seed0 best | 9.7 | 3 |
| PPO RL-UPF seed1 best | 14.8 | 2 |
| PPO RL-UPF seed2 best | 9.7 | 0 |
| DQN RL-PCF seed0 best | 13.6 | 0 |
| DQN RL-PCF seed1 best | 11.9 | 0 |
| DQN RL-PCF seed2 best | 14.8 | 0 |
| DQN RL-UPF seed0 best | 14.4 | 1 |
| DQN RL-UPF seed1 best | 21.2 | 1 |
| DQN RL-UPF seed2 best | 9.2 | 3 |
| best single safe (fixed) | 9.4 | 17 |
| fixed PCF-reach 1pc|-|SP|FIFO|tail|none | 15.8 | 0 |
| fixed PCF-reach 1pc|-|SP|FIFO|tail|flow | 24.0 | 1 |
| fixed PCF-reach 1pc|-|WFQ-gbr|FIFO|tail|none | 50.9 | 0 |
| fixed PCF-reach 1pc|-|WFQ-gbr|FIFO|tail|flow | 41.2 | 0 |
| fixed PCF-reach 1pc|-|WFQ-prio|FIFO|tail|none | 56.2 | 0 |
| fixed PCF-reach 1pc|-|WFQ-prio|FIFO|tail|flow | 50.9 | 0 |
| fixed PCF-reach 1pc|-|WFQ-pdb|FIFO|tail|none | 21.0 | 0 |
| fixed PCF-reach 1pc|-|WFQ-pdb|FIFO|tail|flow | 20.5 | 0 |
| threshold rule | 8.8 | 0 |

### rho 1.0

| policy | mean penalty over 30 distributions | best on (of 30) |
|---|---|---|
| PPO RL-PCF seed0 best | 53.4 | 3 |
| PPO RL-PCF seed1 best | 56.9 | 0 |
| PPO RL-PCF seed2 best | 52.7 | 0 |
| PPO RL-UPF seed0 best | 43.4 | 4 |
| PPO RL-UPF seed1 best | 40.7 | 12 |
| PPO RL-UPF seed2 best | 44.7 | 2 |
| DQN RL-PCF seed0 best | 51.7 | 0 |
| DQN RL-PCF seed1 best | 50.2 | 0 |
| DQN RL-PCF seed2 best | 51.0 | 0 |
| DQN RL-UPF seed0 best | 50.9 | 0 |
| DQN RL-UPF seed1 best | 55.7 | 0 |
| DQN RL-UPF seed2 best | 46.3 | 2 |
| best single safe (fixed) | 46.1 | 3 |
| fixed PCF-reach 1pc|-|SP|FIFO|tail|none | 53.4 | 0 |
| fixed PCF-reach 1pc|-|SP|FIFO|tail|flow | 84.1 | 0 |
| fixed PCF-reach 1pc|-|WFQ-gbr|FIFO|tail|none | 133.0 | 0 |
| fixed PCF-reach 1pc|-|WFQ-gbr|FIFO|tail|flow | 120.6 | 0 |
| fixed PCF-reach 1pc|-|WFQ-prio|FIFO|tail|none | 89.5 | 0 |
| fixed PCF-reach 1pc|-|WFQ-prio|FIFO|tail|flow | 107.0 | 0 |
| fixed PCF-reach 1pc|-|WFQ-pdb|FIFO|tail|none | 76.7 | 0 |
| fixed PCF-reach 1pc|-|WFQ-pdb|FIFO|tail|flow | 95.6 | 0 |
| threshold rule | 41.2 | 4 |

### rho 1.2

| policy | mean penalty over 30 distributions | best on (of 30) |
|---|---|---|
| PPO RL-PCF seed0 best | 78.3 | 2 |
| PPO RL-PCF seed1 best | 84.2 | 0 |
| PPO RL-PCF seed2 best | 78.6 | 0 |
| PPO RL-UPF seed0 best | 62.4 | 3 |
| PPO RL-UPF seed1 best | 56.3 | 11 |
| PPO RL-UPF seed2 best | 62.5 | 3 |
| DQN RL-PCF seed0 best | 70.9 | 0 |
| DQN RL-PCF seed1 best | 74.1 | 0 |
| DQN RL-PCF seed2 best | 71.4 | 0 |
| DQN RL-UPF seed0 best | 70.9 | 1 |
| DQN RL-UPF seed1 best | 79.4 | 0 |
| DQN RL-UPF seed2 best | 62.8 | 4 |
| best single safe (fixed) | 61.5 | 2 |
| fixed PCF-reach 1pc|-|SP|FIFO|tail|none | 78.3 | 0 |
| fixed PCF-reach 1pc|-|SP|FIFO|tail|flow | 138.7 | 0 |
| fixed PCF-reach 1pc|-|WFQ-gbr|FIFO|tail|none | 181.7 | 0 |
| fixed PCF-reach 1pc|-|WFQ-gbr|FIFO|tail|flow | 151.5 | 0 |
| fixed PCF-reach 1pc|-|WFQ-prio|FIFO|tail|none | 111.8 | 0 |
| fixed PCF-reach 1pc|-|WFQ-prio|FIFO|tail|flow | 146.6 | 0 |
| fixed PCF-reach 1pc|-|WFQ-pdb|FIFO|tail|none | 100.4 | 0 |
| fixed PCF-reach 1pc|-|WFQ-pdb|FIFO|tail|flow | 133.8 | 0 |
| threshold rule | 60.7 | 4 |

### rho 1.4

| policy | mean penalty over 30 distributions | best on (of 30) |
|---|---|---|
| PPO RL-PCF seed0 best | 99.8 | 1 |
| PPO RL-PCF seed1 best | 104.3 | 0 |
| PPO RL-PCF seed2 best | 99.5 | 0 |
| PPO RL-UPF seed0 best | 82.4 | 0 |
| PPO RL-UPF seed1 best | 74.3 | 13 |
| PPO RL-UPF seed2 best | 85.1 | 4 |
| DQN RL-PCF seed0 best | 92.6 | 0 |
| DQN RL-PCF seed1 best | 95.1 | 0 |
| DQN RL-PCF seed2 best | 91.9 | 0 |
| DQN RL-UPF seed0 best | 87.1 | 0 |
| DQN RL-UPF seed1 best | 87.8 | 1 |
| DQN RL-UPF seed2 best | 85.6 | 3 |
| best single safe (fixed) | 85.6 | 1 |
| fixed PCF-reach 1pc|-|SP|FIFO|tail|none | 99.8 | 0 |
| fixed PCF-reach 1pc|-|SP|FIFO|tail|flow | 150.4 | 0 |
| fixed PCF-reach 1pc|-|WFQ-gbr|FIFO|tail|none | 197.0 | 0 |
| fixed PCF-reach 1pc|-|WFQ-gbr|FIFO|tail|flow | 162.5 | 0 |
| fixed PCF-reach 1pc|-|WFQ-prio|FIFO|tail|none | 130.8 | 0 |
| fixed PCF-reach 1pc|-|WFQ-prio|FIFO|tail|flow | 158.7 | 0 |
| fixed PCF-reach 1pc|-|WFQ-pdb|FIFO|tail|none | 123.1 | 0 |
| fixed PCF-reach 1pc|-|WFQ-pdb|FIFO|tail|flow | 149.3 | 0 |
| threshold rule | 81.9 | 7 |

