# Step 0.1: stored runs rescored with score6 (no best-effort floor, overload line at voice+gaming = 1.0)

Oracles are approximate: the halving kept sets were chosen under the old score; a pick outside a mix's kept set is scored with its seed-A1 run only and counted as 'unkept'.

Best single safe setup under score6 on the 242 training mixes (no voice violation on any training seed, best mean score6): `1pf|OHOL|SP|FIFO|late|none` = strict priority, 1 queue per flow, oldest head of line, drop late, no bucket.

## Training mixes: per-regime oracle structure under score6

| regime | mixes | oracle structures (share) |
|---|---|---|
| light | 123 | SP|tail|none|1pc 1.00 |
| near capacity | 69 | SP|tail|none|1pc 0.48, SP|late|none|1pc 0.29, SP|late|none|1pf 0.19, SP|late|class|1pf 0.03, SP|tail|none|1pf 0.01 |
| overload | 50 | SP|late|class|4pc.RR-flow 0.46, SP|late|flow|1pf 0.20, SP|late|none|1pf 0.12, SP|late|class|1pf 0.10, SP|late|none|1pc 0.06 |

## Knee (training mixes): strict priority minus guaranteed-rate WFQ (best setup of each) by voice+gaming load

| vg bin | mean (strict priority - WFQ-gbr), score6 points | mixes |
|---|---|---|
| 0.2-0.3 | +0.00 | 15 |
| 0.3-0.4 | +0.05 | 34 |
| 0.4-0.5 | +1.05 | 36 |
| 0.5-0.6 | +2.24 | 22 |
| 0.6-0.7 | +3.81 | 24 |
| 0.7-0.8 | +5.01 | 26 |
| 0.8-0.9 | +4.64 | 20 |
| 0.9-1.0 | +3.22 | 15 |
| 1.0-1.1 | +39.69 | 23 |
| 1.1-1.2 | +85.93 | 22 |
| 1.2-1.3 | +82.28 | 5 |

Threshold that best separates the sign: vg = 1.28 (agreement 242 of 242); strict priority wins everywhere: True.

## Test sets: H1 to H4 under score6 (POST-HOC; criteria from FROZEN/prereg.md; old values from results/v4/eval/criteria.json)

| set | hard mixes | H1 best single safe gap (old) | H2 best rule gap (old) | H3 PCF-reach drop-late gap (old) | H4 structures >= 10 % (old) | verdict (old) | unkept fraction of the best single safe picks |
|---|---|---|---|---|---|---|---|
| ta | 81 | 1.26 (4.45) | 7.91 [R2 (strict priority + class policer)] (9.65) | 0.95 (3.37) | 4 (2) | EASY (EASY) | 0.36 |
|  | structures: SP|late|none|1pc 0.26, SP|late|none|1pf 0.20, SP|tail|none|1pf 0.17, SP|tail|none|1pc 0.14, SP|late|class|1pf 0.10, SP|late|class|1pc 0.06 | | | | | | |
| tw | 50 | 0.84 (3.24) | 7.15 [R2 (strict priority + class policer)] (15.02) | 0.51 (2.37) | 4 (4) | EASY (HARD) | 0.28 |
|  | structures: SP|late|class|1pf 0.20, SP|tail|none|1pf 0.20, SP|late|none|1pc 0.20, SP|late|flow|4pc.RR-flow 0.16, SP|late|class|1pc 0.08, SP|late|class|4pc.RR-flow 0.06 | | | | | | |
| tb | 31 | 1.33 (5.14) | 19.26 [R2 (strict priority + class policer)] (18.87) | 1.53 (5.74) | 1 (1) | EASY (EASY) | 0.10 |
|  | structures: SP|late|none|1pf 0.61, SP|tail|none|1pf 0.10, SP|tail|none|1pc 0.10, SP|late|none|1pc 0.10, SP|late|flow|1pf 0.03, SP|late|class|4pc.JSQP-pkt 0.03 | | | | | | |

Rules on the training mixes under score6 (mean score6): R2 (strict priority + class policer) -9.86, R4 -16.21, R0 (run 1 rule) -16.67, R1 (theta 0.91) -16.74, strict priority -20.49, R3 (theta 0.95, class policer) -23.76, shared queue -109.62.

Plain reading: see the HARD/EASY column; H1 (best single safe gap) says whether a fixed setup is enough, H4 whether the oracle's structure varies.
