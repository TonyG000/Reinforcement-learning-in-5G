# Multi-SLA testbed ramp: summary (objective `sla`, eight classes)

Eight scheduler classes (5QI 65, 1, 3, 2, 4, 6, 7, 9), 20 flows, intensity 0.6 -> 0.8 -> 1.0 -> 1.2 -> 1.4 in 4-minute segments; windows of 10 s after a 20-s settle at the start of each segment. Objective `sla` = threshold SLAs with penalties (push-to-talk 100 at 1 %, voice 100 at 1 %, gaming 50 at 2 %, conversational video 30 at 3 %, buffered video 20 at 5 %, interactive gaming 10 at 5 %, TCP buffered 5 at 10 %) plus 0.2 x the equal-weight sum of late-or-lost %; score7 (the equal-weight sum alone, voice hard at 1 %) is reported beside it. Policy and rule frozen in results/v7/policy7.json (best single safe `1pf|OHOL|WFQ-pdb|FIFO|late|none`; rule {'light': '4pc.RR-pkt|LQF|WFQ-pdb|FIFO|late|none', 'near capacity': '1pc|-|WFQ-pdb|FIFO|late|none', 'overload': '1pf|RR|WFQ-pdb|FIFO|late|none'}).

## Verdict per distribution

- balanced: UPF policy minus fixed +30.60 [+21.81, +39.29] over 110 windows; minus rule +18.06 [+10.15, +25.81]; voice-violation windows UPF policy 0 vs rule 0 -> UPF policy WINS
- balanced: bandit RL-UPF minus fixed +33.08 [+25.09, +41.31] over 110 windows; minus rule +20.54 [+13.13, +27.98]; voice-violation windows bandit RL-UPF 0 vs rule 0 -> bandit RL-UPF WINS
- balanced: PPO RL-UPF minus fixed -0.17 [-4.02, +3.54] over 110 windows; minus rule -12.71 [-19.44, -6.75]; voice-violation windows PPO RL-UPF 0 vs rule 0 -> TIE (a confidence interval covers zero)
- balanced: DQN RL-UPF minus fixed +36.18 [+27.78, +44.38] over 110 windows; minus rule +23.65 [+16.59, +30.52]; voice-violation windows DQN RL-UPF 0 vs rule 0 -> DQN RL-UPF WINS
- balanced: PCF policy minus fixed +22.31 [+15.63, +28.26] over 110 windows; minus rule +9.77 [+4.02, +15.02]; voice-violation windows PCF policy 0 vs rule 0 -> PCF policy WINS
- balanced: PPO RL-PCF minus fixed +23.70 [+17.28, +29.57] over 110 windows; minus rule +11.16 [+5.46, +16.44]; voice-violation windows PPO RL-PCF 0 vs rule 0 -> PPO RL-PCF WINS
- balanced: DQN RL-PCF minus fixed +23.20 [+17.24, +28.80] over 110 windows; minus rule +10.66 [+4.73, +16.02]; voice-violation windows DQN RL-PCF 0 vs rule 0 -> DQN RL-PCF WINS
- gaming-heavy: UPF policy minus fixed -2.61 [-8.91, +3.19] over 110 windows; minus rule -1.40 [-8.00, +5.00]; voice-violation windows UPF policy 3 vs rule 0 -> TIE (a confidence interval covers zero)
- gaming-heavy: bandit RL-UPF minus fixed +3.28 [-0.18, +7.24] over 110 windows; minus rule +4.48 [+0.83, +8.76]; voice-violation windows bandit RL-UPF 1 vs rule 0 -> TIE (a confidence interval covers zero)
- gaming-heavy: PPO RL-UPF minus fixed -3.30 [-7.81, -0.19] over 110 windows; minus rule -2.10 [-6.56, +1.24]; voice-violation windows PPO RL-UPF 3 vs rule 0 -> TIE (a confidence interval covers zero)
- gaming-heavy: DQN RL-UPF minus fixed +8.74 [+3.60, +14.87] over 110 windows; minus rule +9.94 [+4.52, +16.66]; voice-violation windows DQN RL-UPF 0 vs rule 0 -> DQN RL-UPF WINS
- gaming-heavy: PCF policy minus fixed -10.66 [-15.40, -5.20] over 110 windows; minus rule -9.45 [-14.29, -4.01]; voice-violation windows PCF policy 0 vs rule 0 -> PCF policy does NOT win
- gaming-heavy: PPO RL-PCF minus fixed -5.66 [-10.07, -0.62] over 110 windows; minus rule -4.45 [-9.04, +0.56]; voice-violation windows PPO RL-PCF 0 vs rule 0 -> TIE (a confidence interval covers zero)
- gaming-heavy: DQN RL-PCF minus fixed -8.18 [-13.70, -2.14] over 110 windows; minus rule -6.97 [-12.70, -0.65]; voice-violation windows DQN RL-PCF 0 vs rule 0 -> DQN RL-PCF does NOT win
- video-heavy: UPF policy minus fixed -3.58 [-6.51, -1.25] over 110 windows; minus rule -3.66 [-6.59, -1.33]; voice-violation windows UPF policy 0 vs rule 0 -> UPF policy does NOT win
- video-heavy: bandit RL-UPF minus fixed -15.33 [-30.68, -3.17] over 110 windows; minus rule -15.41 [-30.74, -3.28]; voice-violation windows bandit RL-UPF 13 vs rule 0 -> bandit RL-UPF does NOT win
- video-heavy: PPO RL-UPF minus fixed -0.39 [-1.34, +0.10] over 110 windows; minus rule -0.47 [-1.41, +0.01]; voice-violation windows PPO RL-UPF 0 vs rule 0 -> TIE (a confidence interval covers zero)
- video-heavy: DQN RL-UPF minus fixed -6.24 [-9.10, -3.00] over 110 windows; minus rule -6.32 [-9.19, -3.06]; voice-violation windows DQN RL-UPF 0 vs rule 0 -> DQN RL-UPF does NOT win
- video-heavy: PCF policy minus fixed -21.22 [-26.69, -16.24] over 110 windows; minus rule -21.29 [-26.78, -16.29]; voice-violation windows PCF policy 0 vs rule 0 -> PCF policy does NOT win
- video-heavy: PPO RL-PCF minus fixed -15.67 [-19.25, -11.98] over 110 windows; minus rule -15.75 [-19.35, -12.03]; voice-violation windows PPO RL-PCF 0 vs rule 0 -> PPO RL-PCF does NOT win
- video-heavy: DQN RL-PCF minus fixed -24.13 [-30.70, -17.16] over 110 windows; minus rule -24.21 [-30.81, -17.22]; voice-violation windows DQN RL-PCF 0 vs rule 0 -> DQN RL-PCF does NOT win
- voice-video: UPF policy minus fixed +6.83 [+3.47, +11.12] over 110 windows; minus rule +7.20 [+3.59, +11.74]; voice-violation windows UPF policy 0 vs rule 0 -> UPF policy WINS
- voice-video: PPO RL-UPF minus fixed +6.48 [+2.42, +11.24] over 110 windows; minus rule +6.85 [+2.53, +11.82]; voice-violation windows PPO RL-UPF 0 vs rule 0 -> PPO RL-UPF WINS
- voice-video: DQN RL-UPF minus fixed +6.07 [+1.77, +10.92] over 110 windows; minus rule +6.44 [+2.02, +11.47]; voice-violation windows DQN RL-UPF 0 vs rule 0 -> DQN RL-UPF WINS
- voice-video: PCF policy minus fixed -3.17 [-6.99, +1.00] over 110 windows; minus rule -2.80 [-6.91, +1.65]; voice-violation windows PCF policy 0 vs rule 0 -> TIE (a confidence interval covers zero)
- voice-video: PPO RL-PCF minus fixed -3.11 [-7.08, +1.47] over 110 windows; minus rule -2.74 [-6.90, +2.06]; voice-violation windows PPO RL-PCF 0 vs rule 0 -> TIE (a confidence interval covers zero)
- voice-video: DQN RL-PCF minus fixed -1.21 [-5.06, +3.10] over 110 windows; minus rule -0.84 [-4.96, +3.73]; voice-violation windows DQN RL-PCF 0 vs rule 0 -> TIE (a confidence interval covers zero)

## balanced

### Overall

| arm | windows | mean score (objective) | mean score7 (equal sum) | voice-violation windows | ptt lol % | voice lol % | gaming lol % | cvideo lol % | bvideo lol % | tcp lol % | igame lol % | be lol % | gaming_heavy lol % | installs/h |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| best single safe (fixed) | 110 | -74.37 | -60.93 | 0 % | 0.0 | 0.0 | 14.8 | 18.0 | 34.2 | 10.3 | 0.0 | 87.9 | 25.6 | 0 |
| threshold rule (best setup per regime) | 110 | -61.83 | -52.79 | 0 % | 0.0 | 0.0 | 6.3 | 17.8 | 34.0 | 9.0 | 0.0 | 87.5 | 31.7 | 39 |
| UPF policy (argmax over safe setups, 10 s, confirm 2) | 110 | -43.77 | -107.27 | 0 % | 0.0 | 0.0 | 1.3 | 0.5 | 16.1 | 49.0 | 64.2 | 81.5 | 9.4 | 69 |
| emulated PCF policy (8 PCF-reach setups, 60 s) | 110 | -52.06 | -142.12 | 0 % | 0.0 | 0.0 | 1.4 | 0.8 | 40.9 | 59.6 | 70.5 | 82.4 | 11.8 | 23 |
| UPF policy, in-place switching + 3-point hysteresis (post-hoc, exploratory) | 110 | -43.53 | -109.23 | 0 % | 0.0 | 0.0 | 1.0 | 0.5 | 18.1 | 50.0 | 63.5 | 83.7 | 7.7 | 33 |
| emulated PCF policy at 10 s, confirm 2 (post-hoc: same interval as the UPF arm) | 110 | -52.17 | -144.28 | 0 % | 0.0 | 0.0 | 0.7 | 0.8 | 40.9 | 62.0 | 70.9 | 83.3 | 12.7 | 39 |
| FQI RL-UPF (sequential, installed at once; post-hoc) | not run | | | |  |  |  |  |  |  |  |  |  | |
| bandit RL-UPF (partial feedback, 10 s, confirm 2) | 110 | -41.29 | -101.46 | 0 % | 0.0 | 0.0 | 1.0 | 0.6 | 15.4 | 46.3 | 61.3 | 85.3 | 8.4 | 39 |
| bandit RL-PCF (partial feedback, 8 PCF-reach setups, 60 s) | not run | | | |  |  |  |  |  |  |  |  |  | |
| PPO RL-UPF (deep RL, 10 s) | 110 | -74.54 | -59.06 | 0 % | 0.0 | 0.0 | 14.2 | 17.8 | 33.8 | 9.2 | 0.0 | 80.4 | 36.7 | 33 |
| DQN RL-UPF (deep RL, 10 s) | 110 | -38.18 | -103.88 | 0 % | 0.0 | 0.0 | 0.0 | 0.4 | 14.4 | 46.6 | 65.5 | 83.6 | 4.5 | 3 |
| PPO RL-PCF (deep RL, 8 configurations, 10 s) | 110 | -50.67 | -147.87 | 0 % | 0.0 | 0.0 | 0.0 | 0.7 | 40.7 | 62.5 | 74.5 | 88.3 | 0.0 | 0 |
| DQN RL-PCF (deep RL, 8 configurations, 10 s) | 110 | -51.17 | -146.55 | 0 % | 0.0 | 0.0 | 0.3 | 0.7 | 41.4 | 61.7 | 73.6 | 82.3 | 7.9 | 75 |

### rho 0.6

| arm | windows | mean score (objective) | mean score7 (equal sum) | voice-violation windows | ptt lol % | voice lol % | gaming lol % | cvideo lol % | bvideo lol % | tcp lol % | igame lol % | be lol % | gaming_heavy lol % | installs/h |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| best single safe (fixed) | 22 | -0.00 | -0.00 | 0 % | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | 78.8 | 0.0 | 0 |
| threshold rule (best setup per regime) | 22 | -0.01 | -0.03 | 0 % | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | 78.7 | 0.0 | 82 |
| UPF policy (argmax over safe setups, 10 s, confirm 2) | 22 | -0.05 | -0.25 | 0 % | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | 0.3 | 75.0 | 29.8 | 65 |
| emulated PCF policy (8 PCF-reach setups, 60 s) | 22 | -0.03 | -0.14 | 0 % | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | 0.1 | 77.4 | 18.5 | 49 |
| UPF policy, in-place switching + 3-point hysteresis (post-hoc, exploratory) | 22 | -0.04 | -0.18 | 0 % | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | 0.2 | 75.5 | 31.8 | 49 |
| emulated PCF policy at 10 s, confirm 2 (post-hoc: same interval as the UPF arm) | 22 | -0.03 | -0.14 | 0 % | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | 0.1 | 75.5 | 35.2 | 115 |
| FQI RL-UPF (sequential, installed at once; post-hoc) | not run | | | |  |  |  |  |  |  |  |  |  | |
| bandit RL-UPF (partial feedback, 10 s, confirm 2) | 22 | -0.00 | -0.02 | 0 % | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | 77.3 | 36.0 | 49 |
| bandit RL-PCF (partial feedback, 8 PCF-reach setups, 60 s) | not run | | | |  |  |  |  |  |  |  |  |  | |
| PPO RL-UPF (deep RL, 10 s) | 22 | -0.00 | -0.01 | 0 % | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | 73.4 | 39.6 | 98 |
| DQN RL-UPF (deep RL, 10 s) | 22 | -0.10 | -0.50 | 0 % | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | 0.6 | 69.9 | 22.7 | 16 |
| PPO RL-PCF (deep RL, 8 configurations, 10 s) | 22 | -0.18 | -0.90 | 0 % | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | 1.0 | 79.5 | 0.0 | 0 |
| DQN RL-PCF (deep RL, 8 configurations, 10 s) | 22 | -0.09 | -0.43 | 0 % | 0.0 | 0.0 | 0.0 | 0.0 | 0.1 | 0.0 | 0.4 | 71.5 | 28.0 | 278 |

### rho 0.8

