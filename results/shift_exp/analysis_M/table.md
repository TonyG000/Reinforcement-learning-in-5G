# Same start + traffic shift (results/shift_exp)

835 runs. Penalty = SLA penalty per 10-s window; CI = 95 % paired block bootstrap (blocks of 3 windows, 2000 resamples) over traffic seeds, training seeds averaged first.

## Pre / post mean penalty, gain, recovery

| scenario | arm | pre mean [CI] | post mean [CI] | recovery (windows) |
|---|---|---|---|---|
| M1 | Static start cfg | 179.1 [175.5, 181.8] | 142.8 [140.2, 145.3] | 3 |
| M1 | Static start cfg, drop-late only | 116.2 [109.8, 121.8] | 101.7 [94.7, 108.7] | 49 |
| M1 | RL-PCF (published) | 82.5 [78.8, 86.1] | 112.5 [106.2, 119.0] | - |
| M1 | RL-UPF | 67.5 [62.7, 72.4] | 92.3 [83.8, 100.6] | - |
| M1 | Oracle B*(post) | 179.1 [175.3, 181.9] | 84.8 [76.3, 93.6] | - |
| M2 | Static start cfg | 139.6 [135.0, 143.1] | 89.8 [89.4, 90.0] | 3 |
| M2 | Static start cfg, drop-late only | 96.5 [89.8, 103.6] | 63.4 [62.8, 64.1] | 3 |
| M2 | RL-PCF (published) | 110.4 [102.5, 118.0] | 92.4 [90.9, 93.5] | 3 |
| M2 | RL-UPF | 93.8 [85.2, 102.2] | 74.4 [71.9, 76.4] | 29 |
| M2 | Oracle B*(post) | 139.6 [135.1, 143.4] | 63.4 [62.8, 64.1] | 3 |
| M3 | Static start cfg | 90.8 [88.5, 94.4] | 178.9 [175.2, 181.9] | 3 |
| M3 | Static start cfg, drop-late only | 63.2 [61.2, 64.4] | 117.0 [111.4, 121.7] | 52 |
| M3 | RL-PCF (published) | 92.1 [90.2, 93.6] | 81.8 [77.1, 85.8] | 44 |
| M3 | RL-UPF | 75.7 [72.9, 78.2] | 66.2 [60.8, 71.4] | - |
| M3 | Oracle B*(post) | 90.8 [88.5, 94.9] | 61.0 [55.4, 66.5] | - |

## Headline: RL-UPF vs RL-PCF (published), post-shift, paired

| scenario | RL-PCF (published) | RL-UPF | difference UPF - PCF [CI] | gain (PCF - UPF) / PCF |
|---|---|---|---|---|
| M1 | 112.5 | 92.3 | -20.2 [-24.5, -15.8] | +18 % |
| M2 | 92.4 | 74.4 | -18.0 [-19.6, -16.4] | +20 % |
| M3 | 81.8 | 66.2 | -15.5 [-18.1, -13.0] | +19 % |

## Settings RL-UPF uses (share of windows, pre | post): queues.inner / drop

- **M1**: 4pc.JSQP-flow.LQF / late: 65 % | 64 %; 4pc.RR-pkt.RR / late: 21 % | 20 %; 4pc.RR-pkt.LQF / tail: 5 % | 8 %; 4pc.RR-flow.OHOL / late: 2 % | 3 %; 4pc.JSQB-flow.RR / late: 3 % | 1 %; 4pc.JSQP-flow.OHOL / late: 0 % | 1 %
  B*(pre) = `1pc|-|WFQ-pdb|FIFO|tail|none`, B*(post) = `4pc.RR-pkt|RR|SP|FIFO|late|none`
- **M2**: 4pc.JSQP-flow.LQF / late: 63 % | 66 %; 4pc.RR-pkt.RR / late: 19 % | 27 %; 4pc.RR-pkt.LQF / tail: 9 % | 4 %; 4pc.JSQP-flow.RR / late: 1 % | 1 %; 4pc.JSQP-flow.OHOL / late: 0 % | 1 %; 4pc.JSQB-flow.RR / late: 1 % | 0 %
  B*(pre) = `1pc|-|WFQ-pdb|FIFO|tail|none`, B*(post) = `4pc.JSQB-pkt|RR|WFQ-pdb|FIFO|late|none`
