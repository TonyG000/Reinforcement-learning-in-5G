# Per-decision overhead of the deep RL controller on the testbed host (2026-11-05 14:06:31, 1-min load 18.8)

Observations rebuilt from the scheduler samples of `live7_dqn_voice-video_dqn_upf_seed0_best__r1__20261105_085100` (2422 samples at 0.5 s); one BLAS thread; 1000 calls each.

| step | calls | mean ms | p50 ms | p95 ms | max ms |
|---|---|---|---|---|---|
| scheduler read, `psctl stats` inside the UPF pod | 1000 | 1.001 | 0.904 | 1.344 | 7.183 |
| scheduler read, full kubectl exec round trip from the host | 100 | 104.884 | 98.447 | 150.661 | 217.327 |
| observation build (30-s window rates, 19 + 21 + 8 features) | 1000 | 1.114 | 1.173 | 1.274 | 7.005 |
| PPO inference (MlpPolicy 128x128, deterministic) | 1000 | 0.721 | 0.724 | 0.751 | 0.945 |
| DQN inference (MlpPolicy 256x256, argmax over 528) | 1000 | 0.142 | 0.134 | 0.210 | 0.902 |

The deployed controller streams `psctl stats` every 0.5 s through one long-lived exec, so the per-decision cost is the in-pod read; the round trip is what a controller that opened a new exec per decision would pay.
