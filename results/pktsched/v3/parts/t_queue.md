All rows: weighted fair queueing, weights from guaranteed rates; arrival order; drop when the buffer is full; no token bucket.

| test point | configuration (stages that differ) | reps | pass | voice miss % | gaming: p95 delay ms | gaming late % | gaming lost % | gaming Mbit/s | gaming reordered % | best-effort Mbit/s | score − reference (pp, 95 % interval) | best-effort − reference (Mbit/s, 95 % interval) |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| gaming 0.8 × link | 1 queue per class, no dispatch rule, no inner rule (reference) | 2 | yes | 0.00 | 45.5 | 0.16 | 0.64 | 14.89 | 0.0 | 3.38 | – | – |
| gaming 0.8 × link | 1 queue per flow, inner rule round robin | 2 | yes | 0.00 | 30.6 | 0.00 | 0.89 | 14.84 | 0.0 | 3.38 | +0.10 ± 0.18 | +0.01 ± 0.64 |
| gaming 0.8 × link | 1 queue per flow, inner rule largest queue first | 2 | yes | 0.00 | 35.3 | 1.29 | 0.77 | 14.87 | 0.0 | 3.32 | +1.26 ± 1.45 | -0.05 ± 0.44 |
| gaming 0.8 × link | 1 queue per flow, inner rule oldest head of line | 2 | yes | 0.00 | 32.7 | 0.00 | 0.77 | 14.86 | 0.0 | 3.37 | -0.02 ± 0.37 | -0.00 ± 0.31 |
| gaming 0.8 × link | 4 queues per class, dispatch join the shortest queue (bytes) per flow, inner rule round robin | 2 | yes | 0.00 | 36.8 | 0.03 | 0.86 | 14.85 | 0.0 | 3.36 | +0.09 ± 0.34 | -0.02 ± 0.20 |
| gaming 0.8 × link | 4 queues per class, dispatch join the shortest queue (bytes) per flow, inner rule largest queue first | 2 | yes | 0.00 | 39.8 | 2.05 | 0.67 | 14.88 | 0.0 | 3.26 | +1.92 ± 4.37 | -0.12 ± 0.30 |
| gaming 0.8 × link | 4 queues per class, dispatch join the shortest queue (bytes) per flow, inner rule oldest head of line | 2 | yes | 0.00 | 37.0 | 0.00 | 0.74 | 14.87 | 0.0 | 3.37 | -0.06 ± 0.46 | -0.01 ± 0.29 |
| gaming 0.8 × link | 4 queues per class, dispatch join the shortest queue (bytes) per packet, inner rule oldest head of line | 2 | yes | 0.00 | 43.1 | 0.01 | 0.67 | 14.88 | 0.0 | 3.38 | -0.12 ± 0.94 | +0.00 ± 0.03 |
| gaming 0.9 × link | 1 queue per class, no dispatch rule, no inner rule (reference) | 2 | yes | 0.00 | 48.4 | 0.67 | 5.38 | 15.64 | 0.0 | 2.48 | – | – |
| gaming 0.9 × link | 1 queue per flow, inner rule round robin | 2 | yes | 0.00 | 42.5 | 0.04 | 5.50 | 15.60 | 0.0 | 2.52 | -0.51 ± 1.37 | +0.04 ± 0.31 |
| gaming 0.9 × link | 1 queue per flow, inner rule largest queue first | 2 | yes | 0.00 | 51.1 | 5.86 | 5.41 | 15.62 | 0.0 | 2.40 | +5.22 ± 1.37 **(differs)** | -0.07 ± 0.47 |
| gaming 0.9 × link | 1 queue per flow, inner rule oldest head of line | 2 | yes | 0.00 | 36.8 | 0.00 | 5.41 | 15.62 | 0.0 | 2.49 | -0.64 ± 0.70 | +0.01 ± 0.07 |
| gaming 0.9 × link | 4 queues per class, dispatch join the shortest queue (bytes) per flow, inner rule round robin | 2 | yes | 0.00 | 45.3 | 0.15 | 5.43 | 15.61 | 0.0 | 2.44 | -0.47 ± 0.15 | -0.03 ± 0.51 |
| gaming 0.9 × link | 4 queues per class, dispatch join the shortest queue (bytes) per flow, inner rule largest queue first | 2 | yes | 0.00 | 54.6 | 8.00 | 5.36 | 15.63 | 0.0 | 2.29 | +7.31 ± 19.43 | -0.18 ± 0.50 |
| gaming 0.9 × link | 4 queues per class, dispatch join the shortest queue (bytes) per flow, inner rule oldest head of line | 2 | yes | 0.00 | 41.1 | 0.00 | 5.41 | 15.63 | 0.0 | 2.47 | -0.64 ± 0.91 | -0.01 ± 0.00 |
| gaming 0.9 × link | 4 queues per class, dispatch join the shortest queue (bytes) per packet, inner rule oldest head of line | 2 | yes | 0.00 | 46.8 | 0.13 | 5.41 | 15.64 | 0.0 | 2.48 | -0.50 ± 0.30 **(differs)** | +0.00 ± 0.04 |
| gaming 1.1 × link (overload reference) | 1 queue per class, no dispatch rule, no inner rule (reference) | 2 | yes | 0.00 | 49.7 | 2.75 | 17.22 | 16.42 | 0.0 | 1.89 | – | – |
| gaming 1.1 × link (overload reference) | 1 queue per flow, inner rule round robin | 2 | yes | 0.00 | 202.4 | 18.89 | 17.24 | 16.42 | 0.0 | 1.80 | +16.17 ± 10.36 **(differs)** | -0.09 ± 0.19 |
| gaming 1.1 × link (overload reference) | 1 queue per flow, inner rule largest queue first | 2 | yes | 0.00 | 105.4 | 20.28 | 17.22 | 16.42 | 0.0 | 1.89 | +17.52 ± 15.60 **(differs)** | +0.00 ± 0.00 |
| gaming 1.1 × link (overload reference) | 1 queue per flow, inner rule oldest head of line | 2 | yes | 0.00 | 49.7 | 2.85 | 17.23 | 16.42 | 0.0 | 1.85 | +0.11 ± 1.51 | -0.03 ± 0.18 |
| gaming 1.1 × link (overload reference) | 4 queues per class, dispatch join the shortest queue (bytes) per flow, inner rule round robin | 2 | yes | 0.00 | 46.9 | 0.31 | 16.93 | 16.40 | 0.0 | 1.83 | -2.73 ± 1.27 **(differs)** | -0.06 ± 0.00 |
| gaming 1.1 × link (overload reference) | 4 queues per class, dispatch join the shortest queue (bytes) per flow, inner rule largest queue first | 2 | yes | 0.00 | 61.3 | 12.59 | 17.69 | 16.42 | 0.0 | 1.89 | +10.32 ± 6.47 **(differs)** | +0.00 ± 0.00 |
| gaming 1.1 × link (overload reference) | 4 queues per class, dispatch join the shortest queue (bytes) per flow, inner rule oldest head of line | 2 | yes | 0.00 | 42.3 | 0.00 | 17.09 | 16.41 | 0.0 | 1.87 | -2.87 ± 0.85 **(differs)** | -0.02 ± 0.10 |
| gaming 1.1 × link (overload reference) | 4 queues per class, dispatch join the shortest queue (bytes) per packet, inner rule oldest head of line | 2 | yes | 0.00 | 48.3 | 0.50 | 17.26 | 16.42 | 0.0 | 1.89 | -2.21 ± 2.66 | +0.00 ± 0.00 |
| one flow at 2 × its guaranteed rate | 1 queue per class, no dispatch rule, no inner rule (reference) | 2 | yes | 0.00 | 48.0 | 0.38 | 3.19 | 11.00 | 0.0 | 3.15 | – | – |
| one flow at 2 × its guaranteed rate | 1 queue per flow, inner rule round robin | 2 | yes | 0.00 | 13.7 | 0.00 | 0.10 | 11.41 | 0.0 | 3.19 | -3.47 ± 18.35 | +0.03 ± 0.06 |
| one flow at 2 × its guaranteed rate | 1 queue per flow, inner rule largest queue first | 2 | yes | 0.00 | 38.9 | 2.59 | 0.36 | 11.38 | 0.0 | 3.07 | -0.62 ± 19.13 | -0.08 ± 0.37 |
| one flow at 2 × its guaranteed rate | 1 queue per flow, inner rule oldest head of line | 2 | yes | 0.00 | 33.2 | 0.00 | 0.44 | 11.37 | 0.0 | 3.17 | -3.13 ± 16.12 | +0.01 ± 0.04 |
| one flow at 2 × its guaranteed rate | 4 queues per class, dispatch join the shortest queue (bytes) per flow, inner rule round robin | 2 | yes | 0.00 | 38.8 | 0.01 | 0.63 | 11.34 | 0.0 | 3.13 | -2.94 ± 24.54 | -0.02 ± 0.46 |
| one flow at 2 × its guaranteed rate | 4 queues per class, dispatch join the shortest queue (bytes) per flow, inner rule largest queue first | 2 | yes | 0.00 | 50.3 | 6.38 | 1.67 | 11.20 | 0.0 | 3.02 | +4.48 ± 19.01 | -0.14 ± 0.10 |
| one flow at 2 × its guaranteed rate | 4 queues per class, dispatch join the shortest queue (bytes) per flow, inner rule oldest head of line | 2 | yes | 0.00 | 38.3 | 0.00 | 0.95 | 11.30 | 0.0 | 3.14 | -2.63 ± 18.23 | -0.01 ± 0.21 |
| one flow at 2 × its guaranteed rate | 4 queues per class, dispatch join the shortest queue (bytes) per packet, inner rule oldest head of line | 2 | yes | 0.00 | 46.1 | 0.04 | 3.09 | 11.02 | 0.0 | 3.15 | -0.45 ± 2.67 | +0.00 ± 0.01 |
| one flow at 4 × its guaranteed rate (overload reference) | 1 queue per class, no dispatch rule, no inner rule (reference) | 2 | yes | 0.00 | 49.1 | 1.42 | 9.93 | 10.17 | 0.0 | 1.89 | – | – |
| one flow at 4 × its guaranteed rate (overload reference) | 1 queue per flow, inner rule round robin | 2 | yes | 0.00 | 14.0 | 0.00 | 0.09 | 11.41 | 0.0 | 1.86 | -11.25 ± 73.26 | -0.03 ± 0.27 |
| one flow at 4 × its guaranteed rate (overload reference) | 1 queue per flow, inner rule largest queue first | 2 | yes | 0.00 | 43.5 | 4.33 | 0.47 | 11.37 | 0.0 | 1.89 | -6.54 ± 76.41 | +0.00 ± 0.00 |
| one flow at 4 × its guaranteed rate (overload reference) | 1 queue per flow, inner rule oldest head of line | 2 | yes | 0.00 | 33.5 | 0.00 | 0.47 | 11.36 | 0.0 | 1.88 | -10.88 ± 71.29 | -0.00 ± 0.05 |
| one flow at 4 × its guaranteed rate (overload reference) | 4 queues per class, dispatch join the shortest queue (bytes) per flow, inner rule round robin | 2 | yes | 0.00 | 38.7 | 0.01 | 0.60 | 11.34 | 0.0 | 1.84 | -10.74 ± 79.26 | -0.05 ± 0.23 |
| one flow at 4 × its guaranteed rate (overload reference) | 4 queues per class, dispatch join the shortest queue (bytes) per flow, inner rule largest queue first | 2 | yes | 0.00 | 63.1 | 23.45 | 4.41 | 10.88 | 0.0 | 1.89 | +16.51 ± 69.59 | +0.00 ± 0.00 |
| one flow at 4 × its guaranteed rate (overload reference) | 4 queues per class, dispatch join the shortest queue (bytes) per flow, inner rule oldest head of line | 2 | yes | 0.00 | 38.7 | 0.00 | 2.05 | 11.17 | 0.0 | 1.88 | -9.30 ± 75.81 | -0.01 ± 0.11 |
| one flow at 4 × its guaranteed rate (overload reference) | 4 queues per class, dispatch join the shortest queue (bytes) per packet, inner rule oldest head of line | 2 | yes | 0.00 | 47.9 | 0.30 | 11.11 | 10.02 | 0.0 | 1.89 | +0.07 ± 7.68 | +0.00 ± 0.00 |
