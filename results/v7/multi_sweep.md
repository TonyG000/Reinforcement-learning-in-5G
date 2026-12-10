# Multi-SLA ramp in the simulator: is a learned policy needed? (objective `sla`, eight classes)

Eight scheduler classes, one per 5QI of the 20-flow table; score7 = minus the sum over gaming, conversational video, buffered video, TCP buffered and interactive gaming of their late-or-lost percentages against their own UPF budgets, minus 100 per voice class (push-to-talk, voice) above 1 %; best effort unscored; the heavy gaming flow scored apart. Seeds per point: 2. Setups: 528. Simulator errors: 0.

- Best single safe setup (highest mean objective over all 15 points, no voice violation anywhere): `4pc.JSQB-pkt|OHOL|SP|FIFO|late|none` (mean -41.11).
- Best per-regime fixed setup: light: `1pc|-|WFQ-gbr|FIFO|late|class`; near capacity: `1pc|-|SP|FIFO|late|none`; overload: `4pc.JSQB-pkt|OHOL|SP|FIFO|late|none`.
- Best per-distribution fixed setup: balanced: `1pf|OHOL|SP|FIFO|late|none`; gaming-heavy: `1pf|RR|SP|FIFO|late|none`; video-heavy: `1pc|-|WFQ-pdb|FIFO|late|none`.

## Gaps to the oracle per point (objective points; larger = more room for a policy that reads the state)

| distribution | rho | achieved | regime | oracle | oracle value | strict priority default | best PCF-reach (8) | best single safe | best per regime | best per distribution |
|---|---|---|---|---|---|---|---|---|---|---|
| balanced | 0.6 | 0.70 | near capacity | `4pc.JSQB-flow|RR|WFQ-pdb|FIFO|late|none` | 0.00 | 0.07 | 0.00 | 0.06 | 0.06 | 0.06 |
| balanced | 0.8 | 0.89 | near capacity | `4pc.JSQP-pkt|RR|WFQ-pdb|FIFO|late|flow` | -0.32 | 13.65 | 0.66 | 11.58 | 11.58 | 11.58 |
| balanced | 1.0 | 1.07 | overload | `1pc|-|SP|FIFO|late|none` | -21.86 | 16.04 | 16.04 | 0.00 | 0.00 | 0.00 |
| balanced | 1.2 | 1.26 | overload | `1pf|OHOL|SP|FIFO|late|none` | -56.86 | 25.44 | 25.44 | 0.01 | 0.01 | 0.00 |
| balanced | 1.4 | 1.44 | overload | `1pf|RR|SP|FIFO|late|none` | -94.94 | 13.17 | 13.17 | 0.19 | 0.19 | 0.19 |
| gaming-heavy | 0.6 | 0.60 | light | `4pc.JSQB-pkt|LQF|WFQ-prio|FIFO|late|class` | 0.00 | 0.00 | 0.00 | 0.00 | 0.00 | 0.00 |
| gaming-heavy | 0.8 | 0.80 | near capacity | `4pc.JSQB-flow|OHOL|WFQ-pdb|FIFO|late|class` | -0.00 | 0.52 | 0.00 | 0.44 | 0.44 | 0.49 |
| gaming-heavy | 1.0 | 1.00 | near capacity | `1pf|RR|SP|FIFO|late|none` | -21.90 | 19.90 | 19.90 | 0.02 | 0.02 | 0.00 |
| gaming-heavy | 1.2 | 1.20 | overload | `1pf|RR|SP|FIFO|late|none` | -86.84 | 34.65 | 34.65 | 0.30 | 0.30 | 0.00 |
| gaming-heavy | 1.4 | 1.40 | overload | `4pc.JSQB-flow|OHOL|WFQ-pdb|FIFO|late|none` | -118.30 | 20.30 | 20.30 | 2.22 | 2.22 | 2.08 |
| video-heavy | 0.6 | 0.60 | light | `4pc.JSQB-pkt|LQF|WFQ-gbr|FIFO|late|class` | 0.00 | 0.11 | 0.00 | 0.12 | 0.00 | 0.00 |
| video-heavy | 0.8 | 0.80 | near capacity | `4pc.JSQB-flow|OHOL|WFQ-pdb|FIFO|late|class` | -0.08 | 12.51 | 0.08 | 12.21 | 12.21 | 0.00 |
| video-heavy | 1.0 | 1.00 | near capacity | `1pf|RR|SP|FIFO|late|none` | -30.49 | 11.55 | 11.55 | 0.09 | 0.09 | 8.45 |
| video-heavy | 1.2 | 1.20 | overload | `4pc.JSQB-flow|OHOL|WFQ-pdb|FIFO|late|none` | -62.78 | 30.92 | 27.22 | 11.38 | 11.38 | 0.00 |
| video-heavy | 1.4 | 1.40 | overload | `4pc.JSQB-flow|OHOL|WFQ-pdb|FIFO|late|none` | -69.10 | 26.14 | 26.14 | 14.58 | 14.58 | 0.00 |

