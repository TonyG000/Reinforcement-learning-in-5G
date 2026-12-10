# UPF-side overhead of the deep RL controller (balanced distribution, 5 minutes per cell, first 20 s excluded)

UPF pod CPU from the pod cgroup's cpu.stat on the host (5-s deltas); RTT from the first UE tunnel to the traffic sender (1 Hz), halved. 'No agent' = the fixed configuration installed once, no scheduler sampling, no decisions; 'telemetry only' = the same fixed configuration with the controller loop running (scheduler read every 0.5 s, a decision every 10 s that keeps the configuration), i.e. the controller's own cost; 'agent' = the DQN RL-UPF policy as deployed (its reads, decisions and installs, and the configurations it chooses).

| intensity | condition | UPF CPU mean (millicores) | UPF CPU p95 | RTT/2 mean (ms) | RTT/2 p50 | RTT/2 p95 | RTT/2 max | pings | installs | run score |
|---|---|---|---|---|---|---|---|---|---|---|
| 0.8 | no agent | 60 | 71 | 1.13 | 1.12 | 1.49 | 2.38 | 326 | 0 | -13.3 |
| 0.8 | telemetry only | 75 | 92 | 1.10 | 1.08 | 1.56 | 2.31 | 326 | 0 | -13.3 |
| 0.8 | DQN RL-UPF agent | 73 | 86 | 1.12 | 1.07 | 1.68 | 3.33 | 306 | 10 | -96.6 |
| 1.0 | no agent | 62 | 73 | 1.16 | 1.16 | 1.59 | 2.21 | 326 | 0 | -54.0 |
| 1.0 | telemetry only | 75 | 91 | 1.10 | 1.10 | 1.46 | 1.73 | 326 | 0 | -54.0 |
| 1.0 | DQN RL-UPF agent | 75 | 90 | 1.15 | 1.14 | 1.53 | 2.12 | 326 | 4 | -90.1 |
| 1.2 | no agent | 66 | 77 | 1.15 | 1.14 | 1.52 | 2.35 | 326 | 0 | -104.0 |
| 1.2 | telemetry only | 80 | 94 | 1.09 | 1.07 | 1.50 | 1.95 | 326 | 0 | -103.9 |
| 1.2 | DQN RL-UPF agent | 79 | 92 | 1.10 | 1.09 | 1.48 | 1.95 | 326 | 1 | -117.1 |