| arm | windows | mean score (objective) | mean score7 (equal sum) | voice-violation windows | ptt lol % | voice lol % | gaming lol % | cvideo lol % | bvideo lol % | tcp lol % | igame lol % | be lol % | gaming_heavy lol % | installs/h |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| best single safe (fixed) | 22 | -34.61 | -9.40 | 0 % | 0.0 | 0.0 | 7.0 | 0.1 | 3.6 | 0.0 | 0.0 | 88.6 | 2.0 | 0 |
| threshold rule (best setup per regime) | 22 | -22.93 | -7.83 | 0 % | 0.0 | 0.0 | 4.7 | 0.3 | 3.5 | 0.0 | 0.0 | 88.4 | 3.9 | 33 |
| UPF policy (argmax over safe setups, 10 s, confirm 2) | 22 | -32.99 | -14.93 | 0 % | 0.0 | 0.0 | 7.3 | 0.2 | 3.6 | 0.0 | 3.6 | 68.9 | 15.7 | 65 |
| emulated PCF policy (8 PCF-reach setups, 60 s) | 22 | -25.46 | -31.84 | 0 % | 0.0 | 0.0 | 5.8 | 0.0 | 0.9 | 0.4 | 25.0 | 67.6 | 32.2 | 33 |
| UPF policy, in-place switching + 3-point hysteresis (post-hoc, exploratory) | 22 | -27.83 | -18.71 | 0 % | 0.0 | 0.0 | 6.2 | 0.1 | 2.2 | 0.3 | 9.6 | 77.4 | 7.3 | 33 |
| emulated PCF policy at 10 s, confirm 2 (post-hoc: same interval as the UPF arm) | 22 | -21.16 | -30.80 | 0 % | 0.0 | 0.0 | 3.3 | 0.0 | 0.1 | 0.6 | 27.7 | 75.3 | 26.9 | 49 |
| FQI RL-UPF (sequential, installed at once; post-hoc) | not run | | | |  |  |  |  |  |  |  |  |  | |
| bandit RL-UPF (partial feedback, 10 s, confirm 2) | 22 | -22.26 | -15.86 | 0 % | 0.0 | 0.0 | 3.9 | 0.1 | 2.1 | 0.2 | 9.5 | 80.7 | 5.1 | 33 |
| bandit RL-PCF (partial feedback, 8 PCF-reach setups, 60 s) | not run | | | |  |  |  |  |  |  |  |  |  | |
| PPO RL-UPF (deep RL, 10 s) | 22 | -23.93 | -6.03 | 0 % | 0.0 | 0.0 | 4.7 | 0.1 | 2.4 | 0.0 | 0.0 | 66.5 | 30.9 | 16 |
| DQN RL-UPF (deep RL, 10 s) | 22 | -14.22 | -25.64 | 0 % | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | 0.8 | 25.2 | 88.2 | 0.0 | 0 |
| PPO RL-PCF (deep RL, 8 configurations, 10 s) | 22 | -18.88 | -45.53 | 0 % | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | 1.6 | 45.1 | 88.6 | 0.0 | 0 |
| DQN RL-PCF (deep RL, 8 configurations, 10 s) | 22 | -17.07 | -43.33 | 0 % | 0.0 | 0.0 | 0.1 | 0.0 | 0.2 | 1.6 | 42.5 | 77.7 | 7.8 | 65 |

### rho 1.0

| arm | windows | mean score (objective) | mean score7 (equal sum) | voice-violation windows | ptt lol % | voice lol % | gaming lol % | cvideo lol % | bvideo lol % | tcp lol % | igame lol % | be lol % | gaming_heavy lol % | installs/h |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| best single safe (fixed) | 22 | -88.93 | -44.64 | 0 % | 0.0 | 0.0 | 12.9 | 7.4 | 25.5 | 0.2 | 0.0 | 98.5 | 26.9 | 0 |
| threshold rule (best setup per regime) | 22 | -59.75 | -35.09 | 0 % | 0.0 | 0.0 | 2.6 | 7.6 | 24.9 | 0.3 | 0.0 | 96.0 | 34.8 | 82 |
| UPF policy (argmax over safe setups, 10 s, confirm 2) | 22 | -38.86 | -111.35 | 0 % | 0.0 | 0.0 | 0.1 | 0.5 | 2.7 | 34.2 | 72.5 | 97.4 | 1.9 | 82 |
| emulated PCF policy (8 PCF-reach setups, 60 s) | 22 | -48.83 | -130.50 | 0 % | 0.0 | 0.0 | 2.1 | 0.6 | 6.3 | 38.6 | 81.1 | 98.3 | 8.7 | 33 |
| UPF policy, in-place switching + 3-point hysteresis (post-hoc, exploratory) | 22 | -35.85 | -100.85 | 0 % | 0.0 | 0.0 | 0.0 | 0.0 | 1.9 | 33.2 | 62.6 | 97.1 | 0.0 | 33 |
| emulated PCF policy at 10 s, confirm 2 (post-hoc: same interval as the UPF arm) | 22 | -55.13 | -142.68 | 0 % | 0.0 | 0.0 | 0.6 | 0.9 | 7.1 | 50.4 | 80.8 | 98.2 | 1.9 | 33 |
| FQI RL-UPF (sequential, installed at once; post-hoc) | not run | | | |  |  |  |  |  |  |  |  |  | |
| bandit RL-UPF (partial feedback, 10 s, confirm 2) | 22 | -39.67 | -89.26 | 0 % | 0.0 | 0.0 | 1.6 | 1.0 | 4.5 | 24.1 | 54.0 | 96.9 | 1.8 | 49 |
| bandit RL-PCF (partial feedback, 8 PCF-reach setups, 60 s) | not run | | | |  |  |  |  |  |  |  |  |  | |
| PPO RL-UPF (deep RL, 10 s) | 22 | -94.91 | -45.02 | 0 % | 0.0 | 0.0 | 13.5 | 7.5 | 25.1 | 0.2 | 0.0 | 98.4 | 22.8 | 16 |
| DQN RL-UPF (deep RL, 10 s) | 22 | -32.11 | -91.21 | 0 % | 0.0 | 0.0 | 0.0 | 0.0 | 1.4 | 24.9 | 61.7 | 95.4 | 0.0 | 0 |
| PPO RL-PCF (deep RL, 8 configurations, 10 s) | 22 | -49.71 | -145.12 | 0 % | 0.0 | 0.0 | 0.0 | 0.0 | 6.3 | 52.5 | 84.1 | 99.2 | 0.0 | 0 |
| DQN RL-PCF (deep RL, 8 configurations, 10 s) | 22 | -52.78 | -141.19 | 0 % | 0.0 | 0.0 | 1.3 | 0.3 | 9.4 | 48.4 | 81.9 | 99.1 | 4.1 | 33 |

### rho 1.2

| arm | windows | mean score (objective) | mean score7 (equal sum) | voice-violation windows | ptt lol % | voice lol % | gaming lol % | cvideo lol % | bvideo lol % | tcp lol % | igame lol % | be lol % | gaming_heavy lol % | installs/h |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| best single safe (fixed) | 22 | -111.53 | -91.72 | 0 % | 0.0 | 0.0 | 8.9 | 24.2 | 49.6 | 9.7 | 0.0 | 100.0 | 58.5 | 0 |
| threshold rule (best setup per regime) | 22 | -99.25 | -87.16 | 0 % | 0.0 | 0.0 | 5.8 | 24.0 | 49.1 | 9.0 | 0.0 | 100.0 | 52.7 | 0 |
| UPF policy (argmax over safe setups, 10 s, confirm 2) | 22 | -63.43 | -173.95 | 0 % | 0.0 | 0.0 | 0.0 | 0.2 | 15.2 | 64.0 | 95.5 | 99.9 | 0.0 | 65 |
| emulated PCF policy (8 PCF-reach setups, 60 s) | 22 | -83.00 | -249.11 | 0 % | 0.0 | 0.0 | 0.0 | 0.2 | 52.7 | 96.7 | 100.0 | 100.0 | 0.0 | 0 |
| UPF policy, in-place switching + 3-point hysteresis (post-hoc, exploratory) | 22 | -67.05 | -187.52 | 0 % | 0.0 | 0.0 | 0.0 | 0.3 | 21.9 | 68.7 | 96.8 | 100.0 | 0.0 | 16 |
| emulated PCF policy at 10 s, confirm 2 (post-hoc: same interval as the UPF arm) | 22 | -82.95 | -248.86 | 0 % | 0.0 | 0.0 | 0.0 | 0.2 | 52.6 | 96.6 | 100.0 | 100.0 | 0.0 | 0 |
| FQI RL-UPF (sequential, installed at once; post-hoc) | not run | | | |  |  |  |  |  |  |  |  |  | |
| bandit RL-UPF (partial feedback, 10 s, confirm 2) | 22 | -60.94 | -166.09 | 0 % | 0.0 | 0.0 | 0.0 | 0.2 | 11.8 | 60.4 | 94.8 | 100.0 | 0.1 | 49 |
| bandit RL-PCF (partial feedback, 8 PCF-reach setups, 60 s) | not run | | | |  |  |  |  |  |  |  |  |  | |
| PPO RL-UPF (deep RL, 10 s) | 22 | -118.29 | -91.45 | 0 % | 0.0 | 0.0 | 10.2 | 23.7 | 49.2 | 8.8 | 0.0 | 100.0 | 51.7 | 0 |
| DQN RL-UPF (deep RL, 10 s) | 22 | -60.94 | -166.08 | 0 % | 0.0 | 0.0 | 0.0 | 0.3 | 11.7 | 60.3 | 95.0 | 100.0 | 0.0 | 0 |
| PPO RL-PCF (deep RL, 8 configurations, 10 s) | 22 | -82.96 | -248.90 | 0 % | 0.0 | 0.0 | 0.0 | 0.3 | 52.8 | 96.4 | 100.0 | 100.0 | 0.0 | 0 |
| DQN RL-PCF (deep RL, 8 configurations, 10 s) | 22 | -82.95 | -248.82 | 0 % | 0.0 | 0.0 | 0.0 | 0.3 | 52.7 | 96.4 | 100.0 | 100.0 | 0.0 | 0 |

### rho 1.4

| arm | windows | mean score (objective) | mean score7 (equal sum) | voice-violation windows | ptt lol % | voice lol % | gaming lol % | cvideo lol % | bvideo lol % | tcp lol % | igame lol % | be lol % | gaming_heavy lol % | installs/h |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| best single safe (fixed) | 22 | -136.78 | -158.90 | 0 % | 0.0 | 0.0 | 33.6 | 38.7 | 60.1 | 27.8 | 0.0 | 100.0 | 39.9 | 0 |
| threshold rule (best setup per regime) | 22 | -127.22 | -133.84 | 0 % | 0.0 | 0.0 | 13.5 | 37.7 | 60.1 | 23.7 | 0.0 | 100.0 | 65.2 | 0 |
| UPF policy (argmax over safe setups, 10 s, confirm 2) | 22 | -83.54 | -235.89 | 0 % | 0.0 | 0.0 | 0.0 | 1.3 | 41.0 | 94.0 | 99.6 | 100.0 | 0.0 | 65 |
| emulated PCF policy (8 PCF-reach setups, 60 s) | 22 | -102.98 | -299.00 | 0 % | 0.0 | 0.0 | 0.0 | 2.2 | 96.8 | 100.0 | 100.0 | 100.0 | 0.0 | 0 |
| UPF policy, in-place switching + 3-point hysteresis (post-hoc, exploratory) | 22 | -86.87 | -238.89 | 0 % | 0.0 | 0.0 | 0.0 | 1.6 | 43.6 | 94.0 | 99.7 | 100.0 | 0.0 | 33 |
| emulated PCF policy at 10 s, confirm 2 (post-hoc: same interval as the UPF arm) | 22 | -101.60 | -298.92 | 0 % | 0.0 | 0.0 | 0.0 | 2.2 | 96.7 | 100.0 | 100.0 | 100.0 | 0.0 | 0 |
| FQI RL-UPF (sequential, installed at once; post-hoc) | not run | | | |  |  |  |  |  |  |  |  |  | |
| bandit RL-UPF (partial feedback, 10 s, confirm 2) | 22 | -83.58 | -236.08 | 0 % | 0.0 | 0.0 | 0.0 | 1.1 | 40.9 | 94.3 | 99.7 | 100.0 | 0.0 | 16 |
| bandit RL-PCF (partial feedback, 8 PCF-reach setups, 60 s) | not run | | | |  |  |  |  |  |  |  |  |  | |
| PPO RL-UPF (deep RL, 10 s) | 22 | -135.55 | -152.76 | 0 % | 0.0 | 0.0 | 31.5 | 38.0 | 59.9 | 24.7 | 0.1 | 99.9 | 38.5 | 33 |
| DQN RL-UPF (deep RL, 10 s) | 22 | -83.55 | -235.95 | 0 % | 0.0 | 0.0 | 0.0 | 1.1 | 40.7 | 94.4 | 99.7 | 100.0 | 0.0 | 0 |
| PPO RL-PCF (deep RL, 8 configurations, 10 s) | 22 | -101.60 | -298.90 | 0 % | 0.0 | 0.0 | 0.0 | 2.1 | 96.7 | 100.0 | 100.0 | 100.0 | 0.0 | 0 |
| DQN RL-PCF (deep RL, 8 configurations, 10 s) | 22 | -102.97 | -298.96 | 0 % | 0.0 | 0.0 | 0.0 | 2.2 | 96.8 | 100.0 | 100.0 | 100.0 | 0.0 | 0 |

### Paired block-bootstrap 95 % CIs (arm minus reference, objective per window)

