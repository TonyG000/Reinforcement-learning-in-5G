# Overnight 4 (19/20 Oct 2026): index of every output (updated as tasks finish)

## Root and FROZEN/
- `OVERNIGHT_BRIEF_4.md`: the brief, verbatim. `FROZEN/prereg.md`: pre-registration (data, criteria, routes, outcome table, metrics). `FROZEN/manifest.md`: generator seeds, model files, hyper-parameters at the tag `frozen-v4`. `FROZEN/models/<uniform|curr>/`: the trained policies (kNN, random forest, boosted classifier, boosted regressor, MLP regressor, PPO) and their training logs.

## overnight4/ (code and notes)
- `PLAN4.md`, `STATUS4.md`, `DECISIONS4.md`, `DEVIATIONS.md`, `SUMMARY4.md`, `FILES4.md`.
- `gen4.py`: UNIFORM pool, T-A sampler, T-B wrapper (lognormal rates, voice packet size, on/off voice, frame scaling), dedup, noisy states. `surrogate.py`: rule-gap surrogate, curriculum rounds, T-W. `rules4.py`: rule family incl. R4, table loading, best single safe. `masks4.py`: corrected SLA masks for the new mix sets. `sweep4.py`: sharded sweep with successive halving and the T-B wrapper.
- `train4.py`: policy training on UNIFORM and UNIFORM+CURRICULUM. `eval4.py`: test tables (A/B seeds), deployable oracle, gaps, bootstrap, hardness, slice W. `report4.py`: T7 evaluation (tables, H1-H4, W1, W1-W, W2, H-G, surrogate tracking).
- `online4.py`: route 1 (family F, hybrid Thompson sampling with bootstrapping and fallback, LinUCB, PPO over F, frozen rule / selector, gap models, S1/S2 schedules, break-even analysis). `run_online.py`: runner with SimBackend and the TestbedBackend stub.
- `route4.py`: heuristic logs, filtered BC / DM / DR learners, pipeline prior, data-efficiency evaluation. `route3a.py`: switching-cost MDP, policies, PPO per (kappa, p), map. `validate6.py`: oracle validation V1-V5.
- `summary4.py`: assembles the verdict block. Protocols for Tony: `testbed_validation_protocol.md`, `switching_cost_protocol.md`, `live_run_checklist.md`, `testbed_slots.md`, `validate_testbed.py`.
- `run_t1.sh`, `run_t2.sh`: the simulation chains. `logs/`: every job log.

## data/
- `v4_mixes.json`: trainU (192), curr, ta (150), tw (100), tb (60), gridv (12) with target and achieved loads, per-flow rates, heavy flow, T-B extras, generator seeds (meta entries).

## results/v4/
- `states.json`: noisy measured-style states per mix and seed (windows 3 to 30 s).
- `trainU/`, `curr/`: training tables (seeds 11-15; the first 144 trainU shards are symlinks to run 2's). `ta/`, `tw/`, `tb/`: test tables (halving; `<mix>__kept.json` per mix). `gridv/`: the 12 grid cells on seeds 16-25 (V1).
- `mask_<part>.json`: corrected masks. `surrogate.pkl/.json`, `rstar.pkl/.json`.
- `eval/`: `<part>_table.md`, `criteria.json` (T7). `validation.md/.json` (T6). `online/`: `family.json`, `hybrid_tuned.json`, `warm_F_s*.pt`, `sessions/`, `breakeven.md/.json/.png` (route 1). `route3a/`: `hysteresis_tuned.json`, `ppo_k*_p*.zip`, `sessions.json`, `map.md/.json`. `route4/`: `logs_e*_n*.json`, `policies_e*_n*.pkl`, `pipeline_prior.pkl`, `curves.md/.json`.
- `verdicts.md` (the verdict block), `summary.md` (every table), `eval/tb_table.md` (T-B, EASY by H4). `overnight4/SUMMARY4.md` is the handoff; `overnight4/SUMMARY4_body.md` its problems/questions part; `overnight4/finalize4.py` composes it.
