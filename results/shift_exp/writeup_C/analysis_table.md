# Same start + traffic shift (results/shift_exp)

855 runs. Penalty = SLA penalty per 10-s window; CI = 95 % paired block bootstrap (blocks of 3 windows, 2000 resamples) over traffic seeds, training seeds averaged first.

## Pre / post mean penalty, gain, recovery

| scenario | arm | pre mean [CI] | post mean [CI] | recovery (windows) |
|---|---|---|---|---|
| C0 | Static start cfg | 0.1 [0.0, 0.5] | 91.6 [90.8, 92.8] | 3 |
| C0 | Static start cfg, drop-late only | 0.0 [0.0, 0.1] | 64.8 [63.9, 65.7] | 3 |
| C0 | Lookup baseline (nearest swept cell) | 0.0 [0.0, 0.1] | 64.8 [63.8, 65.7] | 3 |
| C0 | RL-PCF (published) | 8.2 [4.8, 12.5] | 60.1 [57.8, 62.3] | 31 |
| C0 | RL-UPF | 8.1 [4.2, 12.8] | 47.9 [45.0, 50.8] | - |
| C0 | Oracle B*(post) | 0.1 [0.0, 0.4] | 41.4 [40.3, 42.4] | 3 |
| C1 | Static start cfg | 0.1 [0.0, 0.5] | 50.7 [36.9, 65.8] | - |
| C1 | Static start cfg, drop-late only | 0.0 [0.0, 0.1] | 13.8 [7.5, 22.4] | - |
| C1 | Lookup baseline (nearest swept cell) | 0.0 [0.0, 0.1] | 10.4 [6.2, 15.2] | - |
| C1 | RL-PCF (published) | 8.2 [4.7, 12.9] | 15.9 [13.3, 19.1] | - |
| C1 | RL-UPF | 8.1 [4.0, 13.1] | 14.3 [12.1, 16.8] | - |
| C1 | Oracle B*(post) | 0.1 [0.0, 0.5] | 10.2 [6.1, 15.0] | - |
| C2 | Static start cfg | 0.1 [0.0, 0.5] | 5.9 [1.1, 13.1] | 60 |
| C2 | Static start cfg, drop-late only | 0.0 [0.0, 0.1] | 1.4 [0.0, 4.8] | - |
| C2 | Lookup baseline (nearest swept cell) | 0.0 [0.0, 0.1] | 2.0 [0.1, 5.7] | - |
| C2 | RL-PCF (published) | 8.2 [4.8, 12.6] | 8.4 [6.0, 11.1] | 60 |
| C2 | RL-UPF | 8.1 [4.1, 12.8] | 7.3 [4.8, 10.5] | 60 |
| C2 | Oracle B*(post) | 0.1 [0.0, 0.4] | 1.4 [0.0, 4.6] | - |
| C3 | Static start cfg | 0.1 [0.0, 0.5] | 0.2 [0.1, 0.6] | - |
| C3 | Static start cfg, drop-late only | 0.0 [0.0, 0.1] | 0.1 [0.1, 0.1] | - |
| C3 | Lookup baseline (nearest swept cell) | 0.0 [0.0, 0.1] | 0.1 [0.1, 0.1] | - |
| C3 | RL-PCF (published) | 8.2 [4.9, 12.5] | 6.7 [5.1, 9.2] | - |
| C3 | RL-UPF | 8.1 [4.1, 12.8] | 12.6 [12.0, 13.3] | 29 |
| C3 | Oracle B*(post) | 0.1 [0.0, 0.5] | 0.1 [0.1, 0.1] | - |

## Headline: RL-UPF vs RL-PCF (published), post-shift, paired

| scenario | RL-PCF (published) | RL-UPF | difference UPF - PCF [CI] | gain (PCF - UPF) / PCF |
|---|---|---|---|---|
| C0 | 60.1 | 47.9 | -12.2 [-14.9, -9.5] | +20 % |
| C1 | 15.9 | 14.3 | -1.6 [-4.0, +0.8] | +10 % |
| C2 | 8.4 | 7.3 | -1.0 [-3.0, +0.8] | +12 % |
| C3 | 6.7 | 12.6 | +5.9 [+3.2, +7.8] | -88 % |

