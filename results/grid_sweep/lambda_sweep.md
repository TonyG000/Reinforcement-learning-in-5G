# Lambda sweep (T3c): oracle's pick and the best-single-safe gap as the best-effort penalty weight changes

Best single safe setup is re-chosen for each lambda (best mean score with no voice violation).

| lambda | oracle at grid-r1.2-g75 | oracle at grid-r1.2-g85 | best single safe | gaming gap, overload (pp) | score gap, overload | gaming gap, all 12 | score gap, all 12 | PCF strict gaming gap, near cap. |
|---|---|---|---|---|---|---|---|---|
| 0 | strict priority, 4 queues per class (JSQB-flow), oldest head of line, drop late, no bucket (1.89 %, BE 1.44 Mbit/s) | strict priority, 1 queue per class, drop late, bucket per class (6.53 %, BE 0.38 Mbit/s) | strict priority, 1 queue per class, drop late, no bucket | +0.01 | 0.01 | +0.00 | 0.00 | +7.39 |
| 5 | strict priority, 4 queues per class (JSQB-flow), round robin, drop late, bucket per flow (2.23 %, BE 1.50 Mbit/s) | WFQ guaranteed-rate, 4 queues per class (JSQB-flow), oldest head of line, drop late, bucket per class (9.39 %, BE 0.81 Mbit/s) | strict priority, 4 queues per class (JSQB-flow), round robin, drop late, no bucket | -1.36 | 0.90 | -0.24 | 0.16 | +7.31 |
| 20 | WFQ guaranteed-rate, 4 queues per class (JSQB-flow), oldest head of line, drop late, no bucket (4.43 %, BE 2.16 Mbit/s) | WFQ guaranteed-rate, 4 queues per class (JSQB-flow), oldest head of line, drop late, bucket per class (9.39 %, BE 0.81 Mbit/s) | WFQ delay-budget, 4 queues per class (JSQB-flow), oldest head of line, drop late, no bucket | +5.78 | 4.89 | +1.20 | 1.05 | +6.72 |
| 100 | WFQ guaranteed-rate, 4 queues per class (JSQB-flow), oldest head of line, drop late, no bucket (4.43 %, BE 2.16 Mbit/s) | WFQ delay-budget, 1 queue per class, drop late, bucket per class (16.29 %, BE 2.76 Mbit/s) | WFQ delay-budget, 4 queues per class (JSQB-flow), oldest head of line, drop late, no bucket | +2.34 | 2.34 | +0.63 | 0.63 | +13.69 |

Oracle picks that change with lambda (any cell):
- lambda 0: 4 cells differ from lambda 20: grid-r0.6-g85 -> strict priority, 1 queue per class, drop late, no bucket, grid-r1.0-g85 -> strict priority, 4 queues per class (JSQB-flow), oldest head of line, drop late, no bucket, grid-r1.2-g75 -> strict priority, 4 queues per class (JSQB-flow), oldest head of line, drop late, no bucket, grid-r1.2-g85 -> strict priority, 1 queue per class, drop late, bucket per class
- lambda 5: 2 cells differ from lambda 20: grid-r1.0-g85 -> strict priority, 4 queues per class (JSQB-flow), round robin, drop late, bucket per flow, grid-r1.2-g75 -> strict priority, 4 queues per class (JSQB-flow), round robin, drop late, bucket per flow
- lambda 20: 0 cells differ from lambda 20: 
- lambda 100: 1 cells differ from lambda 20: grid-r1.2-g85 -> WFQ delay-budget, 1 queue per class, drop late, bucket per class
