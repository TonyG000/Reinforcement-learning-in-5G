# Overnight runs 1 and 2: how to regenerate every table and figure (B6)

All commands run from the repo root on the branch `overnight-2026-10-19`. Nothing touches the testbed. Simulator sweeps use 31 processes and write resumable shards (a shard is skipped if its file exists).

## Run 1 (18 Oct, `overnight/`)
| output | command |
|---|---|
| `overnight/t1_regression.md` (legacy regression) | `python3 overnight/sla.py regression` |
| `data/grid_core20.json`, `data/grid_obs_core20.json`, `overnight/t2_grid.md` | `python3 overnight/grid.py build 16` |
| `results/grid_sweep/grid/*.csv.gz` (63 480 runs, 25 min) | `python3 overnight/sweep.py grid 31` |
| `results/grid_sweep/train/*.csv.gz` (126 960 runs, 56 min) | `python3 overnight/sweep.py train 31` |
| `results/grid_sweep/side/*.csv.gz`, `side_test.md` | `python3 overnight/sweep.py side 8 && python3 overnight/analyse_side.py` |
| `results/grid_sweep/mask_grid.json`, `mask_train.json` (legacy bounds) | `python3 overnight/mask.py both` |
| `results/grid_sweep/nn_picks.json` | `python3 overnight/nn.py` |
| `gap_table.md`, `regime_map.png`, `lambda_sweep.md`, `eq3_check.md`, `gates.json` | `python3 overnight/analyse_grid.py --nn results/grid_sweep/nn_picks.json` |
| `results/grid_sweep/agents/*` (15 trainings, 7 min each) | `overnight/run_t5.sh 3000 0 1 2 3 4` |
| `results/grid_sweep/agent_comparison.md`, `agents_eval.json` | `python3 overnight/eval_agents.py` |

## Run 2 (19 Oct, `overnight2/`)
| output | command |
|---|---|
| `results/master/master_table.md/.csv` | `python3 overnight2/metrics.py` |
| `results/bounds/voice_bound.md`, `mask_grid_v2.json`, `mask_train_v2.json` | `python3 overnight2/bounds.py` |
| `results/bounds/validation.md` (B2) | `python3 overnight2/bounds_validate.py 8` |
| `results/rules/rules.md`, `rules.json` | `python3 overnight2/rules.py` |
| `results/offline/obs_dense.json`, `selectors.md`, `warm_start.pkl` (about 25 min, CPU-heavy) | `python3 overnight2/offline_selectors.py` |
| `results/online/warm_*.pt`, `linucb_prior_*.npz` | `python3 overnight2/online.py bc` |
| `results/online/linucb_alpha.json` | `python3 overnight2/online.py alpha` |
| `results/online/sessions/*.json` (3000 sessions, about 10 min) | `overnight2/run_t4.sh` |
| `results/online/online_summary.md`, `regret_curves.*`, `decisions_to_epsilon.md`, `violations.md`, `ablations.md` | `python3 overnight2/online_analysis.py` |
| `results/master/fig_main_gain.png`, `fig_regime_map.png`, `results/online/fig_steps.png` | `python3 overnight2/figures.py` |
| `results/master/knee.md`, `fig_knee.png` (B1) | `python3 overnight/sweep.py knee 31 && python3 overnight2/knee.py` |
| `paper/main.pdf` | `cd paper && tectonic main.tex` (the binary used tonight is `~/.local/bin/tectonic`) |
| unit tests | `python3 overnight2/tests.py` |

Definitions: the SLA score and policy sets are in `overnight/sla.py`; every aggregate number comes through `overnight2/metrics.py` (`Table.policy_metrics`). Regimes: run 1 by target load, run 2 by achieved load (`overnight2/DECISIONS2.md` item 8).