| arm | vs fixed | vs rule |
|---|---|---|
| threshold rule (best setup per regime) | +12.54 [+7.36, +18.57] (n 110) | +0.00 [+0.00, +0.00] (n 110) |
| threshold rule (best setup per regime) [rho 0.6] | -0.00 [-0.01, -0.00] (n 22) | +0.00 [+0.00, +0.00] (n 22) |
| threshold rule (best setup per regime) [rho 0.8] | +11.68 [+4.58, +23.48] (n 22) | +0.00 [+0.00, +0.00] (n 22) |
| threshold rule (best setup per regime) [rho 1.0] | +29.18 [+14.59, +43.76] (n 22) | +0.00 [+0.00, +0.00] (n 22) |
| threshold rule (best setup per regime) [rho 1.2] | +12.27 [-1.69, +26.20] (n 22) | +0.00 [+0.00, +0.00] (n 22) |
| threshold rule (best setup per regime) [rho 1.4] | +9.56 [+4.86, +15.94] (n 22) | +0.00 [+0.00, +0.00] (n 22) |
| UPF policy (argmax over safe setups, 10 s, confirm 2) | +30.60 [+21.81, +39.29] (n 110) | +18.06 [+10.15, +25.81] (n 110) |
| UPF policy (argmax over safe setups, 10 s, confirm 2) [rho 0.6] | -0.05 [-0.09, -0.01] (n 22) | -0.05 [-0.08, -0.01] (n 22) |
| UPF policy (argmax over safe setups, 10 s, confirm 2) [rho 0.8] | +1.62 [-2.59, +7.68] (n 22) | -10.06 [-22.35, -0.75] (n 22) |
| UPF policy (argmax over safe setups, 10 s, confirm 2) [rho 1.0] | +50.07 [+37.86, +61.29] (n 22) | +20.88 [+13.53, +26.46] (n 22) |
| UPF policy (argmax over safe setups, 10 s, confirm 2) [rho 1.2] | +48.10 [+33.86, +61.98] (n 22) | +35.82 [+20.48, +54.59] (n 22) |
| UPF policy (argmax over safe setups, 10 s, confirm 2) [rho 1.4] | +53.24 [+49.96, +56.14] (n 22) | +43.68 [+38.27, +47.91] (n 22) |
| emulated PCF policy (8 PCF-reach setups, 60 s) | +22.31 [+15.63, +28.26] (n 110) | +9.77 [+4.02, +15.02] (n 110) |
| emulated PCF policy (8 PCF-reach setups, 60 s) [rho 0.6] | -0.03 [-0.06, -0.01] (n 22) | -0.02 [-0.05, -0.00] (n 22) |
| emulated PCF policy (8 PCF-reach setups, 60 s) [rho 0.8] | +9.15 [-0.38, +22.52] (n 22) | -2.53 [-10.98, +6.85] (n 22) |
| emulated PCF policy (8 PCF-reach setups, 60 s) [rho 1.0] | +40.10 [+31.80, +47.88] (n 22) | +10.92 [-2.58, +21.00] (n 22) |
| emulated PCF policy (8 PCF-reach setups, 60 s) [rho 1.2] | +28.52 [+15.87, +39.63] (n 22) | +16.25 [+2.02, +33.25] (n 22) |
| emulated PCF policy (8 PCF-reach setups, 60 s) [rho 1.4] | +33.80 [+25.75, +39.89] (n 22) | +24.24 [+16.48, +30.94] (n 22) |
| UPF policy, in-place switching + 3-point hysteresis (post-hoc, exploratory) | +30.84 [+22.30, +39.28] (n 110) | +18.30 [+11.11, +25.44] (n 110) |
| UPF policy, in-place switching + 3-point hysteresis (post-hoc, exploratory) [rho 0.6] | -0.03 [-0.07, -0.01] (n 22) | -0.03 [-0.06, -0.01] (n 22) |
| UPF policy, in-place switching + 3-point hysteresis (post-hoc, exploratory) [rho 0.8] | +6.77 [-1.46, +18.66] (n 22) | -4.90 [-13.10, +0.62] (n 22) |
| UPF policy, in-place switching + 3-point hysteresis (post-hoc, exploratory) [rho 1.0] | +53.08 [+42.95, +62.94] (n 22) | +23.89 [+15.13, +31.23] (n 22) |
| UPF policy, in-place switching + 3-point hysteresis (post-hoc, exploratory) [rho 1.2] | +44.48 [+28.64, +61.15] (n 22) | +32.20 [+16.63, +52.68] (n 22) |
| UPF policy, in-place switching + 3-point hysteresis (post-hoc, exploratory) [rho 1.4] | +49.91 [+47.17, +54.76] (n 22) | +40.35 [+35.69, +46.71] (n 22) |
| emulated PCF policy at 10 s, confirm 2 (post-hoc: same interval as the UPF arm) | +22.19 [+15.51, +28.12] (n 110) | +9.66 [+4.01, +15.08] (n 110) |
| emulated PCF policy at 10 s, confirm 2 (post-hoc: same interval as the UPF arm) [rho 0.6] | -0.03 [-0.05, -0.01] (n 22) | -0.02 [-0.05, -0.00] (n 22) |
| emulated PCF policy at 10 s, confirm 2 (post-hoc: same interval as the UPF arm) [rho 0.8] | +13.45 [+4.31, +25.08] (n 22) | +1.77 [-3.42, +8.60] (n 22) |
| emulated PCF policy at 10 s, confirm 2 (post-hoc: same interval as the UPF arm) [rho 1.0] | +33.80 [+17.25, +45.21] (n 22) | +4.62 [-8.25, +14.78] (n 22) |
| emulated PCF policy at 10 s, confirm 2 (post-hoc: same interval as the UPF arm) [rho 1.2] | +28.57 [+15.99, +39.66] (n 22) | +16.30 [+2.03, +33.31] (n 22) |
| emulated PCF policy at 10 s, confirm 2 (post-hoc: same interval as the UPF arm) [rho 1.4] | +35.18 [+28.33, +40.69] (n 22) | +25.62 [+18.52, +31.61] (n 22) |
| FQI RL-UPF (sequential, installed at once; post-hoc) | n/a | n/a |
| bandit RL-UPF (partial feedback, 10 s, confirm 2) | +33.08 [+25.09, +41.31] (n 110) | +20.54 [+13.13, +27.98] (n 110) |
| bandit RL-UPF (partial feedback, 10 s, confirm 2) [rho 0.6] | -0.00 [-0.01, +0.00] (n 22) | +0.00 [-0.01, +0.01] (n 22) |
| bandit RL-UPF (partial feedback, 10 s, confirm 2) [rho 0.8] | +12.34 [+4.09, +24.59] (n 22) | +0.67 [-0.62, +2.27] (n 22) |
| bandit RL-UPF (partial feedback, 10 s, confirm 2) [rho 1.0] | +49.26 [+39.57, +58.74] (n 22) | +20.07 [+4.18, +34.70] (n 22) |
| bandit RL-UPF (partial feedback, 10 s, confirm 2) [rho 1.2] | +50.58 [+39.78, +62.21] (n 22) | +38.31 [+25.64, +55.62] (n 22) |
| bandit RL-UPF (partial feedback, 10 s, confirm 2) [rho 1.4] | +53.20 [+49.95, +56.03] (n 22) | +43.64 [+38.17, +47.90] (n 22) |
| bandit RL-PCF (partial feedback, 8 PCF-reach setups, 60 s) | n/a | n/a |
| PPO RL-UPF (deep RL, 10 s) | -0.17 [-4.02, +3.54] (n 110) | -12.71 [-19.44, -6.75] (n 110) |
| PPO RL-UPF (deep RL, 10 s) [rho 0.6] | -0.00 [-0.00, +0.00] (n 22) | +0.00 [-0.00, +0.01] (n 22) |
| PPO RL-UPF (deep RL, 10 s) [rho 0.8] | +10.67 [+2.65, +22.54] (n 22) | -1.01 [-16.09, +13.16] (n 22) |
| PPO RL-UPF (deep RL, 10 s) [rho 1.0] | -5.99 [-18.12, +0.16] (n 22) | -35.17 [-47.27, -23.00] (n 22) |
| PPO RL-UPF (deep RL, 10 s) [rho 1.2] | -6.77 [-15.84, -0.05] (n 22) | -19.04 [-30.97, -7.04] (n 22) |
| PPO RL-UPF (deep RL, 10 s) [rho 1.4] | +1.23 [+0.95, +1.58] (n 22) | -8.33 [-14.69, -3.78] (n 22) |
| DQN RL-UPF (deep RL, 10 s) | +36.18 [+27.78, +44.38] (n 110) | +23.65 [+16.59, +30.52] (n 110) |
| DQN RL-UPF (deep RL, 10 s) [rho 0.6] | -0.10 [-0.17, -0.03] (n 22) | -0.10 [-0.16, -0.03] (n 22) |
| DQN RL-UPF (deep RL, 10 s) [rho 0.8] | +20.39 [+7.46, +36.85] (n 22) | +8.71 [-1.90, +22.42] (n 22) |
| DQN RL-UPF (deep RL, 10 s) [rho 1.0] | +56.82 [+46.76, +66.20] (n 22) | +27.64 [+18.69, +36.18] (n 22) |
| DQN RL-UPF (deep RL, 10 s) [rho 1.2] | +50.58 [+39.76, +62.21] (n 22) | +38.31 [+25.66, +55.62] (n 22) |
| DQN RL-UPF (deep RL, 10 s) [rho 1.4] | +53.23 [+49.99, +56.06] (n 22) | +43.67 [+38.17, +47.94] (n 22) |
| PPO RL-PCF (deep RL, 8 configurations, 10 s) | +23.70 [+17.28, +29.57] (n 110) | +11.16 [+5.46, +16.44] (n 110) |
| PPO RL-PCF (deep RL, 8 configurations, 10 s) [rho 0.6] | -0.18 [-0.24, -0.11] (n 22) | -0.18 [-0.24, -0.10] (n 22) |
| PPO RL-PCF (deep RL, 8 configurations, 10 s) [rho 0.8] | +15.73 [+3.92, +30.13] (n 22) | +4.05 [-5.30, +15.62] (n 22) |
| PPO RL-PCF (deep RL, 8 configurations, 10 s) [rho 1.0] | +39.22 [+30.65, +47.41] (n 22) | +10.04 [-3.36, +19.94] (n 22) |
| PPO RL-PCF (deep RL, 8 configurations, 10 s) [rho 1.2] | +28.56 [+16.09, +39.59] (n 22) | +16.29 [+2.06, +33.32] (n 22) |
| PPO RL-PCF (deep RL, 8 configurations, 10 s) [rho 1.4] | +35.18 [+28.33, +40.71] (n 22) | +25.62 [+18.52, +31.61] (n 22) |
| DQN RL-PCF (deep RL, 8 configurations, 10 s) | +23.20 [+17.24, +28.80] (n 110) | +10.66 [+4.73, +16.02] (n 110) |
| DQN RL-PCF (deep RL, 8 configurations, 10 s) [rho 0.6] | -0.09 [-0.12, -0.04] (n 22) | -0.08 [-0.11, -0.04] (n 22) |
| DQN RL-PCF (deep RL, 8 configurations, 10 s) [rho 0.8] | +17.53 [+7.14, +30.99] (n 22) | +5.85 [-2.60, +16.61] (n 22) |
| DQN RL-PCF (deep RL, 8 configurations, 10 s) [rho 1.0] | +36.14 [+27.77, +43.49] (n 22) | +6.96 [-9.19, +19.35] (n 22) |
| DQN RL-PCF (deep RL, 8 configurations, 10 s) [rho 1.2] | +28.58 [+16.08, +39.68] (n 22) | +16.30 [+2.04, +33.38] (n 22) |
| DQN RL-PCF (deep RL, 8 configurations, 10 s) [rho 1.4] | +33.81 [+25.77, +39.89] (n 22) | +24.25 [+16.49, +30.95] (n 22) |

## gaming-heavy

### Overall

| arm | windows | mean score (objective) | mean score7 (equal sum) | voice-violation windows | ptt lol % | voice lol % | gaming lol % | cvideo lol % | bvideo lol % | tcp lol % | igame lol % | be lol % | gaming_heavy lol % | installs/h |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| best single safe (fixed) | 110 | -54.89 | -34.47 | 0 % | 0.0 | 0.0 | 25.4 | 4.8 | 15.5 | 0.0 | 0.0 | 95.8 | - | 0 |
| threshold rule (best setup per regime) | 110 | -56.10 | -32.77 | 0 % | 0.0 | 0.0 | 22.9 | 5.2 | 15.3 | 0.0 | 0.0 | 94.6 | - | 16 |
| UPF policy (argmax over safe setups, 10 s, confirm 2) | 110 | -57.50 | -83.40 | 3 % | 0.0 | 0.1 | 11.8 | 8.6 | 21.9 | 25.0 | 30.0 | 91.9 | - | 65 |
| emulated PCF policy (8 PCF-reach setups, 60 s) | 110 | -65.55 | -145.50 | 0 % | 0.0 | 0.0 | 14.3 | 26.5 | 44.4 | 44.6 | 49.4 | 95.4 | - | 29 |
| UPF policy, in-place switching + 3-point hysteresis (post-hoc, exploratory) | 110 | -55.51 | -81.64 | 3 % | 0.1 | 0.1 | 11.7 | 7.5 | 21.1 | 22.8 | 30.0 | 94.8 | - | 23 |
| emulated PCF policy at 10 s, confirm 2 (post-hoc: same interval as the UPF arm) | not run | | | |  |  |  |  |  |  |  |  |  | |
| FQI RL-UPF (sequential, installed at once; post-hoc) | not run | | | |  |  |  |  |  |  |  |  |  | |
| bandit RL-UPF (partial feedback, 10 s, confirm 2) | 110 | -51.62 | -58.08 | 1 % | 0.0 | 0.2 | 18.9 | 5.1 | 16.0 | 12.2 | 17.8 | 92.9 | - | 49 |
| bandit RL-PCF (partial feedback, 8 PCF-reach setups, 60 s) | not run | | | |  |  |  |  |  |  |  |  |  | |
| PPO RL-UPF (deep RL, 10 s) | 110 | -58.20 | -36.89 | 3 % | 0.0 | 0.7 | 24.7 | 5.0 | 15.4 | 0.0 | 0.1 | 89.8 | - | 75 |
| DQN RL-UPF (deep RL, 10 s) | 110 | -46.16 | -109.19 | 0 % | 0.0 | 0.0 | 0.0 | 8.8 | 25.9 | 45.1 | 55.8 | 94.6 | - | 0 |
| PPO RL-PCF (deep RL, 8 configurations, 10 s) | 110 | -60.55 | -152.51 | 0 % | 0.0 | 0.0 | 0.2 | 21.5 | 44.0 | 58.9 | 62.9 | 96.1 | - | 0 |
| DQN RL-PCF (deep RL, 8 configurations, 10 s) | 110 | -63.07 | -136.27 | 0 % | 0.0 | 0.0 | 16.6 | 19.2 | 43.0 | 41.1 | 47.8 | 93.4 | - | 85 |

### rho 0.6

| arm | windows | mean score (objective) | mean score7 (equal sum) | voice-violation windows | ptt lol % | voice lol % | gaming lol % | cvideo lol % | bvideo lol % | tcp lol % | igame lol % | be lol % | gaming_heavy lol % | installs/h |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| best single safe (fixed) | 22 | 0.00 | 0.00 | 0 % | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | 100.0 | - | 0 |
| threshold rule (best setup per regime) | 22 | 0.00 | 0.00 | 0 % | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | 100.0 | - | 0 |
| UPF policy (argmax over safe setups, 10 s, confirm 2) | 22 | -0.01 | -0.03 | 0 % | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | 94.3 | - | 82 |
| emulated PCF policy (8 PCF-reach setups, 60 s) | 22 | -0.01 | -0.03 | 0 % | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | 98.7 | - | 49 |
| UPF policy, in-place switching + 3-point hysteresis (post-hoc, exploratory) | 22 | 0.00 | 0.00 | 0 % | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | 100.0 | - | 0 |
| emulated PCF policy at 10 s, confirm 2 (post-hoc: same interval as the UPF arm) | not run | | | |  |  |  |  |  |  |  |  |  | |
| FQI RL-UPF (sequential, installed at once; post-hoc) | not run | | | |  |  |  |  |  |  |  |  |  | |
| bandit RL-UPF (partial feedback, 10 s, confirm 2) | 22 | -0.00 | -0.02 | 0 % | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | 96.9 | - | 65 |
| bandit RL-PCF (partial feedback, 8 PCF-reach setups, 60 s) | not run | | | |  |  |  |  |  |  |  |  |  | |
| PPO RL-UPF (deep RL, 10 s) | 22 | -0.02 | -0.09 | 0 % | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | 0.1 | 90.3 | - | 213 |
| DQN RL-UPF (deep RL, 10 s) | 22 | -0.01 | -0.04 | 0 % | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | 98.6 | - | 0 |
| PPO RL-PCF (deep RL, 8 configurations, 10 s) | 22 | -0.01 | -0.04 | 0 % | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | 100.0 | - | 0 |
| DQN RL-PCF (deep RL, 8 configurations, 10 s) | 22 | -0.00 | -0.02 | 0 % | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | 100.0 | - | 0 |

### rho 0.8

