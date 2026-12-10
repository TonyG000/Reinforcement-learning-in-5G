# Same start + traffic shift (results/shift_exp)

415 runs. Penalty = SLA penalty per 10-s window; CI = 95 % paired block bootstrap (blocks of 3 windows, 2000 resamples) over traffic seeds, training seeds averaged first.

## Pre / post mean penalty, gain, recovery

| scenario | arm | pre mean [CI] | post mean [CI] | recovery (windows) |
|---|---|---|---|---|
| S1 | Static B*(pre) | 9.2 [5.3, 14.9] | 95.3 [88.5, 103.6] | - |
| S1 | RL-PCF (default base) | 15.7 [13.2, 18.5] | 81.8 [77.3, 85.6] | 44 |
| S1 | RL-PCF (B*-base, retrained) | 11.9 [10.0, 13.8] | 62.8 [57.7, 68.1] | - |
| S1 | RL-UPF | 13.3 [11.8, 14.8] | 66.2 [60.7, 71.4] | - |
| S1 | Oracle B*(post) | 9.2 [5.3, 15.0] | 61.0 [55.7, 66.1] | - |
| S2 | Static B*(pre) | 84.3 [75.9, 93.4] | 72.3 [69.7, 74.1] | 29 |
| S2 | RL-PCF (default base) | 110.8 [102.8, 117.9] | 92.4 [90.9, 93.5] | 3 |
| S2 | RL-PCF (B*-base, retrained) | 85.0 [76.5, 93.2] | 69.8 [67.7, 71.4] | 29 |
| S2 | RL-UPF | 93.3 [84.9, 101.4] | 74.4 [71.9, 76.4] | 29 |
| S2 | Oracle B*(post) | 84.3 [75.9, 93.8] | 63.4 [62.8, 64.1] | 3 |
| S3 | Static B*(pre) | 0.0 [0.0, 0.1] | 101.7 [94.2, 108.3] | 49 |
| S3 | RL-PCF (default base) | 8.0 [4.7, 12.9] | 112.5 [106.3, 118.5] | - |
| S3 | RL-PCF (B*-base, retrained) | 0.4 [0.0, 1.2] | 86.5 [78.6, 94.7] | - |
| S3 | RL-UPF | 8.1 [4.2, 12.8] | 92.1 [83.7, 100.2] | - |
| S3 | Oracle B*(post) | 0.0 [0.0, 0.1] | 84.8 [75.9, 93.3] | - |
| S4 | Static B*(pre) | 63.1 [61.3, 64.5] | 0.0 [0.0, 0.1] | - |
| S4 | RL-PCF (default base) | 92.1 [89.9, 93.6] | 6.5 [4.2, 10.1] | 60 |
| S4 | RL-PCF (B*-base, retrained) | 68.6 [65.9, 70.6] | 0.6 [0.2, 1.2] | - |
| S4 | RL-UPF | 75.7 [72.9, 78.4] | 6.4 [4.4, 8.4] | 60 |
| S4 | Oracle B*(post) | 63.1 [61.2, 64.5] | 0.0 [0.0, 0.0] | - |

## Headline: RL-UPF vs RL-PCF (B*-base, retrained), post-shift, paired

| scenario | RL-PCF (B*-base, retrained) | RL-UPF | difference UPF - PCF [CI] | gain (PCF - UPF) / PCF |
|---|---|---|---|---|
| S1 | 62.8 | 66.2 | +3.4 [+1.4, +5.9] | -5 % |
| S2 | 69.8 | 74.4 | +4.6 [+3.4, +6.3] | -7 % |
| S3 | 86.5 | 92.1 | +5.6 [+2.3, +9.0] | -6 % |
| S4 | 0.6 | 6.4 | +5.8 [+3.8, +7.8] | -993 % |

## Settings RL-UPF uses (share of windows, pre | post): queues.inner / drop

