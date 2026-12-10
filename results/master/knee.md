# Knee map (B1): split 5/85/10, voice+gaming load 0.70 to 1.00 (exact), 528 setups x 10 seeds, core20 lambda 20

Runs: 37030, errors 0. Per-flow rate 2.04 to 2.40 Mbit/s (guarantee 2.2).

| cell | voice+gaming | calls | flows | flow rate Mbit/s | oracle setup | oracle gaming % | oracle BE Mbit/s | best single safe setup (grid): score gap / gaming gap | tuned rule R1 (theta 0.91): score gap / gaming gap | run 1 rule R0: score gap / gaming gap | PCF-reach (drop-late default, best of 8): score gap / gaming gap | PCF-reach (drop-when-full default, best of 8): score gap / gaming gap | strict priority (vendor default): score gap / gaming gap | best strict-priority setup: score gap / gaming gap | best WFQ setup: score gap / gaming gap |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| knee-vg0.70 | 0.70 | 6 | 6 | 2.22 | strict priority, 1 queue per class, drop late, no bucket | 0.00 | 1.47 | 0.00 / +0.00 | 0.00 / +0.00 | 0.45 / +0.45 | 0.00 / +0.00 | 0.00 / +0.00 | 0.00 / +0.00 | 0.00 / +0.00 | 0.00 / +0.00 |
| knee-vg0.76 | 0.76 | 7 | 7 | 2.06 | strict priority, 1 queue per class, drop late, no bucket | 0.00 | 1.59 | 0.23 / +0.23 | 0.00 / +0.00 | 0.14 / +0.14 | 0.00 / +0.00 | 0.00 / +0.00 | 0.00 / +0.00 | 0.00 / +0.00 | 0.23 / +0.23 |
| knee-vg0.82 | 0.82 | 7 | 7 | 2.23 | strict priority, 1 queue per class, drop late, no bucket | 0.14 | 1.69 | 1.09 / +1.09 | 0.00 / +0.00 | 0.58 / +0.58 | 0.00 / +0.00 | 2.80 / +2.80 | 4.10 / +3.91 | 0.00 / +0.00 | 1.09 / +1.09 |
| knee-vg0.88 | 0.88 | 8 | 8 | 2.09 | strict priority, 1 queue per flow, largest queue first, drop late, no bucket | 0.72 | 1.40 | 2.37 / +3.02 | 0.06 / -0.12 | 0.10 / +0.01 | 0.06 / -0.12 | 12.94 / +12.56 | 15.26 / +13.75 | 0.00 / +0.00 | 1.01 / +1.67 |
| knee-vg0.92 | 0.92 | 8 | 8 | 2.19 | WFQ guaranteed-rate, 1 queue per class, drop late, no bucket | 4.22 | 1.82 | 1.98 / +1.98 | 0.00 / +0.00 | 3.61 / -2.47 | 0.00 / +0.00 | 31.34 / +24.02 | 34.65 / +26.98 | 0.34 / +0.34 | 0.00 / +0.00 |
| knee-vg0.96 | 0.96 | 8 | 8 | 2.29 | WFQ guaranteed-rate, 1 queue per flow, oldest head of line, drop late, no bucket | 6.78 | 1.75 | 2.48 / +2.48 | 0.00 / +0.00 | 0.32 / +0.32 | 0.00 / +0.00 | 45.04 / +33.83 | 50.80 / +37.58 | 0.32 / +0.32 | 0.00 / +0.00 |
| knee-vg1.00 | 1.00 | 9 | 9 | 2.11 | WFQ guaranteed-rate, 4 queues per class (JSQB-flow), round robin, drop late, bucket per class | 7.26 | 1.08 | 2.99 / +4.68 | 0.05 / -0.08 | 0.07 / -0.06 | 0.05 / -0.08 | 66.51 / +66.38 | 72.10 / +54.29 | 11.97 / -2.11 | 0.00 / +0.00 |