## Settings RL-UPF uses (share of windows, pre | post): queues.inner / drop

- **C0**: 4pc.JSQP-flow.LQF / late: 61 % | 67 %; 4pc.RR-pkt.RR / late: 8 % | 17 %; 1pf.OHOL / late: 3 % | 5 %; 4pc.RR-pkt.LQF / tail: 20 % | 5 %; 4pc.JSQP-flow.RR / late: 1 % | 4 %; 4pc.RR-flow.OHOL / late: 0 % | 1 %
  B*(pre) = `1pc|-|WFQ-pdb|FIFO|tail|none`, B*(post) = `None`
- **C1**: 4pc.JSQP-flow.LQF / late: 61 % | 57 %; 4pc.RR-pkt.RR / late: 8 % | 23 %; 4pc.RR-pkt.LQF / tail: 20 % | 4 %; 4pc.RR-flow.LQF / tail: 1 % | 2 %; 4pc.JSQP-pkt.LQF / tail: 0 % | 2 %; 4pc.RR-flow.OHOL / late: 0 % | 2 %
  B*(pre) = `1pc|-|WFQ-pdb|FIFO|tail|none`, B*(post) = `4pc.JSQB-flow|RR|WFQ-pdb|FIFO|late|none`
- **C2**: 4pc.JSQP-flow.LQF / late: 61 % | 55 %; 4pc.RR-pkt.RR / late: 8 % | 11 %; 4pc.RR-pkt.LQF / tail: 20 % | 7 %; 4pc.RR-pkt.RR / tail: 3 % | 6 %; 4pc.JSQP-pkt.LQF / tail: 0 % | 4 %; 1pf.RR / tail: 0 % | 3 %
  B*(pre) = `1pc|-|WFQ-pdb|FIFO|tail|none`, B*(post) = `None`
- **C3**: 4pc.JSQP-flow.LQF / late: 61 % | 67 %; 4pc.RR-pkt.RR / late: 8 % | 28 %; 4pc.RR-pkt.RR / tail: 3 % | 2 %; 4pc.RR-pkt.LQF / tail: 20 % | 2 %; 4pc.JSQP-flow.OHOL / late: 0 % | 1 %; 4pc.JSQP-pkt.LQF / tail: 0 % | 0 %
  B*(pre) = `1pc|-|WFQ-pdb|FIFO|tail|none`, B*(post) = `None`

## Per-flow late-or-lost % post-shift (min / median / max across flows; CI of the per-flow mean)

