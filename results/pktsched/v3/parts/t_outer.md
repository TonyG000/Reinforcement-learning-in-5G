All rows: 4 queues per class, dispatch join the shortest queue (bytes) per flow, inner rule oldest head of line; arrival order; drop when the buffer is full; no token bucket.

| test point | configuration (stages that differ) | reps | pass | voice miss % | gaming: p95 delay ms | gaming late % | gaming lost % | gaming Mbit/s | gaming reordered % | best-effort Mbit/s | score − reference (pp, 95 % interval) | best-effort − reference (Mbit/s, 95 % interval) |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| gaming 0.7 × link | strict priority (voice before gaming before best-effort) (reference) | 2 | yes | 0.00 | 5.1 | 0.00 | 0.00 | 12.98 | 0.0 | 5.21 | – | – |
| gaming 0.7 × link | weighted fair queueing, weights from guaranteed rates | 2 | yes | 0.00 | 9.3 | 0.00 | 0.01 | 12.98 | 0.0 | 5.23 | +0.01 ± 0.10 | +0.01 ± 0.15 |
| gaming 0.7 × link | weighted fair queueing, weights from 3GPP priority levels | 2 | yes | 0.00 | 50.9 | 6.94 | 2.32 | 12.63 | 0.0 | 5.56 | +9.26 ± 14.83 | +0.34 ± 0.23 |
| gaming 0.7 × link | weighted fair queueing, weights from delay budgets | 2 | yes | 0.00 | 35.4 | 0.00 | 0.25 | 12.94 | 0.0 | 5.26 | +0.25 ± 2.67 | +0.05 ± 0.55 |
| gaming 0.7 × link | earliest deadline first across classes (deadline = arrival + delay budget) | 3 | no: voice misses 62.24 % > 1 % | 63.60 | 66.9 | 54.42 | 13.66 | 10.96 | 0.0 | 7.07 | +123.88 ± 62.93 **(differs)** | +1.87 ± 1.00 |
| gaming 0.8 × link | strict priority (voice before gaming before best-effort) (reference) | 2 | yes | 0.00 | 8.6 | 0.00 | 0.00 | 15.00 | 0.0 | 3.23 | – | – |
| gaming 0.8 × link | weighted fair queueing, weights from guaranteed rates | 2 | yes | 0.00 | 37.0 | 0.00 | 0.74 | 14.87 | 0.0 | 3.37 | +0.74 ± 0.85 | +0.13 ± 0.07 |
| gaming 0.8 × link | weighted fair queueing, weights from 3GPP priority levels | 2 | yes | 0.00 | 52.1 | 12.02 | 8.91 | 13.48 | 0.0 | 4.76 | +20.93 ± 31.28 | +1.53 ± 0.27 |
| gaming 0.8 × link | weighted fair queueing, weights from delay budgets | 2 | yes | 0.00 | 42.5 | 0.12 | 1.98 | 14.66 | 0.0 | 3.58 | +2.10 ± 0.13 **(differs)** | +0.34 ± 0.15 |
| gaming 0.8 × link | earliest deadline first across classes (deadline = arrival + delay budget) | 2 | no: voice misses 45.40 % > 1 % | 39.48 | 56.7 | 33.05 | 12.06 | 12.95 | 0.0 | 5.23 | +84.58 ± 142.72 | +1.99 ± 0.94 |
| gaming 0.9 × link | strict priority (voice before gaming before best-effort) (reference) | 2 | yes | 0.00 | 36.5 | 0.00 | 1.94 | 16.28 | 0.0 | 1.61 | – | – |
| gaming 0.9 × link | weighted fair queueing, weights from guaranteed rates | 2 | yes | 0.00 | 41.1 | 0.00 | 5.41 | 15.63 | 0.0 | 2.47 | +3.47 ± 2.86 **(differs)** | +0.86 ± 0.77 |
| gaming 0.9 × link | weighted fair queueing, weights from 3GPP priority levels | 2 | yes | 0.00 | 50.7 | 5.76 | 11.12 | 14.57 | 0.0 | 3.36 | +14.94 ± 5.02 **(differs)** | +1.75 ± 0.66 |
| gaming 0.9 × link | weighted fair queueing, weights from delay budgets | 2 | yes | 0.00 | 47.8 | 1.29 | 8.20 | 15.11 | 0.0 | 2.99 | +7.55 ± 4.47 **(differs)** | +1.38 ± 0.17 |
| gaming 0.9 × link | earliest deadline first across classes (deadline = arrival + delay budget) | 2 | no: voice misses 5.55 % > 1 % | 6.36 | 50.4 | 5.25 | 10.81 | 14.64 | 0.0 | 3.36 | +20.48 ± 15.10 **(differs)** | +1.75 ± 0.66 |
| gaming 1.1 × link (overload reference) | strict priority (voice before gaming before best-effort) (reference) | 2 | no: best-effort starved (0.0 % of the link while waiting) | 0.00 | 37.9 | 0.00 | 9.89 | 18.00 | 0.0 | 0.14 | – | – |
| gaming 1.1 × link (overload reference) | weighted fair queueing, weights from guaranteed rates | 2 | yes | 0.00 | 42.3 | 0.00 | 17.09 | 16.41 | 0.0 | 1.87 | +7.20 ± 4.03 **(differs)** | +1.73 ± 1.66 |
| gaming 1.1 × link (overload reference) | weighted fair queueing, weights from 3GPP priority levels | 2 | yes | 0.00 | 44.8 | 0.21 | 17.66 | 16.30 | 0.0 | 1.89 | +7.97 ± 4.14 **(differs)** | +1.74 ± 1.56 |
| gaming 1.1 × link (overload reference) | weighted fair queueing, weights from delay budgets | 2 | yes | 0.00 | 44.7 | 0.17 | 17.65 | 16.30 | 0.0 | 1.89 | +7.93 ± 5.18 **(differs)** | +1.74 ± 1.56 |
| gaming 1.1 × link (overload reference) | earliest deadline first across classes (deadline = arrival + delay budget) | 2 | yes | 0.21 | 45.1 | 0.17 | 17.61 | 16.32 | 0.0 | 1.89 | +8.10 ± 5.03 **(differs)** | +1.74 ± 1.56 |
| one flow at 2 × its guaranteed rate | strict priority (voice before gaming before best-effort) (reference) | 2 | yes | 0.00 | 24.5 | 0.00 | 0.29 | 11.39 | 0.0 | 2.55 | – | – |
| one flow at 2 × its guaranteed rate | weighted fair queueing, weights from guaranteed rates | 2 | yes | 0.00 | 38.3 | 0.00 | 0.95 | 11.30 | 0.0 | 3.14 | +0.66 ± 2.94 | +0.59 ± 0.77 |
| one flow at 2 × its guaranteed rate | weighted fair queueing, weights from 3GPP priority levels | 2 | yes | 0.00 | 53.4 | 20.46 | 7.57 | 10.44 | 0.0 | 4.56 | +27.75 ± 89.99 | +2.01 ± 0.33 |
| one flow at 2 × its guaranteed rate | weighted fair queueing, weights from delay budgets | 2 | yes | 0.00 | 46.7 | 0.62 | 2.49 | 11.10 | 0.0 | 3.52 | +2.82 ± 2.01 **(differs)** | +0.97 ± 0.20 |
| one flow at 2 × its guaranteed rate | earliest deadline first across classes (deadline = arrival + delay budget) | 2 | no: voice misses 14.79 % > 1 % | 21.58 | 54.0 | 19.44 | 5.95 | 10.64 | 0.0 | 4.56 | +46.69 ± 158.89 | +2.01 ± 0.33 |
| one flow at 4 × its guaranteed rate (overload reference) | strict priority (voice before gaming before best-effort) (reference) | 2 | no: best-effort starved (0.0 % of the link while waiting) | 0.00 | 32.6 | 0.00 | 1.46 | 11.26 | 0.0 | 0.28 | – | – |
| one flow at 4 × its guaranteed rate (overload reference) | weighted fair queueing, weights from guaranteed rates | 2 | yes | 0.00 | 38.7 | 0.00 | 2.05 | 11.17 | 0.0 | 1.88 | +0.59 ± 11.76 | +1.60 ± 0.21 |
| one flow at 4 × its guaranteed rate (overload reference) | weighted fair queueing, weights from 3GPP priority levels | 2 | yes | 0.00 | 41.0 | 0.00 | 2.72 | 11.09 | 0.0 | 1.89 | +1.26 ± 4.61 | +1.61 ± 0.32 |
| one flow at 4 × its guaranteed rate (overload reference) | weighted fair queueing, weights from delay budgets | 2 | yes | 0.00 | 40.6 | 0.00 | 2.59 | 11.11 | 0.0 | 1.89 | +1.13 ± 5.32 | +1.61 ± 0.32 |
| one flow at 4 × its guaranteed rate (overload reference) | earliest deadline first across classes (deadline = arrival + delay budget) | 2 | yes | 0.02 | 40.5 | 0.00 | 2.29 | 11.15 | 0.0 | 1.89 | +0.85 ± 1.24 | +1.61 ± 0.32 |
