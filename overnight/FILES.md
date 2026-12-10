# Overnight 18 Oct 2026: index of every output (updated as tasks finish)

## overnight/ (code and notes)
- `OVERNIGHT_BRIEF.md` (repo root): the brief, verbatim.
- `CODEBASE_MAP.md`: simulator entry points, the 528 setups, scoring, shield, training, controller, reports (T0).
- `PLAN.md`: time estimates (T0). `DECISIONS.md`: every ambiguity resolved, numbered.
- `sla.py`: profiles core20 / legacy, the SLA score, legacy score, policy sets (PCF-reach, rule, baselines); `python3 overnight/sla.py regression` (T1).
- `t1_regression.md`: the regression result (T1).
- `grid.py`: grid cells and training mixes (derived counts), scenario registration, measured-style states; `python3 overnight/grid.py build` (T2).
- `t2_grid.md`: derived counts, achieved loads, training mixes, measured offered loads (T2).
- `sweep.py`: sharded resumable core20 sweep (`grid` for T3, `train` for T4).
- `analyse_grid.py`: gap table, regime map, lambda sweep, Eq. 3 check, gates G1-G3 (T3).
- `mask.py`: the 20 ms SLA mask from Eqs. 4-6 (bounds per setup and mix, projection to the nearest allowed setup).
- `nn.py`: nearest-neighbour lookup baseline (needs the T4 table).
- `agents.py`, `run_t5.sh`: the three agents (pcf, upf, masked), PPO as the 14 Oct agent (T5).
- `eval_agents.py`: plateau, violating picks, settle steps, gap per regime, override rates, gates G4-G5 (T6).
- `logs/`: `t3_grid.log`, `t4_train.log`, `t5_<agent>_s<seed>.log`.
- `SUMMARY.md`: the verdict and handoff. `FILES.md`: this index.

## data/
- `grid_core20.json`: the 12 cells and 48 training mixes with target and achieved loads, counts, seeds.
- `grid_obs_core20.json`: measured-style 8-number states per (mix, seed) at 10, 20, 30 s windows.

## results/grid_sweep/
- `grid/<cell>__r<seed>.csv.gz`: raw per-run rows, 529 setups per shard (528 + shared queue), core20 and legacy-rescored late-or-lost (T3).
- `grid_summary.csv.gz`: per (cell, setup) means and counts, scores at lambda 0 / 5 / 20 / 100.
- `gap_table.md`, `regime_map.png`, `regime_map.csv`, `lambda_sweep.md`, `eq3_check.md`, `gates.json`, `headline.json` (T3 a-e).
- `mask_train.json`, `mask_grid.json`: bounds and allowed sets per mix.
- `train/<mix>__r<seed>.csv.gz`: the training table's raw runs (T4).
- `nn_picks.json`: nearest-neighbour picks per cell (after T4).
- `agents/<agent>_s<seed>.csv` (per-update log), `.done` (picks), `ppo_<agent>_s<seed>.zip` (T5).
- `agent_comparison.md`, `agents_eval.json` (T6).
- `side/<point>__r<seed>.csv.gz`, `side_test.md`, `side_test.json`: the heavy-flow side test (2x, 4x), compliant flows scored (`overnight/analyse_side.py`).

## paper/
- `main.tex` (IEEEtran skeleton, compiles with tectonic once `regime_map.png` exists), `references.bib` (fields marked TODO-verify), `evidence_map.md`.
