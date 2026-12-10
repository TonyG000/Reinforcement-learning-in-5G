# Sensitivity of the testbed result to beta (re-scored from the logged per-window, per-class late-or-lost percentages; no new runs)

P_t(beta) = sum_k V_k 1[m_kt > theta_k] + beta sum_{k in K'} m_kt, K' = gaming, conversational video, buffered video, TCP, interactive gaming; thresholds and V_k as in the paper. Penalty per 10-s window, lower is better, 110 windows per run; fixed and rule runs of 21 Oct, deep RL runs of 5 Nov (the latest stored run per distribution and arm). CI = paired 95 % block bootstrap (blocks of 3 windows, 2000 resamples) of the UPF-minus-PCF difference on the same windows; 'pooled' concatenates the four distributions (440 windows).

## DQN

| beta | fixed | rule | RL-PCF | RL-UPF | UPF minus PCF, mean of four | pooled 95 % CI | reduction UPF vs PCF | ranking (best first) | per-distribution UPF minus PCF [CI] |
|---|---|---|---|---|---|---|---|---|---|
| 0.0 | 41.5 | 39.3 | 26.3 | 18.7 | -7.6 | [-9.9, -5.5] | -29 % | DQN RL-UPF > DQN RL-PCF > rule > fixed | balanced -4.5 [-7.2, -2.2]; gaming-heavy -11.5 [-16.1, -6.8]; video-heavy -14.1 [-19.7, -8.4]; voice-video -0.3 [-2.4, +1.5] |
| 0.05 | 43.7 | 41.3 | 33.0 | 23.8 | -9.1 | [-11.5, -7.0] | -28 % | DQN RL-UPF > DQN RL-PCF > rule > fixed | balanced -6.6 [-9.5, -4.0]; gaming-heavy -12.9 [-17.6, -8.0]; video-heavy -15.0 [-20.7, -9.4]; voice-video -2.1 [-4.4, +0.1] |
| 0.1 | 45.9 | 43.4 | 39.6 | 28.9 | -10.7 | [-13.1, -8.5] | -27 % | DQN RL-UPF > DQN RL-PCF > rule > fixed | balanced -8.7 [-11.9, -5.8]; gaming-heavy -14.2 [-19.2, -9.2]; video-heavy -16.0 [-21.6, -10.3]; voice-video -3.8 [-6.6, -1.2] |
| 0.2 | 50.4 | 47.6 | 52.9 | 39.2 | -13.8 | [-16.4, -11.4] | -26 % | DQN RL-UPF > rule > fixed > DQN RL-PCF | balanced -13.0 [-17.0, -9.3]; gaming-heavy -16.9 [-22.5, -11.2]; video-heavy -17.9 [-23.7, -12.0]; voice-video -7.3 [-11.0, -3.6] |
| 0.5 | 63.7 | 60.1 | 92.9 | 69.8 | -23.0 | [-26.8, -19.4] | -25 % | rule > fixed > DQN RL-UPF > DQN RL-PCF | balanced -25.8 [-32.4, -19.4]; gaming-heavy -25.0 [-33.6, -17.0]; video-heavy -23.6 [-31.1, -16.2]; voice-video -17.7 [-24.5, -11.0] |
| 1.0 | 85.9 | 80.9 | 159.4 | 120.9 | -38.5 | [-44.6, -32.3] | -24 % | rule > fixed > DQN RL-UPF > DQN RL-PCF | balanced -47.1 [-58.5, -35.8]; gaming-heavy -38.6 [-53.6, -26.1]; video-heavy -33.1 [-45.4, -22.0]; voice-video -35.2 [-47.2, -22.9] |

## PPO

| beta | fixed | rule | RL-PCF | RL-UPF | UPF minus PCF, mean of four | pooled 95 % CI | reduction UPF vs PCF | ranking (best first) | per-distribution UPF minus PCF [CI] |
|---|---|---|---|---|---|---|---|---|---|
| 0.0 | 41.5 | 39.3 | 21.9 | 39.9 | +18.0 | [+14.1, +22.0] | +83 % | PPO RL-PCF > rule > PPO RL-UPF > fixed | balanced +41.6 [+31.5, +51.8]; gaming-heavy +21.3 [+14.8, +27.8]; video-heavy +7.7 [+4.3, +11.2]; voice-video +1.5 [-1.3, +4.0] |
| 0.05 | 43.7 | 41.3 | 29.0 | 42.4 | +13.3 | [+9.7, +17.1] | +46 % | PPO RL-PCF > rule > PPO RL-UPF > fixed | balanced +37.2 [+27.8, +46.5]; gaming-heavy +15.4 [+9.9, +21.2]; video-heavy +1.9 [-0.5, +4.4]; voice-video -1.2 [-3.5, +0.6] |
| 0.1 | 45.9 | 43.4 | 36.2 | 44.8 | +8.6 | [+5.1, +12.2] | +24 % | PPO RL-PCF > rule > PPO RL-UPF > fixed | balanced +32.8 [+24.0, +41.3]; gaming-heavy +9.5 [+4.3, +15.0]; video-heavy -3.8 [-5.9, -1.8]; voice-video -4.0 [-6.1, -2.4] |
| 0.2 | 50.4 | 47.6 | 50.5 | 49.7 | -0.8 | [-4.4, +2.8] | -2 % | rule > PPO RL-UPF > fixed > PPO RL-PCF | balanced +23.9 [+16.8, +30.8]; gaming-heavy -2.4 [-8.3, +4.2]; video-heavy -15.3 [-19.1, -11.5]; voice-video -9.6 [-12.6, -6.9] |
| 0.5 | 63.7 | 60.1 | 93.6 | 64.4 | -29.2 | [-35.3, -23.2] | -31 % | rule > fixed > PPO RL-UPF > PPO RL-PCF | balanced -2.8 [-8.2, +3.1]; gaming-heavy -37.9 [-52.3, -22.7]; video-heavy -49.7 [-62.0, -37.6]; voice-video -26.3 [-34.8, -17.4] |
| 1.0 | 85.9 | 80.9 | 165.3 | 88.9 | -76.4 | [-88.9, -64.1] | -46 % | rule > fixed > PPO RL-UPF > PPO RL-PCF | balanced -47.2 [-60.5, -33.6]; gaming-heavy -97.0 [-127.8, -64.2]; video-heavy -107.1 [-134.2, -80.2]; voice-video -54.1 [-73.1, -35.2] |

