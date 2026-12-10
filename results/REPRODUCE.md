# Reproducing every result in SUMMARY.md

All commands run from `scripts/rl/` (Python 3.13, numpy 2.4, pandas, matplotlib, gymnasium 1.2, stable-baselines3 2.8,
torch; CPU only). Everything is deterministic given the seeds: scenario draws are seeded by (traffic model, seed) via
crc32; the fluid simulator is seeded by the scenario seed; bootstraps use fixed RNG seeds; PPO training is seeded.

Code: the exact sources that produced the CSVs are frozen in `results/code_snapshot/` with `SHA256SUMS` (also the two
trace files and the five RL checkpoints; `cd results/code_snapshot && sha256sum -c SHA256SUMS`). The CSVs'
`source_hash` column is sha256 over `admission.py, scheduler.py, rr_queue.py, traffic_model.py, sla.py, pl_config.py,
pl_sim.py, pl_metrics.py, pl_stats.py, pl_rl.py` (`pl_config.code_version`). The work tree is not committed
(`git_dirty = True`; commits are made by the repository owner), so the snapshot, not the git commit, is the reference.

| Step | Command | Output |
|---|---|---|
| Fixed designs, natural draws (S3, S4, S5) | `python3 pl_sweep.py` | `results/csv/fixed_designs.csv`, `.meta.json`, `results/series/fixed_designs_series.csv.gz` |
| Fixed designs, paired seen / unseen sets | `python3 pl_sweep.py --split seen --out fixed_seen`; `... --split unseen --out fixed_unseen` | `results/csv/fixed_{seen,unseen}.csv` + meta + series |
| Tables and figures (S3–S5, G6, G7) | `python3 pl_analyze.py`; `python3 pl_analyze.py --csv ../../results/csv/fixed_seen.csv --tag seen`; same with `unseen` | `results/csv/{oracle_*,design_summary,paired_*,starvation_by_design}*.csv`, `results/tables/*.md`, `results/figures/{pareto_*,oracle_match*}.png` |
| Packet-level validation | `PKT_PLACEMENT=random python3 pl_packet.py && PKT_PLACEMENT=random python3 pl_packet.py report` (same with `even`); `PKT_PLACEMENT=frame PKT_SEEDS=20 python3 pl_packet.py` (+ `report`); `PKT_PLACEMENT=frame FRAME_SPREAD_MS=4 PKT_SEEDS=20 python3 pl_packet.py` (+ `report`) | `results/csv/packet_validation_{random,even,frame,frame_paced4ms}.csv`, `results/tables/packet_validation_*.md` |
| Reproduction check | `python3 pl_sweep.py --out fixed_designs_rerun && python3 pl_repro_check.py` | `results/csv/reproduction_check.csv` |
| Slides | `python3 pl_slides.py` (PDF: `preview_pptx.py` render, see `results/slides/`) | `results/slides/scheduling_results.{pptx,pdf}` |
| S6 tuning (training traffic only) | `python3 pl_s6.py tune` then (after RL training) `python3 pl_s6.py tune2` (toggle-rule threshold, RL checkpoint selection) | `results/csv/s6_choice.json`, `s6_tuning_fixed.csv`, `s6_tuning_rule.csv`, `s6_tuning_toggle_rl.csv` |
| RL training | `for s in 0 1 2 3 4; do python3 pl_rl.py --seed $s --steps 400000 --envs 5; done` | `scripts/rl/pl_agents/ppo_chooser_s*.zip` (+ `_curve.csv`); SHA-256 prefixes in `results/csv/controllers.meta.json` |
| S6 menu baselines | `python3 pl_s6.py menu` (all 32 menu designs as fixed controllers, seeds 0–19, both sets) | `results/csv/menu_fixed.csv` |
| S6 confirmation (after writing `PREREGISTRATION.md` / `s6_prereg.json`) | `python3 pl_s6.py confirm` | `results/csv/controllers_confirm.csv`, `s6_confirm_tests.csv` |
| Packet replay of the controllers | `PKT_PLACEMENT=random python3 pl_packet.py replay`; `PKT_PLACEMENT=frame python3 pl_packet.py replay`; `PKT_PLACEMENT=frame FRAME_SPREAD_MS=4 python3 pl_packet.py replay` | `results/csv/packet_replay_{random,frame,frame_paced4ms}.csv`, `results/tables/packet_replay_*.md` |
| RL vs non-learned rules, pre-registered | `python3 pl_s6.py h7` (reads `s6_prereg_h7.json`) | `results/csv/s6_h7_runs.csv`, `s6_h7_tests.csv` |
| Stronger non-learned baselines | `python3 pl_s6.py extra` (after `confirm`) | `results/csv/s6_extra_tuning.csv`, `s6_extra_baselines.csv`, `s6_extra_tests.csv` |
| SUMMARY.md | `python3 pl_summary.py` (renders every number from the CSVs) | `results/SUMMARY.md` |
| S6 evaluation and report | `python3 pl_s6.py eval && python3 pl_s6.py report` | `results/csv/controllers.csv`, `controllers.meta.json`, `controllers_with_oracle.csv`, `results/series/controllers_series.csv.gz`, `s6_claims.csv`, `s6_claims_replicated.csv`, `s6_vs_best_fixed.csv`, `s6_pooled.csv`, `s6_intervals.csv`, `results/tables/s6_*.md`, `results/figures/s6_*.png` |

Run times on a 32-core machine: each sweep ~2–4 min, packet validation ~5 min, tuning ~3 min, RL training ~45 min
for 5 seeds in parallel, S6 evaluation ~2 min.
