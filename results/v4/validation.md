# Oracle validation (T6) on the 12 grid cells

## V1 selection bias: in-sample oracle (seeds 1-10) scored on 10 new seeds (16-25)

| cell | regime | in-sample oracle | in-sample score | out-of-sample score of the same setup | bias | out-of-sample oracle | same structure |
|---|---|---|---|---|---|---|---|
| grid-r0.6-g55 | light | strict priority, 1 queue per class, drop when full, no bucket | 0.00 | 0.00 | +0.00 | strict priority, 1 queue per class, drop when full, no bucket (0.00) | yes |
| grid-r0.6-g75 | light | strict priority, 1 queue per class, drop when full, no bucket | 0.00 | 0.00 | +0.00 | strict priority, 1 queue per class, drop when full, no bucket (0.00) | yes |
| grid-r0.6-g85 | light | WFQ guaranteed-rate, 1 queue per class, drop when full, no bucket | 0.00 | 0.00 | +0.00 | strict priority, 1 queue per class, drop when full, no bucket (0.00) | no |
| grid-r0.8-g55 | light | strict priority, 1 queue per class, drop when full, no bucket | 0.00 | 0.00 | +0.00 | strict priority, 1 queue per class, drop when full, no bucket (0.00) | yes |
| grid-r0.8-g75 | light | strict priority, 1 queue per class, drop when full, no bucket | 0.00 | 0.00 | +0.00 | strict priority, 1 queue per class, drop when full, no bucket (0.00) | yes |
| grid-r0.8-g85 | near capacity | strict priority, 1 queue per class, drop when full, no bucket | 0.00 | 0.00 | +0.00 | strict priority, 1 queue per class, drop when full, no bucket (0.00) | yes |
| grid-r1.0-g55 | light | strict priority, 1 queue per class, drop when full, no bucket | 0.00 | 0.00 | +0.00 | strict priority, 1 queue per class, drop when full, no bucket (0.00) | yes |
| grid-r1.0-g75 | near capacity | strict priority, 1 queue per class, drop late, no bucket | -0.10 | -0.08 | -0.02 | strict priority, 1 queue per class, drop late, no bucket (-0.08) | yes |
| grid-r1.0-g85 | near capacity | WFQ guaranteed-rate, 1 queue per class, drop late, no bucket | -4.43 | -4.51 | +0.07 | WFQ guaranteed-rate, 1 queue per class, drop late, no bucket (-4.51) | yes |
| grid-r1.2-g55 | near capacity | strict priority, 1 queue per class, drop when full, no bucket | 0.00 | 0.00 | +0.00 | strict priority, 1 queue per class, drop when full, no bucket (0.00) | yes |
| grid-r1.2-g75 | near capacity | WFQ guaranteed-rate, 1 queue per class, drop late, no bucket | -4.43 | -4.51 | +0.08 | WFQ guaranteed-rate, 1 queue per class, drop late, no bucket (-4.51) | yes |
| grid-r1.2-g85 | overload | WFQ guaranteed-rate, 4 queues per class (RR-flow), oldest head of line, drop late, bucket per class | -11.19 | -11.97 | +0.78 | WFQ guaranteed-rate, 4 queues per class (RR-flow), round robin, drop late, bucket per class (-11.94) | yes |

Selection bias over the hard cells: mean +0.15, max |bias| 0.78 points.

## V2 oracle as a set (within 0.3 of the best or not separable by a one-sided paired bootstrap at 95 %)