- **S1**: 4pc.JSQP-flow.LQF / late: 61 % | 66 %; 4pc.RR-pkt.RR / late: 23 % | 21 %; 4pc.RR-pkt.LQF / tail: 4 % | 5 %; 4pc.JSQB-flow.RR / late: 1 % | 2 %; 4pc.RR-flow.OHOL / late: 2 % | 2 %; 4pc.JSQP-flow.RR / late: 0 % | 1 %
  B*(pre) = `4pc.JSQB-flow|RR|WFQ-pdb|FIFO|late|none`, B*(post) = `1pf|OHOL|SP|FIFO|late|none`
- **S2**: 4pc.JSQP-flow.LQF / late: 64 % | 66 %; 4pc.RR-pkt.RR / late: 18 % | 27 %; 4pc.RR-pkt.LQF / tail: 9 % | 4 %; 4pc.JSQP-flow.RR / late: 1 % | 1 %; 4pc.JSQP-flow.OHOL / late: 0 % | 1 %; 4pc.JSQB-flow.RR / late: 1 % | 0 %
  B*(pre) = `4pc.RR-pkt|RR|SP|FIFO|late|none`, B*(post) = `4pc.JSQB-pkt|RR|WFQ-pdb|FIFO|late|none`
- **S3**: 4pc.JSQP-flow.LQF / late: 61 % | 64 %; 4pc.RR-pkt.RR / late: 8 % | 20 %; 4pc.RR-pkt.LQF / tail: 20 % | 8 %; 4pc.RR-flow.OHOL / late: 0 % | 3 %; 4pc.JSQB-flow.RR / late: 0 % | 1 %; 4pc.JSQP-flow.OHOL / late: 0 % | 1 %
  B*(pre) = `1pc|-|WFQ-pdb|FIFO|late|none`, B*(post) = `4pc.RR-pkt|RR|SP|FIFO|late|none`
- **S4**: 4pc.JSQP-flow.LQF / late: 64 % | 65 %; 4pc.RR-pkt.LQF / tail: 4 % | 20 %; 4pc.RR-pkt.RR / late: 28 % | 6 %; 4pc.RR-pkt.RR / tail: 0 % | 2 %; 1pf.OHOL / late: 0 % | 1 %; 1pf.LQF / late: 1 % | 1 %
  B*(pre) = `4pc.JSQB-pkt|RR|WFQ-pdb|FIFO|late|none`, B*(post) = `1pc|-|WFQ-pdb|FIFO|late|none`

## Per-flow late-or-lost % post-shift (min / median / max across flows; CI of the per-flow mean)