| scenario | class | SLA thr | RL-PCF (published) | RL-UPF |
|---|---|---|---|---|
| C0 | ptt | 1.0 | 0.0 / 0.0 / 0.0 (mean 0.0 [0.0, 0.0]) | 0.0 / 0.0 / 0.0 (mean 0.0 [0.0, 0.0]) |
| C0 | voice | 1.0 | 0.0 / 0.0 / 0.0 (mean 0.0 [0.0, 0.0]) | 0.0 / 0.0 / 0.0 (mean 0.0 [0.0, 0.0]) |
| C0 | gaming | 2.0 | 0.0 / 0.0 / 0.0 (mean 0.0 [0.0, 0.0]) | 0.0 / 0.2 / 5.7 (mean 1.5 [0.9, 2.2]) |
| C0 | cvideo | 3.0 | 0.0 / 0.0 / 1.8 (mean 0.2 [0.1, 0.3]) | 0.0 / 0.3 / 5.9 (mean 1.7 [1.1, 2.3]) |
| C0 | bvideo | 5.0 | 2.1 / 4.5 / 8.0 (mean 4.4 [4.0, 4.8]) | 1.4 / 2.1 / 8.2 (mean 3.5 [2.9, 4.2]) |
| C0 | tcp | 10.0 | 90.0 / 93.2 / 95.1 (mean 93.2 [92.7, 93.8]) | 36.4 / 39.7 / 45.2 (mean 39.8 [38.9, 40.7]) |
| C0 | igame | 5.0 | 98.4 / 100.0 / 100.0 (mean 99.9 [99.8, 100.0]) | 77.5 / 90.4 / 93.5 (mean 88.7 [87.1, 90.2]) |
| C0 | be | - | 100.0 / 100.0 / 100.0 (mean 100.0 [100.0, 100.0]) | 96.9 / 99.8 / 100.0 (mean 99.3 [99.0, 99.5]) |
| C1 | ptt | 1.0 | 0.0 / 0.0 / 0.0 (mean 0.0 [0.0, 0.0]) | 0.0 / 0.0 / 0.0 (mean 0.0 [0.0, 0.0]) |
| C1 | voice | 1.0 | 0.0 / 0.0 / 0.0 (mean 0.0 [0.0, 0.0]) | 0.0 / 0.0 / 0.0 (mean 0.0 [0.0, 0.0]) |
| C1 | gaming | 2.0 | 0.0 / 0.1 / 27.9 (mean 2.9 [1.4, 4.8]) | 0.0 / 0.3 / 10.0 (mean 1.1 [0.6, 1.6]) |
| C1 | cvideo | 3.0 | 0.0 / 0.0 / 0.2 (mean 0.0 [0.0, 0.1]) | 0.0 / 0.1 / 0.5 (mean 0.1 [0.1, 0.2]) |
| C1 | bvideo | 5.0 | 0.0 / 0.0 / 0.2 (mean 0.1 [0.0, 0.1]) | 0.0 / 0.2 / 2.0 (mean 0.4 [0.2, 0.6]) |
| C1 | tcp | 10.0 | 0.1 / 0.2 / 0.4 (mean 0.3 [0.2, 0.3]) | 0.1 / 0.2 / 0.4 (mean 0.2 [0.2, 0.3]) |
| C1 | igame | 5.0 | 14.5 / 34.4 / 48.1 (mean 33.6 [30.6, 36.4]) | 10.3 / 18.5 / 25.1 (mean 17.8 [16.6, 19.1]) |
| C1 | be | - | 75.5 / 83.2 / 95.3 (mean 83.9 [82.2, 85.5]) | 79.3 / 84.9 / 93.3 (mean 85.3 [84.3, 86.5]) |
| C2 | ptt | 1.0 | 0.0 / 0.0 / 0.0 (mean 0.0 [0.0, 0.0]) | 0.0 / 0.0 / 0.0 (mean 0.0 [0.0, 0.0]) |
| C2 | voice | 1.0 | 0.0 / 0.0 / 0.0 (mean 0.0 [0.0, 0.0]) | 0.0 / 0.0 / 0.0 (mean 0.0 [0.0, 0.0]) |
| C2 | gaming | 2.0 | 0.0 / 0.1 / 3.3 (mean 0.3 [0.2, 0.5]) | 0.0 / 0.1 / 15.7 (mean 1.0 [0.4, 1.7]) |
| C2 | cvideo | 3.0 | 0.0 / 0.0 / 0.2 (mean 0.0 [0.0, 0.1]) | 0.0 / 0.0 / 0.3 (mean 0.1 [0.0, 0.1]) |
| C2 | bvideo | 5.0 | 0.0 / 0.0 / 0.1 (mean 0.0 [0.0, 0.0]) | 0.0 / 0.0 / 0.2 (mean 0.1 [0.0, 0.1]) |
| C2 | tcp | 10.0 | 0.0 / 0.1 / 0.2 (mean 0.1 [0.1, 0.1]) | 0.0 / 0.1 / 0.1 (mean 0.1 [0.0, 0.1]) |
| C2 | igame | 5.0 | 4.3 / 8.4 / 12.4 (mean 8.1 [7.3, 8.9]) | 2.2 / 5.9 / 9.9 (mean 5.9 [5.2, 6.7]) |
| C2 | be | - | 77.6 / 82.8 / 88.6 (mean 83.1 [82.2, 83.9]) | 76.4 / 85.0 / 89.7 (mean 84.5 [83.3, 85.6]) |
| C3 | ptt | 1.0 | 0.0 / 0.0 / 0.0 (mean 0.0 [0.0, 0.0]) | 0.0 / 0.0 / 0.0 (mean 0.0 [0.0, 0.0]) |
| C3 | voice | 1.0 | 0.0 / 0.0 / 0.0 (mean 0.0 [0.0, 0.0]) | 0.0 / 0.0 / 0.0 (mean 0.0 [0.0, 0.0]) |
| C3 | gaming | 2.0 | 0.0 / 0.0 / 4.0 (mean 0.1 [0.0, 0.3]) | 0.0 / 0.0 / 0.0 (mean 0.0 [0.0, 0.0]) |
| C3 | cvideo | 3.0 | 0.0 / 0.1 / 0.5 (mean 0.2 [0.1, 0.2]) | 0.0 / 0.0 / 0.3 (mean 0.1 [0.0, 0.1]) |
| C3 | bvideo | 5.0 | 0.0 / 0.4 / 0.9 (mean 0.4 [0.3, 0.4]) | 0.0 / 0.1 / 0.2 (mean 0.1 [0.1, 0.1]) |
| C3 | tcp | 10.0 | 0.0 / 0.2 / 0.4 (mean 0.2 [0.1, 0.2]) | 0.3 / 0.3 / 0.5 (mean 0.4 [0.3, 0.4]) |
| C3 | igame | 5.0 | 0.0 / 6.8 / 16.2 (mean 6.5 [5.0, 8.1]) | 9.7 / 12.4 / 20.7 (mean 13.7 [12.5, 14.8]) |
| C3 | be | - | 89.0 / 95.9 / 99.8 (mean 95.3 [94.3, 96.2]) | 96.0 / 99.0 / 99.9 (mean 98.7 [98.4, 99.0]) |