| arm | windows | mean score (objective) | mean score7 (equal sum) | voice-violation windows | ptt lol % | voice lol % | gaming lol % | cvideo lol % | bvideo lol % | tcp lol % | igame lol % | be lol % | gaming_heavy lol % | installs/h |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| best single safe (fixed) | 22 | -0.00 | -0.02 | 0 % | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | 92.2 | - | 0 |
| threshold rule (best setup per regime) | 22 | -0.01 | -0.03 | 0 % | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | 89.0 | - | 0 |
| UPF policy (argmax over safe setups, 10 s, confirm 2) | 22 | -13.13 | -6.56 | 0 % | 0.0 | 0.0 | 1.0 | 0.0 | 0.0 | 0.0 | 5.7 | 91.6 | - | 49 |
| emulated PCF policy (8 PCF-reach setups, 60 s) | 22 | -12.77 | -7.04 | 0 % | 0.0 | 0.0 | 0.9 | 0.0 | 0.0 | 0.0 | 6.3 | 92.3 | - | 33 |
| UPF policy, in-place switching + 3-point hysteresis (post-hoc, exploratory) | 22 | -3.81 | -3.16 | 0 % | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | 3.2 | 92.2 | - | 16 |
| emulated PCF policy at 10 s, confirm 2 (post-hoc: same interval as the UPF arm) | not run | | | |  |  |  |  |  |  |  |  |  | |
| FQI RL-UPF (sequential, installed at once; post-hoc) | not run | | | |  |  |  |  |  |  |  |  |  | |
| bandit RL-UPF (partial feedback, 10 s, confirm 2) | 22 | -4.56 | -4.61 | 5 % | 0.0 | 1.2 | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | 90.7 | - | 33 |
| bandit RL-PCF (partial feedback, 8 PCF-reach setups, 60 s) | not run | | | |  |  |  |  |  |  |  |  |  | |
| PPO RL-UPF (deep RL, 10 s) | 22 | -14.23 | -14.33 | 14 % | 0.0 | 3.4 | 0.0 | 0.0 | 0.1 | 0.0 | 0.6 | 86.6 | - | 131 |
| DQN RL-UPF (deep RL, 10 s) | 22 | -7.91 | -7.72 | 0 % | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | 8.1 | 91.0 | - | 0 |
| PPO RL-PCF (deep RL, 8 configurations, 10 s) | 22 | -8.64 | -9.09 | 0 % | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | 9.6 | 92.4 | - | 0 |
| DQN RL-PCF (deep RL, 8 configurations, 10 s) | 22 | -9.77 | -1.12 | 0 % | 0.0 | 0.0 | 0.7 | 0.0 | 0.1 | 0.0 | 0.3 | 87.8 | - | 82 |

### rho 1.0

| arm | windows | mean score (objective) | mean score7 (equal sum) | voice-violation windows | ptt lol % | voice lol % | gaming lol % | cvideo lol % | bvideo lol % | tcp lol % | igame lol % | be lol % | gaming_heavy lol % | installs/h |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| best single safe (fixed) | 22 | -52.02 | -19.18 | 0 % | 0.0 | 0.0 | 17.8 | 0.6 | 2.7 | 0.0 | 0.0 | 77.5 | - | 0 |
| threshold rule (best setup per regime) | 22 | -52.86 | -18.87 | 0 % | 0.0 | 0.0 | 16.6 | 0.8 | 3.2 | 0.0 | 0.0 | 73.8 | - | 82 |
| UPF policy (argmax over safe setups, 10 s, confirm 2) | 22 | -44.75 | -97.61 | 0 % | 0.0 | 0.0 | 1.1 | 0.2 | 7.1 | 36.0 | 49.7 | 76.1 | - | 65 |
| emulated PCF policy (8 PCF-reach setups, 60 s) | 22 | -61.09 | -125.88 | 0 % | 0.0 | 0.0 | 4.5 | 0.8 | 10.7 | 47.9 | 58.2 | 78.7 | - | 33 |
| UPF policy, in-place switching + 3-point hysteresis (post-hoc, exploratory) | 22 | -30.71 | -79.69 | 0 % | 0.0 | 0.0 | 0.0 | 0.0 | 1.8 | 24.5 | 51.6 | 75.7 | - | 0 |
| emulated PCF policy at 10 s, confirm 2 (post-hoc: same interval as the UPF arm) | not run | | | |  |  |  |  |  |  |  |  |  | |
| FQI RL-UPF (sequential, installed at once; post-hoc) | not run | | | |  |  |  |  |  |  |  |  |  | |
| bandit RL-UPF (partial feedback, 10 s, confirm 2) | 22 | -32.76 | -77.41 | 0 % | 0.0 | 0.0 | 0.8 | 0.1 | 1.8 | 23.3 | 48.7 | 72.1 | - | 49 |
| bandit RL-PCF (partial feedback, 8 PCF-reach setups, 60 s) | not run | | | |  |  |  |  |  |  |  |  |  | |
| PPO RL-UPF (deep RL, 10 s) | 22 | -51.90 | -18.61 | 0 % | 0.0 | 0.0 | 17.0 | 0.6 | 2.8 | 0.0 | 0.0 | 77.4 | - | 0 |
| DQN RL-UPF (deep RL, 10 s) | 22 | -30.72 | -79.76 | 0 % | 0.0 | 0.0 | 0.0 | 0.0 | 1.7 | 24.4 | 51.7 | 74.4 | - | 0 |
| PPO RL-PCF (deep RL, 8 configurations, 10 s) | 22 | -48.26 | -131.06 | 0 % | 0.0 | 0.0 | 0.0 | 0.1 | 8.5 | 54.9 | 66.2 | 80.2 | - | 0 |
| DQN RL-PCF (deep RL, 8 configurations, 10 s) | 22 | -49.19 | -131.18 | 0 % | 0.0 | 0.0 | 0.0 | 0.2 | 8.6 | 54.8 | 66.1 | 79.9 | - | 33 |

### rho 1.2

| arm | windows | mean score (objective) | mean score7 (equal sum) | voice-violation windows | ptt lol % | voice lol % | gaming lol % | cvideo lol % | bvideo lol % | tcp lol % | igame lol % | be lol % | gaming_heavy lol % | installs/h |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| best single safe (fixed) | 22 | -103.39 | -57.83 | 0 % | 0.0 | 0.0 | 35.0 | 4.1 | 20.8 | 0.0 | 0.0 | 100.0 | - | 0 |
| threshold rule (best setup per regime) | 22 | -109.56 | -54.63 | 0 % | 0.0 | 0.0 | 30.7 | 5.4 | 20.5 | 0.0 | 0.0 | 100.0 | - | 0 |
| UPF policy (argmax over safe setups, 10 s, confirm 2) | 22 | -100.56 | -127.81 | 0 % | 0.0 | 0.0 | 16.1 | 5.3 | 29.3 | 34.8 | 40.4 | 91.1 | - | 49 |
| emulated PCF policy (8 PCF-reach setups, 60 s) | 22 | -108.94 | -278.79 | 0 % | 0.0 | 0.0 | 0.0 | 19.2 | 75.1 | 86.9 | 98.4 | 100.0 | - | 0 |
| UPF policy, in-place switching + 3-point hysteresis (post-hoc, exploratory) | 22 | -109.79 | -137.60 | 5 % | 0.2 | 0.1 | 16.1 | 5.5 | 29.5 | 35.0 | 40.5 | 91.2 | - | 49 |
| emulated PCF policy at 10 s, confirm 2 (post-hoc: same interval as the UPF arm) | not run | | | |  |  |  |  |  |  |  |  |  | |
| FQI RL-UPF (sequential, installed at once; post-hoc) | not run | | | |  |  |  |  |  |  |  |  |  | |
| bandit RL-UPF (partial feedback, 10 s, confirm 2) | 22 | -101.23 | -85.67 | 0 % | 0.0 | 0.0 | 28.9 | 4.0 | 23.3 | 14.8 | 14.4 | 99.8 | - | 33 |
| bandit RL-PCF (partial feedback, 8 PCF-reach setups, 60 s) | not run | | | |  |  |  |  |  |  |  |  |  | |
| PPO RL-UPF (deep RL, 10 s) | 22 | -106.03 | -57.45 | 0 % | 0.0 | 0.0 | 33.8 | 5.4 | 20.3 | 0.0 | 0.0 | 99.6 | - | 33 |
| DQN RL-UPF (deep RL, 10 s) | 22 | -77.79 | -188.94 | 0 % | 0.0 | 0.0 | 0.0 | 2.5 | 32.4 | 68.9 | 87.1 | 100.0 | - | 0 |
| PPO RL-PCF (deep RL, 8 configurations, 10 s) | 22 | -108.93 | -278.73 | 0 % | 0.0 | 0.0 | 0.0 | 19.2 | 75.1 | 86.8 | 98.4 | 100.0 | - | 0 |
| DQN RL-PCF (deep RL, 8 configurations, 10 s) | 22 | -110.18 | -261.11 | 0 % | 0.0 | 0.0 | 15.4 | 15.6 | 74.8 | 73.2 | 82.1 | 99.8 | - | 98 |

### rho 1.4

| arm | windows | mean score (objective) | mean score7 (equal sum) | voice-violation windows | ptt lol % | voice lol % | gaming lol % | cvideo lol % | bvideo lol % | tcp lol % | igame lol % | be lol % | gaming_heavy lol % | installs/h |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| best single safe (fixed) | 22 | -119.06 | -95.28 | 0 % | 0.0 | 0.0 | 50.0 | 13.2 | 36.2 | 0.0 | 0.0 | 100.0 | - | 0 |
| threshold rule (best setup per regime) | 22 | -118.06 | -90.31 | 0 % | 0.0 | 0.0 | 45.3 | 13.4 | 35.3 | 0.0 | 0.0 | 100.0 | - | 0 |
| UPF policy (argmax over safe setups, 10 s, confirm 2) | 22 | -129.05 | -185.00 | 14 % | 0.0 | 0.3 | 27.9 | 26.4 | 49.0 | 32.8 | 39.0 | 97.7 | - | 82 |
| emulated PCF policy (8 PCF-reach setups, 60 s) | 22 | -144.97 | -315.73 | 0 % | 0.0 | 0.0 | 48.4 | 78.6 | 88.3 | 49.1 | 54.4 | 99.9 | - | 33 |
| UPF policy, in-place switching + 3-point hysteresis (post-hoc, exploratory) | 22 | -133.23 | -187.73 | 9 % | 0.3 | 0.3 | 29.0 | 22.1 | 49.8 | 33.1 | 39.2 | 99.5 | - | 49 |
| emulated PCF policy at 10 s, confirm 2 (post-hoc: same interval as the UPF arm) | not run | | | |  |  |  |  |  |  |  |  |  | |
| FQI RL-UPF (sequential, installed at once; post-hoc) | not run | | | |  |  |  |  |  |  |  |  |  | |
| bandit RL-UPF (partial feedback, 10 s, confirm 2) | 22 | -119.54 | -122.68 | 0 % | 0.0 | 0.0 | 43.5 | 14.9 | 36.6 | 13.8 | 19.8 | 93.6 | - | 65 |
| bandit RL-PCF (partial feedback, 8 PCF-reach setups, 60 s) | not run | | | |  |  |  |  |  |  |  |  |  | |
| PPO RL-UPF (deep RL, 10 s) | 22 | -118.79 | -93.97 | 0 % | 0.0 | 0.0 | 48.9 | 13.0 | 36.0 | 0.0 | 0.0 | 100.0 | - | 0 |
| DQN RL-UPF (deep RL, 10 s) | 22 | -114.35 | -269.48 | 0 % | 0.0 | 0.0 | 0.1 | 29.5 | 64.4 | 82.9 | 94.1 | 100.0 | - | 0 |
| PPO RL-PCF (deep RL, 8 configurations, 10 s) | 22 | -136.91 | -343.65 | 0 % | 0.0 | 0.0 | 0.6 | 60.8 | 88.3 | 94.6 | 99.6 | 100.0 | - | 0 |
| DQN RL-PCF (deep RL, 8 configurations, 10 s) | 22 | -146.22 | -287.92 | 0 % | 0.0 | 0.0 | 47.3 | 55.7 | 84.9 | 43.6 | 61.7 | 83.9 | - | 213 |

### Paired block-bootstrap 95 % CIs (arm minus reference, objective per window)