| cell | set size (seeds 1-10) | structures (seeds 1-10) | set size (seeds 16-25) | structures (seeds 16-25) | structures agree |
|---|---|---|---|---|---|
| grid-r0.6-g55 | 176 | 64: SP|late|none|1pc, SP|late|none|1pf, SP|late|none|4pc.JSQB-flow, SP|late|none|4pc.JSQB-pkt, SP|late|none|4pc.JSQP-flow, SP|late|none|4pc.JSQP-pkt, SP|late|none|4 | 176 | 64: SP|late|none|1pc, SP|late|none|1pf, SP|late|none|4pc.JSQB-flow, SP|late|none|4pc.JSQB-pkt, SP|late|none|4pc.JSQP-flow, SP|late|none|4pc.JSQP-pkt, SP|late|none|4 | yes |
| grid-r0.6-g75 | 176 | 64: SP|late|none|1pc, SP|late|none|1pf, SP|late|none|4pc.JSQB-flow, SP|late|none|4pc.JSQB-pkt, SP|late|none|4pc.JSQP-flow, SP|late|none|4pc.JSQP-pkt, SP|late|none|4 | 176 | 64: SP|late|none|1pc, SP|late|none|1pf, SP|late|none|4pc.JSQB-flow, SP|late|none|4pc.JSQB-pkt, SP|late|none|4pc.JSQP-flow, SP|late|none|4pc.JSQP-pkt, SP|late|none|4 | yes |
| grid-r0.6-g85 | 176 | 64: SP|late|none|1pc, SP|late|none|1pf, SP|late|none|4pc.JSQB-flow, SP|late|none|4pc.JSQB-pkt, SP|late|none|4pc.JSQP-flow, SP|late|none|4pc.JSQP-pkt, SP|late|none|4 | 176 | 64: SP|late|none|1pc, SP|late|none|1pf, SP|late|none|4pc.JSQB-flow, SP|late|none|4pc.JSQB-pkt, SP|late|none|4pc.JSQP-flow, SP|late|none|4pc.JSQP-pkt, SP|late|none|4 | yes |
| grid-r0.8-g55 | 176 | 64: SP|late|none|1pc, SP|late|none|1pf, SP|late|none|4pc.JSQB-flow, SP|late|none|4pc.JSQB-pkt, SP|late|none|4pc.JSQP-flow, SP|late|none|4pc.JSQP-pkt, SP|late|none|4 | 176 | 64: SP|late|none|1pc, SP|late|none|1pf, SP|late|none|4pc.JSQB-flow, SP|late|none|4pc.JSQB-pkt, SP|late|none|4pc.JSQP-flow, SP|late|none|4pc.JSQP-pkt, SP|late|none|4 | yes |
| grid-r0.8-g75 | 176 | 64: SP|late|none|1pc, SP|late|none|1pf, SP|late|none|4pc.JSQB-flow, SP|late|none|4pc.JSQB-pkt, SP|late|none|4pc.JSQP-flow, SP|late|none|4pc.JSQP-pkt, SP|late|none|4 | 176 | 64: SP|late|none|1pc, SP|late|none|1pf, SP|late|none|4pc.JSQB-flow, SP|late|none|4pc.JSQB-pkt, SP|late|none|4pc.JSQP-flow, SP|late|none|4pc.JSQP-pkt, SP|late|none|4 | yes |
| grid-r0.8-g85 | 176 | 64: SP|late|none|1pc, SP|late|none|1pf, SP|late|none|4pc.JSQB-flow, SP|late|none|4pc.JSQB-pkt, SP|late|none|4pc.JSQP-flow, SP|late|none|4pc.JSQP-pkt, SP|late|none|4 | 150 | 64: SP|late|none|1pc, SP|late|none|1pf, SP|late|none|4pc.JSQB-flow, SP|late|none|4pc.JSQB-pkt, SP|late|none|4pc.JSQP-flow, SP|late|none|4pc.JSQP-pkt, SP|late|none|4 | yes |
| grid-r1.0-g55 | 110 | 40: SP|late|none|1pc, SP|late|none|1pf, SP|late|none|4pc.JSQB-flow, SP|late|none|4pc.JSQB-pkt, SP|late|none|4pc.JSQP-flow, SP|late|none|4pc.JSQP-pkt, SP|late|none|4 | 122 | 48: SP|late|none|1pc, SP|late|none|1pf, SP|late|none|4pc.JSQB-flow, SP|late|none|4pc.JSQB-pkt, SP|late|none|4pc.JSQP-flow, SP|late|none|4pc.JSQP-pkt, SP|late|none|4 | yes |
| grid-r1.0-g75 | 44 | 16: SP|late|flow|1pc, SP|late|flow|1pf, SP|late|flow|4pc.JSQB-flow, SP|late|flow|4pc.JSQB-pkt, SP|late|flow|4pc.JSQP-flow, SP|late|flow|4pc.JSQP-pkt, SP|late|flow|4 | 22 | 8: SP|late|none|1pc, SP|late|none|1pf, SP|late|none|4pc.JSQB-flow, SP|late|none|4pc.JSQB-pkt, SP|late|none|4pc.JSQP-flow, SP|late|none|4pc.JSQP-pkt, SP|late|none|4 | yes |
| grid-r1.0-g85 | 36 | 16: WFQ-gbr|late|flow|1pc, WFQ-gbr|late|flow|1pf, WFQ-gbr|late|flow|4pc.JSQB-flow, WFQ-gbr|late|flow|4pc.JSQB-pkt, WFQ-gbr|late|flow|4pc.JSQP-flow, WFQ-gbr|late|flo | 51 | 32: WFQ-gbr|late|flow|1pc, WFQ-gbr|late|flow|1pf, WFQ-gbr|late|flow|4pc.JSQB-flow, WFQ-gbr|late|flow|4pc.JSQB-pkt, WFQ-gbr|late|flow|4pc.JSQP-flow, WFQ-gbr|late|flo | yes |
| grid-r1.2-g55 | 66 | 24: SP|late|none|1pc, SP|late|none|1pf, SP|late|none|4pc.JSQB-flow, SP|late|none|4pc.JSQB-pkt, SP|late|none|4pc.JSQP-flow, SP|late|none|4pc.JSQP-pkt, SP|late|none|4 | 66 | 24: SP|late|none|1pc, SP|late|none|1pf, SP|late|none|4pc.JSQB-flow, SP|late|none|4pc.JSQB-pkt, SP|late|none|4pc.JSQP-flow, SP|late|none|4pc.JSQP-pkt, SP|late|none|4 | yes |
| grid-r1.2-g75 | 80 | 32: SP|late|flow|1pc, SP|late|flow|1pf, SP|late|flow|4pc.JSQB-flow, SP|late|flow|4pc.JSQB-pkt, SP|late|flow|4pc.JSQP-flow, SP|late|flow|4pc.JSQP-pkt, SP|late|flow|4 | 76 | 32: SP|late|flow|1pc, SP|late|flow|1pf, SP|late|flow|4pc.JSQB-flow, SP|late|flow|4pc.JSQB-pkt, SP|late|flow|4pc.JSQP-flow, SP|late|flow|4pc.JSQP-pkt, SP|late|flow|4 | yes |
| grid-r1.2-g85 | 36 | 24: WFQ-gbr|late|class|1pc, WFQ-gbr|late|class|1pf, WFQ-gbr|late|class|4pc.JSQB-flow, WFQ-gbr|late|class|4pc.JSQB-pkt, WFQ-gbr|late|class|4pc.JSQP-flow, WFQ-gbr|lat | 35 | 24: WFQ-gbr|late|class|1pc, WFQ-gbr|late|class|1pf, WFQ-gbr|late|class|4pc.JSQB-flow, WFQ-gbr|late|class|4pc.JSQB-pkt, WFQ-gbr|late|class|4pc.JSQP-flow, WFQ-gbr|lat | yes |