Mean gap: strict priority default 15.00; best PCF-reach 13.01; best single safe 3.55; best per regime 3.54; best per distribution 1.52.

## Per-class late-or-lost % at the oracle, the best single safe setup and strict priority (mean over seeds)

| point | setup | ptt | voice | gaming | cvideo | bvideo | tcp | igame | be | gaming_heavy |
|---|---|---|---|---|---|---|---|---|---|---|
| balanced-r0.6 | oracle | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | 93.9 | 0.0 |
| balanced-r0.6 | best single safe | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | 0.3 | 100.0 | 0.0 |
| balanced-r0.6 | strict priority | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | 0.3 | 100.0 | 0.0 |
| balanced-r0.8 | oracle | 0.0 | 0.0 | 0.9 | 0.2 | 0.5 | 0.0 | 0.0 | 93.4 | 36.1 |
| balanced-r0.8 | best single safe | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | 9.5 | 100.0 | 0.0 |
| balanced-r0.8 | strict priority | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | 0.1 | 19.8 | 100.0 | 0.0 |
| balanced-r1.0 | oracle | 0.0 | 0.0 | 0.0 | 0.0 | 0.1 | 6.2 | 53.0 | 100.0 | 0.0 |
| balanced-r1.0 | best single safe | 0.0 | 0.0 | 0.0 | 0.0 | 0.1 | 6.2 | 53.0 | 100.0 | 0.0 |
| balanced-r1.0 | strict priority | 0.0 | 0.0 | 0.0 | 0.0 | 0.2 | 17.3 | 97.0 | 100.0 | 0.0 |
| balanced-r1.2 | oracle | 0.0 | 0.0 | 0.0 | 0.1 | 5.4 | 58.4 | 95.3 | 100.0 | 0.0 |
| balanced-r1.2 | best single safe | 0.0 | 0.0 | 0.0 | 0.1 | 5.4 | 58.4 | 95.4 | 100.0 | 0.0 |
| balanced-r1.2 | strict priority | 0.0 | 0.0 | 0.0 | 0.1 | 36.4 | 100.0 | 100.0 | 100.0 | 0.0 |
| balanced-r1.4 | oracle | 0.0 | 0.0 | 0.0 | 4.3 | 35.2 | 85.9 | 99.3 | 100.0 | 0.0 |
| balanced-r1.4 | best single safe | 0.0 | 0.0 | 0.0 | 3.5 | 35.2 | 87.5 | 99.4 | 100.0 | 0.0 |
| balanced-r1.4 | strict priority | 0.0 | 0.0 | 0.0 | 6.7 | 83.8 | 100.0 | 100.0 | 100.0 | 0.0 |
| gaming-heavy-r0.6 | oracle | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | 52.8 | - |
| gaming-heavy-r0.6 | best single safe | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | 99.4 | - |
| gaming-heavy-r0.6 | strict priority | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | 99.4 | - |
| gaming-heavy-r0.8 | oracle | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | 99.5 | - |
| gaming-heavy-r0.8 | best single safe | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | 2.2 | 99.8 | - |
| gaming-heavy-r0.8 | strict priority | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | 2.6 | 99.8 | - |
| gaming-heavy-r1.0 | oracle | 0.0 | 0.0 | 0.0 | 0.1 | 1.0 | 8.9 | 37.0 | 99.0 | - |
| gaming-heavy-r1.0 | best single safe | 0.0 | 0.0 | 0.0 | 0.0 | 0.8 | 9.0 | 37.2 | 99.0 | - |
| gaming-heavy-r1.0 | strict priority | 0.0 | 0.0 | 0.0 | 0.0 | 4.9 | 17.8 | 73.8 | 99.6 | - |
| gaming-heavy-r1.2 | oracle | 0.0 | 0.0 | 0.0 | 4.9 | 28.2 | 66.5 | 84.5 | 100.0 | - |
| gaming-heavy-r1.2 | best single safe | 0.0 | 0.0 | 0.0 | 4.4 | 28.0 | 68.3 | 85.0 | 100.0 | - |
| gaming-heavy-r1.2 | strict priority | 0.0 | 0.0 | 0.0 | 15.7 | 81.4 | 86.5 | 98.9 | 100.0 | - |
| gaming-heavy-r1.4 | oracle | 0.0 | 0.0 | 42.6 | 13.6 | 35.4 | 0.0 | 0.0 | 99.9 | - |
| gaming-heavy-r1.4 | best single safe | 0.0 | 0.0 | 0.0 | 24.3 | 68.4 | 89.4 | 95.6 | 100.0 | - |
| gaming-heavy-r1.4 | strict priority | 0.0 | 0.0 | 0.0 | 73.6 | 94.4 | 100.0 | 100.0 | 100.0 | - |
| video-heavy-r0.6 | oracle | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | 66.0 | - |
| video-heavy-r0.6 | best single safe | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | 0.6 | 100.0 | - |
| video-heavy-r0.6 | strict priority | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | 0.6 | 100.0 | - |
| video-heavy-r0.8 | oracle | 0.0 | 0.0 | 0.0 | 0.2 | 0.2 | 0.0 | 0.0 | 99.8 | - |
| video-heavy-r0.8 | best single safe | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | 0.3 | 11.1 | 100.0 | - |
| video-heavy-r0.8 | strict priority | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | 0.4 | 12.5 | 100.0 | - |
| video-heavy-r1.0 | oracle | 0.0 | 0.0 | 0.0 | 0.0 | 0.8 | 17.5 | 59.1 | 100.0 | - |
| video-heavy-r1.0 | best single safe | 0.0 | 0.0 | 0.0 | 0.0 | 0.3 | 17.1 | 60.4 | 100.0 | - |
| video-heavy-r1.0 | strict priority | 0.0 | 0.0 | 0.0 | 0.0 | 0.9 | 42.8 | 91.4 | 100.0 | - |
| video-heavy-r1.2 | oracle | 0.0 | 0.0 | 0.0 | 19.1 | 44.8 | 0.0 | 0.0 | 100.0 | - |
| video-heavy-r1.2 | best single safe | 0.0 | 0.0 | 0.0 | 0.2 | 13.6 | 83.6 | 98.5 | 100.0 | - |
| video-heavy-r1.2 | strict priority | 0.0 | 0.0 | 0.0 | 0.2 | 93.3 | 100.0 | 100.0 | 100.0 | - |
| video-heavy-r1.4 | oracle | 0.0 | 0.0 | 0.0 | 35.9 | 58.4 | 1.2 | 0.0 | 100.0 | - |
| video-heavy-r1.4 | best single safe | 0.0 | 0.0 | 0.0 | 1.0 | 43.4 | 99.0 | 100.0 | 100.0 | - |
| video-heavy-r1.4 | strict priority | 0.0 | 0.0 | 0.0 | 1.2 | 100.0 | 100.0 | 100.0 | 100.0 | - |