| arm | vs fixed | vs rule |
|---|---|---|
| threshold rule (best setup per regime) | -1.21 [-2.99, +0.09] (n 110) | +0.00 [+0.00, +0.00] (n 110) |
| threshold rule (best setup per regime) [rho 0.6] | +0.00 [+0.00, +0.00] (n 22) | +0.00 [+0.00, +0.00] (n 22) |
| threshold rule (best setup per regime) [rho 0.8] | -0.00 [-0.00, +0.00] (n 22) | +0.00 [+0.00, +0.00] (n 22) |
| threshold rule (best setup per regime) [rho 1.0] | -0.85 [-2.83, +0.23] (n 22) | +0.00 [+0.00, +0.00] (n 22) |
| threshold rule (best setup per regime) [rho 1.2] | -6.18 [-13.07, -0.93] (n 22) | +0.00 [+0.00, +0.00] (n 22) |
| threshold rule (best setup per regime) [rho 1.4] | +0.99 [+0.76, +1.25] (n 22) | +0.00 [+0.00, +0.00] (n 22) |
| UPF policy (argmax over safe setups, 10 s, confirm 2) | -2.61 [-8.91, +3.19] (n 110) | -1.40 [-8.00, +5.00] (n 110) |
| UPF policy (argmax over safe setups, 10 s, confirm 2) [rho 0.6] | -0.01 [-0.01, -0.00] (n 22) | -0.01 [-0.01, -0.00] (n 22) |
| UPF policy (argmax over safe setups, 10 s, confirm 2) [rho 0.8] | -13.13 [-23.79, -6.23] (n 22) | -13.13 [-23.79, -6.23] (n 22) |
| UPF policy (argmax over safe setups, 10 s, confirm 2) [rho 1.0] | +7.27 [-7.07, +19.81] (n 22) | +8.12 [-6.48, +21.21] (n 22) |
| UPF policy (argmax over safe setups, 10 s, confirm 2) [rho 1.2] | +2.82 [-5.61, +11.55] (n 22) | +9.00 [+0.61, +21.43] (n 22) |
| UPF policy (argmax over safe setups, 10 s, confirm 2) [rho 1.4] | -9.99 [-30.53, +10.36] (n 22) | -10.98 [-31.40, +9.38] (n 22) |
| emulated PCF policy (8 PCF-reach setups, 60 s) | -10.66 [-15.40, -5.20] (n 110) | -9.45 [-14.29, -4.01] (n 110) |
| emulated PCF policy (8 PCF-reach setups, 60 s) [rho 0.6] | -0.01 [-0.02, +0.00] (n 22) | -0.01 [-0.02, +0.00] (n 22) |
| emulated PCF policy (8 PCF-reach setups, 60 s) [rho 0.8] | -12.77 [-23.60, -5.60] (n 22) | -12.77 [-23.60, -5.60] (n 22) |
| emulated PCF policy (8 PCF-reach setups, 60 s) [rho 1.0] | -9.07 [-17.86, +2.02] (n 22) | -8.22 [-17.11, +3.16] (n 22) |
| emulated PCF policy (8 PCF-reach setups, 60 s) [rho 1.2] | -5.55 [-15.56, +10.33] (n 22) | +0.62 [-7.62, +14.60] (n 22) |
| emulated PCF policy (8 PCF-reach setups, 60 s) [rho 1.4] | -25.91 [-34.29, -14.49] (n 22) | -26.90 [-35.43, -15.37] (n 22) |
| UPF policy, in-place switching + 3-point hysteresis (post-hoc, exploratory) | -0.62 [-8.25, +6.98] (n 110) | +0.59 [-7.32, +8.42] (n 110) |
| UPF policy, in-place switching + 3-point hysteresis (post-hoc, exploratory) [rho 0.6] | +0.00 [+0.00, +0.00] (n 22) | +0.00 [+0.00, +0.00] (n 22) |
| UPF policy, in-place switching + 3-point hysteresis (post-hoc, exploratory) [rho 0.8] | -3.81 [-7.52, -0.58] (n 22) | -3.81 [-7.52, -0.58] (n 22) |
| UPF policy, in-place switching + 3-point hysteresis (post-hoc, exploratory) [rho 1.0] | +21.31 [+11.70, +28.97] (n 22) | +22.15 [+12.82, +29.46] (n 22) |
| UPF policy, in-place switching + 3-point hysteresis (post-hoc, exploratory) [rho 1.2] | -6.41 [-28.92, +8.98] (n 22) | -0.23 [-25.67, +18.86] (n 22) |
| UPF policy, in-place switching + 3-point hysteresis (post-hoc, exploratory) [rho 1.4] | -14.17 [-40.01, +12.97] (n 22) | -15.17 [-41.11, +12.16] (n 22) |
| emulated PCF policy at 10 s, confirm 2 (post-hoc: same interval as the UPF arm) | n/a | n/a |
| FQI RL-UPF (sequential, installed at once; post-hoc) | n/a | n/a |
| bandit RL-UPF (partial feedback, 10 s, confirm 2) | +3.28 [-0.18, +7.24] (n 110) | +4.48 [+0.83, +8.76] (n 110) |
| bandit RL-UPF (partial feedback, 10 s, confirm 2) [rho 0.6] | -0.00 [-0.01, -0.00] (n 22) | -0.00 [-0.01, -0.00] (n 22) |
| bandit RL-UPF (partial feedback, 10 s, confirm 2) [rho 0.8] | -4.55 [-9.10, +0.00] (n 22) | -4.55 [-9.10, +0.00] (n 22) |
| bandit RL-UPF (partial feedback, 10 s, confirm 2) [rho 1.0] | +19.26 [+12.47, +26.84] (n 22) | +20.11 [+13.41, +27.65] (n 22) |
| bandit RL-UPF (partial feedback, 10 s, confirm 2) [rho 1.2] | +2.16 [-0.36, +6.95] (n 22) | +8.34 [+2.85, +16.27] (n 22) |
| bandit RL-UPF (partial feedback, 10 s, confirm 2) [rho 1.4] | -0.48 [-4.43, +3.35] (n 22) | -1.47 [-5.48, +2.45] (n 22) |
| bandit RL-PCF (partial feedback, 8 PCF-reach setups, 60 s) | n/a | n/a |
| PPO RL-UPF (deep RL, 10 s) | -3.30 [-7.81, -0.19] (n 110) | -2.10 [-6.56, +1.24] (n 110) |
| PPO RL-UPF (deep RL, 10 s) [rho 0.6] | -0.02 [-0.03, -0.01] (n 22) | -0.02 [-0.03, -0.01] (n 22) |
| PPO RL-UPF (deep RL, 10 s) [rho 0.8] | -14.22 [-30.11, -0.01] (n 22) | -14.22 [-30.11, -0.01] (n 22) |
| PPO RL-UPF (deep RL, 10 s) [rho 1.0] | +0.11 [+0.07, +0.15] (n 22) | +0.96 [-0.11, +2.92] (n 22) |
| PPO RL-UPF (deep RL, 10 s) [rho 1.2] | -2.65 [-6.65, +0.08] (n 22) | +3.53 [-0.52, +9.07] (n 22) |
| PPO RL-UPF (deep RL, 10 s) [rho 1.4] | +0.26 [+0.20, +0.34] (n 22) | -0.73 [-0.92, -0.55] (n 22) |
| DQN RL-UPF (deep RL, 10 s) | +8.74 [+3.60, +14.87] (n 110) | +9.94 [+4.52, +16.66] (n 110) |
| DQN RL-UPF (deep RL, 10 s) [rho 0.6] | -0.01 [-0.02, +0.00] (n 22) | -0.01 [-0.02, +0.00] (n 22) |
| DQN RL-UPF (deep RL, 10 s) [rho 0.8] | -7.90 [-11.59, -4.77] (n 22) | -7.90 [-11.59, -4.77] (n 22) |
| DQN RL-UPF (deep RL, 10 s) [rho 1.0] | +21.29 [+11.66, +29.01] (n 22) | +22.14 [+12.75, +29.46] (n 22) |
| DQN RL-UPF (deep RL, 10 s) [rho 1.2] | +25.60 [+15.95, +40.23] (n 22) | +31.78 [+24.10, +45.16] (n 22) |
| DQN RL-UPF (deep RL, 10 s) [rho 1.4] | +4.71 [-5.01, +19.89] (n 22) | +3.71 [-6.20, +19.06] (n 22) |
| PPO RL-PCF (deep RL, 8 configurations, 10 s) | -5.66 [-10.07, -0.62] (n 110) | -4.45 [-9.04, +0.56] (n 110) |
| PPO RL-PCF (deep RL, 8 configurations, 10 s) [rho 0.6] | -0.01 [-0.02, -0.00] (n 22) | -0.01 [-0.02, -0.00] (n 22) |
| PPO RL-PCF (deep RL, 8 configurations, 10 s) [rho 0.8] | -8.63 [-12.08, -6.12] (n 22) | -8.63 [-12.08, -6.12] (n 22) |
| PPO RL-PCF (deep RL, 8 configurations, 10 s) [rho 1.0] | +3.76 [-9.87, +16.86] (n 22) | +4.61 [-8.89, +17.32] (n 22) |
| PPO RL-PCF (deep RL, 8 configurations, 10 s) [rho 1.2] | -5.54 [-15.57, +10.36] (n 22) | +0.64 [-7.61, +14.61] (n 22) |
| PPO RL-PCF (deep RL, 8 configurations, 10 s) [rho 1.4] | -17.86 [-25.69, -10.09] (n 22) | -18.85 [-26.83, -10.93] (n 22) |
| DQN RL-PCF (deep RL, 8 configurations, 10 s) | -8.18 [-13.70, -2.14] (n 110) | -6.97 [-12.70, -0.65] (n 110) |
| DQN RL-PCF (deep RL, 8 configurations, 10 s) [rho 0.6] | -0.00 [-0.01, +0.00] (n 22) | -0.00 [-0.01, +0.00] (n 22) |
| DQN RL-PCF (deep RL, 8 configurations, 10 s) [rho 0.8] | -9.76 [-23.08, -0.10] (n 22) | -9.76 [-23.08, -0.10] (n 22) |
| DQN RL-PCF (deep RL, 8 configurations, 10 s) [rho 1.0] | +2.83 [-10.67, +16.44] (n 22) | +3.67 [-9.49, +17.12] (n 22) |
| DQN RL-PCF (deep RL, 8 configurations, 10 s) [rho 1.2] | -6.79 [-16.88, +9.01] (n 22) | -0.61 [-9.63, +13.82] (n 22) |
| DQN RL-PCF (deep RL, 8 configurations, 10 s) [rho 1.4] | -27.16 [-37.77, -15.82] (n 22) | -28.16 [-39.01, -16.66] (n 22) |

## video-heavy

### Overall

| arm | windows | mean score (objective) | mean score7 (equal sum) | voice-violation windows | ptt lol % | voice lol % | gaming lol % | cvideo lol % | bvideo lol % | tcp lol % | igame lol % | be lol % | gaming_heavy lol % | installs/h |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| best single safe (fixed) | 110 | -35.40 | -39.28 | 0 % | 0.0 | 0.0 | 0.0 | 16.3 | 33.2 | 0.7 | 0.0 | 99.7 | - | 0 |
| threshold rule (best setup per regime) | 110 | -35.32 | -38.89 | 0 % | 0.0 | 0.0 | 0.0 | 16.2 | 32.6 | 0.8 | 0.0 | 99.7 | - | 3 |
| UPF policy (argmax over safe setups, 10 s, confirm 2) | 110 | -38.98 | -73.99 | 0 % | 0.0 | 0.0 | 0.3 | 11.2 | 26.0 | 24.0 | 27.1 | 98.0 | - | 65 |
| emulated PCF policy (8 PCF-reach setups, 60 s) | 110 | -56.62 | -147.40 | 0 % | 0.0 | 0.0 | 1.5 | 1.2 | 51.6 | 60.9 | 64.8 | 98.9 | - | 16 |
| UPF policy, in-place switching + 3-point hysteresis (post-hoc, exploratory) | 110 | -39.74 | -48.02 | 2 % | 0.1 | 0.1 | 0.1 | 15.9 | 32.0 | 3.5 | 3.9 | 99.6 | - | 10 |
| emulated PCF policy at 10 s, confirm 2 (post-hoc: same interval as the UPF arm) | not run | | | |  |  |  |  |  |  |  |  |  | |
| FQI RL-UPF (sequential, installed at once; post-hoc) | not run | | | |  |  |  |  |  |  |  |  |  | |
| bandit RL-UPF (partial feedback, 10 s, confirm 2) | 110 | -50.73 | -69.79 | 12 % | 0.0 | 3.0 | 1.0 | 14.3 | 28.3 | 9.7 | 15.5 | 97.6 | - | 65 |
| bandit RL-PCF (partial feedback, 8 PCF-reach setups, 60 s) | not run | | | |  |  |  |  |  |  |  |  |  | |
| PPO RL-UPF (deep RL, 10 s) | 110 | -35.79 | -38.96 | 0 % | 0.0 | 0.0 | 0.1 | 16.0 | 32.9 | 0.7 | 0.0 | 97.9 | - | 39 |
| DQN RL-UPF (deep RL, 10 s) | 110 | -41.64 | -112.98 | 0 % | 0.0 | 0.0 | 0.0 | 0.5 | 17.2 | 54.4 | 65.2 | 99.5 | - | 0 |
| PPO RL-PCF (deep RL, 8 configurations, 10 s) | 110 | -51.08 | -153.79 | 0 % | 0.0 | 0.0 | 0.0 | 0.5 | 51.7 | 64.1 | 69.4 | 100.0 | - | 0 |
| DQN RL-PCF (deep RL, 8 configurations, 10 s) | 110 | -59.53 | -131.98 | 0 % | 0.0 | 0.0 | 3.4 | 16.9 | 52.0 | 42.8 | 45.0 | 99.0 | - | 137 |

### rho 0.6

| arm | windows | mean score (objective) | mean score7 (equal sum) | voice-violation windows | ptt lol % | voice lol % | gaming lol % | cvideo lol % | bvideo lol % | tcp lol % | igame lol % | be lol % | gaming_heavy lol % | installs/h |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| best single safe (fixed) | 22 | -0.01 | -0.05 | 0 % | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | 100.0 | - | 0 |
| threshold rule (best setup per regime) | 22 | -0.01 | -0.05 | 0 % | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | 100.0 | - | 0 |
| UPF policy (argmax over safe setups, 10 s, confirm 2) | 22 | -0.33 | -1.66 | 0 % | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | 1.6 | 98.0 | - | 65 |
| emulated PCF policy (8 PCF-reach setups, 60 s) | 22 | -0.01 | -0.06 | 0 % | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | 99.5 | - | 16 |
| UPF policy, in-place switching + 3-point hysteresis (post-hoc, exploratory) | 22 | -0.01 | -0.04 | 0 % | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | 100.0 | - | 0 |
| emulated PCF policy at 10 s, confirm 2 (post-hoc: same interval as the UPF arm) | not run | | | |  |  |  |  |  |  |  |  |  | |
| FQI RL-UPF (sequential, installed at once; post-hoc) | not run | | | |  |  |  |  |  |  |  |  |  | |
| bandit RL-UPF (partial feedback, 10 s, confirm 2) | 22 | -0.01 | -0.06 | 0 % | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | 98.6 | - | 33 |
| bandit RL-PCF (partial feedback, 8 PCF-reach setups, 60 s) | not run | | | |  |  |  |  |  |  |  |  |  | |
| PPO RL-UPF (deep RL, 10 s) | 22 | -0.01 | -0.05 | 0 % | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | 100.0 | - | 0 |
| DQN RL-UPF (deep RL, 10 s) | 22 | -0.30 | -1.51 | 0 % | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | 1.5 | 100.0 | - | 0 |
| PPO RL-PCF (deep RL, 8 configurations, 10 s) | 22 | -0.30 | -1.52 | 0 % | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | 1.5 | 100.0 | - | 0 |
| DQN RL-PCF (deep RL, 8 configurations, 10 s) | 22 | -0.01 | -0.04 | 0 % | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | 100.0 | - | 0 |

### rho 0.8

| arm | windows | mean score (objective) | mean score7 (equal sum) | voice-violation windows | ptt lol % | voice lol % | gaming lol % | cvideo lol % | bvideo lol % | tcp lol % | igame lol % | be lol % | gaming_heavy lol % | installs/h |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| best single safe (fixed) | 22 | -0.15 | -0.73 | 0 % | 0.0 | 0.0 | 0.0 | 0.0 | 0.7 | 0.0 | 0.0 | 100.0 | - | 0 |
| threshold rule (best setup per regime) | 22 | -0.14 | -0.72 | 0 % | 0.0 | 0.0 | 0.0 | 0.0 | 0.7 | 0.0 | 0.0 | 100.0 | - | 0 |
| UPF policy (argmax over safe setups, 10 s, confirm 2) | 22 | -6.11 | -3.26 | 0 % | 0.0 | 0.0 | 1.5 | 0.0 | 0.6 | 0.0 | 1.5 | 98.0 | - | 65 |
| emulated PCF policy (8 PCF-reach setups, 60 s) | 22 | -11.97 | -14.41 | 0 % | 0.0 | 0.0 | 0.0 | 1.8 | 3.2 | 0.3 | 8.8 | 98.3 | - | 49 |
| UPF policy, in-place switching + 3-point hysteresis (post-hoc, exploratory) | 22 | -0.15 | -0.74 | 0 % | 0.0 | 0.0 | 0.0 | 0.0 | 0.7 | 0.0 | 0.0 | 100.0 | - | 0 |
| emulated PCF policy at 10 s, confirm 2 (post-hoc: same interval as the UPF arm) | not run | | | |  |  |  |  |  |  |  |  |  | |
| FQI RL-UPF (sequential, installed at once; post-hoc) | not run | | | |  |  |  |  |  |  |  |  |  | |
| bandit RL-UPF (partial feedback, 10 s, confirm 2) | 22 | -71.38 | -54.64 | 50 % | 0.0 | 12.5 | 4.8 | 0.1 | 0.4 | 0.2 | 0.0 | 97.3 | - | 65 |
| bandit RL-PCF (partial feedback, 8 PCF-reach setups, 60 s) | not run | | | |  |  |  |  |  |  |  |  |  | |
| PPO RL-UPF (deep RL, 10 s) | 22 | -2.49 | -1.07 | 0 % | 0.0 | 0.0 | 0.3 | 0.1 | 0.8 | 0.0 | 0.0 | 93.8 | - | 147 |
| DQN RL-UPF (deep RL, 10 s) | 22 | -14.30 | -21.50 | 0 % | 0.0 | 0.0 | 0.0 | 0.0 | 0.1 | 0.5 | 20.9 | 100.0 | - | 0 |
| PPO RL-PCF (deep RL, 8 configurations, 10 s) | 22 | -14.89 | -24.47 | 0 % | 0.0 | 0.0 | 0.0 | 0.0 | 0.1 | 0.7 | 23.7 | 100.0 | - | 0 |
| DQN RL-PCF (deep RL, 8 configurations, 10 s) | 22 | -18.99 | -6.33 | 0 % | 0.0 | 0.0 | 5.4 | 0.1 | 1.0 | 0.0 | 1.1 | 97.2 | - | 115 |

