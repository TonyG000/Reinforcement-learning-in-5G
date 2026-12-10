# SLA violations during learning (per 100 decisions; sampled run flags of the installed setup)

| method | gap | H | voice violations | best-effort starvations | fallback triggers | switches per hour | mask override rate |
|---|---|---|---|---|---|---|---|
| M1 frozen offline selector | G0 | 360 | 0.00 | 9.15 | 0.0 | 4.5 | – |
| M1 frozen offline selector | G1:0.5 | 360 | 0.00 | 9.15 | 0.0 | 4.5 | – |
| M1 frozen offline selector | G1:1.8 | 360 | 0.00 | 9.15 | 0.0 | 4.5 | – |
| M1 frozen offline selector | G2:0.5 | 360 | 0.00 | 9.15 | 0.0 | 4.5 | – |
| M1 frozen offline selector | G2:1.0 | 360 | 0.00 | 9.15 | 0.0 | 4.5 | – |
| M2 PPO cold start (masked, 528) | G0 | 360 | 0.00 | 6.65 | 0.0 | 357.0 | 0.000 |
| M2 PPO cold start (masked, 528) | G1:0.5 | 360 | 0.00 | 6.65 | 0.0 | 357.0 | 0.000 |
| M2 PPO cold start (masked, 528) | G1:1.8 | 360 | 0.00 | 6.64 | 0.0 | 357.1 | 0.000 |
| M2 PPO cold start (masked, 528) | G1:1.8 | 1080 | 0.00 | 7.65 | 0.0 | 357.7 | 0.000 |
| M2 PPO cold start (masked, 528) | G2:0.5 | 360 | 0.00 | 6.65 | 0.0 | 357.1 | 0.000 |
| M2 PPO cold start (masked, 528) | G2:1.0 | 360 | 0.00 | 6.64 | 0.0 | 357.1 | 0.000 |
| M2 PPO cold start (masked, 528) | G2:1.0 | 1080 | 0.00 | 7.48 | 0.0 | 357.6 | 0.000 |
| M3 PPO warm start (masked, 528) | G0 | 360 | 0.00 | 8.16 | 0.0 | 79.2 | 0.000 |
| M3 PPO warm start (masked, 528) | G1:0.5 | 360 | 0.00 | 8.13 | 0.0 | 79.5 | 0.000 |
| M3 PPO warm start (masked, 528) | G1:1.8 | 360 | 0.00 | 8.12 | 0.0 | 79.3 | 0.000 |
| M3 PPO warm start (masked, 528) | G1:1.8 | 1080 | 0.00 | 9.23 | 0.0 | 77.5 | 0.000 |
| M3 PPO warm start (masked, 528) | G2:0.5 | 360 | 0.00 | 8.16 | 0.0 | 79.3 | 0.000 |
| M3 PPO warm start (masked, 528) | G2:1.0 | 360 | 0.00 | 8.12 | 0.0 | 79.1 | 0.000 |
| M3 PPO warm start (masked, 528) | G2:1.0 | 1080 | 0.00 | 9.19 | 0.0 | 78.4 | 0.000 |
| M3 with kappa = 1 (switch penalty) | G1:1.8 | 360 | 0.00 | 8.15 | 0.0 | 77.8 | 0.000 |
| M3 with kappa = 1 (switch penalty) | G2:1.0 | 360 | 0.00 | 8.19 | 0.0 | 78.0 | 0.000 |
| M3 with lag = 1 | G1:1.8 | 360 | 0.00 | 8.34 | 0.0 | 79.0 | 0.000 |
| M3 with lag = 1 | G2:1.0 | 360 | 0.00 | 8.34 | 0.0 | 78.6 | 0.000 |
| M3 without the mask | G1:1.8 | 360 | 0.00 | 8.14 | 0.0 | 81.2 | – |
| M3 without the mask | G2:1.0 | 360 | 0.00 | 8.13 | 0.0 | 80.7 | – |
| M4 = M3 + safe fallback | G0 | 360 | 0.00 | 2.64 | 9.5 | 61.2 | 0.000 |
| M4 = M3 + safe fallback | G1:0.5 | 360 | 0.00 | 2.63 | 9.5 | 61.7 | 0.000 |
| M4 = M3 + safe fallback | G1:1.8 | 360 | 0.00 | 2.63 | 9.5 | 61.6 | 0.000 |
| M4 = M3 + safe fallback | G2:0.5 | 360 | 0.00 | 2.62 | 9.4 | 61.4 | 0.000 |
| M4 = M3 + safe fallback | G2:1.0 | 360 | 0.00 | 2.63 | 9.5 | 61.3 | 0.000 |
| M5 PCF-reach warm start (8 setups, drop-late default) | G0 | 360 | 0.00 | 8.91 | 0.0 | 7.0 | 0.000 |
| M5 PCF-reach warm start (8 setups, drop-late default) | G1:0.5 | 360 | 0.00 | 8.92 | 0.0 | 7.0 | 0.000 |
| M5 PCF-reach warm start (8 setups, drop-late default) | G1:1.8 | 360 | 0.00 | 8.92 | 0.0 | 7.0 | 0.000 |
| M5 PCF-reach warm start (8 setups, drop-late default) | G2:0.5 | 360 | 0.00 | 8.91 | 0.0 | 7.1 | 0.000 |
| M5 PCF-reach warm start (8 setups, drop-late default) | G2:1.0 | 360 | 0.00 | 8.91 | 0.0 | 7.1 | 0.000 |
| M6 LinUCB (ridge prior) | G0 | 360 | 0.00 | 4.64 | 0.0 | 50.3 | – |
| M6 LinUCB (ridge prior) | G1:0.5 | 360 | 0.00 | 4.56 | 0.0 | 50.4 | – |
| M6 LinUCB (ridge prior) | G1:1.8 | 360 | 0.00 | 3.69 | 0.0 | 57.2 | – |
| M6 LinUCB (ridge prior) | G2:0.5 | 360 | 0.00 | 5.03 | 0.0 | 49.2 | – |
| M6 LinUCB (ridge prior) | G2:1.0 | 360 | 0.00 | 4.64 | 0.0 | 48.2 | – |
| M7 eps-greedy 0.05 on the selector | G0 | 360 | 0.00 | 8.42 | 0.0 | 47.2 | – |
| M7 eps-greedy 0.05 on the selector | G1:0.5 | 360 | 0.00 | 8.41 | 0.0 | 46.7 | – |
| M7 eps-greedy 0.05 on the selector | G1:1.8 | 360 | 0.00 | 8.41 | 0.0 | 47.6 | – |
| M7 eps-greedy 0.05 on the selector | G2:0.5 | 360 | 0.00 | 8.41 | 0.0 | 46.8 | – |
| M7 eps-greedy 0.05 on the selector | G2:1.0 | 360 | 0.00 | 8.40 | 0.0 | 46.1 | – |
| M7 eps-greedy 0.10 on the selector | G0 | 360 | 0.00 | 8.33 | 0.0 | 79.7 | – |
| M7 eps-greedy 0.10 on the selector | G1:0.5 | 360 | 0.00 | 8.33 | 0.0 | 79.6 | – |
| M7 eps-greedy 0.10 on the selector | G1:1.8 | 360 | 0.00 | 8.33 | 0.0 | 79.7 | – |
| M7 eps-greedy 0.10 on the selector | G2:0.5 | 360 | 0.00 | 8.33 | 0.0 | 78.2 | – |
| M7 eps-greedy 0.10 on the selector | G2:1.0 | 360 | 0.00 | 8.32 | 0.0 | 77.5 | – |