## Sanity checks

- C0: pcf_default pre-shift 8.2 vs static 0.1 (+8.1)  **FLAG: agent moves away from B*(pre) and gets worse**
- C0: upf pre-shift 8.1 vs static 0.1 (+8.0)  **FLAG: agent moves away from B*(pre) and gets worse**
- C0: RL-PCF (published) post 60.1 vs RL-PCF (default) 60.1 (+0.0)
- C0: static switches/run 0.0, flushed pkts/run 0
- C0: oracle switches/run 1.0, flushed pkts/run 0
- C0: pcf_default switches/run 40.5, flushed pkts/run 20096
- C0: upf switches/run 26.0, flushed pkts/run 14421
- C1: pcf_default pre-shift 8.2 vs static 0.1 (+8.1)  **FLAG: agent moves away from B*(pre) and gets worse**
- C1: upf pre-shift 8.1 vs static 0.1 (+8.0)  **FLAG: agent moves away from B*(pre) and gets worse**
- C1: RL-PCF (published) post 15.9 vs RL-PCF (default) 15.9 (+0.0)
- C1: static switches/run 0.0, flushed pkts/run 0
- C1: oracle switches/run 1.0, flushed pkts/run 0
- C1: pcf_default switches/run 57.9, flushed pkts/run 26916
- C1: upf switches/run 28.7, flushed pkts/run 10029
- C2: pcf_default pre-shift 8.2 vs static 0.1 (+8.1)  **FLAG: agent moves away from B*(pre) and gets worse**
- C2: upf pre-shift 8.1 vs static 0.1 (+8.0)  **FLAG: agent moves away from B*(pre) and gets worse**
- C2: RL-PCF (published) post 8.4 vs RL-PCF (default) 8.4 (+0.0)
- C2: static switches/run 0.0, flushed pkts/run 0
- C2: oracle switches/run 1.0, flushed pkts/run 0
- C2: pcf_default switches/run 76.8, flushed pkts/run 36239
- C2: upf switches/run 36.3, flushed pkts/run 14678
- C3: pcf_default pre-shift 8.2 vs static 0.1 (+8.1)  **FLAG: agent moves away from B*(pre) and gets worse**
- C3: upf pre-shift 8.1 vs static 0.1 (+8.0)  **FLAG: agent moves away from B*(pre) and gets worse**
- C3: RL-PCF (published) post 6.7 vs RL-PCF (default) 6.7 (+0.0)
- C3: static switches/run 0.0, flushed pkts/run 0
- C3: oracle switches/run 1.0, flushed pkts/run 0
- C3: pcf_default switches/run 67.7, flushed pkts/run 33997
- C3: upf switches/run 18.4, flushed pkts/run 7832