### rho 1.0

| arm | windows | mean score (objective) | mean score7 (equal sum) | voice-violation windows | ptt lol % | voice lol % | gaming lol % | cvideo lol % | bvideo lol % | tcp lol % | igame lol % | be lol % | gaming_heavy lol % | installs/h |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| best single safe (fixed) | 22 | -42.69 | -24.81 | 0 % | 0.0 | 0.0 | 0.0 | 5.6 | 19.2 | 0.0 | 0.0 | 96.4 | - | 0 |
| threshold rule (best setup per regime) | 22 | -42.65 | -24.63 | 0 % | 0.0 | 0.0 | 0.0 | 5.9 | 18.8 | 0.0 | 0.0 | 96.6 | - | 16 |
| UPF policy (argmax over safe setups, 10 s, confirm 2) | 22 | -44.43 | -83.50 | 0 % | 0.0 | 0.0 | 0.1 | 2.5 | 13.1 | 26.4 | 38.1 | 94.7 | - | 65 |
| emulated PCF policy (8 PCF-reach setups, 60 s) | 22 | -82.42 | -129.12 | 0 % | 0.0 | 0.0 | 7.5 | 1.9 | 6.0 | 41.2 | 72.8 | 95.3 | - | 16 |
| UPF policy, in-place switching + 3-point hysteresis (post-hoc, exploratory) | 22 | -51.92 | -47.08 | 5 % | 0.2 | 0.2 | 0.2 | 4.8 | 16.1 | 5.7 | 9.5 | 96.1 | - | 33 |
| emulated PCF policy at 10 s, confirm 2 (post-hoc: same interval as the UPF arm) | not run | | | |  |  |  |  |  |  |  |  |  | |
| FQI RL-UPF (sequential, installed at once; post-hoc) | not run | | | |  |  |  |  |  |  |  |  |  | |
| bandit RL-UPF (partial feedback, 10 s, confirm 2) | 22 | -46.13 | -99.98 | 9 % | 0.0 | 2.3 | 0.9 | 0.3 | 2.3 | 26.0 | 60.3 | 90.3 | - | 49 |
| bandit RL-PCF (partial feedback, 8 PCF-reach setups, 60 s) | not run | | | |  |  |  |  |  |  |  |  |  | |
| PPO RL-UPF (deep RL, 10 s) | 22 | -42.66 | -24.64 | 0 % | 0.0 | 0.0 | 0.0 | 5.6 | 19.0 | 0.0 | 0.0 | 96.1 | - | 0 |
| DQN RL-UPF (deep RL, 10 s) | 22 | -34.14 | -94.54 | 0 % | 0.0 | 0.0 | 0.0 | 0.0 | 1.9 | 27.2 | 64.7 | 95.0 | - | 0 |
| PPO RL-PCF (deep RL, 8 configurations, 10 s) | 22 | -51.67 | -150.38 | 0 % | 0.0 | 0.0 | 0.0 | 0.0 | 10.3 | 56.7 | 83.3 | 100.0 | - | 0 |
| DQN RL-PCF (deep RL, 8 configurations, 10 s) | 22 | -54.12 | -147.86 | 0 % | 0.0 | 0.0 | 0.9 | 1.9 | 14.6 | 51.6 | 78.1 | 98.6 | - | 33 |

### rho 1.2

| arm | windows | mean score (objective) | mean score7 (equal sum) | voice-violation windows | ptt lol % | voice lol % | gaming lol % | cvideo lol % | bvideo lol % | tcp lol % | igame lol % | be lol % | gaming_heavy lol % | installs/h |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| best single safe (fixed) | 22 | -63.54 | -67.70 | 0 % | 0.0 | 0.1 | 0.0 | 18.7 | 48.9 | 0.1 | 0.0 | 100.0 | - | 0 |
| threshold rule (best setup per regime) | 22 | -63.40 | -67.01 | 0 % | 0.0 | 0.0 | 0.0 | 19.4 | 47.6 | 0.1 | 0.0 | 100.0 | - | 0 |
| UPF policy (argmax over safe setups, 10 s, confirm 2) | 22 | -72.02 | -164.64 | 0 % | 0.0 | 0.0 | 0.0 | 4.8 | 24.5 | 63.9 | 72.8 | 99.8 | - | 115 |
| emulated PCF policy (8 PCF-reach setups, 60 s) | 22 | -93.45 | -292.26 | 0 % | 0.0 | 0.1 | 0.0 | 0.8 | 91.5 | 100.0 | 100.0 | 100.0 | - | 0 |
| UPF policy, in-place switching + 3-point hysteresis (post-hoc, exploratory) | 22 | -75.90 | -88.61 | 5 % | 0.2 | 0.2 | 0.2 | 17.8 | 45.8 | 6.9 | 9.0 | 99.7 | - | 16 |
| emulated PCF policy at 10 s, confirm 2 (post-hoc: same interval as the UPF arm) | not run | | | |  |  |  |  |  |  |  |  |  | |
| FQI RL-UPF (sequential, installed at once; post-hoc) | not run | | | |  |  |  |  |  |  |  |  |  | |
| bandit RL-UPF (partial feedback, 10 s, confirm 2) | 22 | -64.82 | -84.35 | 0 % | 0.0 | 0.1 | 0.0 | 16.9 | 43.8 | 10.5 | 14.0 | 99.3 | - | 82 |
| bandit RL-PCF (partial feedback, 8 PCF-reach setups, 60 s) | not run | | | |  |  |  |  |  |  |  |  |  | |
| PPO RL-UPF (deep RL, 10 s) | 22 | -63.41 | -67.03 | 0 % | 0.0 | 0.0 | 0.0 | 18.5 | 48.5 | 0.1 | 0.0 | 100.0 | - | 0 |
| DQN RL-UPF (deep RL, 10 s) | 22 | -74.85 | -199.26 | 0 % | 0.0 | 0.1 | 0.0 | 1.0 | 14.3 | 85.3 | 98.7 | 100.0 | - | 0 |
| PPO RL-PCF (deep RL, 8 configurations, 10 s) | 22 | -93.29 | -291.45 | 0 % | 0.0 | 0.1 | 0.0 | 1.0 | 90.6 | 100.0 | 100.0 | 100.0 | - | 0 |
| DQN RL-PCF (deep RL, 8 configurations, 10 s) | 22 | -103.55 | -254.14 | 0 % | 0.0 | 0.1 | 2.4 | 18.3 | 88.6 | 72.7 | 72.7 | 99.4 | - | 196 |

### rho 1.4

| arm | windows | mean score (objective) | mean score7 (equal sum) | voice-violation windows | ptt lol % | voice lol % | gaming lol % | cvideo lol % | bvideo lol % | tcp lol % | igame lol % | be lol % | gaming_heavy lol % | installs/h |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| best single safe (fixed) | 22 | -70.62 | -103.12 | 0 % | 0.0 | 0.0 | 0.0 | 38.1 | 62.5 | 2.5 | 0.0 | 100.0 | - | 0 |
| threshold rule (best setup per regime) | 22 | -70.41 | -102.04 | 0 % | 0.0 | 0.0 | 0.0 | 37.1 | 62.2 | 2.8 | 0.0 | 100.0 | - | 0 |
| UPF policy (argmax over safe setups, 10 s, confirm 2) | 22 | -72.01 | -116.87 | 0 % | 0.0 | 0.0 | 0.0 | 34.2 | 62.2 | 11.3 | 7.6 | 99.9 | - | 16 |
| emulated PCF policy (8 PCF-reach setups, 60 s) | 22 | -95.23 | -301.16 | 0 % | 0.0 | 0.0 | 0.0 | 1.2 | 100.0 | 100.0 | 100.0 | 100.0 | - | 0 |
| UPF policy, in-place switching + 3-point hysteresis (post-hoc, exploratory) | 22 | -70.73 | -103.64 | 0 % | 0.0 | 0.0 | 0.0 | 38.1 | 63.2 | 2.4 | 0.0 | 100.0 | - | 0 |
| emulated PCF policy at 10 s, confirm 2 (post-hoc: same interval as the UPF arm) | not run | | | |  |  |  |  |  |  |  |  |  | |
| FQI RL-UPF (sequential, installed at once; post-hoc) | not run | | | |  |  |  |  |  |  |  |  |  | |
| bandit RL-UPF (partial feedback, 10 s, confirm 2) | 22 | -71.30 | -109.90 | 0 % | 0.0 | 0.0 | 0.0 | 36.4 | 61.8 | 7.0 | 3.6 | 99.5 | - | 98 |
| bandit RL-PCF (partial feedback, 8 PCF-reach setups, 60 s) | not run | | | |  |  |  |  |  |  |  |  |  | |
| PPO RL-UPF (deep RL, 10 s) | 22 | -70.40 | -102.01 | 0 % | 0.0 | 0.0 | 0.0 | 37.3 | 62.2 | 2.5 | 0.0 | 99.8 | - | 49 |
| DQN RL-UPF (deep RL, 10 s) | 22 | -84.62 | -248.11 | 0 % | 0.0 | 0.0 | 0.0 | 0.9 | 47.8 | 99.4 | 99.9 | 100.0 | - | 0 |
| PPO RL-PCF (deep RL, 8 configurations, 10 s) | 22 | -95.22 | -301.11 | 0 % | 0.0 | 0.0 | 0.0 | 1.1 | 100.0 | 100.0 | 100.0 | 100.0 | - | 0 |
| DQN RL-PCF (deep RL, 8 configurations, 10 s) | 22 | -120.99 | -251.52 | 0 % | 0.0 | 0.0 | 6.5 | 43.5 | 99.2 | 52.4 | 49.7 | 99.1 | - | 344 |

### Paired block-bootstrap 95 % CIs (arm minus reference, objective per window)

| arm | vs fixed | vs rule |
|---|---|---|
| threshold rule (best setup per regime) | +0.08 [+0.05, +0.11] (n 110) | +0.00 [+0.00, +0.00] (n 110) |
| threshold rule (best setup per regime) [rho 0.6] | -0.00 [-0.01, +0.01] (n 22) | +0.00 [+0.00, +0.00] (n 22) |
| threshold rule (best setup per regime) [rho 0.8] | +0.00 [-0.00, +0.01] (n 22) | +0.00 [+0.00, +0.00] (n 22) |
| threshold rule (best setup per regime) [rho 1.0] | +0.03 [+0.01, +0.05] (n 22) | +0.00 [+0.00, +0.00] (n 22) |
| threshold rule (best setup per regime) [rho 1.2] | +0.14 [+0.11, +0.17] (n 22) | +0.00 [+0.00, +0.00] (n 22) |
| threshold rule (best setup per regime) [rho 1.4] | +0.22 [+0.18, +0.26] (n 22) | +0.00 [+0.00, +0.00] (n 22) |
| UPF policy (argmax over safe setups, 10 s, confirm 2) | -3.58 [-6.51, -1.25] (n 110) | -3.66 [-6.59, -1.33] (n 110) |
| UPF policy (argmax over safe setups, 10 s, confirm 2) [rho 0.6] | -0.32 [-0.38, -0.29] (n 22) | -0.32 [-0.38, -0.29] (n 22) |
| UPF policy (argmax over safe setups, 10 s, confirm 2) [rho 0.8] | -5.96 [-14.32, -0.02] (n 22) | -5.96 [-14.32, -0.02] (n 22) |
| UPF policy (argmax over safe setups, 10 s, confirm 2) [rho 1.0] | -1.74 [-10.33, +5.88] (n 22) | -1.77 [-10.34, +5.85] (n 22) |
| UPF policy (argmax over safe setups, 10 s, confirm 2) [rho 1.2] | -8.48 [-10.90, -5.12] (n 22) | -8.62 [-11.04, -5.26] (n 22) |
| UPF policy (argmax over safe setups, 10 s, confirm 2) [rho 1.4] | -1.39 [-2.79, +0.02] (n 22) | -1.60 [-3.00, -0.20] (n 22) |
| emulated PCF policy (8 PCF-reach setups, 60 s) | -21.22 [-26.69, -16.24] (n 110) | -21.29 [-26.78, -16.29] (n 110) |
| emulated PCF policy (8 PCF-reach setups, 60 s) [rho 0.6] | -0.00 [-0.01, +0.01] (n 22) | -0.00 [-0.01, +0.00] (n 22) |
| emulated PCF policy (8 PCF-reach setups, 60 s) [rho 0.8] | -11.83 [-20.04, -3.76] (n 22) | -11.83 [-20.04, -3.76] (n 22) |
| emulated PCF policy (8 PCF-reach setups, 60 s) [rho 1.0] | -39.73 [-51.31, -28.20] (n 22) | -39.76 [-51.35, -28.24] (n 22) |
| emulated PCF policy (8 PCF-reach setups, 60 s) [rho 1.2] | -29.91 [-31.09, -28.80] (n 22) | -30.05 [-31.23, -28.93] (n 22) |
| emulated PCF policy (8 PCF-reach setups, 60 s) [rho 1.4] | -24.61 [-25.51, -23.65] (n 22) | -24.82 [-25.75, -23.85] (n 22) |
| UPF policy, in-place switching + 3-point hysteresis (post-hoc, exploratory) | -4.34 [-11.46, +0.43] (n 110) | -4.42 [-11.55, +0.35] (n 110) |
| UPF policy, in-place switching + 3-point hysteresis (post-hoc, exploratory) [rho 0.6] | +0.00 [-0.00, +0.01] (n 22) | +0.00 [-0.00, +0.00] (n 22) |
| UPF policy, in-place switching + 3-point hysteresis (post-hoc, exploratory) [rho 0.8] | -0.00 [-0.01, +0.00] (n 22) | -0.00 [-0.01, +0.00] (n 22) |
| UPF policy, in-place switching + 3-point hysteresis (post-hoc, exploratory) [rho 1.0] | -9.23 [-28.21, +4.55] (n 22) | -9.26 [-28.24, +4.53] (n 22) |
| UPF policy, in-place switching + 3-point hysteresis (post-hoc, exploratory) [rho 1.2] | -12.36 [-36.18, -0.04] (n 22) | -12.50 [-36.33, -0.18] (n 22) |
| UPF policy, in-place switching + 3-point hysteresis (post-hoc, exploratory) [rho 1.4] | -0.10 [-0.13, -0.06] (n 22) | -0.32 [-0.34, -0.29] (n 22) |
| emulated PCF policy at 10 s, confirm 2 (post-hoc: same interval as the UPF arm) | n/a | n/a |
| FQI RL-UPF (sequential, installed at once; post-hoc) | n/a | n/a |
| bandit RL-UPF (partial feedback, 10 s, confirm 2) | -15.33 [-30.68, -3.17] (n 110) | -15.41 [-30.74, -3.28] (n 110) |
| bandit RL-UPF (partial feedback, 10 s, confirm 2) [rho 0.6] | -0.00 [-0.01, +0.00] (n 22) | -0.00 [-0.01, +0.00] (n 22) |
| bandit RL-UPF (partial feedback, 10 s, confirm 2) [rho 0.8] | -71.24 [-110.40, -20.75] (n 22) | -71.24 [-110.40, -20.75] (n 22) |
| bandit RL-UPF (partial feedback, 10 s, confirm 2) [rho 1.0] | -3.44 [-17.39, +12.14] (n 22) | -3.48 [-17.43, +12.11] (n 22) |
| bandit RL-UPF (partial feedback, 10 s, confirm 2) [rho 1.2] | -1.28 [-2.84, -0.02] (n 22) | -1.42 [-2.98, -0.17] (n 22) |
| bandit RL-UPF (partial feedback, 10 s, confirm 2) [rho 1.4] | -0.67 [-1.37, +0.04] (n 22) | -0.89 [-1.58, -0.18] (n 22) |
| bandit RL-PCF (partial feedback, 8 PCF-reach setups, 60 s) | n/a | n/a |
| PPO RL-UPF (deep RL, 10 s) | -0.39 [-1.34, +0.10] (n 110) | -0.47 [-1.41, +0.01] (n 110) |
| PPO RL-UPF (deep RL, 10 s) [rho 0.6] | -0.00 [-0.00, +0.01] (n 22) | +0.00 [-0.00, +0.00] (n 22) |
| PPO RL-UPF (deep RL, 10 s) [rho 0.8] | -2.34 [-6.97, -0.01] (n 22) | -2.34 [-6.97, -0.01] (n 22) |
| PPO RL-UPF (deep RL, 10 s) [rho 1.0] | +0.03 [+0.01, +0.05] (n 22) | -0.00 [-0.02, +0.02] (n 22) |
| PPO RL-UPF (deep RL, 10 s) [rho 1.2] | +0.13 [+0.10, +0.16] (n 22) | -0.00 [-0.03, +0.02] (n 22) |
| PPO RL-UPF (deep RL, 10 s) [rho 1.4] | +0.22 [+0.19, +0.24] (n 22) | +0.00 [-0.04, +0.03] (n 22) |
| DQN RL-UPF (deep RL, 10 s) | -6.24 [-9.10, -3.00] (n 110) | -6.32 [-9.19, -3.06] (n 110) |
| DQN RL-UPF (deep RL, 10 s) [rho 0.6] | -0.29 [-0.33, -0.26] (n 22) | -0.29 [-0.33, -0.26] (n 22) |
| DQN RL-UPF (deep RL, 10 s) [rho 0.8] | -14.16 [-15.18, -13.07] (n 22) | -14.16 [-15.18, -13.07] (n 22) |
| DQN RL-UPF (deep RL, 10 s) [rho 1.0] | +8.55 [+2.70, +14.00] (n 22) | +8.52 [+2.68, +13.97] (n 22) |
| DQN RL-UPF (deep RL, 10 s) [rho 1.2] | -11.31 [-12.08, -10.43] (n 22) | -11.45 [-12.23, -10.56] (n 22) |
| DQN RL-UPF (deep RL, 10 s) [rho 1.4] | -14.00 [-14.50, -13.47] (n 22) | -14.21 [-14.72, -13.70] (n 22) |
| PPO RL-PCF (deep RL, 8 configurations, 10 s) | -15.67 [-19.25, -11.98] (n 110) | -15.75 [-19.35, -12.03] (n 110) |
| PPO RL-PCF (deep RL, 8 configurations, 10 s) [rho 0.6] | -0.29 [-0.33, -0.26] (n 22) | -0.29 [-0.33, -0.26] (n 22) |
| PPO RL-PCF (deep RL, 8 configurations, 10 s) [rho 0.8] | -14.75 [-16.03, -13.43] (n 22) | -14.75 [-16.03, -13.43] (n 22) |
| PPO RL-PCF (deep RL, 8 configurations, 10 s) [rho 1.0] | -8.98 [-14.97, -2.12] (n 22) | -9.01 [-14.98, -2.15] (n 22) |
| PPO RL-PCF (deep RL, 8 configurations, 10 s) [rho 1.2] | -29.75 [-31.07, -28.41] (n 22) | -29.89 [-31.21, -28.56] (n 22) |
| PPO RL-PCF (deep RL, 8 configurations, 10 s) [rho 1.4] | -24.60 [-25.50, -23.64] (n 22) | -24.81 [-25.74, -23.83] (n 22) |
| DQN RL-PCF (deep RL, 8 configurations, 10 s) | -24.13 [-30.70, -17.16] (n 110) | -24.21 [-30.81, -17.22] (n 110) |
| DQN RL-PCF (deep RL, 8 configurations, 10 s) [rho 0.6] | +0.00 [-0.00, +0.01] (n 22) | +0.00 [-0.00, +0.01] (n 22) |
| DQN RL-PCF (deep RL, 8 configurations, 10 s) [rho 0.8] | -18.85 [-34.45, -5.94] (n 22) | -18.85 [-34.44, -5.94] (n 22) |
| DQN RL-PCF (deep RL, 8 configurations, 10 s) [rho 1.0] | -11.43 [-17.98, -2.77] (n 22) | -11.46 [-18.04, -2.79] (n 22) |
| DQN RL-PCF (deep RL, 8 configurations, 10 s) [rho 1.2] | -40.01 [-47.19, -34.25] (n 22) | -40.15 [-47.32, -34.40] (n 22) |
| DQN RL-PCF (deep RL, 8 configurations, 10 s) [rho 1.4] | -50.36 [-56.45, -43.14] (n 22) | -50.58 [-56.67, -43.32] (n 22) |

