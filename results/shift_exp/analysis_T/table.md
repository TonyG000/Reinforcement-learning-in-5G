# Same start + traffic shift (results/shift_exp)

700 runs. Penalty = SLA penalty per 10-s window; CI = 95 % paired block bootstrap (blocks of 3 windows, 2000 resamples) over traffic seeds, training seeds averaged first.

## Pre / post mean penalty, gain, recovery

| scenario | arm | pre mean [CI] | post mean [CI] | recovery (windows) |
|---|---|---|---|---|
| T1 | Static start cfg | 0.1 [0.0, 0.5] | 178.9 [175.2, 181.9] | 3 |
| T1 | Static start cfg, drop-late only | 0.0 [0.0, 0.1] | 117.0 [111.2, 121.6] | 52 |
| T1 | Lookup baseline (nearest swept cell) | 0.0 [0.0, 0.1] | 62.6 [57.8, 67.6] | - |
| T1 | RL-PCF (published) | 8.2 [4.8, 12.5] | 81.8 [77.3, 85.8] | 44 |
| T1 | RL-UPF | 8.1 [4.2, 12.8] | 66.3 [60.5, 71.5] | - |
| T1 | Oracle B*(post) | 0.1 [0.0, 0.4] | 61.0 [55.6, 66.3] | - |
| T2 | Static start cfg | 0.1 [0.0, 0.5] | 142.8 [140.1, 145.1] | 3 |
| T2 | Static start cfg, drop-late only | 0.0 [0.0, 0.1] | 101.7 [94.8, 108.2] | 49 |
| T2 | Lookup baseline (nearest swept cell) | 0.0 [0.0, 0.1] | 85.9 [77.1, 94.5] | - |
| T2 | RL-PCF (published) | 8.2 [4.7, 12.9] | 112.5 [106.3, 118.7] | - |
| T2 | RL-UPF | 8.1 [4.0, 13.1] | 92.1 [83.6, 100.3] | - |
| T2 | Oracle B*(post) | 0.1 [0.0, 0.5] | 84.8 [76.3, 93.2] | - |
| T3 | Static start cfg | 0.1 [0.0, 0.5] | 89.8 [89.4, 90.0] | 3 |
| T3 | Static start cfg, drop-late only | 0.0 [0.0, 0.1] | 63.4 [62.8, 64.1] | 3 |
| T3 | Lookup baseline (nearest swept cell) | 0.0 [0.0, 0.1] | 63.4 [62.7, 64.0] | 3 |
| T3 | RL-PCF (published) | 8.2 [4.8, 12.6] | 92.4 [90.9, 93.5] | 3 |
| T3 | RL-UPF | 8.1 [4.1, 12.8] | 74.2 [71.9, 76.0] | 29 |
| T3 | Oracle B*(post) | 0.1 [0.0, 0.4] | 63.4 [62.8, 64.1] | 3 |

## Headline: RL-UPF vs RL-PCF (published), post-shift, paired

| scenario | RL-PCF (published) | RL-UPF | difference UPF - PCF [CI] | gain (PCF - UPF) / PCF |
|---|---|---|---|---|
| T1 | 81.8 | 66.3 | -15.5 [-17.9, -13.1] | +19 % |
| T2 | 112.5 | 92.1 | -20.4 [-24.5, -16.3] | +18 % |
| T3 | 92.4 | 74.2 | -18.2 [-19.6, -16.8] | +20 % |

## Settings RL-UPF uses (share of windows, pre | post): queues.inner / drop

- **T1**: 4pc.JSQP-flow.LQF / late: 61 % | 66 %; 4pc.RR-pkt.RR / late: 8 % | 21 %; 4pc.RR-pkt.LQF / tail: 20 % | 5 %; 4pc.JSQB-flow.RR / late: 0 % | 2 %; 4pc.RR-flow.OHOL / late: 0 % | 2 %; 1pf.OHOL / late: 3 % | 1 %
  B*(pre) = `1pc|-|WFQ-pdb|FIFO|tail|none`, B*(post) = `1pf|OHOL|SP|FIFO|late|none`
