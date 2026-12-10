# Simulator against testbed, per arm and intensity (objective `sla`)

sim = the simulator's objective of the setups the arm had installed during the segment (weighted by their share of the scored windows); testbed = the mean objective of the same windows; gap = testbed - sim (negative: the testbed is worse than the simulator promised). oracle = the simulator's best setup for the point and its value.

| distribution | rho | arm | installed setups (share) | sim | testbed | gap | simulator oracle |
|---|---|---|---|---|---|---|---|
| balanced | 0.6 | best single safe | `1pf|OHOL|WFQ-pdb|FIFO|late|none` 100 % | 0.0 | -0.0 | -0.0 | `1pc|-|WFQ-prio|FIFO|tail|none` 0.0 |
| balanced | 0.8 | best single safe | `1pf|OHOL|WFQ-pdb|FIFO|late|none` 100 % | -0.4 | -34.6 | -34.2 | `4pc.JSQP-pkt|RR|WFQ-pdb|FIFO|late|flow` -0.3 |
| balanced | 1.0 | best single safe | `1pf|OHOL|WFQ-pdb|FIFO|late|none` 100 % | -82.6 | -88.9 | -6.3 | `1pc|-|SP|FIFO|late|none` -21.9 |
| balanced | 1.2 | best single safe | `1pf|OHOL|WFQ-pdb|FIFO|late|none` 100 % | -118.7 | -111.5 | +7.2 | `1pf|OHOL|SP|FIFO|late|none` -56.9 |
| balanced | 1.4 | best single safe | `1pf|OHOL|WFQ-pdb|FIFO|late|none` 100 % | -132.9 | -136.8 | -3.9 | `1pf|RR|SP|FIFO|late|none` -94.9 |
| balanced | 0.6 | threshold rule | `1pc|-|WFQ-pdb|FIFO|late|none` 59 %, `4pc.RR-pkt|LQF|WFQ-pdb|FIFO|late|none` 41 % | 0.0 | -0.0 | -0.0 | `1pc|-|WFQ-prio|FIFO|tail|none` 0.0 |
| balanced | 0.8 | threshold rule | `1pc|-|WFQ-pdb|FIFO|late|none` 86 %, `1pf|RR|WFQ-pdb|FIFO|late|none` 14 % | -0.4 | -22.9 | -22.5 | `4pc.JSQP-pkt|RR|WFQ-pdb|FIFO|late|flow` -0.3 |
| balanced | 1.0 | threshold rule | `1pf|RR|WFQ-pdb|FIFO|late|none` 73 %, `1pc|-|WFQ-pdb|FIFO|late|none` 27 % | -64.0 | -59.7 | +4.3 | `1pc|-|SP|FIFO|late|none` -21.9 |
| balanced | 1.2 | threshold rule | `1pf|RR|WFQ-pdb|FIFO|late|none` 100 % | -117.8 | -99.3 | +18.6 | `1pf|OHOL|SP|FIFO|late|none` -56.9 |
| balanced | 1.4 | threshold rule | `1pf|RR|WFQ-pdb|FIFO|late|none` 100 % | -130.8 | -127.2 | +3.5 | `1pf|RR|SP|FIFO|late|none` -94.9 |
| balanced | 0.6 | UPF policy | `4pc.RR-flow|RR|WFQ-gbr|FIFO|tail|flow` 45 %, `4pc.JSQP-pkt|OHOL|WFQ-gbr|FIFO|late|flow` 32 %, `1pf|OHOL|WFQ-pdb|FIFO|late|none` 14 % | 0.0 | -0.1 | -0.1 | `1pc|-|WFQ-prio|FIFO|tail|none` 0.0 |
| balanced | 0.8 | UPF policy | `1pc|-|WFQ-pdb|FIFO|late|none` 45 %, `4pc.RR-pkt|OHOL|WFQ-pdb|FIFO|late|flow` 18 %, `4pc.JSQB-flow|RR|WFQ-pdb|FIFO|tail|flow` 14 % | -1.7 | -33.0 | -31.3 | `4pc.JSQP-pkt|RR|WFQ-pdb|FIFO|late|flow` -0.3 |
| balanced | 1.0 | UPF policy | `4pc.JSQP-pkt|OHOL|SP|FIFO|late|none` 36 %, `4pc.RR-flow|OHOL|SP|FIFO|tail|flow` 23 %, `4pc.RR-flow|RR|SP|FIFO|tail|none` 14 % | -38.7 | -38.9 | -0.2 | `1pc|-|SP|FIFO|late|none` -21.9 |
| balanced | 1.2 | UPF policy | `4pc.RR-pkt|LQF|SP|FIFO|late|none` 59 %, `4pc.RR-pkt|OHOL|SP|FIFO|late|none` 23 %, `4pc.JSQP-pkt|OHOL|SP|FIFO|late|none` 9 % | -59.2 | -63.4 | -4.2 | `1pf|OHOL|SP|FIFO|late|none` -56.9 |
| balanced | 1.4 | UPF policy | `1pf|OHOL|SP|FIFO|late|none` 45 %, `4pc.RR-pkt|LQF|SP|FIFO|late|none` 27 %, `4pc.RR-pkt|RR|SP|FIFO|late|none` 14 % | -95.1 | -83.5 | +11.6 | `1pf|RR|SP|FIFO|late|none` -94.9 |
| balanced | 0.6 | emulated PCF policy | `1pc|-|WFQ-gbr|FIFO|tail|flow` 55 %, `1pc|-|WFQ-pdb|FIFO|tail|none` 27 %, `1pf|OHOL|WFQ-pdb|FIFO|late|none` 18 % | 0.0 | -0.0 | -0.0 | `1pc|-|WFQ-prio|FIFO|tail|none` 0.0 |
| balanced | 0.8 | emulated PCF policy | `1pc|-|SP|FIFO|tail|flow` 55 %, `1pc|-|SP|FIFO|tail|none` 27 %, `1pc|-|WFQ-pdb|FIFO|tail|flow` 18 % | -10.5 | -25.5 | -15.0 | `4pc.JSQP-pkt|RR|WFQ-pdb|FIFO|late|flow` -0.3 |
| balanced | 1.0 | emulated PCF policy | `1pc|-|SP|FIFO|tail|none` 73 %, `1pc|-|SP|FIFO|tail|flow` 27 % | -48.8 | -48.8 | -0.1 | `1pc|-|SP|FIFO|late|none` -21.9 |
| balanced | 1.2 | emulated PCF policy | `1pc|-|SP|FIFO|tail|none` 100 % | -82.3 | -83.0 | -0.7 | `1pf|OHOL|SP|FIFO|late|none` -56.9 |
| balanced | 1.4 | emulated PCF policy | `1pc|-|SP|FIFO|tail|none` 100 % | -108.1 | -103.0 | +5.1 | `1pf|RR|SP|FIFO|late|none` -94.9 |
| balanced | 0.6 | UPF policy, in-place switching + 3-point hysteresis | `4pc.RR-flow|RR|WFQ-gbr|FIFO|tail|flow` 55 %, `4pc.JSQP-pkt|OHOL|WFQ-gbr|FIFO|late|flow` 32 %, `1pf|OHOL|WFQ-pdb|FIFO|late|none` 14 % | 0.0 | -0.0 | -0.0 | `1pc|-|WFQ-prio|FIFO|tail|none` 0.0 |
| balanced | 0.8 | UPF policy, in-place switching + 3-point hysteresis | `4pc.RR-pkt|OHOL|WFQ-pdb|FIFO|late|none` 64 %, `4pc.RR-pkt|OHOL|SP|FIFO|late|none` 23 %, `4pc.RR-flow|RR|WFQ-gbr|FIFO|tail|flow` 14 % | -5.2 | -27.8 | -22.6 | `4pc.JSQP-pkt|RR|WFQ-pdb|FIFO|late|flow` -0.3 |
| balanced | 1.0 | UPF policy, in-place switching + 3-point hysteresis | `4pc.JSQP-pkt|OHOL|SP|FIFO|late|none` 50 %, `4pc.RR-pkt|OHOL|SP|FIFO|late|none` 36 %, `4pc.JSQP-pkt|OHOL|SP|FIFO|tail|none` 14 % | -24.0 | -35.9 | -11.8 | `1pc|-|SP|FIFO|late|none` -21.9 |
| balanced | 1.2 | UPF policy, in-place switching + 3-point hysteresis | `4pc.JSQP-pkt|OHOL|SP|FIFO|late|none` 68 %, `4pc.RR-flow|RR|SP|FIFO|tail|none` 32 % | -64.9 | -67.0 | -2.2 | `1pf|OHOL|SP|FIFO|late|none` -56.9 |
| balanced | 1.4 | UPF policy, in-place switching + 3-point hysteresis | `4pc.RR-pkt|LQF|SP|FIFO|late|none` 73 %, `1pf|RR|SP|FIFO|late|none` 23 %, `4pc.RR-flow|RR|SP|FIFO|tail|none` 5 % | -95.7 | -86.9 | +8.9 | `1pf|RR|SP|FIFO|late|none` -94.9 |
| balanced | 0.6 | emulated PCF policy at 10 s, confirm 2 | `1pc|-|WFQ-gbr|FIFO|tail|flow` 32 %, `1pc|-|WFQ-pdb|FIFO|tail|flow` 32 %, `1pc|-|WFQ-pdb|FIFO|tail|none` 23 % | -0.0 | -0.0 | -0.0 | `1pc|-|WFQ-prio|FIFO|tail|none` 0.0 |
| balanced | 0.8 | emulated PCF policy at 10 s, confirm 2 | `1pc|-|SP|FIFO|tail|flow` 64 %, `1pc|-|SP|FIFO|tail|none` 36 % | -12.6 | -21.2 | -8.5 | `4pc.JSQP-pkt|RR|WFQ-pdb|FIFO|late|flow` -0.3 |
| balanced | 1.0 | emulated PCF policy at 10 s, confirm 2 | `1pc|-|SP|FIFO|tail|none` 64 %, `1pc|-|SP|FIFO|tail|flow` 36 % | -52.4 | -55.1 | -2.7 | `1pc|-|SP|FIFO|late|none` -21.9 |
| balanced | 1.2 | emulated PCF policy at 10 s, confirm 2 | `1pc|-|SP|FIFO|tail|none` 100 % | -82.3 | -83.0 | -0.7 | `1pf|OHOL|SP|FIFO|late|none` -56.9 |
| balanced | 1.4 | emulated PCF policy at 10 s, confirm 2 | `1pc|-|SP|FIFO|tail|none` 100 % | -108.1 | -101.6 | +6.5 | `1pf|RR|SP|FIFO|late|none` -94.9 |
| balanced | 0.6 | bandit RL-UPF | `4pc.RR-pkt|OHOL|WFQ-pdb|FIFO|late|flow` 73 %, `1pf|OHOL|WFQ-pdb|FIFO|late|class` 23 %, `1pf|OHOL|WFQ-pdb|FIFO|late|none` 5 % | -0.0 | -0.0 | +0.0 | `1pc|-|WFQ-prio|FIFO|tail|none` 0.0 |
| balanced | 0.8 | bandit RL-UPF | `1pf|OHOL|WFQ-pdb|FIFO|late|none` 64 %, `1pf|OHOL|SP|FIFO|late|none` 27 %, `4pc.RR-pkt|OHOL|WFQ-pdb|FIFO|late|flow` 9 % | -3.5 | -22.3 | -18.7 | `4pc.JSQP-pkt|RR|WFQ-pdb|FIFO|late|flow` -0.3 |
| balanced | 1.0 | bandit RL-UPF | `4pc.JSQP-flow|OHOL|SP|FIFO|late|none` 50 %, `1pf|OHOL|SP|FIFO|late|none` 41 %, `1pf|OHOL|WFQ-pdb|FIFO|late|none` 9 % | -27.4 | -39.7 | -12.3 | `1pc|-|SP|FIFO|late|none` -21.9 |
| balanced | 1.2 | bandit RL-UPF | `1pf|OHOL|SP|FIFO|late|none` 64 %, `4pc.JSQP-flow|OHOL|SP|FIFO|late|none` 36 % | -56.9 | -60.9 | -4.1 | `1pf|OHOL|SP|FIFO|late|none` -56.9 |
| balanced | 1.4 | bandit RL-UPF | `4pc.JSQP-pkt|OHOL|SP|FIFO|late|none` 95 %, `1pf|OHOL|SP|FIFO|late|none` 5 % | -95.1 | -83.6 | +11.6 | `1pf|RR|SP|FIFO|late|none` -94.9 |
| balanced | 0.6 | PPO RL-UPF | `4pc.JSQP-pkt|RR|WFQ-pdb|FIFO|late|flow` 77 %, `4pc.JSQP-pkt|RR|WFQ-pdb|FIFO|late|none` 18 %, `1pf|RR|WFQ-pdb|FIFO|late|flow` 5 % | 0.0 | -0.0 | -0.0 | `1pc|-|WFQ-prio|FIFO|tail|none` 0.0 |
| balanced | 0.8 | PPO RL-UPF | `4pc.JSQP-pkt|RR|WFQ-pdb|FIFO|late|flow` 68 %, `4pc.JSQP-pkt|RR|WFQ-pdb|FIFO|late|none` 32 % | -0.3 | -23.9 | -23.6 | `4pc.JSQP-pkt|RR|WFQ-pdb|FIFO|late|flow` -0.3 |
| balanced | 1.0 | PPO RL-UPF | `4pc.JSQP-pkt|RR|WFQ-pdb|FIFO|late|none` 82 %, `4pc.JSQP-pkt|RR|WFQ-pdb|FIFO|late|flow` 18 % | -86.7 | -94.9 | -8.2 | `1pc|-|SP|FIFO|late|none` -21.9 |
| balanced | 1.2 | PPO RL-UPF | `4pc.JSQP-pkt|RR|WFQ-pdb|FIFO|late|none` 100 % | -118.8 | -118.3 | +0.5 | `1pf|OHOL|SP|FIFO|late|none` -56.9 |
| balanced | 1.4 | PPO RL-UPF | `4pc.JSQP-pkt|RR|WFQ-pdb|FIFO|late|none` 91 %, `1pf|RR|WFQ-pdb|FIFO|late|none` 5 %, `4pc.RR-pkt|RR|WFQ-pdb|FIFO|late|none` 5 % | -132.9 | -135.6 | -2.7 | `1pf|RR|SP|FIFO|late|none` -94.9 |
| balanced | 0.6 | DQN RL-UPF | `4pc.JSQP-flow|OHOL|SP|FIFO|late|none` 59 %, `4pc.JSQB-flow|OHOL|WFQ-pdb|FIFO|tail|flow` 41 % | -0.0 | -0.1 | -0.1 | `1pc|-|WFQ-prio|FIFO|tail|none` 0.0 |
| balanced | 0.8 | DQN RL-UPF | `4pc.JSQP-flow|OHOL|SP|FIFO|late|none` 100 % | -11.9 | -14.2 | -2.3 | `4pc.JSQP-pkt|RR|WFQ-pdb|FIFO|late|flow` -0.3 |
| balanced | 1.0 | DQN RL-UPF | `4pc.JSQP-flow|OHOL|SP|FIFO|late|none` 100 % | -21.9 | -32.1 | -10.2 | `1pc|-|SP|FIFO|late|none` -21.9 |
| balanced | 1.2 | DQN RL-UPF | `4pc.JSQP-flow|OHOL|SP|FIFO|late|none` 100 % | -56.9 | -60.9 | -4.1 | `1pf|OHOL|SP|FIFO|late|none` -56.9 |
| balanced | 1.4 | DQN RL-UPF | `4pc.JSQP-flow|OHOL|SP|FIFO|late|none` 100 % | -95.2 | -83.6 | +11.6 | `1pf|RR|SP|FIFO|late|none` -94.9 |
| balanced | 0.6 | PPO RL-PCF | `1pc|-|SP|FIFO|tail|none` 100 % | -0.1 | -0.2 | -0.1 | `1pc|-|WFQ-prio|FIFO|tail|none` 0.0 |
| balanced | 0.8 | PPO RL-PCF | `1pc|-|SP|FIFO|tail|none` 100 % | -14.0 | -18.9 | -4.9 | `4pc.JSQP-pkt|RR|WFQ-pdb|FIFO|late|flow` -0.3 |
| balanced | 1.0 | PPO RL-PCF | `1pc|-|SP|FIFO|tail|none` 100 % | -37.9 | -49.7 | -11.8 | `1pc|-|SP|FIFO|late|none` -21.9 |
| balanced | 1.2 | PPO RL-PCF | `1pc|-|SP|FIFO|tail|none` 100 % | -82.3 | -83.0 | -0.7 | `1pf|OHOL|SP|FIFO|late|none` -56.9 |
| balanced | 1.4 | PPO RL-PCF | `1pc|-|SP|FIFO|tail|none` 100 % | -108.1 | -101.6 | +6.5 | `1pf|RR|SP|FIFO|late|none` -94.9 |
| gaming-heavy | 0.6 | best single safe | `1pf|OHOL|WFQ-pdb|FIFO|late|none` 100 % | 0.0 | 0.0 | +0.0 | `1pc|-|SP|FIFO|tail|none` 0.0 |
| gaming-heavy | 0.8 | best single safe | `1pf|OHOL|WFQ-pdb|FIFO|late|none` 100 % | -0.0 | -0.0 | -0.0 | `1pc|-|WFQ-pdb|FIFO|tail|none` -0.0 |
| gaming-heavy | 1.0 | best single safe | `1pf|OHOL|WFQ-pdb|FIFO|late|none` 100 % | -52.1 | -52.0 | +0.1 | `1pf|RR|SP|FIFO|late|none` -21.9 |
| gaming-heavy | 1.2 | best single safe | `1pf|OHOL|WFQ-pdb|FIFO|late|none` 100 % | -95.3 | -103.4 | -8.1 | `1pf|RR|SP|FIFO|late|none` -86.8 |
| gaming-heavy | 1.4 | best single safe | `1pf|OHOL|WFQ-pdb|FIFO|late|none` 100 % | -118.3 | -119.1 | -0.8 | `1pc|-|WFQ-pdb|FIFO|late|none` -118.3 |
| gaming-heavy | 0.6 | threshold rule | `4pc.RR-pkt|LQF|WFQ-pdb|FIFO|late|none` 100 % | 0.0 | 0.0 | +0.0 | `1pc|-|SP|FIFO|tail|none` 0.0 |
| gaming-heavy | 0.8 | threshold rule | `1pc|-|WFQ-pdb|FIFO|late|none` 100 % | -0.0 | -0.0 | -0.0 | `1pc|-|WFQ-pdb|FIFO|tail|none` -0.0 |
| gaming-heavy | 1.0 | threshold rule | `1pc|-|WFQ-pdb|FIFO|late|none` 59 %, `1pf|RR|WFQ-pdb|FIFO|late|none` 41 % | -52.2 | -52.9 | -0.6 | `1pf|RR|SP|FIFO|late|none` -21.9 |
| gaming-heavy | 1.2 | threshold rule | `1pf|RR|WFQ-pdb|FIFO|late|none` 100 % | -110.5 | -109.6 | +0.9 | `1pf|RR|SP|FIFO|late|none` -86.8 |
| gaming-heavy | 1.4 | threshold rule | `1pf|RR|WFQ-pdb|FIFO|late|none` 100 % | -118.6 | -118.1 | +0.5 | `1pc|-|WFQ-pdb|FIFO|late|none` -118.3 |
| gaming-heavy | 0.6 | UPF policy | `4pc.RR-flow|RR|WFQ-pdb|FIFO|tail|none` 32 %, `4pc.RR-flow|RR|WFQ-gbr|FIFO|tail|none` 27 %, `4pc.RR-flow|RR|WFQ-prio|FIFO|tail|none` 23 % | 0.0 | -0.0 | -0.0 | `1pc|-|SP|FIFO|tail|none` 0.0 |
| gaming-heavy | 0.8 | UPF policy | `4pc.RR-pkt|OHOL|SP|FIFO|late|none` 55 %, `4pc.RR-flow|RR|WFQ-pdb|FIFO|tail|none` 23 %, `4pc.JSQP-flow|LQF|WFQ-prio|FIFO|tail|flow` 18 % | -10.2 | -13.1 | -3.0 | `1pc|-|WFQ-pdb|FIFO|tail|none` -0.0 |
| gaming-heavy | 1.0 | UPF policy | `4pc.RR-pkt|OHOL|SP|FIFO|late|none` 32 %, `4pc.RR-flow|RR|SP|FIFO|tail|none` 27 %, `1pf|OHOL|SP|FIFO|late|none` 23 % | -32.6 | -44.7 | -12.2 | `1pf|RR|SP|FIFO|late|none` -21.9 |
| gaming-heavy | 1.2 | UPF policy | `4pc.JSQB-flow|RR|WFQ-pdb|FIFO|late|none` 45 %, `4pc.RR-pkt|OHOL|SP|FIFO|late|none` 36 %, `1pf|OHOL|SP|FIFO|late|none` 9 % | -98.1 | -100.6 | -2.5 | `1pf|RR|SP|FIFO|late|none` -86.8 |
| gaming-heavy | 1.4 | UPF policy | `4pc.RR-pkt|OHOL|WFQ-pdb|FIFO|late|class` 27 %, `1pf|OHOL|SP|FIFO|late|none` 23 %, `1pf|OHOL|WFQ-pdb|FIFO|late|none` 23 % | -119.7 | -129.0 | -9.4 | `1pc|-|WFQ-pdb|FIFO|late|none` -118.3 |
| gaming-heavy | 0.6 | emulated PCF policy | `1pc|-|SP|FIFO|tail|none` 55 %, `1pc|-|WFQ-prio|FIFO|tail|flow` 27 %, `1pf|OHOL|WFQ-pdb|FIFO|late|none` 18 % | 0.0 | -0.0 | -0.0 | `1pc|-|SP|FIFO|tail|none` 0.0 |
| gaming-heavy | 0.8 | emulated PCF policy | `1pc|-|SP|FIFO|tail|none` 55 %, `1pc|-|WFQ-pdb|FIFO|tail|none` 27 %, `1pc|-|WFQ-prio|FIFO|tail|flow` 18 % | -10.2 | -12.8 | -2.6 | `1pc|-|WFQ-pdb|FIFO|tail|none` -0.0 |
| gaming-heavy | 1.0 | emulated PCF policy | `1pc|-|SP|FIFO|tail|none` 55 %, `1pc|-|SP|FIFO|tail|flow` 27 %, `1pc|-|WFQ-pdb|FIFO|tail|none` 18 % | -54.6 | -61.1 | -6.5 | `1pf|RR|SP|FIFO|late|none` -21.9 |
| gaming-heavy | 1.2 | emulated PCF policy | `1pc|-|SP|FIFO|tail|none` 100 % | -121.5 | -108.9 | +12.6 | `1pf|RR|SP|FIFO|late|none` -86.8 |
| gaming-heavy | 1.4 | emulated PCF policy | `1pc|-|SP|FIFO|tail|none` 55 %, `1pc|-|WFQ-pdb|FIFO|tail|none` 45 % | -148.2 | -145.0 | +3.2 | `1pc|-|WFQ-pdb|FIFO|late|none` -118.3 |
| gaming-heavy | 0.6 | UPF policy, in-place switching + 3-point hysteresis | `1pf|OHOL|WFQ-pdb|FIFO|late|none` 100 % | 0.0 | 0.0 | +0.0 | `1pc|-|SP|FIFO|tail|none` 0.0 |
| gaming-heavy | 0.8 | UPF policy, in-place switching + 3-point hysteresis | `1pf|OHOL|WFQ-pdb|FIFO|late|none` 59 %, `4pc.RR-pkt|OHOL|SP|FIFO|late|none` 41 % | -0.2 | -3.8 | -3.6 | `1pc|-|WFQ-pdb|FIFO|tail|none` -0.0 |
| gaming-heavy | 1.0 | UPF policy, in-place switching + 3-point hysteresis | `4pc.RR-pkt|OHOL|SP|FIFO|late|none` 100 % | -21.9 | -30.7 | -8.8 | `1pf|RR|SP|FIFO|late|none` -21.9 |
| gaming-heavy | 1.2 | UPF policy, in-place switching + 3-point hysteresis | `4pc.RR-pkt|OHOL|SP|FIFO|late|none` 45 %, `4pc.JSQB-flow|RR|WFQ-pdb|FIFO|late|none` 45 %, `4pc.JSQB-flow|OHOL|WFQ-prio|FIFO|late|none` 9 % | -98.1 | -109.8 | -11.7 | `1pf|RR|SP|FIFO|late|none` -86.8 |
| gaming-heavy | 1.4 | UPF policy, in-place switching + 3-point hysteresis | `4pc.RR-pkt|LQF|WFQ-pdb|FIFO|late|none` 36 %, `1pf|OHOL|SP|FIFO|late|none` 36 %, `1pf|OHOL|WFQ-pdb|FIFO|late|none` 23 % | -119.4 | -133.2 | -13.8 | `1pc|-|WFQ-pdb|FIFO|late|none` -118.3 |
| gaming-heavy | 0.6 | bandit RL-UPF | `1pf|OHOL|WFQ-pdb|FIFO|late|class` 41 %, `1pf|OHOL|WFQ-pdb|FIFO|late|flow` 32 %, `1pf|OHOL|WFQ-pdb|FIFO|late|none` 27 % | 0.0 | -0.0 | -0.0 | `1pc|-|SP|FIFO|tail|none` 0.0 |
| gaming-heavy | 0.8 | bandit RL-UPF | `1pf|OHOL|WFQ-pdb|FIFO|late|none` 86 %, `4pc.RR-pkt|OHOL|WFQ-pdb|FIFO|late|flow` 9 %, `1pf|OHOL|WFQ-pdb|FIFO|late|class` 5 % | -0.0 | -4.6 | -4.6 | `1pc|-|WFQ-pdb|FIFO|tail|none` -0.0 |
| gaming-heavy | 1.0 | bandit RL-UPF | `4pc.JSQP-flow|OHOL|SP|FIFO|late|none` 77 %, `1pf|OHOL|SP|FIFO|late|none` 14 %, `1pf|OHOL|WFQ-pdb|FIFO|late|none` 9 % | -24.7 | -32.8 | -8.1 | `1pf|RR|SP|FIFO|late|none` -21.9 |
| gaming-heavy | 1.2 | bandit RL-UPF | `4pc.JSQP-flow|OHOL|WFQ-pdb|FIFO|late|none` 82 %, `4pc.JSQP-flow|OHOL|SP|FIFO|late|none` 18 % | -93.8 | -101.2 | -7.4 | `1pf|RR|SP|FIFO|late|none` -86.8 |
| gaming-heavy | 1.4 | bandit RL-UPF | `4pc.JSQP-flow|OHOL|WFQ-pdb|FIFO|late|none` 68 %, `4pc.JSQB-flow|LQF|SP|FIFO|late|none` 18 %, `4pc.JSQP-flow|OHOL|WFQ-prio|FIFO|late|none` 14 % | -120.2 | -119.5 | +0.7 | `1pc|-|WFQ-pdb|FIFO|late|none` -118.3 |
| gaming-heavy | 0.6 | PPO RL-UPF | `1pc|-|WFQ-prio|FIFO|tail|flow` 32 %, `1pc|-|WFQ-gbr|FIFO|tail|flow` 14 %, `1pc|-|WFQ-gbr|FIFO|late|flow` 9 % | -0.0 | -0.0 | -0.0 | `1pc|-|SP|FIFO|tail|none` 0.0 |
| gaming-heavy | 0.8 | PPO RL-UPF | `4pc.JSQP-pkt|RR|WFQ-pdb|FIFO|late|none` 68 %, `4pc.JSQB-flow|RR|SP|FIFO|tail|class` 5 %, `4pc.JSQB-flow|OHOL|SP|FIFO|late|none` 5 % | -1.5 | -14.2 | -12.7 | `1pc|-|WFQ-pdb|FIFO|tail|none` -0.0 |
| gaming-heavy | 1.0 | PPO RL-UPF | `4pc.JSQP-pkt|RR|WFQ-pdb|FIFO|late|none` 100 % | -52.2 | -51.9 | +0.2 | `1pf|RR|SP|FIFO|late|none` -21.9 |
| gaming-heavy | 1.2 | PPO RL-UPF | `4pc.JSQP-pkt|RR|WFQ-pdb|FIFO|late|none` 91 %, `4pc.JSQP-pkt|RR|WFQ-pdb|FIFO|late|flow` 9 % | -96.9 | -106.0 | -9.1 | `1pf|RR|SP|FIFO|late|none` -86.8 |
| gaming-heavy | 1.4 | PPO RL-UPF | `4pc.JSQP-pkt|RR|WFQ-pdb|FIFO|late|none` 100 % | -118.4 | -118.8 | -0.4 | `1pc|-|WFQ-pdb|FIFO|late|none` -118.3 |
| gaming-heavy | 0.6 | DQN RL-UPF | `4pc.JSQP-flow|OHOL|SP|FIFO|late|none` 100 % | 0.0 | -0.0 | -0.0 | `1pc|-|SP|FIFO|tail|none` 0.0 |
| gaming-heavy | 0.8 | DQN RL-UPF | `4pc.JSQP-flow|OHOL|SP|FIFO|late|none` 100 % | -0.4 | -7.9 | -7.5 | `1pc|-|WFQ-pdb|FIFO|tail|none` -0.0 |
| gaming-heavy | 1.0 | DQN RL-UPF | `4pc.JSQP-flow|OHOL|SP|FIFO|late|none` 100 % | -21.9 | -30.7 | -8.8 | `1pf|RR|SP|FIFO|late|none` -21.9 |
| gaming-heavy | 1.2 | DQN RL-UPF | `4pc.JSQP-flow|OHOL|SP|FIFO|late|none` 100 % | -87.2 | -77.8 | +9.4 | `1pf|RR|SP|FIFO|late|none` -86.8 |
| gaming-heavy | 1.4 | DQN RL-UPF | `4pc.JSQP-flow|OHOL|SP|FIFO|late|none` 100 % | -120.5 | -114.3 | +6.2 | `1pc|-|WFQ-pdb|FIFO|late|none` -118.3 |
| gaming-heavy | 0.6 | PPO RL-PCF | `1pc|-|SP|FIFO|tail|none` 100 % | 0.0 | -0.0 | -0.0 | `1pc|-|SP|FIFO|tail|none` 0.0 |
| gaming-heavy | 0.8 | PPO RL-PCF | `1pc|-|SP|FIFO|tail|none` 100 % | -0.5 | -8.6 | -8.1 | `1pc|-|WFQ-pdb|FIFO|tail|none` -0.0 |
| gaming-heavy | 1.0 | PPO RL-PCF | `1pc|-|SP|FIFO|tail|none` 100 % | -41.8 | -48.3 | -6.5 | `1pf|RR|SP|FIFO|late|none` -21.9 |
| gaming-heavy | 1.2 | PPO RL-PCF | `1pc|-|SP|FIFO|tail|none` 100 % | -121.5 | -108.9 | +12.6 | `1pf|RR|SP|FIFO|late|none` -86.8 |
| gaming-heavy | 1.4 | PPO RL-PCF | `1pc|-|SP|FIFO|tail|none` 100 % | -138.6 | -136.9 | +1.7 | `1pc|-|WFQ-pdb|FIFO|late|none` -118.3 |
| video-heavy | 0.6 | best single safe | `1pf|OHOL|WFQ-pdb|FIFO|late|none` 100 % | 0.0 | -0.0 | -0.0 | `1pc|-|WFQ-pdb|FIFO|tail|none` 0.0 |
| video-heavy | 0.8 | best single safe | `1pf|OHOL|WFQ-pdb|FIFO|late|none` 100 % | -0.1 | -0.1 | -0.1 | `1pc|-|WFQ-pdb|FIFO|late|none` -0.1 |
| video-heavy | 1.0 | best single safe | `1pf|OHOL|WFQ-pdb|FIFO|late|none` 100 % | -38.9 | -42.7 | -3.8 | `1pf|RR|SP|FIFO|late|none` -30.5 |
| video-heavy | 1.2 | best single safe | `1pf|OHOL|WFQ-pdb|FIFO|late|none` 100 % | -62.8 | -63.5 | -0.8 | `1pc|-|WFQ-pdb|FIFO|late|none` -62.8 |
| video-heavy | 1.4 | best single safe | `1pf|OHOL|WFQ-pdb|FIFO|late|none` 100 % | -69.1 | -70.6 | -1.5 | `1pc|-|WFQ-pdb|FIFO|late|none` -69.1 |
| video-heavy | 0.6 | threshold rule | `4pc.RR-pkt|LQF|WFQ-pdb|FIFO|late|none` 100 % | 0.0 | -0.0 | -0.0 | `1pc|-|WFQ-pdb|FIFO|tail|none` 0.0 |
| video-heavy | 0.8 | threshold rule | `1pc|-|WFQ-pdb|FIFO|late|none` 100 % | -0.1 | -0.1 | -0.1 | `1pc|-|WFQ-pdb|FIFO|late|none` -0.1 |
| video-heavy | 1.0 | threshold rule | `1pc|-|WFQ-pdb|FIFO|late|none` 64 %, `1pf|RR|WFQ-pdb|FIFO|late|none` 36 % | -39.0 | -42.7 | -3.6 | `1pf|RR|SP|FIFO|late|none` -30.5 |
| video-heavy | 1.2 | threshold rule | `1pf|RR|WFQ-pdb|FIFO|late|none` 100 % | -62.9 | -63.4 | -0.5 | `1pc|-|WFQ-pdb|FIFO|late|none` -62.8 |
| video-heavy | 1.4 | threshold rule | `1pf|RR|WFQ-pdb|FIFO|late|none` 100 % | -69.3 | -70.4 | -1.1 | `1pc|-|WFQ-pdb|FIFO|late|none` -69.1 |
| video-heavy | 0.6 | UPF policy | `4pc.RR-pkt|LQF|SP|FIFO|late|flow` 50 %, `4pc.RR-pkt|LQF|SP|FIFO|late|none` 41 %, `1pf|OHOL|WFQ-pdb|FIFO|late|none` 9 % | -0.1 | -0.3 | -0.2 | `1pc|-|WFQ-pdb|FIFO|tail|none` 0.0 |
| video-heavy | 0.8 | UPF policy | `4pc.RR-pkt|LQF|WFQ-pdb|FIFO|late|none` 50 %, `4pc.RR-pkt|LQF|WFQ-pdb|FIFO|late|flow` 23 %, `4pc.RR-pkt|OHOL|WFQ-pdb|FIFO|late|flow` 18 % | -1.2 | -6.1 | -4.9 | `1pc|-|WFQ-pdb|FIFO|late|none` -0.1 |
| video-heavy | 1.0 | UPF policy | `4pc.RR-pkt|LQF|WFQ-pdb|FIFO|late|none` 36 %, `4pc.RR-flow|RR|SP|FIFO|tail|none` 23 %, `4pc.RR-flow|OHOL|SP|FIFO|late|flow` 18 % | -40.7 | -44.4 | -3.7 | `1pf|RR|SP|FIFO|late|none` -30.5 |
| video-heavy | 1.2 | UPF policy | `4pc.RR-pkt|OHOL|SP|FIFO|late|none` 55 %, `4pc.RR-pkt|OHOL|WFQ-pdb|FIFO|late|none` 18 %, `4pc.RR-pkt|LQF|WFQ-pdb|FIFO|late|none` 9 % | -71.0 | -72.0 | -1.0 | `1pc|-|WFQ-pdb|FIFO|late|none` -62.8 |
| video-heavy | 1.4 | UPF policy | `4pc.RR-pkt|LQF|WFQ-pdb|FIFO|late|none` 91 %, `4pc.RR-pkt|OHOL|SP|FIFO|late|none` 9 % | -70.5 | -72.0 | -1.5 | `1pc|-|WFQ-pdb|FIFO|late|none` -69.1 |
| video-heavy | 0.6 | emulated PCF policy | `1pc|-|WFQ-prio|FIFO|tail|none` 82 %, `1pf|OHOL|WFQ-pdb|FIFO|late|none` 18 % | -0.0 | -0.0 | -0.0 | `1pc|-|WFQ-pdb|FIFO|tail|none` 0.0 |
| video-heavy | 0.8 | emulated PCF policy | `1pc|-|WFQ-pdb|FIFO|tail|flow` 27 %, `1pc|-|WFQ-pdb|FIFO|tail|none` 27 %, `1pc|-|SP|FIFO|tail|none` 27 % | -13.1 | -12.0 | +1.1 | `1pc|-|WFQ-pdb|FIFO|late|none` -0.1 |
| video-heavy | 1.0 | emulated PCF policy | `1pc|-|SP|FIFO|tail|flow` 73 %, `1pc|-|SP|FIFO|tail|none` 27 % | -57.3 | -82.4 | -25.1 | `1pf|RR|SP|FIFO|late|none` -30.5 |
| video-heavy | 1.2 | emulated PCF policy | `1pc|-|SP|FIFO|tail|none` 100 % | -93.7 | -93.5 | +0.3 | `1pc|-|WFQ-pdb|FIFO|late|none` -62.8 |
| video-heavy | 1.4 | emulated PCF policy | `1pc|-|SP|FIFO|tail|none` 100 % | -95.2 | -95.2 | +0.0 | `1pc|-|WFQ-pdb|FIFO|late|none` -69.1 |
| video-heavy | 0.6 | UPF policy, in-place switching + 3-point hysteresis | `1pf|OHOL|WFQ-pdb|FIFO|late|none` 100 % | 0.0 | -0.0 | -0.0 | `1pc|-|WFQ-pdb|FIFO|tail|none` 0.0 |
| video-heavy | 0.8 | UPF policy, in-place switching + 3-point hysteresis | `1pf|OHOL|WFQ-pdb|FIFO|late|none` 100 % | -0.1 | -0.1 | -0.1 | `1pc|-|WFQ-pdb|FIFO|late|none` -0.1 |
| video-heavy | 1.0 | UPF policy, in-place switching + 3-point hysteresis | `1pf|OHOL|WFQ-pdb|FIFO|late|none` 77 %, `4pc.RR-pkt|OHOL|SP|FIFO|late|none` 14 %, `4pc.RR-pkt|OHOL|WFQ-pdb|FIFO|late|none` 9 % | -37.8 | -51.9 | -14.1 | `1pf|RR|SP|FIFO|late|none` -30.5 |
| video-heavy | 1.2 | UPF policy, in-place switching + 3-point hysteresis | `4pc.RR-pkt|LQF|WFQ-pdb|FIFO|late|none` 91 %, `4pc.RR-pkt|OHOL|SP|FIFO|late|none` 9 % | -63.9 | -75.9 | -12.0 | `1pc|-|WFQ-pdb|FIFO|late|none` -62.8 |
| video-heavy | 1.4 | UPF policy, in-place switching + 3-point hysteresis | `4pc.RR-pkt|LQF|WFQ-pdb|FIFO|late|none` 100 % | -69.2 | -70.7 | -1.5 | `1pc|-|WFQ-pdb|FIFO|late|none` -69.1 |
| video-heavy | 0.6 | bandit RL-UPF | `1pf|OHOL|WFQ-pdb|FIFO|late|class` 91 %, `4pc.JSQP-pkt|OHOL|WFQ-pdb|FIFO|late|flow` 9 % | 0.0 | -0.0 | -0.0 | `1pc|-|WFQ-pdb|FIFO|tail|none` 0.0 |
| video-heavy | 0.8 | bandit RL-UPF | `4pc.RR-pkt|OHOL|WFQ-pdb|FIFO|late|flow` 41 %, `1pf|OHOL|WFQ-pdb|FIFO|late|class` 36 %, `1pf|LQF|WFQ-gbr|FIFO|late|class` 14 % | -0.1 | -71.4 | -71.3 | `1pc|-|WFQ-pdb|FIFO|late|none` -0.1 |
| video-heavy | 1.0 | bandit RL-UPF | `4pc.JSQB-pkt|OHOL|SP|FIFO|late|none` 73 %, `4pc.JSQP-pkt|OHOL|SP|FIFO|late|none` 18 %, `1pf|OHOL|WFQ-pdb|FIFO|late|class` 9 % | -35.9 | -46.1 | -10.2 | `1pf|RR|SP|FIFO|late|none` -30.5 |
| video-heavy | 1.2 | bandit RL-UPF | `1pc|-|WFQ-pdb|FIFO|late|none` 45 %, `4pc.JSQB-pkt|LQF|WFQ-pdb|FIFO|late|none` 32 %, `4pc.JSQB-pkt|OHOL|SP|FIFO|late|none` 14 % | -64.4 | -64.8 | -0.5 | `1pc|-|WFQ-pdb|FIFO|late|none` -62.8 |
| video-heavy | 1.4 | bandit RL-UPF | `1pc|-|WFQ-pdb|FIFO|late|none` 41 %, `1pf|OHOL|WFQ-pdb|FIFO|late|none` 18 %, `4pc.JSQP-pkt|RR|WFQ-pdb|FIFO|late|none` 18 % | -69.8 | -71.3 | -1.5 | `1pc|-|WFQ-pdb|FIFO|late|none` -69.1 |
| video-heavy | 0.6 | PPO RL-UPF | `4pc.RR-pkt|RR|WFQ-pdb|FIFO|late|none` 100 % | 0.0 | -0.0 | -0.0 | `1pc|-|WFQ-pdb|FIFO|tail|none` 0.0 |
| video-heavy | 0.8 | PPO RL-UPF | `4pc.JSQP-pkt|RR|WFQ-pdb|FIFO|late|none` 59 %, `4pc.JSQP-pkt|RR|WFQ-pdb|FIFO|late|flow` 27 %, `1pc|-|WFQ-pdb|FIFO|late|none` 5 % | -0.1 | -2.5 | -2.4 | `1pc|-|WFQ-pdb|FIFO|late|none` -0.1 |
| video-heavy | 1.0 | PPO RL-UPF | `4pc.JSQP-pkt|RR|WFQ-pdb|FIFO|late|none` 100 % | -38.9 | -42.7 | -3.7 | `1pf|RR|SP|FIFO|late|none` -30.5 |
| video-heavy | 1.2 | PPO RL-UPF | `4pc.JSQP-pkt|RR|WFQ-pdb|FIFO|late|none` 100 % | -62.8 | -63.4 | -0.6 | `1pc|-|WFQ-pdb|FIFO|late|none` -62.8 |
| video-heavy | 1.4 | PPO RL-UPF | `4pc.RR-pkt|RR|WFQ-pdb|FIFO|late|none` 55 %, `4pc.JSQP-pkt|RR|WFQ-pdb|FIFO|late|none` 36 %, `1pf|RR|WFQ-pdb|FIFO|late|none` 9 % | -69.1 | -70.4 | -1.3 | `1pc|-|WFQ-pdb|FIFO|late|none` -69.1 |
| video-heavy | 0.6 | DQN RL-UPF | `4pc.JSQP-flow|OHOL|SP|FIFO|late|none` 100 % | -0.1 | -0.3 | -0.2 | `1pc|-|WFQ-pdb|FIFO|tail|none` 0.0 |
| video-heavy | 0.8 | DQN RL-UPF | `4pc.JSQP-flow|OHOL|SP|FIFO|late|none` 100 % | -12.3 | -14.3 | -2.0 | `1pc|-|WFQ-pdb|FIFO|late|none` -0.1 |
| video-heavy | 1.0 | DQN RL-UPF | `4pc.JSQP-flow|OHOL|SP|FIFO|late|none` 100 % | -30.6 | -34.1 | -3.5 | `1pf|RR|SP|FIFO|late|none` -30.5 |
| video-heavy | 1.2 | DQN RL-UPF | `4pc.JSQP-flow|OHOL|SP|FIFO|late|none` 100 % | -74.2 | -74.9 | -0.6 | `1pc|-|WFQ-pdb|FIFO|late|none` -62.8 |
| video-heavy | 1.4 | DQN RL-UPF | `4pc.JSQP-flow|OHOL|SP|FIFO|late|none` 100 % | -83.7 | -84.6 | -0.9 | `1pc|-|WFQ-pdb|FIFO|late|none` -69.1 |
| video-heavy | 0.6 | PPO RL-PCF | `1pc|-|SP|FIFO|tail|none` 100 % | -0.1 | -0.3 | -0.2 | `1pc|-|WFQ-pdb|FIFO|tail|none` 0.0 |
| video-heavy | 0.8 | PPO RL-PCF | `1pc|-|SP|FIFO|tail|none` 100 % | -12.6 | -14.9 | -2.3 | `1pc|-|WFQ-pdb|FIFO|late|none` -0.1 |
| video-heavy | 1.0 | PPO RL-PCF | `1pc|-|SP|FIFO|tail|none` 100 % | -42.0 | -51.7 | -9.6 | `1pf|RR|SP|FIFO|late|none` -30.5 |
| video-heavy | 1.2 | PPO RL-PCF | `1pc|-|SP|FIFO|tail|none` 100 % | -93.7 | -93.3 | +0.4 | `1pc|-|WFQ-pdb|FIFO|late|none` -62.8 |
| video-heavy | 1.4 | PPO RL-PCF | `1pc|-|SP|FIFO|tail|none` 100 % | -95.2 | -95.2 | +0.0 | `1pc|-|WFQ-pdb|FIFO|late|none` -69.1 |
| voice-video | 0.6 | best single safe | `1pf|OHOL|WFQ-pdb|FIFO|late|none` 100 % | nan | 0.0 | +nan | `None` nan |
| voice-video | 0.8 | best single safe | `1pf|OHOL|WFQ-pdb|FIFO|late|none` 100 % | nan | -0.0 | +nan | `None` nan |
| voice-video | 1.0 | best single safe | `1pf|OHOL|WFQ-pdb|FIFO|late|none` 100 % | nan | -43.1 | +nan | `None` nan |
| voice-video | 1.2 | best single safe | `1pf|OHOL|WFQ-pdb|FIFO|late|none` 100 % | nan | -65.1 | +nan | `None` nan |
| voice-video | 1.4 | best single safe | `1pf|OHOL|WFQ-pdb|FIFO|late|none` 100 % | nan | -75.6 | +nan | `None` nan |
| voice-video | 0.6 | threshold rule | `4pc.RR-pkt|LQF|WFQ-pdb|FIFO|late|none` 100 % | nan | 0.0 | +nan | `None` nan |
| voice-video | 0.8 | threshold rule | `1pc|-|WFQ-pdb|FIFO|late|none` 100 % | nan | -0.0 | +nan | `None` nan |
| voice-video | 1.0 | threshold rule | `1pc|-|WFQ-pdb|FIFO|late|none` 50 %, `1pf|RR|WFQ-pdb|FIFO|late|none` 50 % | nan | -45.9 | +nan | `None` nan |
| voice-video | 1.2 | threshold rule | `1pf|RR|WFQ-pdb|FIFO|late|none` 100 % | nan | -64.9 | +nan | `None` nan |
| voice-video | 1.4 | threshold rule | `1pf|RR|WFQ-pdb|FIFO|late|none` 100 % | nan | -75.0 | +nan | `None` nan |
| voice-video | 0.6 | UPF policy | `4pc.RR-flow|LQF|WFQ-pdb|FIFO|tail|flow` 36 %, `4pc.RR-flow|OHOL|WFQ-prio|FIFO|tail|class` 27 %, `1pf|OHOL|WFQ-pdb|FIFO|late|none` 18 % | nan | -0.0 | +nan | `None` nan |
| voice-video | 0.8 | UPF policy | `4pc.RR-pkt|LQF|WFQ-pdb|FIFO|late|none` 55 %, `4pc.RR-pkt|OHOL|WFQ-pdb|FIFO|late|flow` 27 %, `4pc.RR-flow|OHOL|WFQ-prio|FIFO|tail|class` 9 % | nan | -1.1 | +nan | `None` nan |
| voice-video | 1.0 | UPF policy | `4pc.RR-pkt|OHOL|SP|FIFO|late|none` 41 %, `4pc.JSQB-flow|RR|SP|FIFO|late|none` 32 %, `4pc.RR-pkt|LQF|WFQ-pdb|FIFO|late|none` 18 % | nan | -25.5 | +nan | `None` nan |
| voice-video | 1.2 | UPF policy | `4pc.RR-pkt|OHOL|SP|FIFO|late|none` 55 %, `4pc.JSQB-flow|RR|SP|FIFO|late|none` 45 % | nan | -45.3 | +nan | `None` nan |
| voice-video | 1.4 | UPF policy | `4pc.RR-pkt|OHOL|SP|FIFO|late|none` 68 %, `4pc.RR-pkt|LQF|SP|FIFO|late|none` 32 % | nan | -77.7 | +nan | `None` nan |
| voice-video | 0.6 | emulated PCF policy | `1pc|-|WFQ-prio|FIFO|tail|none` 55 %, `1pc|-|WFQ-prio|FIFO|tail|flow` 27 %, `1pf|OHOL|WFQ-pdb|FIFO|late|none` 18 % | nan | -0.0 | +nan | `None` nan |
| voice-video | 0.8 | emulated PCF policy | `1pc|-|WFQ-pdb|FIFO|tail|flow` 55 %, `1pc|-|SP|FIFO|tail|none` 27 %, `1pc|-|WFQ-prio|FIFO|tail|flow` 18 % | nan | -3.4 | +nan | `None` nan |
| voice-video | 1.0 | emulated PCF policy | `1pc|-|SP|FIFO|tail|none` 82 %, `1pc|-|WFQ-pdb|FIFO|tail|flow` 18 % | nan | -36.5 | +nan | `None` nan |
| voice-video | 1.2 | emulated PCF policy | `1pc|-|SP|FIFO|tail|none` 100 % | nan | -66.0 | +nan | `None` nan |
| voice-video | 1.4 | emulated PCF policy | `1pc|-|SP|FIFO|tail|none` 100 % | nan | -93.9 | +nan | `None` nan |
| voice-video | 0.6 | PPO RL-UPF | `1pc|-|WFQ-gbr|FIFO|late|flow` 45 %, `1pf|RR|WFQ-gbr|FIFO|tail|flow` 41 %, `4pc.JSQP-flow|LQF|WFQ-gbr|FIFO|late|none` 5 % | nan | -0.0 | +nan | `None` nan |
| voice-video | 0.8 | PPO RL-UPF | `4pc.JSQB-flow|OHOL|SP|FIFO|late|flow` 9 %, `4pc.JSQB-flow|RR|SP|FIFO|late|none` 9 %, `4pc.JSQB-flow|OHOL|SP|FIFO|late|none` 9 % | nan | -9.0 | +nan | `None` nan |
| voice-video | 1.0 | PPO RL-UPF | `4pc.JSQB-flow|RR|SP|FIFO|late|none` 86 %, `4pc.JSQB-flow|OHOL|SP|FIFO|late|none` 14 % | nan | -20.3 | +nan | `None` nan |
| voice-video | 1.2 | PPO RL-UPF | `4pc.JSQB-flow|RR|SP|FIFO|late|none` 36 %, `4pc.RR-pkt|RR|SP|FIFO|late|none` 36 %, `4pc.JSQB-flow|OHOL|SP|FIFO|late|none` 23 % | nan | -46.4 | +nan | `None` nan |
| voice-video | 1.4 | PPO RL-UPF | `4pc.RR-pkt|RR|WFQ-pdb|FIFO|late|none` 64 %, `1pf|RR|WFQ-pdb|FIFO|late|none` 27 %, `4pc.JSQB-flow|RR|WFQ-pdb|FIFO|late|none` 5 % | nan | -75.8 | +nan | `None` nan |
| voice-video | 0.6 | DQN RL-UPF | `4pc.JSQP-flow|OHOL|SP|FIFO|late|none` 100 % | nan | -0.0 | +nan | `None` nan |
| voice-video | 0.8 | DQN RL-UPF | `4pc.JSQP-flow|OHOL|SP|FIFO|late|none` 100 % | nan | -10.7 | +nan | `None` nan |
| voice-video | 1.0 | DQN RL-UPF | `4pc.JSQP-flow|OHOL|SP|FIFO|late|none` 100 % | nan | -20.4 | +nan | `None` nan |
| voice-video | 1.2 | DQN RL-UPF | `4pc.JSQP-flow|OHOL|SP|FIFO|late|none` 100 % | nan | -44.6 | +nan | `None` nan |
| voice-video | 1.4 | DQN RL-UPF | `4pc.JSQP-flow|OHOL|SP|FIFO|late|none` 100 % | nan | -77.7 | +nan | `None` nan |
| voice-video | 0.6 | PPO RL-PCF | `1pc|-|SP|FIFO|tail|none` 100 % | nan | -0.0 | +nan | `None` nan |
| voice-video | 0.8 | PPO RL-PCF | `1pc|-|SP|FIFO|tail|none` 100 % | nan | -11.0 | +nan | `None` nan |
| voice-video | 1.0 | PPO RL-PCF | `1pc|-|SP|FIFO|tail|none` 100 % | nan | -28.6 | +nan | `None` nan |
| voice-video | 1.2 | PPO RL-PCF | `1pc|-|SP|FIFO|tail|none` 100 % | nan | -65.9 | +nan | `None` nan |
| voice-video | 1.4 | PPO RL-PCF | `1pc|-|SP|FIFO|tail|none` 100 % | nan | -93.9 | +nan | `None` nan |
