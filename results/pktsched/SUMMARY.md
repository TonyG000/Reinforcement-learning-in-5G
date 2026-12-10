# Packet scheduler study — headline testbed numbers

Generated from `testbed_runs.csv` (465 valid runs: 31 configurations × 3 load regimes × 5 paired reps, BPF qdisc on UPF2's N3). Each cell: mean over the 5 reps [min–max]. Full tables, verdicts and the simulator comparison: RESULTS.md.

| comparison | A | A value | B | B value |
|---|---|---|---|---|
| Task 2 dispatch, gbr-overload, gaming miss % | per-packet RR | 50.9 [24.7–83.9] | per-flow (any rule) | 38.4 [16.9–59.4] |
| Task 2 dispatch, overload, gaming reordered % (worst flow) | per-packet JSQ-b | 33.3 [32.0–34.0] | per-flow | 0.0 [0.0–0.0] |
| Task 2 dispatch under WRR, gbr-overload, gaming miss % | RR | 15.6 [7.8–21.5] | LEW | 5.9 [2.4–8.9] |
| Task 3 ordering, gbr-overload, gaming miss % | FIFO | 51.0 [24.7–84.0] | FIFO + EDF-drop | 7.8 [2.7–13.4] |
| Task 3 ordering, gbr-overload, gaming miss % | EDF-VC | 23.1 [10.2–44.0] | FIFO + RED | 11.0 [5.3–15.3] |
| Task 3 ordering, overload, best-effort mean delay ms | FIFO | 1765 [1426–1996] | FIFO + CoDel | 692 [584–792] |
| Task 4 inner × dispatch, gbr-overload, gaming miss % | RR × RR | 50.9 [24.7–83.9] | LQF × LEW | 6.2 [2.8–8.8] |
| Task 6 bucket placement, light, gaming loss % | per-flow buckets | 7.8 [4.0–11.1] | per-class buckets | 1.4 [0.0–4.5] |
| Task 6 bucket placement, overload, voice loss % | no bucket | 0.0 [0.0–0.0] | one link bucket | 2.9 [1.1–5.1] |
| Task 6 bucket placement, overload, gaming loss % | per-class buckets | 1.4 [0.0–4.6] | one link bucket | 26.7 [25.4–28.4] |
| Task 7 outer rule, gbr-overload, gaming miss % | SP | 51.0 [24.7–84.0] | WFQ W-GBR | 93.2 [87.2–100.0] |
| Task 7 outer rule, gbr-overload, gaming miss % | WFQ W-PDB | 65.8 [44.2–87.6] | EDF across classes | 91.7 [83.4–100.0] |
| Task 7 outer rule, overload, voice miss % | SP | 0.0 [0.0–0.0] | EDF across classes | 95.9 [81.4–100.0] |
| Task 7 outer rule, overload, best-effort loss % | SP | 34.7 [32.9–36.8] | EDF across classes | 0.0 [0.0–0.0] |
