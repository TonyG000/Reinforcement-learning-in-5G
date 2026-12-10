# Eq. 3 check (T3d): is strict priority the oracle's outer rule below 0.95 of the link and WFQ above?

Eq. 3: lambda_g <= 0.95 C - lambda_v, i.e. voice + gaming offered load <= 0.95 of the link. Achieved loads.

| cell | voice+gaming achieved | predicted outer rule | oracle outer rule (lambda 20) | oracle setup | agrees | best SP setup gaming % | best WFQ setup gaming % | SP voice violations |
|---|---|---|---|---|---|---|---|---|
| grid-r0.6-g55 | 0.359 | SP | SP | strict priority, 1 queue per class, drop late, no bucket | tie (both rules within 0.05 pp) | 0.00 (strict priority, 1 queue per class, drop late, no bucket) | 0.00 (WFQ guaranteed-rate, 1 queue per class, drop late, no bucket) | 0 |
| grid-r0.6-g75 | 0.469 | SP | SP | strict priority, 1 queue per class, drop late, no bucket | tie (both rules within 0.05 pp) | 0.00 (strict priority, 1 queue per class, drop late, no bucket) | 0.00 (WFQ guaranteed-rate, 1 queue per class, drop late, no bucket) | 0 |
| grid-r0.6-g85 | 0.579 | SP | WFQ-gbr | WFQ guaranteed-rate, 1 queue per class, drop late, no bucket | tie (both rules within 0.05 pp) | 0.00 (strict priority, 1 queue per class, drop late, no bucket) | 0.00 (WFQ guaranteed-rate, 1 queue per class, drop late, no bucket) | 0 |
| grid-r0.8-g55 | 0.474 | SP | SP | strict priority, 1 queue per class, drop late, no bucket | tie (both rules within 0.05 pp) | 0.00 (strict priority, 1 queue per class, drop late, no bucket) | 0.00 (WFQ delay-budget, 1 queue per class, drop late, no bucket) | 0 |
| grid-r0.8-g75 | 0.584 | SP | SP | strict priority, 1 queue per class, drop late, no bucket | tie (both rules within 0.05 pp) | 0.00 (strict priority, 1 queue per class, drop late, no bucket) | 0.00 (WFQ delay-budget, 1 queue per class, drop late, no bucket) | 0 |
| grid-r0.8-g85 | 0.694 | SP | SP | strict priority, 1 queue per class, drop late, no bucket | tie (both rules within 0.05 pp) | 0.00 (strict priority, 1 queue per class, drop late, no bucket) | 0.01 (WFQ delay-budget, 1 queue per class, drop late, no bucket) | 0 |
| grid-r1.0-g55 | 0.596 | SP | WFQ-pdb | WFQ delay-budget, 1 queue per class, drop late, no bucket | tie (both rules within 0.05 pp) | 0.00 (strict priority, 1 queue per class, drop late, no bucket) | 0.00 (WFQ delay-budget, 1 queue per class, drop late, no bucket) | 0 |
| grid-r1.0-g75 | 0.816 | SP | SP | strict priority, 1 queue per class, drop late, no bucket | yes | 0.10 (strict priority, 1 queue per class, drop late, no bucket) | 2.38 (WFQ delay-budget, 1 queue per class, drop late, no bucket) | 0 |
| grid-r1.0-g85 | 0.926 | SP | WFQ-gbr | WFQ guaranteed-rate, 1 queue per class, drop late, no bucket | no | 4.80 (strict priority, 1 queue per class, drop late, bucket per class) | 4.43 (WFQ guaranteed-rate, 1 queue per class, drop late, no bucket) | 0 |
| grid-r1.2-g55 | 0.711 | SP | SP | strict priority, 1 queue per flow, round robin, drop late, no bucket | yes | 0.00 (strict priority, 1 queue per flow, round robin, drop late, no bucket) | 0.17 (WFQ delay-budget, 1 queue per class, drop late, no bucket) | 0 |
| grid-r1.2-g75 | 0.931 | SP | WFQ-gbr | WFQ guaranteed-rate, 4 queues per class (JSQB-flow), oldest head of line, drop late, no bucket | no | 4.80 (strict priority, 4 queues per class (JSQB-flow), round robin, drop late, bucket per class) | 4.43 (WFQ guaranteed-rate, 4 queues per class (JSQB-flow), oldest head of line, drop late, no bucket) | 0 |
| grid-r1.2-g85 | 1.041 | WFQ | WFQ-gbr | WFQ guaranteed-rate, 4 queues per class (JSQB-flow), oldest head of line, drop late, bucket per class | yes | 6.66 (strict priority, 1 queue per flow, round robin, drop late, bucket per class) | 9.39 (WFQ guaranteed-rate, 4 queues per class (JSQB-flow), oldest head of line, drop late, bucket per class) | 0 |

