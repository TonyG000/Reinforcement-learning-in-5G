# Per-decision overhead of the deep RL controller on the testbed host (2026-11-05 17:24:16, 1-min load 1.5)

Observations rebuilt from the scheduler samples of `live7_dqn_voice-video_dqn_upf_seed0_best__r1__20261105_085100` (2422 samples at 0.5 s); one BLAS thread; 1000 calls each.

| step | calls | mean ms | p50 ms | p95 ms | max ms |
|---|---|---|---|---|---|
| scheduler read, `psctl stats` inside the UPF pod | 1000 | 1.626 | 1.057 | 2.888 | 11.537 |
| scheduler read, full kubectl exec round trip from the host | 100 | 101.552 | 99.773 | 129.126 | 140.015 |
| observation build (30-s window rates, 19 + 21 + 8 features) | 1000 | 0.460 | 0.455 | 0.480 | 3.862 |
| PPO inference (MlpPolicy 128x128, deterministic) | 1000 | 0.147 | 0.146 | 0.152 | 0.188 |
| DQN inference (MlpPolicy 256x256, argmax over 528) | 1000 | 0.050 | 0.050 | 0.053 | 0.067 |

The deployed controller streams `psctl stats` every 0.5 s through one long-lived exec, so the per-decision cost is the in-pod read; the round trip is what a controller that opened a new exec per decision would pay.
