# Drop-late-only ablation (T1-T3, 30 Nov 2026)

Start config 1pc|-|WFQ-pdb|FIFO|tail|none with ONLY the drop rule changed to late, held fixed through the shift (no agent, no switching). Same 5 traffic seeds, same 60+60 windows, same 95 % paired block bootstrap (blocks of 3, 2000 resamples) as analysis_T.

## Post-shift mean penalty per 10-s window [95 % CI]

| scenario | Static start cfg (tail drop) | Static start cfg, drop=late only | RL-PCF (published) | RL-UPF | Oracle B*(post) |
|---|---|---|---|---|---|
| T1 | 178.9 [175.3, 182.0] | 117.0 [111.5, 121.6] | 81.8 [77.2, 85.8] | 66.3 [60.9, 71.3] | 61.0 [55.8, 66.4] |
| T2 | 142.8 [140.2, 145.1] | 101.7 [94.8, 108.3] | 112.5 [106.2, 118.6] | 92.1 [83.4, 100.3] | 84.8 [76.3, 93.6] |
| T3 | 89.8 [89.4, 90.0] | 63.4 [62.8, 64.1] | 92.4 [90.9, 93.5] | 74.2 [71.9, 75.9] | 63.4 [62.8, 64.1] |

## Paired post-shift differences [95 % CI] (negative = first arm better)

| scenario | UPF - static_late | UPF gain vs static_late | PCF(pub) - static_late | static_late - static(tail) | UPF - PCF(pub) |
|---|---|---|---|---|---|
| T1 | -50.7 [-54.3, -47.1] | +43 % | -35.2 [-38.3, -32.0] | -61.9 [-65.3, -59.2] | -15.5 [-17.9, -13.1] |
| T2 | -9.6 [-18.5, -0.8] | +9 % | 10.7 [2.9, 18.7] | -41.0 [-47.1, -35.2] | -20.4 [-24.5, -16.2] |
| T3 | 10.8 [8.9, 12.2] | -17 % | 29.0 [28.0, 29.8] | -26.4 [-26.9, -25.8] | -18.2 [-19.7, -17.0] |
