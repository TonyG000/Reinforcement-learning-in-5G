# Overnight 2 (19 Oct 2026): index of every output (updated as tasks finish)

## overnight2/ (code and notes)
- `OVERNIGHT_BRIEF_2.md` (repo root): the brief, verbatim. `DECISIONS2.md`: every ambiguity resolved, numbered. `PLAN2.md`: time estimates.
- `metrics.py`: one definition for every number (T1a); `Table` class used by every other script.
- `bounds.py`: corrected voice bound (own packet size in Eq. 6), v2 masks (T1b).
- `rules.py`: rule family R0 to R3 tuned on the training mixes, PCF-reach variants (T2).
- `offline_selectors.py`: kNN, MLP regressor, MLP classifier, boosted-tree classifier, learning curve, warm start (T3).
- `online.py`: online environment (sessions, gap levels, mask from the observation, fallback), methods M1 to M7, behaviour-cloning warm start, LinUCB prior and alpha selection, parallel driver (T4). `online_jobs.py`: job lists. `online_analysis.py`: regret, epsilon, violations, ablations, D3 to D6.
- `figures.py`: main gain figure, regime map, steps figure (T5).
- `logs/`: pip, t3_selectors, t4_*.
- `SUMMARY2.md`: verdict and handoff. `FILES2.md`: this index.

## results/master/
- `master_table.md`, `master_table.csv`, `policies.json`: all run 1 policies on both metrics (T1a).
- `fig_main_gain.png`, `fig_main_gain.csv`, `fig_regime_map.png` (T5).

## results/bounds/
- `voice_bound.md`: bound per cell and outer rule, legacy vs corrected, setups forbidden (T1b).
- `mask_grid_v2.json`, `mask_train_v2.json`: corrected masks (allowed sets, bounds, max packet sizes).

## results/rules/
- `rules.md`, `rules.json`: R0 to R3 (theta sweeps, training vs grid), PCF-reach variants, best tuned rule (T2).

## results/offline/
- `obs_dense.json`: measured-style states, windows 5 to 30 s, every seed of every mix.
- `selectors.md`, `selectors.json`: selector results and learning curve; `warm_start.pkl`: the best selector (T3).

## results/online/
- `warm_upf_s{0,1,2}.pt`, `warm_pcf_s{0,1,2}.pt`: behaviour-cloned policies; `linucb_prior_{upf,pcf}.npz`; `linucb_alpha.json`.
- `jobs_main.json`, `jobs_long.json`, `jobs_ablate.json`; `sessions/<method>__<gap>__H<H>__sch<s>__s<seed>.json`: one file per session (per-decision regret, installed setup, flags).
- `online_summary.md`, `online_results.json`, `regret_curves.csv`, `regret_curves.png`, `decisions_to_epsilon.md`, `violations.md`, `ablations.md`, `fig_steps.png` (T4, T5).
- `sessions_bc_v1/`: the M3, M4, M5 sessions run with the first (weaker) warm start, kept for the record (DECISIONS2 13); `warm_v1/` its policies.

## results/master (B1)
- `knee.md`, `knee.csv`, `fig_knee.png`: the knee map (`overnight2/knee.py`); raw shards in `results/grid_sweep/knee/`.
- `b4_robust.md`, `b5_link.md` (`overnight2/b4_b5.py`); raw shards in `results/grid_sweep/robust/`, `link/`.

## results/offline (B3)
- `b3_curve.md`, `b3_curve.csv`, `fig_b3_curve.png` (`overnight2/b3_curve.py`); raw shards `results/grid_sweep/train96/`, `train144/` (the first 48 mixes are symlinks to `train/`).

## overnight2 (B2, B6)
- `bounds_validate.py` -> `results/bounds/validation.md/.csv`; `README.md` (one command per output); `tests.py` (unit tests).

## paper/
- `main.tex` (section 4 reframed as offline selector + online layer; placeholders filled from results), `references.bib` (run 2 entries added), `evidence_map.md`.