| scenario | class | SLA thr | RL-PCF (B*-base, retrained) | RL-UPF |
|---|---|---|---|---|
| S1 | ptt | 1.0 | 0.0 / 0.0 / 0.0 (mean 0.0 [0.0, 0.0]) | 0.0 / 0.0 / 0.0 (mean 0.0 [0.0, 0.0]) |
| S1 | voice | 1.0 | 0.0 / 0.0 / 0.0 (mean 0.0 [0.0, 0.0]) | 0.0 / 0.0 / 0.0 (mean 0.0 [0.0, 0.0]) |
| S1 | gaming | 2.0 | 0.0 / 0.1 / 11.9 (mean 1.0 [0.4, 1.6]) | 0.0 / 0.3 / 18.8 (mean 1.7 [1.0, 2.6]) |
| S1 | cvideo | 3.0 | 0.1 / 1.2 / 4.1 (mean 1.5 [1.1, 1.9]) | 0.2 / 1.0 / 9.6 (mean 2.2 [1.4, 3.2]) |
| S1 | bvideo | 5.0 | 11.3 / 15.6 / 19.7 (mean 15.6 [14.6, 16.5]) | 11.0 / 15.5 / 33.4 (mean 18.1 [15.9, 20.5]) |
| S1 | tcp | 10.0 | 49.9 / 58.4 / 62.7 (mean 57.5 [56.3, 58.6]) | 50.0 / 60.4 / 63.6 (mean 59.2 [57.9, 60.4]) |
| S1 | igame | 5.0 | 77.2 / 90.0 / 95.7 (mean 88.3 [86.6, 90.0]) | 67.9 / 89.8 / 96.0 (mean 87.1 [84.2, 89.7]) |
| S1 | be | - | 99.5 / 99.9 / 100.0 (mean 99.9 [99.8, 99.9]) | 92.7 / 99.8 / 100.0 (mean 99.0 [98.5, 99.4]) |
| S2 | ptt | 1.0 | 0.0 / 0.0 / 0.0 (mean 0.0 [0.0, 0.0]) | 0.0 / 0.0 / 0.0 (mean 0.0 [0.0, 0.0]) |
| S2 | voice | 1.0 | 0.0 / 0.0 / 0.0 (mean 0.0 [0.0, 0.0]) | 0.0 / 0.0 / 0.0 (mean 0.0 [0.0, 0.0]) |
| S2 | gaming | 2.0 | 0.0 / 0.0 / 0.1 (mean 0.0 [0.0, 0.0]) | 0.0 / 0.0 / 3.2 (mean 0.3 [0.2, 0.5]) |
| S2 | cvideo | 3.0 | 0.1 / 4.7 / 17.4 (mean 5.2 [3.6, 6.8]) | 0.2 / 0.6 / 4.9 (mean 1.1 [0.7, 1.7]) |
| S2 | bvideo | 5.0 | 8.6 / 23.7 / 44.0 (mean 23.3 [20.6, 26.1]) | 14.5 / 15.8 / 29.5 (mean 18.7 [16.9, 20.6]) |
| S2 | tcp | 10.0 | 38.9 / 55.7 / 80.9 (mean 60.0 [54.6, 65.6]) | 76.5 / 80.4 / 83.7 (mean 80.5 [79.7, 81.2]) |
| S2 | igame | 5.0 | 46.9 / 67.8 / 97.2 (mean 72.3 [66.2, 78.5]) | 87.5 / 96.6 / 98.7 (mean 96.0 [95.0, 97.0]) |
| S2 | be | - | 98.8 / 99.3 / 100.0 (mean 99.4 [99.3, 99.5]) | 96.4 / 99.9 / 100.0 (mean 99.5 [99.2, 99.8]) |
| S3 | ptt | 1.0 | 0.0 / 0.0 / 0.0 (mean 0.0 [0.0, 0.0]) | 0.0 / 0.0 / 0.0 (mean 0.0 [0.0, 0.0]) |
| S3 | voice | 1.0 | 0.0 / 0.0 / 0.0 (mean 0.0 [0.0, 0.0]) | 0.0 / 0.0 / 0.0 (mean 0.0 [0.0, 0.0]) |
| S3 | gaming | 2.0 | 0.5 / 5.0 / 16.0 (mean 5.9 [4.9, 7.0]) | 0.0 / 1.6 / 9.9 (mean 2.3 [1.7, 2.9]) |
| S3 | cvideo | 3.0 | 1.1 / 5.0 / 10.5 (mean 5.2 [4.3, 6.1]) | 4.8 / 8.0 / 17.6 (mean 9.1 [7.9, 10.4]) |
| S3 | bvideo | 5.0 | 23.6 / 32.2 / 44.1 (mean 32.7 [31.1, 34.4]) | 31.3 / 37.5 / 51.6 (mean 38.4 [36.5, 40.4]) |
| S3 | tcp | 10.0 | 45.1 / 54.7 / 65.7 (mean 56.1 [54.1, 58.2]) | 57.0 / 63.9 / 70.0 (mean 64.1 [63.0, 65.3]) |
| S3 | igame | 5.0 | 63.9 / 73.8 / 86.8 (mean 74.1 [71.8, 76.5]) | 72.8 / 83.2 / 90.9 (mean 82.6 [80.8, 84.4]) |
| S3 | be | - | 92.3 / 98.5 / 99.8 (mean 97.6 [96.9, 98.3]) | 95.7 / 98.5 / 99.7 (mean 98.2 [97.9, 98.6]) |
| S4 | ptt | 1.0 | 0.0 / 0.0 / 0.0 (mean 0.0 [0.0, 0.0]) | 0.0 / 0.0 / 0.0 (mean 0.0 [0.0, 0.0]) |
| S4 | voice | 1.0 | 0.0 / 0.0 / 0.0 (mean 0.0 [0.0, 0.0]) | 0.0 / 0.0 / 0.0 (mean 0.0 [0.0, 0.0]) |
| S4 | gaming | 2.0 | 0.0 / 0.0 / 0.3 (mean 0.0 [0.0, 0.0]) | 0.0 / 0.0 / 0.0 (mean 0.0 [0.0, 0.0]) |
| S4 | cvideo | 3.0 | 0.0 / 0.1 / 0.5 (mean 0.1 [0.1, 0.1]) | 0.0 / 0.0 / 0.3 (mean 0.1 [0.0, 0.1]) |
| S4 | bvideo | 5.0 | 0.0 / 0.1 / 0.3 (mean 0.1 [0.1, 0.1]) | 0.0 / 0.0 / 0.3 (mean 0.0 [0.0, 0.1]) |
| S4 | tcp | 10.0 | 0.0 / 0.0 / 0.0 (mean 0.0 [0.0, 0.0]) | 0.0 / 0.0 / 0.1 (mean 0.0 [0.0, 0.0]) |
| S4 | igame | 5.0 | 0.0 / 0.2 / 4.4 (mean 0.6 [0.3, 1.0]) | 3.2 / 5.3 / 11.1 (mean 5.8 [5.1, 6.6]) |
| S4 | be | - | 94.9 / 98.5 / 99.9 (mean 98.1 [97.7, 98.6]) | 90.0 / 96.9 / 99.9 (mean 96.7 [95.9, 97.6]) |

