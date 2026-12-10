# Codebase map (T0, written 18 Oct 2026 18:40)

Repo `/home/g6/Aly/open5gs-k8s-pcf`, branch `overnight-2026-10-18`. All packet-scheduler code is under `scripts/rl/`; legacy results under `results/pktsched/`; the Obsidian vault with every report and note is `waterloo 5g thesis/Packet scheduler study/`.

## Simulator
- `scripts/rl/pktsched/` (pure Python + numpy): `sim.py: simulate(trace, cfg)` is the event simulator of the UPF pipeline; `config.py: SimConfig, ClassConfig` (queues per class, buffer, dispatch, granularity, inner rule, aqm = None | edf_drop | red | codel, outer = sp | wfq | edf | edfv, wfq weights, `pdb_s` per class used by the drop-late rule and EDF deadlines, buckets per flow / class / link). Test suite `test_pktsched.py`.
- `scripts/rl/ps_study3.py`: the study-v3 layer. `SCN` = named traffic scenarios (dict C, nv calls, gaming = list of per-flow bit/s, nb best-effort flows, be bit/s, heavy index). `_scn()` builds one; `phase2.register(nv, ng, g, heavy)` adds a "p2-..." mix (best effort fills the link to 1.1). `schedule(scn, rep)` = per-flow packet lists for 35 s (3 s pre, 2 s warm-up, 30 s measured) from seeded generators (voice 50 pkt/s constant, gaming from video frame traces rescaled to the target rate, best effort Poisson). `settings(cid, scn, flows)` turns a configuration id into simulator settings. `sim_one(scn, rep, cid, sched)` runs one configuration and returns per-group metrics (`miss_pct` = lost or later than `PDB_MS` = 100 / 50 / 300 ms, throughput, delay percentiles; per-packet delays exist inside the function, as `per[fid]["d"]`) and link-fill / best-effort-share medians per 0.5 s window. Speed measured tonight: 0.22 to 0.28 s per run per core (schedule build 0.2 s per (scenario, seed), shared across configurations).
- Configuration id string `setup|inner|outer[-weights]|order|drop|bucket`, e.g. `1pc|-|WFQ-gbr|FIFO|late|flow`. `cid()`, `parse_cid()`, `full_name()` in `ps_study3.py`.

## The 528 setups
- `scripts/rl/ps_agent/space.py`: `SETUPS` (8: 1 queue per class `1pc`, 1 per flow `1pf`, 4 per class with dispatch RR / JSQ-packets / JSQ-bytes at packet or flow granularity), `INNERS` (RR, LQF, OHOL; `1pc` has none), `OUTERS_V3` (SP, WFQ-gbr, WFQ-prio, WFQ-pdb, EDF, EDFV), `DROPS_V2` (tail = drop when full, late = drop late), `TBS_V2` (none, per flow, per class). Space v4 = the 528 without EDF/EDFV: `all_cids_v4()`, `to_cid_v4(action)`, `NVEC_V4 = (8, 3, 4, 2, 3)` (864 actions, 528 distinct ids because `1pc` ignores the inner rule). `descriptor(scn)` = the agent's 8-number state (voice, gaming, best-effort offered rate / C, calls / 30, gaming flows / 8, best-effort flows / 6, largest gaming flow / C, heavy flag).
- WFQ weights (`ps_study3.wfq_weights`): gbr = per-class sums of GFBR (voice 128 kbit/s per call, gaming 2.2 Mbit/s per flow), remainder to best effort (at least 5 %); prio = (9, 6, 2); pdb = (3, 6, 1) = 1/100 : 1/50 : 1/300.

## Scoring and reward (legacy)
- Gate: voice misses > 1 % or best-effort share < 5 % of the link in the median backlogged 0.5-s window (`phase2_eval._job`). Legacy score per run = -(voice + gaming miss %) - 20 x [gate fails] + 0.4 x (best-effort delivered / offered) (`phase2c_train.load_table`). Ranking of fixed configurations: (any seed fails, mean misses, -best-effort) (`phase2_eval.key`).
- Exhaustive tables: `results/pktsched/phase2b/eval_exhaustive.csv.gz` (12 legacy test mixes x 792 setups x seeds 1-10; columns scn, cfg, rep, voice, gaming, be_mbps, be_off, be_share, fail); `results/pktsched/phase2c/train_table.csv.gz` (48 training mixes x 528 x seeds 11-15); `results/pktsched/agent1/truth_v3_<point>.csv.gz` (the 7 Oct points).

## Shield / gate
- `scripts/rl/ps_theory/t5.py`: `check(cid, scn)` (voice latency-rate bound at 100 ms under SP or WFQ, no whole-link bucket, best-effort 5 % by WFQ weight or by policing with burst condition sigma_H <= 0.5 s x (0.95 C - rho_H)), `shield(cid, scn)` nearest safe variant, `shield_or_flag`. Bounds: SP voice (sigma_v + L) / C; WFQ class x: sigma_x / R_x + L / R_x + 2 L / C with R_x = w_x C, valid while rho_x <= R_x.

## Agent
- Training (final agent, "phase 2d"): `scripts/rl/ps_agent/phase2c_train.py` with `PHASE2C_OBS=results/pktsched/phase2d/obs_samples.json`: contextual bandit on the exact score table; `TableEnv` draws a training mix, observes a sampled live-style state, one pick, reward = mean score of the pick - best mean score on that mix; PPO (`MlpPolicy`, net 128x128, 16 envs x 32 steps, batch 256, 8 epochs, lr 5e-4, entropy 0.01, gamma 1, 3000 updates); greedy picks logged every 25 updates. Policies `results/pktsched/phase2d/ppo_s{0..4}[_shield].zip`.
- Live-style states: `obs_samples.py` (offered rates since the period start at 10 s steps through `live_cont.estimate`).
- Evaluation in the simulator: `phase2d_eval.py` (live-style picks every 10 s with the two-in-a-row rule, scored by the exhaustive table); the per-type gap numbers of the 14 Oct report come from the same table.
- Controller (testbed; NOT used tonight): `live_cont.py` (decide every 10 s, confirm 2, session-change rules `LIVE_SESSION_RESET`, `LIVE_SESSION_PICK`).

## Reports and notes read
- 7 Oct report `results/pktsched/v3/REPORT_V3.pdf` (fixed configuration per traffic type; one-setting-for-all = `4pc.JSQB-flow|OHOL|WFQ-gbr|FIFO|tail|none`).
- 14 Oct report `waterloo 5g thesis/Packet scheduler study/Report 14 Oct 2026 — RL agent/report_rl_agent_14oct.pdf` (+ `CONTEXT_FOR_REVISION.md` with every number; section 7 has the equations used as Eq. 4 to 6 in the brief); vault notes "START HERE — 14 Oct 2026 evening handoff", "Meeting 9 Oct 2026 — scheduler review and the plan after it" (the meeting transcript), "PCF action list — what the PCF can change and where it lands".
- Testbed numbers are not used tonight (brief, section 9).

## Machine
32 cores, 62 GiB RAM (21 used at start), stable-baselines3 2.9.0, no sb3-contrib (masking done with a wrapper), tectonic binary from the 14 Oct session may be gone (check `/tmp/claude-1001/.../tectonic_bin`); `pdftoppm` available.
