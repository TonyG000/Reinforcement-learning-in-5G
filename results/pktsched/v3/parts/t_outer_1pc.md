All rows: 1 queue per class, no dispatch rule, no inner rule; arrival order; drop when the buffer is full; no token bucket.

| test point | configuration (stages that differ) | reps | pass | voice miss % | gaming: p95 delay ms | gaming late % | gaming lost % | gaming Mbit/s | gaming reordered % | best-effort Mbit/s | score − reference (pp, 95 % interval) | best-effort − reference (Mbit/s, 95 % interval) |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| gaming 0.7 × link | strict priority (voice before gaming before best-effort) (reference) | 2 | yes | 0.00 | 4.9 | 0.00 | 0.00 | 12.98 | 0.0 | 5.24 | – | – |
| gaming 0.7 × link | weighted fair queueing, weights from guaranteed rates | 3 | yes | 0.00 | 7.6 | 0.00 | 0.00 | 12.98 | 0.0 | 5.12 | +0.00 ± 0.00 | +0.01 ± 0.14 |
| gaming 0.7 × link | weighted fair queueing, weights from 3GPP priority levels | 2 | yes | 0.00 | 56.0 | 18.27 | 2.32 | 12.64 | 0.0 | 5.60 | +20.59 ± 21.71 | +0.36 ± 0.46 |
| gaming 0.7 × link | weighted fair queueing, weights from delay budgets | 2 | yes | 0.00 | 41.8 | 0.62 | 0.21 | 12.95 | 0.0 | 5.29 | +0.82 ± 10.47 | +0.04 ± 0.54 |
| gaming 0.7 × link | earliest deadline first across classes (deadline = arrival + delay budget) | 3 | no: voice misses 89.86 % > 1 % | 83.14 | 72.3 | 72.09 | 13.84 | 10.97 | 0.0 | 7.07 | +172.81 ± 107.01 **(differs)** | +1.84 ± 0.59 |
| gaming 0.8 × link | strict priority (voice before gaming before best-effort) (reference) | 2 | yes | 0.00 | 8.6 | 0.00 | 0.00 | 15.00 | 0.0 | 3.26 | – | – |
| gaming 0.8 × link | weighted fair queueing, weights from guaranteed rates | 2 | yes | 0.00 | 45.5 | 0.16 | 0.64 | 14.89 | 0.0 | 3.38 | +0.80 ± 0.40 **(differs)** | +0.12 ± 0.06 |
| gaming 0.8 × link | weighted fair queueing, weights from 3GPP priority levels | 2 | yes | 0.00 | 58.1 | 66.47 | 8.95 | 13.50 | 0.0 | 4.82 | +75.42 ± 41.91 **(differs)** | +1.56 ± 0.59 |
| gaming 0.8 × link | weighted fair queueing, weights from delay budgets | 2 | yes | 0.00 | 49.9 | 4.79 | 1.93 | 14.67 | 0.0 | 3.60 | +6.72 ± 7.49 | +0.34 ± 0.21 |
| gaming 0.8 × link | earliest deadline first across classes (deadline = arrival + delay budget) | 2 | no: voice misses 75.95 % > 1 % | 81.63 | 63.1 | 71.00 | 12.38 | 12.96 | 0.0 | 5.23 | +165.01 ± 133.59 **(differs)** | +1.97 ± 1.24 |
| gaming 0.9 × link | strict priority (voice before gaming before best-effort) (reference) | 2 | no: best-effort starved (4.9 % of the link while waiting) | 0.00 | 42.7 | 0.00 | 1.87 | 16.29 | 0.0 | 1.60 | – | – |
| gaming 0.9 × link | weighted fair queueing, weights from guaranteed rates | 2 | yes | 0.00 | 48.4 | 0.67 | 5.38 | 15.64 | 0.0 | 2.48 | +4.18 ± 3.60 **(differs)** | +0.88 ± 0.93 |
| gaming 0.9 × link | weighted fair queueing, weights from 3GPP priority levels | 2 | yes | 0.00 | 55.7 | 33.84 | 11.15 | 14.59 | 0.0 | 3.36 | +43.12 ± 36.54 **(differs)** | +1.76 ± 0.50 |
| gaming 0.9 × link | weighted fair queueing, weights from delay budgets | 2 | yes | 0.00 | 51.1 | 11.08 | 8.23 | 15.12 | 0.0 | 3.03 | +17.44 ± 2.59 **(differs)** | +1.43 ± 0.15 |
| gaming 0.9 × link | earliest deadline first across classes (deadline = arrival + delay budget) | 2 | no: voice misses 39.66 % > 1 % | 37.83 | 55.0 | 32.53 | 10.84 | 14.65 | 0.0 | 3.36 | +79.33 ± 57.26 **(differs)** | +1.76 ± 0.50 |
| gaming 1.1 × link (overload reference) | strict priority (voice before gaming before best-effort) (reference) | 2 | no: best-effort starved (0.0 % of the link while waiting) | 0.00 | 44.8 | 0.00 | 9.89 | 18.03 | 0.0 | 0.14 | – | – |
| gaming 1.1 × link (overload reference) | weighted fair queueing, weights from guaranteed rates | 2 | yes | 0.00 | 49.7 | 2.75 | 17.22 | 16.42 | 0.0 | 1.89 | +10.08 ± 3.53 **(differs)** | +1.75 ± 1.46 |
| gaming 1.1 × link (overload reference) | weighted fair queueing, weights from 3GPP priority levels | 2 | yes | 0.00 | 51.2 | 9.11 | 17.78 | 16.31 | 0.0 | 1.89 | +17.01 ± 7.57 **(differs)** | +1.75 ± 1.46 |
| gaming 1.1 × link (overload reference) | weighted fair queueing, weights from delay budgets | 2 | yes | 0.00 | 50.9 | 8.01 | 17.76 | 16.31 | 0.0 | 1.89 | +15.88 ± 6.55 **(differs)** | +1.75 ± 1.46 |
| gaming 1.1 × link (overload reference) | earliest deadline first across classes (deadline = arrival + delay budget) | 2 | no: voice misses 8.21 % > 1 % | 9.67 | 50.7 | 6.87 | 17.77 | 16.32 | 0.0 | 1.89 | +24.44 ± 26.04 | +1.75 ± 1.46 |
| one flow at 2 × its guaranteed rate | strict priority (voice before gaming before best-effort) (reference) | 2 | yes | 0.00 | 29.3 | 0.00 | 0.48 | 11.36 | 0.0 | 2.51 | – | – |
| one flow at 2 × its guaranteed rate | weighted fair queueing, weights from guaranteed rates | 2 | yes | 0.00 | 48.0 | 0.38 | 3.19 | 11.00 | 0.0 | 3.15 | +3.09 ± 12.28 | +0.65 ± 0.00 |
| one flow at 2 × its guaranteed rate | weighted fair queueing, weights from 3GPP priority levels | 2 | yes | 0.00 | 58.1 | 56.98 | 13.53 | 9.68 | 0.0 | 4.56 | +70.03 ± 47.59 **(differs)** | +2.05 ± 1.31 |
| one flow at 2 × its guaranteed rate | weighted fair queueing, weights from delay budgets | 2 | yes | 0.00 | 50.9 | 8.90 | 5.75 | 10.67 | 0.0 | 3.54 | +14.17 ± 17.27 | +1.03 ± 0.71 |
| one flow at 2 × its guaranteed rate | earliest deadline first across classes (deadline = arrival + delay budget) | 2 | no: voice misses 54.32 % > 1 % | 57.34 | 59.7 | 48.92 | 12.50 | 9.83 | 0.0 | 4.56 | +118.28 ± 87.38 **(differs)** | +2.05 ± 1.31 |
| one flow at 4 × its guaranteed rate (overload reference) | strict priority (voice before gaming before best-effort) (reference) | 2 | no: best-effort starved (0.0 % of the link while waiting) | 0.00 | 44.3 | 0.00 | 6.58 | 10.59 | 0.0 | 0.23 | – | – |
| one flow at 4 × its guaranteed rate (overload reference) | weighted fair queueing, weights from guaranteed rates | 2 | yes | 0.00 | 49.1 | 1.42 | 9.93 | 10.17 | 0.0 | 1.89 | +4.77 ± 24.26 | +1.65 ± 0.47 |
| one flow at 4 × its guaranteed rate (overload reference) | weighted fair queueing, weights from 3GPP priority levels | 2 | yes | 0.00 | 50.9 | 7.68 | 10.84 | 10.06 | 0.0 | 1.89 | +11.94 ± 25.35 | +1.65 ± 0.47 |
| one flow at 4 × its guaranteed rate (overload reference) | weighted fair queueing, weights from delay budgets | 2 | yes | 0.00 | 50.4 | 5.95 | 10.60 | 10.09 | 0.0 | 1.89 | +9.97 ± 34.45 | +1.65 ± 0.47 |
| one flow at 4 × its guaranteed rate (overload reference) | earliest deadline first across classes (deadline = arrival + delay budget) | 2 | no: voice misses 8.39 % > 1 % | 7.02 | 50.2 | 4.97 | 11.25 | 10.01 | 0.0 | 1.89 | +16.67 ± 38.87 | +1.65 ± 0.47 |
