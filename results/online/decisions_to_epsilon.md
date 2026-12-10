# Decisions to within epsilon (20-decision moving average of regret below 0.3)

| method | gap | H | overall (mean; fraction reaching) | per cell block (mean decisions after a change) |
|---|---|---|---|---|
| M1 frozen offline selector | G0 | 360 | 20 (1.00) | 0.0 |
| M1 frozen offline selector | G1:0.5 | 360 | 278 (0.80) | 5.2 |
| M1 frozen offline selector | G1:1.8 | 360 | 339 (0.50) | 12.9 |
| M1 frozen offline selector | G2:0.5 | 360 | 348 (0.15) | 27.9 |
| M1 frozen offline selector | G2:1.0 | 360 | 360 (0.05) | 30.4 |
| M2 PPO cold start (masked, 528) | G0 | 360 | 361 (0.00) | 30.2 |
| M2 PPO cold start (masked, 528) | G1:0.5 | 360 | 361 (0.00) | 30.3 |
| M2 PPO cold start (masked, 528) | G1:1.8 | 360 | 361 (0.00) | 30.4 |
| M2 PPO cold start (masked, 528) | G1:1.8 | 1080 | 1081 (0.07) | 30.2 |
| M2 PPO cold start (masked, 528) | G2:0.5 | 360 | 361 (0.00) | 31.0 |
| M2 PPO cold start (masked, 528) | G2:1.0 | 360 | 361 (0.00) | 31.0 |
| M2 PPO cold start (masked, 528) | G2:1.0 | 1080 | 1081 (0.00) | 31.0 |
| M3 PPO warm start (masked, 528) | G0 | 360 | 310 (0.58) | 9.3 |
| M3 PPO warm start (masked, 528) | G1:0.5 | 360 | 342 (0.35) | 14.5 |
| M3 PPO warm start (masked, 528) | G1:1.8 | 360 | 344 (0.35) | 15.3 |
| M3 PPO warm start (masked, 528) | G1:1.8 | 1080 | 1065 (0.40) | 15.3 |
| M3 PPO warm start (masked, 528) | G2:0.5 | 360 | 353 (0.10) | 29.4 |
| M3 PPO warm start (masked, 528) | G2:1.0 | 360 | 361 (0.00) | 30.8 |
| M3 PPO warm start (masked, 528) | G2:1.0 | 1080 | 1081 (0.00) | 30.8 |
| M3 with kappa = 1 (switch penalty) | G1:1.8 | 360 | 344 (0.35) | 15.3 |
| M3 with kappa = 1 (switch penalty) | G2:1.0 | 360 | 361 (0.00) | 30.8 |
| M3 with lag = 1 | G1:1.8 | 360 | 345 (0.35) | 15.4 |
| M3 with lag = 1 | G2:1.0 | 360 | 361 (0.00) | 30.8 |
| M3 without the mask | G1:1.8 | 360 | 345 (0.35) | 15.5 |
| M3 without the mask | G2:1.0 | 360 | 361 (0.00) | 30.8 |
| M4 = M3 + safe fallback | G0 | 360 | 310 (0.62) | 9.5 |
| M4 = M3 + safe fallback | G1:0.5 | 360 | 342 (0.35) | 14.7 |
| M4 = M3 + safe fallback | G1:1.8 | 360 | 344 (0.35) | 15.5 |
| M4 = M3 + safe fallback | G2:0.5 | 360 | 358 (0.10) | 29.7 |
| M4 = M3 + safe fallback | G2:1.0 | 360 | 361 (0.00) | 30.8 |
| M5 PCF-reach warm start (8 setups, drop-late default) | G0 | 360 | 95 (1.00) | 1.3 |
| M5 PCF-reach warm start (8 setups, drop-late default) | G1:0.5 | 360 | 298 (0.80) | 6.4 |
| M5 PCF-reach warm start (8 setups, drop-late default) | G1:1.8 | 360 | 340 (0.50) | 13.7 |
| M5 PCF-reach warm start (8 setups, drop-late default) | G2:0.5 | 360 | 349 (0.15) | 27.8 |
| M5 PCF-reach warm start (8 setups, drop-late default) | G2:1.0 | 360 | 360 (0.05) | 30.2 |
| M6 LinUCB (ridge prior) | G0 | 360 | 299 (0.55) | 9.2 |
| M6 LinUCB (ridge prior) | G1:0.5 | 360 | 341 (0.35) | 14.3 |
| M6 LinUCB (ridge prior) | G1:1.8 | 360 | 344 (0.35) | 15.5 |
| M6 LinUCB (ridge prior) | G2:0.5 | 360 | 361 (0.00) | 30.9 |
| M6 LinUCB (ridge prior) | G2:1.0 | 360 | 361 (0.00) | 31.0 |
| M7 eps-greedy 0.05 on the selector | G0 | 360 | 309 (0.73) | 12.6 |
| M7 eps-greedy 0.05 on the selector | G1:0.5 | 360 | 344 (0.53) | 15.7 |
| M7 eps-greedy 0.05 on the selector | G1:1.8 | 360 | 351 (0.40) | 19.5 |
| M7 eps-greedy 0.05 on the selector | G2:0.5 | 360 | 358 (0.08) | 29.1 |
| M7 eps-greedy 0.05 on the selector | G2:1.0 | 360 | 360 (0.03) | 30.4 |
| M7 eps-greedy 0.10 on the selector | G0 | 360 | 343 (0.58) | 19.2 |
| M7 eps-greedy 0.10 on the selector | G1:0.5 | 360 | 352 (0.38) | 21.1 |
| M7 eps-greedy 0.10 on the selector | G1:1.8 | 360 | 353 (0.35) | 23.2 |
| M7 eps-greedy 0.10 on the selector | G2:0.5 | 360 | 360 (0.05) | 29.8 |
| M7 eps-greedy 0.10 on the selector | G2:1.0 | 360 | 361 (0.00) | 30.7 |
