All rows: weighted fair queueing, weights from guaranteed rates; 1 queue per class, no dispatch rule, no inner rule; no token bucket.

| test point | configuration (stages that differ) | reps | pass | voice miss % | gaming: p95 delay ms | gaming late % | gaming lost % | gaming Mbit/s | gaming reordered % | best-effort Mbit/s | score − reference (pp, 95 % interval) | best-effort − reference (Mbit/s, 95 % interval) |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| gaming 0.9 × link | arrival order; drop when the buffer is full (reference) | 10 | yes | 0.00 | 48.4 | 0.42 | 5.68 | 15.62 | 0.0 | 2.40 | – | – |
| gaming 0.9 × link | arrival order; drop packets already past their deadline | 10 | yes | 0.00 | 48.1 | 0.00 | 5.69 | 15.62 | 0.0 | 2.40 | -0.42 ± 0.24 | +0.00 ± 0.00 |
| gaming 0.9 × link | arrival order; random early detection | 10 | yes | 0.00 | 38.6 | 0.02 | 6.67 | 15.56 | 0.0 | 2.39 | +0.59 ± 0.27 **(differs)** | -0.01 ± 0.04 |
| gaming 0.9 × link | arrival order; controlled delay (CoDel) | 10 | yes | 0.00 | 44.2 | 0.00 | 6.41 | 15.58 | 0.0 | 2.24 | +0.31 ± 0.17 | -0.16 ± 0.05 |
| gaming 0.9 × link | earliest deadline first (deadline = send time + delay budget); drop when the buffer is full | 10 | yes | 0.00 | 48.4 | 0.42 | 5.68 | 15.62 | 0.0 | 2.40 | +0.00 ± 0.00 | +0.00 ± 0.00 |
| gaming 0.9 × link | earliest deadline first (deadline = send time + delay budget); drop packets already past their deadline | 10 | yes | 0.00 | 48.1 | 0.00 | 5.69 | 15.62 | 0.0 | 2.40 | -0.42 ± 0.24 | +0.00 ± 0.00 |
| gaming 0.9 × link | earliest deadline first (deadline = send time + delay budget); random early detection | 10 | yes | 0.00 | 38.6 | 0.02 | 6.67 | 15.56 | 0.0 | 2.39 | +0.59 ± 0.27 **(differs)** | -0.01 ± 0.04 |
| gaming 0.9 × link | earliest deadline first (deadline = send time + delay budget); controlled delay (CoDel) | 10 | yes | 0.00 | 44.2 | 0.00 | 6.41 | 15.58 | 0.0 | 2.24 | +0.31 ± 0.17 | -0.16 ± 0.05 |
| gaming 0.9 × link | virtual clock at the guaranteed rate; drop when the buffer is full | 10 | yes | 0.00 | 248.2 | 10.68 | 5.69 | 15.62 | 0.0 | 2.40 | +10.27 ± 1.07 **(differs)** | +0.00 ± 0.00 |
| gaming 0.9 × link | virtual clock at the guaranteed rate; drop packets already past their deadline | 10 | yes | 0.00 | 248.3 | 10.71 | 5.72 | 15.62 | 0.0 | 2.40 | +10.33 ± 1.09 **(differs)** | +0.00 ± 0.00 |
| gaming 0.9 × link | virtual clock at the guaranteed rate; random early detection | 10 | yes | 0.00 | 124.0 | 8.55 | 6.68 | 15.55 | 0.0 | 2.39 | +9.13 ± 1.20 **(differs)** | -0.01 ± 0.03 |
| gaming 0.9 × link | virtual clock at the guaranteed rate; controlled delay (CoDel) | 10 | yes | 0.00 | 248.3 | 10.69 | 5.70 | 15.62 | 0.0 | 2.20 | +10.28 ± 1.07 **(differs)** | -0.20 ± 0.05 |
| gaming 1.1 × link (overload reference) | arrival order; drop when the buffer is full (reference) | 10 | yes | 0.00 | 49.3 | 1.45 | 18.05 | 16.31 | 0.0 | 1.88 | – | – |
| gaming 1.1 × link (overload reference) | arrival order; drop packets already past their deadline | 10 | yes | 0.00 | 48.9 | 0.00 | 18.05 | 16.31 | 0.0 | 1.88 | -1.44 ± 0.34 **(differs)** | +0.00 ± 0.00 |
| gaming 1.1 × link (overload reference) | arrival order; random early detection | 10 | yes | 0.00 | 44.3 | 0.13 | 19.71 | 16.29 | 0.0 | 1.86 | +0.35 ± 0.49 | -0.02 ± 0.02 |
| gaming 1.1 × link (overload reference) | arrival order; controlled delay (CoDel) | 10 | yes | 0.00 | 44.5 | 0.01 | 18.98 | 16.35 | 0.0 | 1.73 | -0.51 ± 0.46 **(differs)** | -0.16 ± 0.02 |
| gaming 1.1 × link (overload reference) | earliest deadline first (deadline = send time + delay budget); drop when the buffer is full | 10 | yes | 0.00 | 49.3 | 1.45 | 18.05 | 16.31 | 0.0 | 1.88 | +0.00 ± 0.00 | +0.00 ± 0.00 |
| gaming 1.1 × link (overload reference) | earliest deadline first (deadline = send time + delay budget); drop packets already past their deadline | 10 | yes | 0.00 | 48.9 | 0.00 | 18.05 | 16.31 | 0.0 | 1.88 | -1.44 ± 0.34 **(differs)** | +0.00 ± 0.00 |
| gaming 1.1 × link (overload reference) | earliest deadline first (deadline = send time + delay budget); random early detection | 10 | yes | 0.00 | 44.3 | 0.13 | 19.71 | 16.29 | 0.0 | 1.86 | +0.35 ± 0.49 | -0.02 ± 0.02 |
| gaming 1.1 × link (overload reference) | earliest deadline first (deadline = send time + delay budget); controlled delay (CoDel) | 10 | yes | 0.00 | 44.5 | 0.01 | 18.98 | 16.35 | 0.0 | 1.73 | -0.51 ± 0.46 **(differs)** | -0.16 ± 0.02 |
| gaming 1.1 × link (overload reference) | virtual clock at the guaranteed rate; drop when the buffer is full | 10 | yes | 0.00 | 248.6 | 13.04 | 18.07 | 16.31 | 0.0 | 1.88 | +11.62 ± 0.75 **(differs)** | +0.00 ± 0.00 |
| gaming 1.1 × link (overload reference) | virtual clock at the guaranteed rate; drop packets already past their deadline | 10 | yes | 0.00 | 248.5 | 13.02 | 18.10 | 16.31 | 0.0 | 1.88 | +11.63 ± 0.76 **(differs)** | +0.00 ± 0.00 |
| gaming 1.1 × link (overload reference) | virtual clock at the guaranteed rate; random early detection | 10 | yes | 0.00 | 217.4 | 10.64 | 19.74 | 16.30 | 0.0 | 1.86 | +10.88 ± 0.78 **(differs)** | -0.02 ± 0.02 |
| gaming 1.1 × link (overload reference) | virtual clock at the guaranteed rate; controlled delay (CoDel) | 10 | yes | 0.00 | 248.3 | 12.98 | 17.82 | 16.37 | 0.0 | 1.72 | +11.30 ± 0.74 **(differs)** | -0.16 ± 0.02 |