## Sanity checks

- S1: pcf_base pre-shift 11.9 vs static 9.2 (+2.7)  **FLAG: agent moves away from B*(pre) and gets worse**
- S1: upf pre-shift 13.3 vs static 9.2 (+4.1)  **FLAG: agent moves away from B*(pre) and gets worse**
- S1: RL-PCF (B*-base, retrained) post 62.8 vs RL-PCF (default) 81.8 (-19.0)
- S1: static switches/run 0.0, flushed pkts/run 0
- S1: oracle switches/run 1.0, flushed pkts/run 0
- S1: pcf_base switches/run 13.1, flushed pkts/run 3435
- S1: upf switches/run 24.3, flushed pkts/run 12746
- S2: pcf_base pre-shift 85.0 vs static 84.3 (+0.8)
- S2: upf pre-shift 93.3 vs static 84.3 (+9.0)
- S2: RL-PCF (B*-base, retrained) post 69.8 vs RL-PCF (default) 92.4 (-22.6)
- S2: static switches/run 0.0, flushed pkts/run 0
- S2: oracle switches/run 1.0, flushed pkts/run 0
- S2: pcf_base switches/run 45.5, flushed pkts/run 32990
- S2: upf switches/run 24.7, flushed pkts/run 22849
- S3: pcf_base pre-shift 0.4 vs static 0.0 (+0.4)
- S3: upf pre-shift 8.1 vs static 0.0 (+8.1)  **FLAG: agent moves away from B*(pre) and gets worse**
- S3: RL-PCF (B*-base, retrained) post 86.5 vs RL-PCF (default) 112.5 (-26.0)
- S3: static switches/run 0.0, flushed pkts/run 0
- S3: oracle switches/run 1.0, flushed pkts/run 0
- S3: pcf_base switches/run 22.1, flushed pkts/run 14599
- S3: upf switches/run 28.5, flushed pkts/run 20104
- S4: pcf_base pre-shift 68.6 vs static 63.1 (+5.4)
- S4: upf pre-shift 75.7 vs static 63.1 (+12.6)  **FLAG: agent moves away from B*(pre) and gets worse**
- S4: RL-PCF (B*-base, retrained) post 0.6 vs RL-PCF (default) 6.5 (-6.0)
- S4: static switches/run 0.0, flushed pkts/run 0
- S4: oracle switches/run 1.0, flushed pkts/run 0
- S4: pcf_base switches/run 34.1, flushed pkts/run 21657
- S4: upf switches/run 20.0, flushed pkts/run 12422