## Top 5 setups per point

- balanced-r0.6: `1pc|-|WFQ-gbr|FIFO|late|flow` 0.00; `1pc|-|WFQ-gbr|FIFO|late|none` 0.00; `1pc|-|WFQ-gbr|FIFO|tail|flow` 0.00; `1pc|-|WFQ-gbr|FIFO|tail|none` 0.00; `1pc|-|WFQ-pdb|FIFO|late|flow` 0.00
- balanced-r0.8: `4pc.JSQP-pkt|RR|WFQ-pdb|FIFO|late|flow` -0.32; `1pc|-|WFQ-pdb|FIFO|late|flow` -0.32; `1pf|OHOL|WFQ-pdb|FIFO|late|flow` -0.32; `4pc.JSQB-flow|OHOL|WFQ-pdb|FIFO|late|flow` -0.32; `4pc.JSQB-pkt|OHOL|WFQ-pdb|FIFO|late|flow` -0.32
- balanced-r1.0: `1pc|-|SP|FIFO|late|none` -21.86; `1pf|OHOL|SP|FIFO|late|none` -21.86; `4pc.JSQB-pkt|OHOL|SP|FIFO|late|none` -21.86; `4pc.JSQP-pkt|OHOL|SP|FIFO|late|none` -21.86; `4pc.RR-pkt|OHOL|SP|FIFO|late|none` -21.86
- balanced-r1.2: `1pf|OHOL|SP|FIFO|late|none` -56.86; `4pc.RR-pkt|RR|SP|FIFO|late|none` -56.87; `1pc|-|SP|FIFO|late|none` -56.87; `4pc.JSQP-pkt|OHOL|SP|FIFO|late|none` -56.87; `4pc.RR-pkt|OHOL|SP|FIFO|late|none` -56.87
- balanced-r1.4: `1pf|RR|SP|FIFO|late|none` -94.94; `4pc.JSQB-flow|RR|SP|FIFO|late|none` -94.98; `4pc.JSQP-flow|RR|SP|FIFO|late|none` -94.98; `4pc.RR-flow|RR|SP|FIFO|late|none` -94.98; `1pf|LQF|SP|FIFO|late|none` -95.02
- gaming-heavy-r0.6: `1pc|-|SP|FIFO|late|class` 0.00; `1pc|-|SP|FIFO|late|flow` 0.00; `1pc|-|SP|FIFO|late|none` 0.00; `1pc|-|SP|FIFO|tail|class` 0.00; `1pc|-|SP|FIFO|tail|flow` 0.00
- gaming-heavy-r0.8: `1pc|-|WFQ-pdb|FIFO|late|class` -0.00; `1pc|-|WFQ-pdb|FIFO|late|flow` -0.00; `1pc|-|WFQ-pdb|FIFO|late|none` -0.00; `1pc|-|WFQ-pdb|FIFO|tail|class` -0.00; `1pc|-|WFQ-pdb|FIFO|tail|flow` -0.00
- gaming-heavy-r1.0: `1pf|RR|SP|FIFO|late|none` -21.90; `1pc|-|SP|FIFO|late|none` -21.91; `1pf|OHOL|SP|FIFO|late|none` -21.91; `4pc.JSQB-pkt|OHOL|SP|FIFO|late|none` -21.91; `4pc.JSQP-pkt|OHOL|SP|FIFO|late|none` -21.91
- gaming-heavy-r1.2: `1pf|RR|SP|FIFO|late|none` -86.84; `4pc.JSQB-flow|RR|SP|FIFO|late|none` -86.93; `4pc.JSQP-flow|RR|SP|FIFO|late|none` -86.93; `4pc.RR-flow|RR|SP|FIFO|late|none` -86.93; `1pf|LQF|SP|FIFO|late|none` -86.98
- gaming-heavy-r1.4: `1pc|-|WFQ-pdb|FIFO|late|none` -118.30; `1pf|OHOL|WFQ-pdb|FIFO|late|none` -118.30; `4pc.JSQB-flow|OHOL|WFQ-pdb|FIFO|late|none` -118.30; `4pc.JSQB-pkt|OHOL|WFQ-pdb|FIFO|late|none` -118.30; `4pc.JSQP-flow|OHOL|WFQ-pdb|FIFO|late|none` -118.30
- video-heavy-r0.6: `1pc|-|WFQ-gbr|FIFO|late|class` 0.00; `1pc|-|WFQ-gbr|FIFO|late|flow` 0.00; `1pc|-|WFQ-gbr|FIFO|late|none` 0.00; `1pc|-|WFQ-gbr|FIFO|tail|class` 0.00; `1pc|-|WFQ-gbr|FIFO|tail|flow` 0.00
- video-heavy-r0.8: `1pc|-|WFQ-pdb|FIFO|late|class` -0.08; `1pc|-|WFQ-pdb|FIFO|late|flow` -0.08; `1pc|-|WFQ-pdb|FIFO|late|none` -0.08; `1pf|OHOL|WFQ-pdb|FIFO|late|class` -0.08; `1pf|OHOL|WFQ-pdb|FIFO|late|flow` -0.08
- video-heavy-r1.0: `1pf|RR|SP|FIFO|late|none` -30.49; `4pc.JSQB-flow|RR|SP|FIFO|late|none` -30.51; `4pc.JSQP-flow|RR|SP|FIFO|late|none` -30.51; `4pc.RR-flow|RR|SP|FIFO|late|none` -30.51; `4pc.JSQB-flow|LQF|SP|FIFO|late|none` -30.53
- video-heavy-r1.2: `1pc|-|WFQ-pdb|FIFO|late|none` -62.78; `1pf|OHOL|WFQ-pdb|FIFO|late|none` -62.78; `4pc.JSQB-flow|OHOL|WFQ-pdb|FIFO|late|none` -62.78; `4pc.JSQB-pkt|OHOL|WFQ-pdb|FIFO|late|none` -62.78; `4pc.JSQP-flow|OHOL|WFQ-pdb|FIFO|late|none` -62.78
- video-heavy-r1.4: `1pc|-|WFQ-pdb|FIFO|late|none` -69.10; `1pf|OHOL|WFQ-pdb|FIFO|late|none` -69.10; `4pc.JSQB-flow|OHOL|WFQ-pdb|FIFO|late|none` -69.10; `4pc.JSQB-pkt|OHOL|WFQ-pdb|FIFO|late|none` -69.10; `4pc.JSQP-flow|OHOL|WFQ-pdb|FIFO|late|none` -69.10