Agreement: 3 of 5 decisive cells (7 ties where the best strict-priority and the best WFQ setup are within 0.05 pp of gaming misses and of score).

## Drop rule

Oracle picks with drop late: 12 of 12 cells.

| regime | best drop-when-full setup, gaming gap to the oracle (pp, mean) | best drop-late setup, gap | best setup without any bucket, gap | best 1-queue-per-class setup, gap |
|---|---|---|---|---|
| light | +0.00 | +0.00 | +0.00 | +0.00 |
| near capacity | +0.25 | +0.00 | +0.00 | +0.00 |
| overload | +10.69 | +0.00 | +0.00 | +0.00 |
| average (12 cells) | +1.86 | +0.00 | +0.00 | +0.00 |

Per cell: the best drop-when-full setup and the best PCF-reach strict setup against the oracle (gaming pp):

| cell | oracle | best drop-when-full setup | gap | best PCF-reach strict setup | gap |
|---|---|---|---|---|---|
| grid-r0.6-g55 | strict priority, 1 queue per class, drop late, no bucket (0.00 %) | strict priority, 1 queue per class, drop when full, no bucket | +0.00 | strict priority, 1 queue per class, drop when full, no bucket | +0.00 |
| grid-r0.6-g75 | strict priority, 1 queue per class, drop late, no bucket (0.00 %) | strict priority, 1 queue per class, drop when full, no bucket | +0.00 | strict priority, 1 queue per class, drop when full, no bucket | +0.00 |
| grid-r0.6-g85 | WFQ guaranteed-rate, 1 queue per class, drop late, no bucket (0.00 %) | WFQ guaranteed-rate, 1 queue per class, drop when full, no bucket | +0.00 | WFQ guaranteed-rate, 1 queue per class, drop when full, no bucket | +0.00 |
| grid-r0.8-g55 | strict priority, 1 queue per class, drop late, no bucket (0.00 %) | strict priority, 1 queue per class, drop when full, no bucket | +0.00 | strict priority, 1 queue per class, drop when full, no bucket | +0.00 |
| grid-r0.8-g75 | strict priority, 1 queue per class, drop late, no bucket (0.00 %) | strict priority, 1 queue per class, drop when full, no bucket | +0.00 | strict priority, 1 queue per class, drop when full, no bucket | +0.00 |
| grid-r0.8-g85 | strict priority, 1 queue per class, drop late, no bucket (0.00 %) | strict priority, 1 queue per class, drop when full, no bucket | +0.00 | strict priority, 1 queue per class, drop when full, no bucket | +0.00 |
| grid-r1.0-g55 | WFQ delay-budget, 1 queue per class, drop late, no bucket (0.00 %) | WFQ delay-budget, 1 queue per class, drop when full, no bucket | +0.00 | strict priority, 1 queue per class, drop when full, no bucket | +0.00 |
| grid-r1.0-g75 | strict priority, 1 queue per class, drop late, no bucket (0.10 %) | strict priority, 1 queue per flow, round robin, drop when full, bucket per flow | +0.63 | strict priority, 1 queue per class, drop when full, bucket per flow | +2.18 |
| grid-r1.0-g85 | WFQ guaranteed-rate, 1 queue per class, drop late, no bucket (4.43 %) | strict priority, 1 queue per class, drop when full, bucket per class | +0.37 | strict priority, 1 queue per class, drop when full, bucket per flow | +24.68 |
| grid-r1.2-g55 | strict priority, 1 queue per flow, round robin, drop late, no bucket (0.00 %) | strict priority, 1 queue per flow, round robin, drop when full, no bucket | +0.00 | strict priority, 1 queue per class, drop when full, no bucket | +0.00 |
| grid-r1.2-g75 | WFQ guaranteed-rate, 4 queues per class (JSQB-flow), oldest head of line, drop late, no bucket (4.43 %) | strict priority, 4 queues per class (JSQB-flow), round robin, drop when full, bucket per class | +0.37 | strict priority, 1 queue per class, drop when full, bucket per flow | +26.99 |
| grid-r1.2-g85 | WFQ guaranteed-rate, 4 queues per class (JSQB-flow), oldest head of line, drop late, bucket per class (9.39 %) | WFQ guaranteed-rate, 1 queue per flow, round robin, drop when full, bucket per flow | +21.00 | WFQ guaranteed-rate, 1 queue per class, drop when full, bucket per flow | +72.22 |
