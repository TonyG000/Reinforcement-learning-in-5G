# Training and evaluation of the multi-SLA policy (objective `sla`)

- Training: 120 sampled mixes x 528 setups = 63360 rows, one seed; regressor HGB (600 iterations). Safe setups (no voice violation on any training mix): 528.
- Best single safe setup on the training mixes: `1pf|OHOL|WFQ-pdb|FIFO|late|none`. Threshold rule (best fixed setup per regime): light: `4pc.RR-pkt|LQF|WFQ-pdb|FIFO|late|none`; near capacity: `1pc|-|WFQ-pdb|FIFO|late|none`; overload: `1pf|RR|WFQ-pdb|FIFO|late|none`.
- In-sample gap of the argmax policy on the training mixes: 0.33 points.

## Ramp points (test; simulator table, two seeds): gap to the oracle in score7 points

| point | regime | oracle | policy (UPF, all safe setups) | policy (PCF-reach 8) | threshold rule | best single safe | strict priority |
|---|---|---|---|---|---|---|---|
| gaming-heavy-r0.6 | light | `1pc|-|SP|FIFO|tail|none` | 0.00 (`4pc.RR-flow|RR|WFQ-prio|FIFO|tail|none`) | 0.00 | 0.00 | 0.00 | 0.00 |
| gaming-heavy-r0.8 | near capacity | `1pc|-|WFQ-pdb|FIFO|tail|none` | 0.00 (`4pc.RR-pkt|OHOL|WFQ-pdb|FIFO|late|none`) | 0.52 | 0.00 | 0.00 | 0.52 |
| gaming-heavy-r1.0 | near capacity | `1pf|RR|SP|FIFO|late|none` | 0.02 (`4pc.JSQP-pkt|OHOL|SP|FIFO|late|none`) | 19.90 | 30.22 | 30.22 | 19.90 |
| gaming-heavy-r1.2 | overload | `1pf|RR|SP|FIFO|late|none` | 23.67 (`4pc.RR-flow|RR|WFQ-pdb|FIFO|late|none`) | 34.65 | 23.67 | 8.45 | 34.65 |
| gaming-heavy-r1.4 | overload | `1pc|-|WFQ-pdb|FIFO|late|none` | 2.25 (`1pf|OHOL|SP|FIFO|late|none`) | 20.30 | 0.28 | 0.00 | 20.30 |
| video-heavy-r0.6 | light | `1pc|-|WFQ-pdb|FIFO|tail|none` | 0.12 (`4pc.RR-pkt|LQF|SP|FIFO|late|flow`) | 0.00 | 0.00 | 0.00 | 0.11 |
| video-heavy-r0.8 | near capacity | `1pc|-|WFQ-pdb|FIFO|late|none` | 0.00 (`4pc.RR-pkt|LQF|WFQ-pdb|FIFO|late|class`) | 0.08 | 0.00 | 0.00 | 12.51 |
| video-heavy-r1.0 | near capacity | `1pf|RR|SP|FIFO|late|none` | 11.04 (`4pc.RR-flow|RR|SP|FIFO|tail|none`) | 11.55 | 8.45 | 8.45 | 11.55 |
| video-heavy-r1.2 | overload | `1pc|-|WFQ-pdb|FIFO|late|none` | 10.88 (`4pc.RR-flow|RR|SP|FIFO|late|none`) | 30.92 | 0.07 | 0.00 | 30.92 |
| video-heavy-r1.4 | overload | `1pc|-|WFQ-pdb|FIFO|late|none` | 0.11 (`4pc.RR-pkt|LQF|WFQ-pdb|FIFO|late|none`) | 26.14 | 0.16 | 0.00 | 26.14 |
| balanced-r0.6 | near capacity | `1pc|-|WFQ-prio|FIFO|tail|none` | 0.00 (`4pc.RR-flow|RR|WFQ-gbr|FIFO|late|flow`) | 0.00 | 0.00 | 0.00 | 0.07 |
| balanced-r0.8 | near capacity | `4pc.JSQP-pkt|RR|WFQ-pdb|FIFO|late|flow` | 0.08 (`4pc.RR-pkt|OHOL|WFQ-pdb|FIFO|late|none`) | 11.57 | 0.08 | 0.08 | 13.65 |
| balanced-r1.0 | overload | `1pc|-|SP|FIFO|late|none` | 15.38 (`4pc.RR-flow|RR|SP|FIFO|tail|none`) | 16.04 | 35.23 | 60.74 | 16.04 |
| balanced-r1.2 | overload | `1pf|OHOL|SP|FIFO|late|none` | 0.01 (`4pc.RR-pkt|OHOL|SP|FIFO|late|none`) | 25.44 | 60.94 | 61.87 | 25.44 |
| balanced-r1.4 | overload | `1pf|RR|SP|FIFO|late|none` | 0.27 (`4pc.RR-pkt|LQF|SP|FIFO|late|none`) | 13.17 | 35.81 | 37.97 | 13.17 |

Mean gaps: dm 4.26; pcf 14.02; rule 12.99; bss 13.85; sp 15.00.