- **T2**: 4pc.JSQP-flow.LQF / late: 61 % | 64 %; 4pc.RR-pkt.RR / late: 8 % | 20 %; 4pc.RR-pkt.LQF / tail: 20 % | 8 %; 4pc.RR-flow.OHOL / late: 0 % | 3 %; 4pc.JSQP-flow.OHOL / late: 0 % | 1 %; 4pc.JSQB-flow.RR / late: 0 % | 1 %
  B*(pre) = `1pc|-|WFQ-pdb|FIFO|tail|none`, B*(post) = `4pc.RR-pkt|RR|SP|FIFO|late|none`
- **T3**: 4pc.JSQP-flow.LQF / late: 61 % | 66 %; 4pc.RR-pkt.RR / late: 8 % | 27 %; 4pc.RR-pkt.LQF / tail: 20 % | 4 %; 4pc.JSQP-flow.RR / late: 1 % | 1 %; 4pc.JSQP-flow.OHOL / late: 0 % | 1 %; 4pc.JSQB-flow.RR / late: 0 % | 0 %
  B*(pre) = `1pc|-|WFQ-pdb|FIFO|tail|none`, B*(post) = `4pc.JSQB-pkt|RR|WFQ-pdb|FIFO|late|none`

## Per-flow late-or-lost % post-shift (min / median / max across flows; CI of the per-flow mean)

| scenario | class | SLA thr | RL-PCF (published) | RL-UPF |
|---|---|---|---|---|
| T1 | ptt | 1.0 | 0.0 / 0.0 / 0.0 (mean 0.0 [0.0, 0.0]) | 0.0 / 0.0 / 0.0 (mean 0.0 [0.0, 0.0]) |
| T1 | voice | 1.0 | 0.0 / 0.0 / 0.0 (mean 0.0 [0.0, 0.0]) | 0.0 / 0.0 / 0.0 (mean 0.0 [0.0, 0.0]) |
| T1 | gaming | 2.0 | 0.0 / 0.0 / 0.1 (mean 0.0 [0.0, 0.0]) | 0.0 / 0.4 / 18.6 (mean 1.7 [1.0, 2.5]) |
| T1 | cvideo | 3.0 | 0.0 / 0.4 / 0.7 (mean 0.3 [0.3, 0.4]) | 0.2 / 1.0 / 8.8 (mean 2.3 [1.5, 3.3]) |
| T1 | bvideo | 5.0 | 51.1 / 56.5 / 64.0 (mean 57.1 [55.6, 58.8]) | 11.0 / 15.6 / 33.8 (mean 18.3 [16.0, 20.6]) |
| T1 | tcp | 10.0 | 83.9 / 89.9 / 96.2 (mean 90.7 [89.2, 92.2]) | 51.0 / 60.1 / 63.6 (mean 59.5 [58.4, 60.5]) |
| T1 | igame | 5.0 | 98.5 / 99.8 / 100.0 (mean 99.7 [99.5, 99.8]) | 69.9 / 89.7 / 96.0 (mean 87.2 [84.5, 89.8]) |
| T1 | be | - | 100.0 / 100.0 / 100.0 (mean 100.0 [100.0, 100.0]) | 92.8 / 99.8 / 100.0 (mean 99.0 [98.5, 99.4]) |
| T2 | ptt | 1.0 | 0.0 / 0.0 / 0.0 (mean 0.0 [0.0, 0.0]) | 0.0 / 0.0 / 0.0 (mean 0.0 [0.0, 0.0]) |
| T2 | voice | 1.0 | 0.0 / 0.0 / 0.0 (mean 0.0 [0.0, 0.0]) | 0.0 / 0.0 / 0.0 (mean 0.0 [0.0, 0.0]) |
| T2 | gaming | 2.0 | 0.0 / 0.6 / 20.5 (mean 4.3 [2.8, 6.1]) | 0.0 / 1.6 / 9.9 (mean 2.3 [1.7, 3.0]) |
| T2 | cvideo | 3.0 | 15.8 / 23.7 / 28.9 (mean 23.5 [22.2, 24.8]) | 4.8 / 8.0 / 17.6 (mean 9.1 [7.9, 10.4]) |
| T2 | bvideo | 5.0 | 66.8 / 73.3 / 75.9 (mean 72.6 [71.6, 73.5]) | 31.3 / 37.5 / 51.6 (mean 38.4 [36.5, 40.5]) |
| T2 | tcp | 10.0 | 71.6 / 84.7 / 89.6 (mean 82.9 [80.6, 85.0]) | 57.0 / 63.9 / 70.0 (mean 64.1 [62.9, 65.2]) |
| T2 | igame | 5.0 | 81.3 / 96.0 / 99.0 (mean 93.3 [91.2, 95.1]) | 72.8 / 83.2 / 90.9 (mean 82.6 [80.8, 84.4]) |
| T2 | be | - | 96.2 / 98.7 / 100.0 (mean 98.7 [98.4, 99.1]) | 95.7 / 98.5 / 99.7 (mean 98.2 [97.9, 98.6]) |
| T3 | ptt | 1.0 | 0.0 / 0.0 / 0.0 (mean 0.0 [0.0, 0.0]) | 0.0 / 0.0 / 0.0 (mean 0.0 [0.0, 0.0]) |
| T3 | voice | 1.0 | 0.0 / 0.0 / 0.0 (mean 0.0 [0.0, 0.0]) | 0.0 / 0.0 / 0.0 (mean 0.0 [0.0, 0.0]) |
| T3 | gaming | 2.0 | 0.0 / 0.0 / 0.6 (mean 0.0 [0.0, 0.1]) | 0.0 / 0.0 / 1.8 (mean 0.2 [0.1, 0.4]) |
| T3 | cvideo | 3.0 | 0.0 / 8.1 / 15.0 (mean 6.8 [4.9, 8.7]) | 0.0 / 0.6 / 4.9 (mean 1.1 [0.7, 1.5]) |
| T3 | bvideo | 5.0 | 81.8 / 90.4 / 94.0 (mean 89.4 [88.2, 90.5]) | 14.5 / 15.8 / 29.6 (mean 18.7 [16.9, 20.8]) |
| T3 | tcp | 10.0 | 83.0 / 91.6 / 100.0 (mean 92.7 [90.6, 94.8]) | 76.7 / 80.4 / 84.3 (mean 80.4 [79.8, 81.1]) |
| T3 | igame | 5.0 | 83.4 / 92.0 / 100.0 (mean 93.1 [91.0, 95.2]) | 89.4 / 96.7 / 98.7 (mean 96.1 [95.3, 96.9]) |
| T3 | be | - | 99.4 / 99.8 / 100.0 (mean 99.8 [99.8, 99.9]) | 96.4 / 99.9 / 100.0 (mean 99.6 [99.3, 99.8]) |