## What the oracle changes along the ramp

- balanced-r0.6: layout 4pc.JSQB-flow, inner RR, outer WFQ-pdb, drop late, bucket none
- balanced-r0.8: layout 4pc.JSQP-pkt, inner RR, outer WFQ-pdb, drop late, bucket flow
- balanced-r1.0: layout 1pc, inner -, outer SP, drop late, bucket none
- balanced-r1.2: layout 1pf, inner OHOL, outer SP, drop late, bucket none
- balanced-r1.4: layout 1pf, inner RR, outer SP, drop late, bucket none
- gaming-heavy-r0.6: layout 4pc.JSQB-pkt, inner LQF, outer WFQ-prio, drop late, bucket class
- gaming-heavy-r0.8: layout 4pc.JSQB-flow, inner OHOL, outer WFQ-pdb, drop late, bucket class
- gaming-heavy-r1.0: layout 1pf, inner RR, outer SP, drop late, bucket none
- gaming-heavy-r1.2: layout 1pf, inner RR, outer SP, drop late, bucket none
- gaming-heavy-r1.4: layout 4pc.JSQB-flow, inner OHOL, outer WFQ-pdb, drop late, bucket none
- video-heavy-r0.6: layout 4pc.JSQB-pkt, inner LQF, outer WFQ-gbr, drop late, bucket class
- video-heavy-r0.8: layout 4pc.JSQB-flow, inner OHOL, outer WFQ-pdb, drop late, bucket class
- video-heavy-r1.0: layout 1pf, inner RR, outer SP, drop late, bucket none
- video-heavy-r1.2: layout 4pc.JSQB-flow, inner OHOL, outer WFQ-pdb, drop late, bucket none
- video-heavy-r1.4: layout 4pc.JSQB-flow, inner OHOL, outer WFQ-pdb, drop late, bucket none