- **M3**: 4pc.JSQP-flow.LQF / late: 64 % | 66 %; 4pc.RR-pkt.RR / late: 28 % | 21 %; 4pc.RR-pkt.LQF / tail: 4 % | 5 %; 4pc.JSQB-flow.RR / late: 0 % | 2 %; 4pc.RR-flow.OHOL / late: 0 % | 2 %; 1pf.OHOL / late: 0 % | 1 %
  B*(pre) = `1pc|-|WFQ-pdb|FIFO|tail|none`, B*(post) = `1pf|OHOL|SP|FIFO|late|none`

## Per-flow late-or-lost % post-shift (min / median / max across flows; CI of the per-flow mean)

| scenario | class | SLA thr | RL-PCF (published) | RL-UPF |
|---|---|---|---|---|
| M1 | ptt | 1.0 | 0.0 / 0.0 / 0.0 (mean 0.0 [0.0, 0.0]) | 0.0 / 0.0 / 0.0 (mean 0.0 [0.0, 0.0]) |
| M1 | voice | 1.0 | 0.0 / 0.0 / 0.0 (mean 0.0 [0.0, 0.0]) | 0.0 / 0.0 / 0.0 (mean 0.0 [0.0, 0.0]) |
| M1 | gaming | 2.0 | 0.0 / 0.6 / 20.5 (mean 4.3 [2.7, 6.0]) | 0.0 / 1.8 / 8.7 (mean 2.4 [1.8, 3.1]) |
| M1 | cvideo | 3.0 | 15.8 / 23.7 / 28.9 (mean 23.5 [22.2, 24.9]) | 4.8 / 8.0 / 17.6 (mean 9.2 [8.0, 10.5]) |
| M1 | bvideo | 5.0 | 66.8 / 73.3 / 75.9 (mean 72.6 [71.5, 73.4]) | 31.3 / 37.5 / 51.1 (mean 38.1 [36.4, 40.0]) |
| M1 | tcp | 10.0 | 71.6 / 84.7 / 89.6 (mean 82.9 [80.5, 84.9]) | 57.0 / 63.7 / 70.0 (mean 63.7 [62.4, 64.9]) |
| M1 | igame | 5.0 | 81.3 / 96.0 / 99.0 (mean 93.3 [91.4, 95.1]) | 68.7 / 83.2 / 90.9 (mean 82.2 [80.2, 84.1]) |
| M1 | be | - | 96.2 / 98.7 / 100.0 (mean 98.7 [98.3, 99.0]) | 95.6 / 98.2 / 99.7 (mean 98.0 [97.6, 98.4]) |
| M2 | ptt | 1.0 | 0.0 / 0.0 / 0.0 (mean 0.0 [0.0, 0.0]) | 0.0 / 0.0 / 0.0 (mean 0.0 [0.0, 0.0]) |
| M2 | voice | 1.0 | 0.0 / 0.0 / 0.0 (mean 0.0 [0.0, 0.0]) | 0.0 / 0.0 / 0.0 (mean 0.0 [0.0, 0.0]) |
| M2 | gaming | 2.0 | 0.0 / 0.0 / 0.6 (mean 0.0 [0.0, 0.1]) | 0.0 / 0.0 / 3.2 (mean 0.3 [0.2, 0.5]) |
| M2 | cvideo | 3.0 | 0.0 / 8.1 / 15.0 (mean 6.8 [4.8, 8.7]) | 0.2 / 0.6 / 4.9 (mean 1.1 [0.7, 1.7]) |
| M2 | bvideo | 5.0 | 81.8 / 90.4 / 94.0 (mean 89.4 [88.2, 90.5]) | 14.5 / 15.8 / 29.5 (mean 18.7 [16.9, 20.5]) |
| M2 | tcp | 10.0 | 83.0 / 91.6 / 100.0 (mean 92.7 [90.7, 94.9]) | 76.5 / 80.4 / 83.7 (mean 80.5 [79.7, 81.2]) |
| M2 | igame | 5.0 | 83.4 / 92.0 / 100.0 (mean 93.1 [91.1, 95.2]) | 87.5 / 96.6 / 98.7 (mean 96.0 [95.0, 96.9]) |
| M2 | be | - | 99.4 / 99.8 / 100.0 (mean 99.8 [99.8, 99.9]) | 96.4 / 99.9 / 100.0 (mean 99.5 [99.1, 99.8]) |
| M3 | ptt | 1.0 | 0.0 / 0.0 / 0.0 (mean 0.0 [0.0, 0.0]) | 0.0 / 0.0 / 0.0 (mean 0.0 [0.0, 0.0]) |
| M3 | voice | 1.0 | 0.0 / 0.0 / 0.0 (mean 0.0 [0.0, 0.0]) | 0.0 / 0.0 / 0.0 (mean 0.0 [0.0, 0.0]) |
| M3 | gaming | 2.0 | 0.0 / 0.0 / 0.1 (mean 0.0 [0.0, 0.0]) | 0.0 / 0.4 / 18.8 (mean 1.7 [0.9, 2.5]) |
| M3 | cvideo | 3.0 | 0.0 / 0.4 / 0.7 (mean 0.3 [0.3, 0.4]) | 0.2 / 1.0 / 9.6 (mean 2.2 [1.4, 3.1]) |
| M3 | bvideo | 5.0 | 51.1 / 56.5 / 64.0 (mean 57.1 [55.6, 58.7]) | 11.0 / 15.6 / 33.4 (mean 18.2 [16.0, 20.5]) |
| M3 | tcp | 10.0 | 83.9 / 89.9 / 96.2 (mean 90.7 [89.2, 92.2]) | 50.0 / 60.1 / 63.6 (mean 59.2 [57.9, 60.4]) |
| M3 | igame | 5.0 | 98.5 / 99.8 / 100.0 (mean 99.7 [99.5, 99.8]) | 67.9 / 89.7 / 96.0 (mean 87.0 [84.0, 89.5]) |
| M3 | be | - | 100.0 / 100.0 / 100.0 (mean 100.0 [100.0, 100.0]) | 92.7 / 99.8 / 100.0 (mean 99.0 [98.5, 99.4]) |