## voice-video

### Overall

| arm | windows | mean score (objective) | mean score7 (equal sum) | voice-violation windows | ptt lol % | voice lol % | gaming lol % | cvideo lol % | bvideo lol % | tcp lol % | igame lol % | be lol % | gaming_heavy lol % | installs/h |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| best single safe (fixed) | 110 | -36.77 | -43.15 | 0 % | 0.0 | 0.0 | 0.0 | 20.4 | 31.6 | 3.5 | 0.0 | 100.0 | - | 0 |
| threshold rule (best setup per regime) | 110 | -37.14 | -42.27 | 0 % | 0.0 | 0.0 | 0.0 | 19.8 | 31.2 | 3.3 | 0.0 | 99.9 | - | 23 |
| UPF policy (argmax over safe setups, 10 s, confirm 2) | 110 | -29.93 | -80.35 | 0 % | 0.0 | 0.0 | 0.0 | 0.2 | 7.5 | 37.7 | 56.2 | 98.5 | - | 65 |
| emulated PCF policy (8 PCF-reach setups, 60 s) | 110 | -39.94 | -118.79 | 0 % | 0.0 | 0.0 | 0.0 | 1.0 | 32.7 | 49.8 | 65.2 | 98.2 | - | 20 |
| UPF policy, in-place switching + 3-point hysteresis (post-hoc, exploratory) | not run | | | |  |  |  |  |  |  |  |  |  | |
| emulated PCF policy at 10 s, confirm 2 (post-hoc: same interval as the UPF arm) | not run | | | |  |  |  |  |  |  |  |  |  | |
| FQI RL-UPF (sequential, installed at once; post-hoc) | not run | | | |  |  |  |  |  |  |  |  |  | |
| bandit RL-UPF (partial feedback, 10 s, confirm 2) | not run | | | |  |  |  |  |  |  |  |  |  | |
| bandit RL-PCF (partial feedback, 8 PCF-reach setups, 60 s) | not run | | | |  |  |  |  |  |  |  |  |  | |
| PPO RL-UPF (deep RL, 10 s) | 110 | -30.29 | -63.72 | 0 % | 0.0 | 0.0 | 0.0 | 12.6 | 17.6 | 15.4 | 32.6 | 89.1 | - | 236 |
| DQN RL-UPF (deep RL, 10 s) | 110 | -30.69 | -82.79 | 0 % | 0.0 | 0.0 | 0.0 | 0.0 | 6.8 | 37.9 | 59.5 | 99.6 | - | 0 |
| PPO RL-PCF (deep RL, 8 configurations, 10 s) | 110 | -39.88 | -119.39 | 0 % | 0.0 | 0.0 | 0.0 | 0.0 | 29.7 | 49.8 | 70.3 | 100.0 | - | 0 |
| DQN RL-PCF (deep RL, 8 configurations, 10 s) | 110 | -37.98 | -117.63 | 0 % | 0.0 | 0.0 | 0.0 | 0.0 | 29.7 | 49.8 | 68.9 | 98.4 | - | 10 |

### rho 0.6

| arm | windows | mean score (objective) | mean score7 (equal sum) | voice-violation windows | ptt lol % | voice lol % | gaming lol % | cvideo lol % | bvideo lol % | tcp lol % | igame lol % | be lol % | gaming_heavy lol % | installs/h |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| best single safe (fixed) | 22 | 0.00 | 0.00 | 0 % | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | 100.0 | - | 0 |
| threshold rule (best setup per regime) | 22 | 0.00 | 0.00 | 0 % | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | 100.0 | - | 0 |
| UPF policy (argmax over safe setups, 10 s, confirm 2) | 22 | -0.00 | -0.02 | 0 % | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | 97.9 | - | 49 |
| emulated PCF policy (8 PCF-reach setups, 60 s) | 22 | -0.00 | -0.00 | 0 % | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | 99.1 | - | 33 |
| UPF policy, in-place switching + 3-point hysteresis (post-hoc, exploratory) | not run | | | |  |  |  |  |  |  |  |  |  | |
| emulated PCF policy at 10 s, confirm 2 (post-hoc: same interval as the UPF arm) | not run | | | |  |  |  |  |  |  |  |  |  | |
| FQI RL-UPF (sequential, installed at once; post-hoc) | not run | | | |  |  |  |  |  |  |  |  |  | |
| bandit RL-UPF (partial feedback, 10 s, confirm 2) | not run | | | |  |  |  |  |  |  |  |  |  | |
| bandit RL-PCF (partial feedback, 8 PCF-reach setups, 60 s) | not run | | | |  |  |  |  |  |  |  |  |  | |
| PPO RL-UPF (deep RL, 10 s) | 22 | -0.03 | -0.15 | 0 % | 0.0 | 0.0 | 0.0 | 0.0 | 0.1 | 0.0 | 0.0 | 85.9 | - | 360 |
| DQN RL-UPF (deep RL, 10 s) | 22 | -0.03 | -0.14 | 0 % | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | 0.1 | 100.0 | - | 0 |
| PPO RL-PCF (deep RL, 8 configurations, 10 s) | 22 | -0.02 | -0.12 | 0 % | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | 0.1 | 100.0 | - | 0 |
| DQN RL-PCF (deep RL, 8 configurations, 10 s) | 22 | 0.00 | 0.00 | 0 % | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | 100.0 | - | 0 |

### rho 0.8

| arm | windows | mean score (objective) | mean score7 (equal sum) | voice-violation windows | ptt lol % | voice lol % | gaming lol % | cvideo lol % | bvideo lol % | tcp lol % | igame lol % | be lol % | gaming_heavy lol % | installs/h |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| best single safe (fixed) | 22 | -0.00 | -0.01 | 0 % | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | 100.0 | - | 0 |
| threshold rule (best setup per regime) | 22 | -0.00 | -0.01 | 0 % | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | 100.0 | - | 0 |
| UPF policy (argmax over safe setups, 10 s, confirm 2) | 22 | -1.12 | -1.05 | 0 % | 0.0 | 0.0 | 0.0 | 0.2 | 0.0 | 0.0 | 0.9 | 98.0 | - | 82 |
| emulated PCF policy (8 PCF-reach setups, 60 s) | 22 | -3.37 | -3.19 | 0 % | 0.0 | 0.0 | 0.0 | 0.3 | 0.1 | 0.0 | 3.1 | 94.9 | - | 49 |
| UPF policy, in-place switching + 3-point hysteresis (post-hoc, exploratory) | not run | | | |  |  |  |  |  |  |  |  |  | |
| emulated PCF policy at 10 s, confirm 2 (post-hoc: same interval as the UPF arm) | not run | | | |  |  |  |  |  |  |  |  |  | |
| FQI RL-UPF (sequential, installed at once; post-hoc) | not run | | | |  |  |  |  |  |  |  |  |  | |
| bandit RL-UPF (partial feedback, 10 s, confirm 2) | not run | | | |  |  |  |  |  |  |  |  |  | |
| bandit RL-PCF (partial feedback, 8 PCF-reach setups, 60 s) | not run | | | |  |  |  |  |  |  |  |  |  | |
| PPO RL-UPF (deep RL, 10 s) | 22 | -8.96 | -8.43 | 0 % | 0.0 | 0.0 | 0.0 | 0.0 | 0.1 | 0.1 | 8.6 | 86.3 | - | 344 |
| DQN RL-UPF (deep RL, 10 s) | 22 | -10.66 | -7.83 | 0 % | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | 8.0 | 100.0 | - | 0 |
| PPO RL-PCF (deep RL, 8 configurations, 10 s) | 22 | -11.01 | -9.61 | 0 % | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | 9.8 | 100.0 | - | 0 |
| DQN RL-PCF (deep RL, 8 configurations, 10 s) | 22 | -1.56 | -0.99 | 0 % | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | 0.7 | 94.3 | - | 49 |

### rho 1.0

| arm | windows | mean score (objective) | mean score7 (equal sum) | voice-violation windows | ptt lol % | voice lol % | gaming lol % | cvideo lol % | bvideo lol % | tcp lol % | igame lol % | be lol % | gaming_heavy lol % | installs/h |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| best single safe (fixed) | 22 | -43.12 | -22.43 | 0 % | 0.0 | 0.0 | 0.0 | 4.8 | 17.7 | 0.0 | 0.0 | 100.0 | - | 0 |
| threshold rule (best setup per regime) | 22 | -45.86 | -22.47 | 0 % | 0.0 | 0.0 | 0.0 | 5.3 | 17.2 | 0.0 | 0.0 | 99.0 | - | 115 |
| UPF policy (argmax over safe setups, 10 s, confirm 2) | 22 | -25.50 | -47.96 | 0 % | 0.0 | 0.0 | 0.0 | 0.7 | 2.9 | 1.6 | 40.7 | 99.6 | - | 65 |
| emulated PCF policy (8 PCF-reach setups, 60 s) | 22 | -36.45 | -95.90 | 0 % | 0.0 | 0.0 | 0.0 | 4.6 | 14.5 | 2.4 | 71.8 | 100.0 | - | 16 |
| UPF policy, in-place switching + 3-point hysteresis (post-hoc, exploratory) | not run | | | |  |  |  |  |  |  |  |  |  | |
| emulated PCF policy at 10 s, confirm 2 (post-hoc: same interval as the UPF arm) | not run | | | |  |  |  |  |  |  |  |  |  | |
| FQI RL-UPF (sequential, installed at once; post-hoc) | not run | | | |  |  |  |  |  |  |  |  |  | |
| bandit RL-UPF (partial feedback, 10 s, confirm 2) | not run | | | |  |  |  |  |  |  |  |  |  | |
| bandit RL-PCF (partial feedback, 8 PCF-reach setups, 60 s) | not run | | | |  |  |  |  |  |  |  |  |  | |
| PPO RL-UPF (deep RL, 10 s) | 22 | -20.32 | -51.60 | 0 % | 0.0 | 0.0 | 0.0 | 0.0 | 0.1 | 1.8 | 49.8 | 92.5 | - | 115 |
| DQN RL-UPF (deep RL, 10 s) | 22 | -20.44 | -52.18 | 0 % | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | 1.5 | 50.6 | 95.6 | - | 0 |
| PPO RL-PCF (deep RL, 8 configurations, 10 s) | 22 | -28.56 | -92.81 | 0 % | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | 2.4 | 92.2 | 100.0 | - | 0 |
| DQN RL-PCF (deep RL, 8 configurations, 10 s) | 22 | -28.56 | -92.78 | 0 % | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | 2.4 | 92.2 | 100.0 | - | 0 |

