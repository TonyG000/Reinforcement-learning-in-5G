# Evidence map (paper skeleton, 18 Oct 2026; updated 19 Oct run 2)

Each claim, the figure or table that supports it, the source file, and its status. Status values: `done` (number exists in the named file), `pending` (job running or not yet run tonight), `TODO` (needs work after tonight).

| claim | figure / table | source file | status |
|---|---|---|---|
| C1 no fixed configuration is right across traffic (best single safe gap in the hard cells) | Table gap, Fig. regime map | `results/grid_sweep/gap_table.md`, `regime_map.png/.csv`, `gates.json` (G1) | done (overnight/SUMMARY.md) |
| C2 the agent beats the best fixed configuration, the closed-form rule and the nearest-neighbour lookup | agent comparison table | `results/grid_sweep/agent_comparison.md`, `agents_eval.json` (G4), `nn_picks.json` | done (overnight/SUMMARY.md) |
| C3 UPF internals matter (PCF-reach gap near capacity) | Table gap rows "PCF-reach strict / generous" | `results/grid_sweep/gap_table.md`, `gates.json` (G3) | done (overnight/SUMMARY.md) |
| C4 the mask cuts SLA-violating training picks and speeds convergence; override rate | mask ablation paragraph | `results/grid_sweep/agent_comparison.md` (G5), `results/grid_sweep/agents/*.csv` | done (overnight/SUMMARY.md) |
| Eq. 3 boundary predicts the oracle's outer rule | Table eq3 | `results/grid_sweep/eq3_check.md` | done (overnight/SUMMARY.md) |
| lambda sensitivity of the oracle and of the best single safe gap | lambda paragraph | `results/grid_sweep/lambda_sweep.md` | done (overnight/SUMMARY.md) |
| the mask admits guaranteed-rate WFQ in 1 of 12 cells at 20 ms (voice bound 20.0 to 33.0 ms) | Section 3.2 text | `results/grid_sweep/mask_grid.json`, `overnight/DECISIONS.md` item 14 | done |
| achieved loads and derived counts per cell | Section 5.1 table | `overnight/t2_grid.md`, `data/grid_core20.json` | done |
| legacy regression (the new scorer reproduces the 14 Oct numbers) | threats-to-validity text | `overnight/t1_regression.md` | done (PASS) |
| drop-late dominance; per-flow bucket isolation | Section 3.3 | `results/grid_sweep/eq3_check.md` (drop rule section), `results/grid_sweep/side_test.md` | done |
| simulator fidelity (0.65 ms per packet) | threats to validity | `results/pktsched/live_cont/gap_investigation.md` (legacy, 14 Oct) | TODO: cite or re-measure |
| testbed hours (agent vs best fixed on the real UPF) | Section 5 testbed paragraph | 14 Oct live hours exist (`results/pktsched/live_cont/`) but numbers disagree across notes and were scored under the legacy SLA; not cited | TODO: re-measure under the SLA of Table 1 |
| related-work positioning | Section 6 | `paper/references.bib` (fields marked TODO-verify) | TODO: verify every entry |
| NOMS 2027 page limit and template | whole paper | CFP | TODO: check |

## Added in run 2 (19 Oct 2026)

| claim | figure / table | source file | status |
|---|---|---|---|
| a two-threshold rule (theta 0.91) and the PCF-reachable set with a drop-late default reach the oracle on the grid | Section 5 "Tuned rules" | `results/rules/rules.md`, `results/master/master_table.md` | done |
| offline selector matches the rule; boosted classifier beats kNN by 0.58 (D1, D2) | Section 5 "Offline selectors" | `results/offline/selectors.md` | done |
| online learning does not beat the frozen selector within an hour under assumed gaps (D3, D4); small action set helps (D5); mask null (D6) | Table online, Fig. regret curves, Fig. steps | `results/online/online_summary.md`, `regret_curves.png`, `fig_steps.png`, `ablations.md`, `violations.md` | done (gap ASSUMED) |
| corrected voice bound forbids nothing on the grid | Section 3.2 | `results/bounds/voice_bound.md` | done |
| main figure: gain over the best single safe setup against load | Fig. main | `results/master/fig_main_gain.png` | done |
| knee of the oracle family against load (B1): between 0.88 and 0.92 | Section 3.5 | `results/master/knee.md`, `fig_knee.png` | done |
| bounds valid and tightness (B2) | Section 3.2 | `results/bounds/validation.md` | done |
| selector gap vs training-set size (B3) | threats / future work | `results/offline/b3_curve.md` | done if present |
| oracle structure stable under rate +-20 % (B4) and at C = 10 / 40 (B5) | threats to validity | `results/master/b4_robust.md`, `b5_link.md` | done |
| references added for selection, bandits, masking, fallback | Section 6 | `paper/references.bib` | TODO-verify fields |
