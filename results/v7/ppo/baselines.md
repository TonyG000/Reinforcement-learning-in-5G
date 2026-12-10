# Reference policies on the PPO held-out stories (8 stories, 8 minutes each, flush on)

| policy | reward per step | penalty per window | switches per episode |
|---|---|---|---|
| best single safe (fixed) | 0.886 | 35.8 | 0.0 |
| threshold rule | 0.900 | 31.5 | 5.8 |
| bandit RL-UPF seed0 + two-in-a-row | 0.896 | 32.8 | 5.4 |
| bandit RL-UPF seed1 + two-in-a-row | 0.882 | 37.1 | 6.4 |
| bandit RL-UPF seed2 + two-in-a-row | 0.894 | 33.3 | 6.1 |
| bandit RL-PCF seed0 + two-in-a-row | 0.814 | 58.6 | 3.5 |
| bandit RL-PCF seed1 + two-in-a-row | 0.817 | 57.6 | 4.2 |
| bandit RL-PCF seed2 + two-in-a-row | 0.822 | 56.2 | 3.9 |
| dm7 (labelled reference) RL-UPF + two-in-a-row | 0.876 | 39.2 | 5.8 |