### rho 1.2

| arm | windows | mean score (objective) | mean score7 (equal sum) | voice-violation windows | ptt lol % | voice lol % | gaming lol % | cvideo lol % | bvideo lol % | tcp lol % | igame lol % | be lol % | gaming_heavy lol % | installs/h |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| best single safe (fixed) | 22 | -65.06 | -75.28 | 0 % | 0.0 | 0.0 | 0.0 | 27.2 | 47.2 | 1.0 | 0.0 | 100.0 | - | 0 |
| threshold rule (best setup per regime) | 22 | -64.86 | -74.31 | 0 % | 0.0 | 0.0 | 0.0 | 26.5 | 46.7 | 1.3 | 0.0 | 100.0 | - | 0 |
| UPF policy (argmax over safe setups, 10 s, confirm 2) | 22 | -45.34 | -139.22 | 0 % | 0.0 | 0.0 | 0.0 | 0.1 | 2.4 | 46.8 | 90.0 | 99.9 | - | 65 |
| emulated PCF policy (8 PCF-reach setups, 60 s) | 22 | -65.97 | -200.31 | 0 % | 0.0 | 0.0 | 0.0 | 0.1 | 14.7 | 85.5 | 100.0 | 100.0 | - | 0 |
| UPF policy, in-place switching + 3-point hysteresis (post-hoc, exploratory) | not run | | | |  |  |  |  |  |  |  |  |  | |
| emulated PCF policy at 10 s, confirm 2 (post-hoc: same interval as the UPF arm) | not run | | | |  |  |  |  |  |  |  |  |  | |
| FQI RL-UPF (sequential, installed at once; post-hoc) | not run | | | |  |  |  |  |  |  |  |  |  | |
| bandit RL-UPF (partial feedback, 10 s, confirm 2) | not run | | | |  |  |  |  |  |  |  |  |  | |
| bandit RL-PCF (partial feedback, 8 PCF-reach setups, 60 s) | not run | | | |  |  |  |  |  |  |  |  |  | |
| PPO RL-UPF (deep RL, 10 s) | 22 | -46.37 | -136.42 | 0 % | 0.0 | 0.0 | 0.0 | 1.9 | 4.9 | 43.7 | 85.1 | 99.8 | - | 213 |
| DQN RL-UPF (deep RL, 10 s) | 22 | -44.61 | -140.11 | 0 % | 0.0 | 0.0 | 0.0 | 0.1 | 2.0 | 47.5 | 90.6 | 100.0 | - | 0 |
| PPO RL-PCF (deep RL, 8 configurations, 10 s) | 22 | -65.91 | -200.00 | 0 % | 0.0 | 0.0 | 0.0 | 0.1 | 14.4 | 85.5 | 100.0 | 100.0 | - | 0 |
| DQN RL-PCF (deep RL, 8 configurations, 10 s) | 22 | -65.90 | -199.95 | 0 % | 0.0 | 0.0 | 0.0 | 0.0 | 14.5 | 85.4 | 100.0 | 100.0 | - | 0 |

### rho 1.4

| arm | windows | mean score (objective) | mean score7 (equal sum) | voice-violation windows | ptt lol % | voice lol % | gaming lol % | cvideo lol % | bvideo lol % | tcp lol % | igame lol % | be lol % | gaming_heavy lol % | installs/h |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| best single safe (fixed) | 22 | -75.65 | -118.02 | 0 % | 0.1 | 0.0 | 0.0 | 46.2 | 60.4 | 11.4 | 0.0 | 100.0 | - | 0 |
| threshold rule (best setup per regime) | 22 | -74.96 | -114.57 | 0 % | 0.1 | 0.0 | 0.0 | 44.4 | 59.8 | 10.4 | 0.0 | 100.0 | - | 0 |
| UPF policy (argmax over safe setups, 10 s, confirm 2) | 22 | -77.70 | -213.50 | 0 % | 0.1 | 0.0 | 0.0 | 0.1 | 22.9 | 90.9 | 99.7 | 100.0 | - | 65 |
| emulated PCF policy (8 PCF-reach setups, 60 s) | 22 | -93.91 | -294.57 | 0 % | 0.1 | 0.0 | 0.0 | 0.1 | 94.5 | 100.0 | 100.0 | 100.0 | - | 0 |
| UPF policy, in-place switching + 3-point hysteresis (post-hoc, exploratory) | not run | | | |  |  |  |  |  |  |  |  |  | |
| emulated PCF policy at 10 s, confirm 2 (post-hoc: same interval as the UPF arm) | not run | | | |  |  |  |  |  |  |  |  |  | |
| FQI RL-UPF (sequential, installed at once; post-hoc) | not run | | | |  |  |  |  |  |  |  |  |  | |
| bandit RL-UPF (partial feedback, 10 s, confirm 2) | not run | | | |  |  |  |  |  |  |  |  |  | |
| bandit RL-PCF (partial feedback, 8 PCF-reach setups, 60 s) | not run | | | |  |  |  |  |  |  |  |  |  | |
| PPO RL-UPF (deep RL, 10 s) | 22 | -75.76 | -121.99 | 0 % | 0.0 | 0.0 | 0.0 | 43.4 | 58.8 | 15.5 | 3.4 | 99.5 | - | 147 |
| DQN RL-UPF (deep RL, 10 s) | 22 | -77.74 | -213.68 | 0 % | 0.0 | 0.0 | 0.0 | 0.1 | 22.8 | 91.1 | 99.8 | 100.0 | - | 0 |
| PPO RL-PCF (deep RL, 8 configurations, 10 s) | 22 | -93.88 | -294.41 | 0 % | 0.0 | 0.0 | 0.0 | 0.1 | 94.3 | 100.0 | 100.0 | 100.0 | - | 0 |
| DQN RL-PCF (deep RL, 8 configurations, 10 s) | 22 | -93.88 | -294.41 | 0 % | 0.0 | 0.0 | 0.0 | 0.1 | 94.3 | 100.0 | 100.0 | 100.0 | - | 0 |

### Paired block-bootstrap 95 % CIs (arm minus reference, objective per window)

| arm | vs fixed | vs rule |
|---|---|---|
| threshold rule (best setup per regime) | -0.37 [-1.22, +0.22] (n 110) | +0.00 [+0.00, +0.00] (n 110) |
| threshold rule (best setup per regime) [rho 0.6] | +0.00 [+0.00, +0.00] (n 22) | +0.00 [+0.00, +0.00] (n 22) |
| threshold rule (best setup per regime) [rho 0.8] | +0.00 [+0.00, +0.00] (n 22) | +0.00 [+0.00, +0.00] (n 22) |
| threshold rule (best setup per regime) [rho 1.0] | -2.74 [-6.83, -0.01] (n 22) | +0.00 [+0.00, +0.00] (n 22) |
| threshold rule (best setup per regime) [rho 1.2] | +0.19 [+0.15, +0.22] (n 22) | +0.00 [+0.00, +0.00] (n 22) |
| threshold rule (best setup per regime) [rho 1.4] | +0.69 [+0.59, +0.77] (n 22) | +0.00 [+0.00, +0.00] (n 22) |
| UPF policy (argmax over safe setups, 10 s, confirm 2) | +6.83 [+3.47, +11.12] (n 110) | +7.20 [+3.59, +11.74] (n 110) |
| UPF policy (argmax over safe setups, 10 s, confirm 2) [rho 0.6] | -0.00 [-0.01, +0.00] (n 22) | -0.00 [-0.01, +0.00] (n 22) |
| UPF policy (argmax over safe setups, 10 s, confirm 2) [rho 0.8] | -1.12 [-3.23, -0.01] (n 22) | -1.12 [-3.23, -0.01] (n 22) |
| UPF policy (argmax over safe setups, 10 s, confirm 2) [rho 1.0] | +17.62 [+8.60, +25.93] (n 22) | +20.36 [+11.26, +29.06] (n 22) |
| UPF policy (argmax over safe setups, 10 s, confirm 2) [rho 1.2] | +19.71 [+13.79, +24.97] (n 22) | +19.52 [+13.59, +24.81] (n 22) |
| UPF policy (argmax over safe setups, 10 s, confirm 2) [rho 1.4] | -2.05 [-4.67, +0.47] (n 22) | -2.74 [-5.28, -0.31] (n 22) |
| emulated PCF policy (8 PCF-reach setups, 60 s) | -3.17 [-6.99, +1.00] (n 110) | -2.80 [-6.91, +1.65] (n 110) |
| emulated PCF policy (8 PCF-reach setups, 60 s) [rho 0.6] | -0.00 [-0.00, +0.00] (n 22) | -0.00 [-0.00, +0.00] (n 22) |
| emulated PCF policy (8 PCF-reach setups, 60 s) [rho 0.8] | -3.36 [-7.66, -0.61] (n 22) | -3.36 [-7.66, -0.61] (n 22) |
| emulated PCF policy (8 PCF-reach setups, 60 s) [rho 1.0] | +6.67 [-3.60, +16.89] (n 22) | +9.41 [-0.99, +20.33] (n 22) |
| emulated PCF policy (8 PCF-reach setups, 60 s) [rho 1.2] | -0.91 [-9.24, +7.24] (n 22) | -1.11 [-9.44, +7.07] (n 22) |
| emulated PCF policy (8 PCF-reach setups, 60 s) [rho 1.4] | -18.27 [-21.27, -15.46] (n 22) | -18.95 [-21.93, -16.24] (n 22) |
| UPF policy, in-place switching + 3-point hysteresis (post-hoc, exploratory) | n/a | n/a |
| emulated PCF policy at 10 s, confirm 2 (post-hoc: same interval as the UPF arm) | n/a | n/a |
| FQI RL-UPF (sequential, installed at once; post-hoc) | n/a | n/a |
| bandit RL-UPF (partial feedback, 10 s, confirm 2) | n/a | n/a |
| bandit RL-PCF (partial feedback, 8 PCF-reach setups, 60 s) | n/a | n/a |
| PPO RL-UPF (deep RL, 10 s) | +6.48 [+2.42, +11.24] (n 110) | +6.85 [+2.53, +11.82] (n 110) |
| PPO RL-UPF (deep RL, 10 s) [rho 0.6] | -0.03 [-0.04, -0.02] (n 22) | -0.03 [-0.04, -0.02] (n 22) |
| PPO RL-UPF (deep RL, 10 s) [rho 0.8] | -8.96 [-10.99, -6.14] (n 22) | -8.96 [-10.99, -6.14] (n 22) |
| PPO RL-UPF (deep RL, 10 s) [rho 1.0] | +22.80 [+13.66, +30.26] (n 22) | +25.54 [+16.99, +32.97] (n 22) |
| PPO RL-UPF (deep RL, 10 s) [rho 1.2] | +18.68 [+12.51, +24.78] (n 22) | +18.49 [+12.31, +24.59] (n 22) |
| PPO RL-UPF (deep RL, 10 s) [rho 1.4] | -0.11 [-0.89, +0.31] (n 22) | -0.80 [-1.53, -0.39] (n 22) |
| DQN RL-UPF (deep RL, 10 s) | +6.07 [+1.77, +10.92] (n 110) | +6.44 [+2.02, +11.47] (n 110) |
| DQN RL-UPF (deep RL, 10 s) [rho 0.6] | -0.03 [-0.04, -0.01] (n 22) | -0.03 [-0.04, -0.01] (n 22) |
| DQN RL-UPF (deep RL, 10 s) [rho 0.8] | -10.65 [-11.68, -9.17] (n 22) | -10.65 [-11.68, -9.17] (n 22) |
| DQN RL-UPF (deep RL, 10 s) [rho 1.0] | +22.69 [+13.48, +30.14] (n 22) | +25.42 [+16.84, +32.85] (n 22) |
| DQN RL-UPF (deep RL, 10 s) [rho 1.2] | +20.44 [+15.67, +24.93] (n 22) | +20.25 [+15.46, +24.75] (n 22) |
| DQN RL-UPF (deep RL, 10 s) [rho 1.4] | -2.09 [-4.71, +0.44] (n 22) | -2.77 [-5.33, -0.33] (n 22) |
| PPO RL-PCF (deep RL, 8 configurations, 10 s) | -3.11 [-7.08, +1.47] (n 110) | -2.74 [-6.90, +2.06] (n 110) |
| PPO RL-PCF (deep RL, 8 configurations, 10 s) [rho 0.6] | -0.02 [-0.03, -0.01] (n 22) | -0.02 [-0.03, -0.01] (n 22) |
| PPO RL-PCF (deep RL, 8 configurations, 10 s) [rho 0.8] | -11.01 [-12.09, -9.47] (n 22) | -11.01 [-12.09, -9.47] (n 22) |
| PPO RL-PCF (deep RL, 8 configurations, 10 s) [rho 1.0] | +14.56 [+5.87, +21.27] (n 22) | +17.30 [+9.54, +23.92] (n 22) |
| PPO RL-PCF (deep RL, 8 configurations, 10 s) [rho 1.2] | -0.85 [-9.10, +7.27] (n 22) | -1.05 [-9.30, +7.08] (n 22) |
| PPO RL-PCF (deep RL, 8 configurations, 10 s) [rho 1.4] | -18.23 [-21.27, -15.42] (n 22) | -18.92 [-21.92, -16.18] (n 22) |
| DQN RL-PCF (deep RL, 8 configurations, 10 s) | -1.21 [-5.06, +3.10] (n 110) | -0.84 [-4.96, +3.73] (n 110) |
| DQN RL-PCF (deep RL, 8 configurations, 10 s) [rho 0.6] | +0.00 [+0.00, +0.00] (n 22) | +0.00 [+0.00, +0.00] (n 22) |
| DQN RL-PCF (deep RL, 8 configurations, 10 s) [rho 0.8] | -1.56 [-3.57, -0.00] (n 22) | -1.56 [-3.57, -0.00] (n 22) |
| DQN RL-PCF (deep RL, 8 configurations, 10 s) [rho 1.0] | +14.57 [+5.88, +21.28] (n 22) | +17.30 [+9.55, +23.92] (n 22) |
| DQN RL-PCF (deep RL, 8 configurations, 10 s) [rho 1.2] | -0.84 [-9.12, +7.27] (n 22) | -1.04 [-9.31, +7.11] (n 22) |
| DQN RL-PCF (deep RL, 8 configurations, 10 s) [rho 1.4] | -18.23 [-21.28, -15.43] (n 22) | -18.92 [-21.92, -16.18] (n 22) |

## Limits

- 20-minute runs, one repetition per arm and distribution unless stated: only large differences count. Frozen policy, no online learning. The PCF arm is emulated (same model, 8 setups, 60-s decisions). The rates are scaled along the ramp with the flow set fixed; guaranteed rates are the rates at intensity 1.0, so above it every flow exceeds its guarantee. Conversational and buffered video use synthetic frame-size models (lognormal), not traces.

## What did not finish

- 2026-10-21 00:57:56: skip smoke7: tunnels 6 < 20
- 2026-10-21 00:58:00: skip smoke7: tunnels 6 < 20