## Sanity checks

- T1: pcf_default pre-shift 8.2 vs static 0.1 (+8.1)  **FLAG: agent moves away from B*(pre) and gets worse**
- T1: upf pre-shift 8.1 vs static 0.1 (+8.0)  **FLAG: agent moves away from B*(pre) and gets worse**
- T1: RL-PCF (published) post 81.8 vs RL-PCF (default) 81.8 (+0.0)
- T1: static switches/run 0.0, flushed pkts/run 0
- T1: oracle switches/run 1.0, flushed pkts/run 0
- T1: pcf_default switches/run 40.3, flushed pkts/run 19933
- T1: upf switches/run 25.3, flushed pkts/run 15649
- T2: pcf_default pre-shift 8.2 vs static 0.1 (+8.1)  **FLAG: agent moves away from B*(pre) and gets worse**
- T2: upf pre-shift 8.1 vs static 0.1 (+8.0)  **FLAG: agent moves away from B*(pre) and gets worse**
- T2: RL-PCF (published) post 112.5 vs RL-PCF (default) 112.5 (+0.0)
- T2: static switches/run 0.0, flushed pkts/run 0
- T2: oracle switches/run 1.0, flushed pkts/run 0
- T2: pcf_default switches/run 47.1, flushed pkts/run 26949
- T2: upf switches/run 28.5, flushed pkts/run 20104
- T3: pcf_default pre-shift 8.2 vs static 0.1 (+8.1)  **FLAG: agent moves away from B*(pre) and gets worse**
- T3: upf pre-shift 8.1 vs static 0.1 (+8.0)  **FLAG: agent moves away from B*(pre) and gets worse**
- T3: RL-PCF (published) post 92.4 vs RL-PCF (default) 92.4 (+0.0)
- T3: static switches/run 0.0, flushed pkts/run 0
- T3: oracle switches/run 1.0, flushed pkts/run 0
- T3: pcf_default switches/run 48.7, flushed pkts/run 31126
- T3: upf switches/run 20.5, flushed pkts/run 13272
