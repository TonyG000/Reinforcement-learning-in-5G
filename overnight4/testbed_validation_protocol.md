# Testbed validation protocol for Tony (oracle validation on the real UPF; write-only tonight)

Purpose: check that the simulator's ranking of setups holds on the UPF, cell by cell, and measure the testbed gap of the simulator's oracle.

## Cells (4)
- light: rho 0.6, split 5/55/40 (5 calls, 3 gaming flows)
- near the knee: rho 1.0, split 5/85/10 (8 calls, 8 flows; voice+gaming 0.926) and rho 1.2, split 5/75/20 (9 calls, 8 flows; 0.931)
- overload: rho 1.2, split 5/85/10 (9 calls, 9 flows; 1.041)
Counts and loads: `overnight/t2_grid.md`.

## Setups per cell (10)
1 to 3: the top three of the oracle set of the cell on seeds 16 to 25 (`results/v4/validation.md`, V2; if fewer than three, fill from the seeds 1 to 10 set);
4: the tuned rule's pick (R*, `results/v4/rstar.json` applied to the cell's load);
5: the best single safe setup (`results/grid_sweep/gates.json`);
6: PCF-reach strict with the drop-when-full default (best of the 4 on the cell, `results/rules/rules.md`);
7: strict priority, 1 queue per class, drop when full, no bucket;
8: the shared queue (`1q|-|-|FIFO|tail|none`);
9 and 10: two setups drawn at random from the 528 with a recorded seed.

## Procedure
Same packets for all setups of a cell (one recorded schedule per cell, `live_cont.py` style), 5 minutes per setup, 10 setups x 4 cells = 40 runs of 5 min = 3 h 20 min plus set-up (about 4 h). Log per run: gaming late-or-lost % (20 ms budget, compliant flows), voice late-or-lost %, best-effort delivered Mbit/s while backlogged, and the core20 score.

## Analysis (`overnight4/validate_testbed.py`)
Per cell: Spearman rank correlation between the simulator's seed-B mean scores (from `results/grid_sweep/grid`, seeds 6 to 10) and the testbed scores over the 10 setups; the testbed gap of the simulator's oracle = testbed score of the best testbed setup minus the testbed score of the simulator's oracle-A pick. Report both per cell; the drop-late versus drop-when-full difference on the testbed (setups 6 vs 7 vs the oracle) is the measured version of the G1 gap for the break-even map.

Restart the UPF pod before the campaign (memory leak, 8 GiB limit after about 10 live hours).
