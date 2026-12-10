# DQN testbed rows, exported from the stored runs (penalty per 10-s window, lower is better; 22 windows per load level, 110 per run)

## Penalty by intensity

| distribution | arm | 0.6 | 0.8 | 1.0 | 1.2 | 1.4 | mean |
|---|---|---|---|---|---|---|---|
| balanced | fixed | 0.0 | 34.6 | 88.9 | 111.5 | 136.8 | 74.4 |
| balanced | rule | 0.0 | 22.9 | 59.7 | 99.3 | 127.2 | 61.8 |
| balanced | DQN RL-PCF | 0.1 | 17.1 | 52.8 | 82.9 | 103.0 | 51.2 |
| balanced | DQN RL-UPF | 0.1 | 14.2 | 32.1 | 60.9 | 83.6 | 38.2 |
| gaming-heavy | fixed | -0.0 | 0.0 | 52.0 | 103.4 | 119.1 | 54.9 |
| gaming-heavy | rule | -0.0 | 0.0 | 52.9 | 109.6 | 118.1 | 56.1 |
| gaming-heavy | DQN RL-PCF | 0.0 | 9.8 | 49.2 | 110.2 | 146.2 | 63.1 |
| gaming-heavy | DQN RL-UPF | 0.0 | 7.9 | 30.7 | 77.8 | 114.3 | 46.2 |
| video-heavy | fixed | 0.0 | 0.1 | 42.7 | 63.5 | 70.6 | 35.4 |
| video-heavy | rule | 0.0 | 0.1 | 42.7 | 63.4 | 70.4 | 35.3 |
| video-heavy | DQN RL-PCF | 0.0 | 19.0 | 54.1 | 103.6 | 121.0 | 59.5 |
| video-heavy | DQN RL-UPF | 0.3 | 14.3 | 34.1 | 74.9 | 84.6 | 41.6 |
| voice-video | fixed | -0.0 | 0.0 | 43.1 | 65.1 | 75.6 | 36.8 |
| voice-video | rule | -0.0 | 0.0 | 45.9 | 64.9 | 75.0 | 37.1 |
| voice-video | DQN RL-PCF | -0.0 | 1.6 | 28.6 | 65.9 | 93.9 | 38.0 |
| voice-video | DQN RL-UPF | 0.0 | 10.7 | 20.4 | 44.6 | 77.7 | 30.7 |
| mean of four | fixed | 0.0 | 8.7 | 56.7 | 85.9 | 100.5 | 50.4 |
| mean of four | rule | 0.0 | 5.8 | 50.3 | 84.3 | 97.7 | 47.6 |
| mean of four | DQN RL-PCF | 0.0 | 11.9 | 46.2 | 90.6 | 116.0 | 52.9 |
| mean of four | DQN RL-UPF | 0.1 | 11.8 | 29.4 | 64.5 | 90.1 | 39.2 |

## Per-class late-or-lost % over the 110 scored windows

| distribution | arm | ptt | voice | gaming | cvideo | bvideo | tcp | igame | be |
|---|---|---|---|---|---|---|---|---|---|
| balanced | fixed | 0.0 | 0.0 | 14.8 | 18.0 | 34.2 | 10.3 | 0.0 | 87.9 |
| balanced | rule | 0.0 | 0.0 | 6.3 | 17.8 | 34.0 | 9.0 | 0.0 | 87.5 |
| balanced | DQN RL-PCF | 0.0 | 0.0 | 0.3 | 0.7 | 41.4 | 61.7 | 73.6 | 82.3 |
| balanced | DQN RL-UPF | 0.0 | 0.0 | 0.0 | 0.4 | 14.4 | 46.6 | 65.5 | 83.6 |
| gaming-heavy | fixed | 0.0 | 0.0 | 25.4 | 4.8 | 15.5 | 0.0 | 0.0 | 95.8 |
| gaming-heavy | rule | 0.0 | 0.0 | 22.9 | 5.2 | 15.3 | 0.0 | 0.0 | 94.6 |
| gaming-heavy | DQN RL-PCF | 0.0 | 0.0 | 16.6 | 19.2 | 43.0 | 41.1 | 47.8 | 93.4 |
| gaming-heavy | DQN RL-UPF | 0.0 | 0.0 | 0.0 | 8.8 | 25.9 | 45.1 | 55.8 | 94.6 |
| video-heavy | fixed | 0.0 | 0.0 | 0.0 | 16.3 | 33.2 | 0.7 | 0.0 | 99.7 |
| video-heavy | rule | 0.0 | 0.0 | 0.0 | 16.2 | 32.6 | 0.8 | 0.0 | 99.7 |
| video-heavy | DQN RL-PCF | 0.0 | 0.0 | 3.4 | 16.9 | 52.0 | 42.8 | 45.0 | 99.0 |
| video-heavy | DQN RL-UPF | 0.0 | 0.0 | 0.0 | 0.5 | 17.2 | 54.4 | 65.2 | 99.5 |
| voice-video | fixed | 0.0 | 0.0 | 0.0 | 20.4 | 31.6 | 3.5 | 0.0 | 100.0 |
| voice-video | rule | 0.0 | 0.0 | 0.0 | 19.8 | 31.2 | 3.3 | 0.0 | 99.9 |
| voice-video | DQN RL-PCF | 0.0 | 0.0 | 0.0 | 0.0 | 29.7 | 49.8 | 68.9 | 98.4 |
| voice-video | DQN RL-UPF | 0.0 | 0.0 | 0.0 | 0.0 | 6.8 | 37.9 | 59.5 | 99.6 |

## Checkpoints used by the DQN testbed arms

- DQN RL-UPF: seed 0, checkpoint at 147,460 decisions (3072 rollouts, 410 h of traffic), held-out penalty 46.5; the best checkpoint at the time of the runs (07:48 to 09:11); its file was later overwritten by the extension, see DECISIONS7 34.
- DQN RL-PCF: seed 2, checkpoint at 282,624 decisions (5888 rollouts, 785 h of traffic), held-out penalty 46.3; frozen copy results/v7/ppo/dqn_pcf_seed2_best_testbed.zip, stored as policy.zip in each run folder.