## V3 sensitivity: oracle structure per cell under score variants (seeds 1-10)

| variant | r0.6-g55 | r0.6-g75 | r0.6-g85 | r0.8-g55 | r0.8-g75 | r0.8-g85 | r1.0-g55 | r1.0-g75 | r1.0-g85 | r1.2-g55 | r1.2-g75 | r1.2-g85 |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| lambda 0 | SP|tail|none|1pc | SP|tail|none|1pc | SP|tail|none|1pc | SP|tail|none|1pc | SP|tail|none|1pc | SP|tail|none|1pc | SP|tail|none|1pc | SP|late|none|1pc | SP|late|none|1pc | SP|tail|none|1pc | SP|late|none|1pc | SP|late|class|1pc |
| lambda 5 | SP|tail|none|1pc | SP|tail|none|1pc | WFQ-gbr|tail|none|1pc | SP|tail|none|1pc | SP|tail|none|1pc | SP|tail|none|1pc | SP|tail|none|1pc | SP|late|none|1pc | SP|late|flow|4pc.RR-flow | SP|tail|none|1pc | SP|late|flow|4pc.RR-flow | WFQ-gbr|late|class|4pc.RR-flow |
| lambda 20 (base) | SP|tail|none|1pc | SP|tail|none|1pc | WFQ-gbr|tail|none|1pc | SP|tail|none|1pc | SP|tail|none|1pc | SP|tail|none|1pc | SP|tail|none|1pc | SP|late|none|1pc | WFQ-gbr|late|none|1pc | SP|tail|none|1pc | WFQ-gbr|late|none|1pc | WFQ-gbr|late|class|4pc.RR-flow |
| lambda 100 | SP|tail|none|1pc | SP|tail|none|1pc | WFQ-gbr|tail|none|1pc | SP|tail|none|1pc | SP|tail|none|1pc | SP|tail|none|1pc | SP|tail|none|1pc | SP|late|none|1pc | WFQ-gbr|late|none|1pc | SP|tail|none|1pc | WFQ-gbr|late|none|1pc | WFQ-pdb|late|class|1pc |
| legacy budgets | SP|tail|none|1pc | SP|tail|none|1pc | WFQ-gbr|tail|none|1pc | SP|tail|none|1pc | SP|tail|none|1pc | SP|tail|none|1pc | SP|tail|none|1pc | SP|tail|none|4pc.JSQP-pkt | WFQ-gbr|tail|none|4pc.JSQB-pkt | SP|tail|none|1pc | WFQ-gbr|tail|none|4pc.JSQB-pkt | WFQ-gbr|tail|class|4pc.JSQP-pkt |
| floor 3 % | SP|tail|none|1pc | SP|tail|none|1pc | WFQ-gbr|tail|none|1pc | SP|tail|none|1pc | SP|tail|none|1pc | SP|tail|none|1pc | SP|tail|none|1pc | SP|late|none|1pc | WFQ-gbr|late|none|1pc | SP|tail|none|1pc | SP|late|flow|4pc.RR-flow | WFQ-gbr|late|class|4pc.RR-flow |
| floor 10 % | SP|tail|none|1pc | SP|tail|none|1pc | WFQ-gbr|tail|none|1pc | SP|tail|none|1pc | SP|tail|none|1pc | SP|tail|none|1pc | SP|tail|none|1pc | SP|late|none|4pc.JSQB-pkt | SP|tail|class|1pc | SP|tail|none|1pc | WFQ-gbr|late|class|1pf | WFQ-pdb|late|class|1pc |
| voice threshold 2 % | SP|tail|none|1pc | SP|tail|none|1pc | WFQ-gbr|tail|none|1pc | SP|tail|none|1pc | SP|tail|none|1pc | SP|tail|none|1pc | SP|tail|none|1pc | SP|late|none|1pc | WFQ-gbr|late|none|1pc | SP|tail|none|1pc | WFQ-gbr|late|none|1pc | WFQ-gbr|late|class|4pc.RR-flow |

