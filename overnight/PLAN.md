# Overnight plan and time estimates (T0, 18 Oct 2026 18:45 Cairo)

Deadline 07:00. Simulator speed measured: 0.22 to 0.28 s per run per core, schedule build 0.2 s per (mix, seed) shared across configurations. Using 31 of 32 cores (`nice -n 19`), about 100 to 120 runs per second in practice.

| task | runs | projected wall time | planned slot |
|---|---|---|---|
| T1 SLA scorer + regression on the legacy table (no new runs) | 0 | 30 min of coding | 18:45 to 19:30 |
| T2 generator, grid + 48 training mixes, measured-style states | 0 (traffic only) | 30 min | 19:30 to 20:00 |
| T3 grid sweep, 528 x 12 x 10 seeds, core20 (legacy rescored in the same runs) | 63 360 | 10 to 15 min compute, about 30 min with analysis | 20:00 to 21:00 |
| T4 training table, 528 x 48 x 5 seeds, core20 | 126 720 | 20 to 30 min | 21:00 to 21:45 (background) |
| T5 three agents x 5 seeds, 3000 updates each (table lookups, CPU only) | 15 trainings | legacy run: about 40 min per training with 2 torch threads, 10 side by side; 15 trainings in two waves, about 1.5 h | 21:45 to 23:30 (background) |
| T6 evaluation (greedy picks, settle steps, override rate) | lookups | 30 min | 23:30 to 00:30 |
| T7 paper skeleton + evidence map + bib | 0 | 1.5 h, written while T4/T5 run | 21:00 to 00:00 interleaved |
| SUMMARY.md, FILES.md, final commit | | 30 min | by 01:30, refreshed up to 06:45 |

Sharding: T3 and T4 write one gzip CSV per (mix, seed) shard in `results/grid_sweep/<table>/`; a shard is skipped if its file exists, so a restart resumes. Logs in `overnight/logs/`.

Fallbacks: if T3 projects beyond 3 h (it should not), seeds 1 to 5 first. If T4 or T5 fall behind, 3 training seeds and 1500 updates as the brief allows.
