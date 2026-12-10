# Side test: one flow above its guarantee (core20, lambda 20, compliant flows scored)

Base cell grid-r1.0-g75 (8 calls, 7 gaming flows, best effort 0.184 of the link); the first gaming flow at 2x and 4x of 2.2 Mbit/s. Runs: 10580, 0 errors.

| point | policy | setup | compliant gaming late-or-lost % | heavy flow late-or-lost % | voice % | best effort Mbit/s | score | gap to oracle (pp) |
|---|---|---|---|---|---|---|---|---|
| side-grid-r1.0-g75-h2 | oracle | strict priority, 1 queue per flow, round robin, drop late, bucket per flow | 0.42 | 41.44 | 0.00 | 2.73 | -0.42 | +0.00 |
| side-grid-r1.0-g75-h2 | best single safe setup (grid) | WFQ delay-budget, 4 queues per class (JSQB-flow), oldest head of line, drop late, no bucket | 8.85 | 13.42 | 0.00 | 2.99 | -8.85 | +8.43 |
| side-grid-r1.0-g75-h2 | best setup with a bucket per flow | strict priority, 1 queue per flow, round robin, drop late, bucket per flow | 0.42 | 41.44 | 0.00 | 2.73 | -0.42 | +0.00 |
| side-grid-r1.0-g75-h2 | best setup with a bucket per class | strict priority, 1 queue per class, drop late, bucket per class | 11.75 | 18.60 | 0.00 | 3.47 | -11.75 | +11.33 |
| side-grid-r1.0-g75-h2 | best setup without any bucket | WFQ delay-budget, 1 queue per flow, round robin, drop late, no bucket | 0.79 | 39.34 | 0.00 | 2.91 | -0.79 | +0.37 |
| side-grid-r1.0-g75-h2 | PCF-reach strict (best of 4) | strict priority, 1 queue per class, drop when full, bucket per flow | 6.13 | 46.08 | 0.00 | 2.76 | -6.13 | +5.72 |
| side-grid-r1.0-g75-h2 | closed-form rule | strict priority, 1 queue per class, drop late, bucket per flow | 0.67 | 40.33 | 0.00 | 2.80 | -0.67 | +0.26 |
| side-grid-r1.0-g75-h2 | strict priority (vendor default) | strict priority, 1 queue per class, drop when full, no bucket | 41.40 | 46.06 | 0.00 | 1.37 | -51.48 | +40.98 |
| side-grid-r1.0-g75-h4 | oracle | strict priority, 4 queues per class (JSQB-flow), round robin, drop late, bucket per flow | 0.39 | 71.16 | 0.00 | 2.78 | -0.39 | +0.00 |
| side-grid-r1.0-g75-h4 | best single safe setup (grid) | WFQ delay-budget, 4 queues per class (JSQB-flow), oldest head of line, drop late, no bucket | 11.32 | 46.40 | 0.00 | 2.80 | -11.32 | +10.92 |
| side-grid-r1.0-g75-h4 | best setup with a bucket per flow | strict priority, 4 queues per class (JSQB-flow), round robin, drop late, bucket per flow | 0.39 | 71.16 | 0.00 | 2.78 | -0.39 | +0.00 |
| side-grid-r1.0-g75-h4 | best setup with a bucket per class | strict priority, 1 queue per class, drop late, bucket per class | 15.07 | 49.41 | 0.00 | 3.47 | -15.07 | +14.68 |
| side-grid-r1.0-g75-h4 | best setup without any bucket | WFQ delay-budget, 1 queue per flow, round robin, drop late, no bucket | 0.50 | 64.63 | 0.00 | 2.76 | -0.50 | +0.11 |
| side-grid-r1.0-g75-h4 | PCF-reach strict (best of 4) | strict priority, 1 queue per class, drop when full, bucket per flow | 4.49 | 72.93 | 0.00 | 2.87 | -4.49 | +4.10 |
| side-grid-r1.0-g75-h4 | closed-form rule | WFQ guaranteed-rate, 1 queue per class, drop late, bucket per flow | 4.76 | 72.85 | 0.00 | 3.47 | -4.76 | +4.37 |
| side-grid-r1.0-g75-h4 | strict priority (vendor default) | strict priority, 1 queue per class, drop when full, no bucket | 79.85 | 88.83 | 0.00 | 0.49 | -99.85 | +79.46 |