## V4 analytic cross-check (seeds 1-10)

| cell | load | pairs (outer, bucket, queue) where drop late beats drop when full / total | mean gain of drop late (points) | Eq. 3 predicts | oracle outer rule | agrees |
|---|---|---|---|---|---|---|
| grid-r0.6-g55 | 0.359 | 0 / 264 | +0.00 | SP | SP | tie |
| grid-r0.6-g75 | 0.469 | 0 / 264 | +0.00 | SP | SP | tie |
| grid-r0.6-g85 | 0.579 | 0 / 264 | +0.00 | SP | WFQ-gbr | tie |
| grid-r0.8-g55 | 0.474 | 44 / 264 | +0.01 | SP | SP | tie |
| grid-r0.8-g75 | 0.584 | 88 / 264 | +0.02 | SP | SP | tie |
| grid-r0.8-g85 | 0.694 | 132 / 264 | +0.05 | SP | SP | tie |
| grid-r1.0-g55 | 0.596 | 110 / 264 | +7.62 | SP | SP | tie |
| grid-r1.0-g75 | 0.816 | 216 / 264 | +23.07 | SP | SP | yes |
| grid-r1.0-g85 | 0.926 | 231 / 264 | +31.24 | SP | WFQ-gbr | NO |
| grid-r1.2-g55 | 0.711 | 153 / 264 | +14.00 | SP | SP | yes |
| grid-r1.2-g75 | 0.931 | 233 / 264 | +46.05 | SP | WFQ-gbr | NO |
| grid-r1.2-g85 | 1.041 | 264 / 264 | +63.67 | WFQ | WFQ-gbr | yes |

Cells where the oracle contradicts Eq. 3 (not a tie): ['grid-r1.0-g85', 'grid-r1.2-g75'] (the knee lies between 0.88 and 0.92 on this traffic, B1 of run 2).

## V5 verdict: **FLAG**

- selection bias up to 0.78 points in the hard cells
