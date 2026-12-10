# UPF-side overhead of the deep RL controller (balanced distribution, 5 minutes per cell, first 20 s excluded)

UPF pod CPU from the pod cgroup's cpu.stat on the host (5-s deltas); RTT from the first UE tunnel to the traffic sender (1 Hz), halved. 'No agent' = the fixed configuration installed once, no scheduler sampling, no decisions; 'telemetry only' = the same fixed configuration with the controller loop running (scheduler read every 0.5 s, a decision every 10 s that keeps the configuration), i.e. the controller's own cost; 'agent' = the DQN RL-UPF policy as deployed (its reads, decisions and installs, and the configurations it chooses).

| intensity | condition | UPF CPU mean (millicores) | UPF CPU p95 | RTT/2 mean (ms) | RTT/2 p50 | RTT/2 p95 | RTT/2 max | pings | installs | run score |
|---|---|---|---|---|---|---|---|---|---|---|
| 0.8 | no agent | 44 | 50 | 0.94 | 0.93 | 1.31 | 2.40 | 326 | 0 | None |
| 0.8 | telemetry only | 24 | 58 | 1.28 | 1.28 | 1.46 | 2.07 | 326 | 0 | -13.2 |
| 0.8 | DQN RL-UPF agent | 51 | 58 | 0.97 | 0.96 | 1.34 | 2.83 | 303 | 10 | None |
| 1.0 | no agent | 43 | 50 | 1.00 | 1.00 | 1.35 | 1.95 | 326 | 0 | None |
| 1.0 | telemetry only | 10 | 54 | 1.43 | 1.28 | 2.54 | 4.18 | 326 | 0 | -54.0 |
| 1.0 | DQN RL-UPF agent | 51 | 59 | 0.98 | 0.98 | 1.29 | 1.89 | 324 | 4 | None |
| 1.2 | no agent | 48 | 57 | 0.99 | 0.98 | 1.33 | 2.65 | 326 | 0 | None |
| 1.2 | telemetry only | 17 | 61 | 1.31 | 1.31 | 1.47 | 2.06 | 326 | 0 | -103.7 |
| 1.2 | DQN RL-UPF agent | 32 | 64 | 1.28 | 1.29 | 1.50 | 3.73 | 326 | 1 | None |