## Sanity checks

- M1: pcf_default pre-shift 82.5 vs static 179.1 (-96.6)
- M1: upf pre-shift 67.5 vs static 179.1 (-111.6)
- M1: RL-PCF (published) post 112.5 vs RL-PCF (default) 112.5 (+0.0)
- M1: static switches/run 0.0, flushed pkts/run 0
- M1: oracle switches/run 1.0, flushed pkts/run 0
- M1: pcf_default switches/run 7.7, flushed pkts/run 7016
- M1: upf switches/run 28.3, flushed pkts/run 23383
- M2: pcf_default pre-shift 110.4 vs static 139.6 (-29.2)
- M2: upf pre-shift 93.8 vs static 139.6 (-45.8)
- M2: RL-PCF (published) post 92.4 vs RL-PCF (default) 92.4 (+0.0)
- M2: static switches/run 0.0, flushed pkts/run 0
- M2: oracle switches/run 1.0, flushed pkts/run 0
- M2: pcf_default switches/run 14.3, flushed pkts/run 16229
- M2: upf switches/run 25.2, flushed pkts/run 23253
- M3: pcf_default pre-shift 92.1 vs static 90.8 (+1.3)
- M3: upf pre-shift 75.7 vs static 90.8 (-15.0)
- M3: RL-PCF (published) post 81.8 vs RL-PCF (default) 81.8 (+0.0)
- M3: static switches/run 0.0, flushed pkts/run 0
- M3: oracle switches/run 1.0, flushed pkts/run 0
- M3: pcf_default switches/run 10.7, flushed pkts/run 12852
- M3: upf switches/run 20.1, flushed pkts/run 16923
