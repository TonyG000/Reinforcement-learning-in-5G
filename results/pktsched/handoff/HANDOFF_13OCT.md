# Handoff: 5G thesis, 11–13 October 2026

Tony Gerges and Ali Elaswad (supervisor Noura Limam). Built 13 October 2026 16:30 from the result files. Repo `open5gs-k8s-pcf`, branch `pipeline-freeze-2026-09`.

## 1. What this document covers

Everything done on the thesis between the handoff of 11 October 2026 and 13 October 2026. Each section says what was asked, how it was done, the result with its numbers, and where the evidence is. Every number below is read by `scripts/rl/ps_agent/handoff.py` from the result files named in that section, so it cannot drift from the data.

| work item | state | evidence |
|---|---|---|
| v3 work committed to git | done 11 Oct | commits f9f3b1c, 8ecf1cf |
| PCF action list for the next meeting | drafted 11 Oct | vault note *PCF action list — what the PCF can change and where it lands* |
| Plan to the NOMS deadline | written 11 Oct | vault *Plan to NOMS — 11 Oct 2026.pdf* |
| Agent over the whole pipeline, phase 1 (fixed traffic) | done 12 Oct (simulator) | `results/pktsched/agent1/` |
| Theory T1–T4 | done 12 Oct | `results/pktsched/theory/` |
| T5 safety shield | done 13 Oct | `results/pktsched/theory/t5_*.json` |
| Agent phase 2 (changing mix), with and without the shield | not finished | `results/pktsched/phase2/` |
| Testbed confirmation of the agent's picks | NOT RUN (see section 9) | `results/pktsched/testbed2/tb_confirm.csv` |
| Processing cost per configuration | NOT RUN (see section 9) | `results/pktsched/testbed2/tb_cost.csv`, `cost_progstats.csv` |

## 2. Common method

- **Pipeline and names.** One configuration sets six stages: queues per class and dispatch rule, inner rule, outer rule and weights, order inside a queue, drop policy, token bucket. Every configuration is named in full. The baseline is strict priority, 1 queue per class, arrival order, drop when the buffer is full, no token bucket.
- **Simulator.** The v3 packet-level simulator (`scripts/rl/pktsched`), fed by the v3 traffic generator (`ps_study3.schedule`): 60 fps cloud-gaming trace, constant-rate voice, Poisson best-effort. The v3 report measured its agreement with the testbed at 0.44 pp mean miss-rate gap, and its five check configurations matched.
- **Seeds.** Seeds 1–10 are the test seeds (the v3 study's). Seeds 11–40 are used only for training. A comparison is always paired on identical traffic patterns.
- **Ranking rule (v3, fixed 7 Oct).** A run fails the gate if voice misses more than 1 % (late or lost) or best-effort gets under 5 % of the link while backlogged (median of 0.5 s windows). Passing runs are ranked by voice miss % + gaming miss %, with best-effort delivered rate as tie-break. Two configurations differ only if the 95 % interval of the mean paired difference excludes 0 and the gap is at least 0.5 pp.
- **Reporting rules.** Application-data rates only; no wire rates and no buffer sizes in results. 'Forced' marks a result that follows from arithmetic. Every ± is a 95 % interval of the mean paired difference over the stated seeds.

## 3. Agent over the whole pipeline, phase 1: fixed traffic

**Question (professor, 9 Oct).** Does an agent that sets every stage, for one fixed traffic model, reach the configuration the sweeps found?

**Method.**
1. **Exhaustive ground truth.** All 5 280 configurations (8 queue/dispatch setups × 3 inner rules × 5 outer rules × 3 orders × 4 drop policies × 4 bucket placements; 1 queue per class has no inner rule) on seeds 1–10, for 8 traffic models. That is 422 400 simulator runs (`ps_agent/truth.py`, `results/pktsched/agent1/truth_*.csv.gz`).
2. **Agent.** PPO (stable-baselines3 2.9) with a multi-discrete policy, one head per stage, two hidden layers of 64, learning rate 1e-3, entropy bonus 0.005. One step = one simulator run on a training seed. Reward = −(voice + gaming miss %) − 20 on a gate failure + 0.4 × best-effort delivered fraction. 100 updates × 64 runs per training run; 5 training seeds per model; 40 runs plus 2 sensitivity runs with entropy bonus 0.03.
3. **Convergence** is judged by quality, because the pick flips among configurations that tie. After every update the greedy pick is scored on seeds 1–10. A run has converged when its last 25 picks share the final pick's gate outcome and lie within 0.5 pp of its score.
4. **Comparison** of each agent pick, the exhaustive optimum and the v3 sweep's winner, on seeds 1–10, paired (`ps_agent/evalc.py`).

| traffic model | exhaustive optimum (misses %) | configurations tying with it | agent picks equivalent to optimum | agent picks equivalent to the sweep winner | agent − optimum, pp | sweep winner − optimum, pp |
|---|---|---|---|---|---|---|
| gaming 0.7 | weighted fair queueing, weights from guaranteed rates; 1 queue per class, no dispatch rule, no inner rule; arrival order; drop when the buffer is full; no token bucket (0.00) | 322 | 5 of 5 | 5 of 5 | +0.00 | +0.00 ± 0.00 |
| gaming 0.9 | earliest deadline first across classes (deadline = arrival + delay budget); 4 queues per class, dispatch round robin per packet, inner rule oldest head of line; arrival order; controlled delay (CoDel); no token bucket (2.59) | 4 | 0 of 5 | 5 of 5 | +3.58 | +3.10 ± 0.61 |
| gaming 1.1 | earliest deadline first across classes (deadline = arrival + delay budget); 1 queue per flow, inner rule round robin; arrival order; drop packets already past their deadline; no token bucket (16.30) | 2 | 0 of 5 | 4 of 5 | +1.91 / +2.07 | +1.64 ± 0.12 |
| one flow at 2× | strict priority (voice before gaming before best-effort); 1 queue per flow, inner rule round robin; arrival order; drop when the buffer is full; token bucket per flow at its guaranteed rate (0.00) | 217 | 5 of 5 | 5 of 5 | +0.00 | +0.00 ± 0.00 |
| one flow at 4× | strict priority (voice before gaming before best-effort); 1 queue per flow, inner rule oldest head of line; arrival order; drop when the buffer is full; token bucket per flow at its guaranteed rate (0.00) | 394 | 5 of 5 | 5 of 5 | +0.00 / +0.01 | +0.00 ± 0.00 |
| gaming-heavy mix | strict priority (voice before gaming before best-effort); 1 queue per class, no dispatch rule, no inner rule; arrival order; drop when the buffer is full; no token bucket (0.00) | 306 | 5 of 5 | 5 of 5 | +0.00 | +0.00 ± 0.00 |
| best-effort-heavy mix | weighted fair queueing, weights from guaranteed rates; 4 queues per class, dispatch join the shortest queue (packets) per packet, inner rule largest queue first; arrival order; drop when the buffer is full; no token bucket (0.00) | 400+ | 5 of 5 | 5 of 5 | +0.00 | +0.00 ± 0.00 |
| voice-heavy mix | strict priority (voice before gaming before best-effort); 1 queue per class, no dispatch rule, no inner rule; arrival order; drop when the buffer is full; no token bucket (0.00) | 400+ | 5 of 5 | 5 of 5 | +0.00 | +0.00 ± 0.00 |

**Result.** 39 of 40 runs converged. 30 of 40 picks are equivalent to the exhaustive optimum, 39 of 40 to the v3 sweep's winner, and 1 of 40 fail the gate on the test seeds.

- **Forced points** (gaming 0.7, one flow at 2× and 4×, the three mixes): agent, sweep and exhaustive search agree in every seed.
- **Gaming 0.9 and 1.1.** The exhaustive optimum is a narrow niche: earliest deadline first (EDF) across classes, made safe for voice by an early-drop policy (CoDel at 0.9, drop-late at 1.1), with per-packet dispatch and oldest head of line. Only 4 and 2 of the 5 280 configurations tie with it.
- **Neither the sweep nor the agent found the niche.** The one-factor sweep could not, because EDF alone fails the voice gate. The agent's policy ends with probability about 0.000 on EDF: EDF earns the fail penalty on most early samples, so it is abandoned before the right drop policy is tried. A 6× larger entropy bonus did not change this.
- **The agent's plateau** is a token bucket per class at the class's total guarantee, under strict priority or WFQ. It turns delay misses into deterministic policer drops: 6.17 % at 0.9 in every seed, exactly the gaming traffic above the guarantee. It ties with the sweep's winner.
- **The one failure.** At gaming 1.1, training seed 4 settled late on a whole-link bucket under WFQ with delay-budget weights, which misses 1.13 % voice on one test seed. T5 (section 5) excludes exactly that configuration.

Evidence: `results/pktsched/agent1/REPORT_AGENT1.pdf`, `compare.json`, `compare.csv`, `train_*.csv` (greedy pick and entropy per update), `ppo_*` (policies), `pilot/` (the two pilot runs whose early-stopping rule was dropped).

## 4. Theory T1–T4

**T1, delay bounds** (network calculus; Cruz 1991, Le Boudec and Thiran 2001; latency-rate servers, Stiliadis and Varma 1998). A class bounded by burst σ and rate ρ, on a link of rate C with largest packet L:

- strict priority, class p behind classes H: **D_p ≤ (σ_p + Σ_H σ_h + L) / (C − Σ_H ρ_h)**, if ρ_p + Σ_H ρ_h < C;
- WFQ (start-time fair queueing), share w_c, R_c = w_c C: **D_c ≤ σ_c / R_c + L / R_c + 2 L / C**, if ρ_c ≤ R_c;
- the class buffer B_c caps the delay of packets it keeps at B_c / (service rate). Effective bound = the minimum of the two.

*Check 1, controlled bursts.* Per-flow token buckets of 4 depths × 3 gaming loads × 2 outer rules × 10 seeds, measuring voice and gaming: the bound held in 480 of 480 class-runs (`theory/t1_sweep.csv`).
*Check 2, the exhaustive study's runs.* Bound computed from each seed's own traffic envelope: held in 640 of 640 class-runs (`theory/t1_check.csv`).
The bound is loose by 3–5× with a one-frame bucket, as worst-case bounds are.

**T2, feasibility map** (`theory/t2_map.csv`). Without policing, the gaming class has a finite bound only below 0.88 of the link, the sum of its guarantees (8 × 2.2 Mbit/s). It fits the 50 ms budget up to about 0.7 under strict priority and 0.6 under WFQ-GBR. Above 0.88 there is no deterministic promise for gaming at all, so the choice of rule is about who loses. That is the regime where v3's ranking switched from strict priority to WFQ-GBR. A per-flow bucket of one frame gives 46.6 ms under strict priority at any load, at the price of the bucket's drops: 2.9 % at 0.7, 8.2 % at 0.8, 14.3 % at 0.9.

**T3, reduction lemma.** With FIFO queues and the oldest-head-of-line inner rule, the class's oldest packet is always served next, so the service order equals one FIFO per class whatever the dispatch rule. Only the drop pattern changes. The evidence is the v3 simulator's equivalence classes (`v3/grid1_sim_classes.json`).

**T4, adaptation is necessary.** Over the exhaustive truth, 0 configurations are best at all 8 traffic models, and 9 pairs of models have disjoint best sets (witnesses), for example gaming 0.7 vs gaming 0.9; gaming 0.7 vs gaming 1.1; gaming 0.9 vs gaming 1.1; gaming 0.9 vs one flow at 2×. The price-of-fixing matrix is in `REPORT_THEORY.pdf` (`theory/t4_witnesses.json`).

Evidence: `results/pktsched/theory/REPORT_THEORY.pdf`; code `scripts/rl/ps_theory/`.

## 5. T5: the safety shield

**What it guarantees.** For conforming voice traffic, both conditions of the gate: voice within its 100 ms budget with no loss to policing, and best-effort at least 5 % of the link in every 0.5 s window in which it is backlogged.

**The checks, all derived from T1** (`ps_theory/t5.py`):
1. The outer rule is strict priority or WFQ. EDF across classes has no latency-rate guarantee for voice.
2. Voice's T1 bound is at most 100 ms.
3. There is no whole-link bucket, which could drop voice for others' bursts.
4. Best-effort keeps 5 %. WFQ weight ≥ 5 %; or, under strict priority, the higher classes are policed per flow or per class with σ_H ≤ 0.5 s × (0.95 C − ρ_H).

**The shield** replaces an unsafe action with the nearest safe one: EDF becomes WFQ-GBR; a whole-link bucket becomes a per-class bucket; strict priority without policing gets a per-class bucket. If that is still unsafe, it tries the other WFQ weightings. Every returned configuration is checked.

**How it was validated, including the two errors the validation caught:**
- *Version 1* lacked condition 4's burst term. On the exhaustive runs, 3 304 runs under 'safe' configurations failed the gate, all best-effort starved under strict priority with deep per-flow buckets.
- *Version 2* had an unchecked fallback. On phase-2 mixes whose guarantees exceed the link, 8 of 240 sampled shielded runs failed.

*Final version, exhaustive phase-1 runs:* **0 of 200640** runs under shield-safe configurations fail the gate. The price of safety (best safe configuration − optimum) is gaming 0.7 +0.00 ± 0.00, gaming 0.9 +3.10 ± 0.61, gaming 1.1 +1.64 ± 0.12, one flow at 2× +0.02 ± 0.02, one flow at 4× +0.00 ± 0.01, gaming-heavy mix +0.29 ± 0.27, best-effort-heavy mix +0.00 ± 0.00, voice-heavy mix +0.15 ± 0.27 pp. Only the excluded EDF niche costs anything, at gaming 0.9 and 1.1 (`theory/t5_validation.json`).

## 6. Agent phase 2: changing traffic mix, with and without the shield

**Question (plan of 9 Oct).** Train offline, run long with a shifting mix, and compare the agent with and without the T5 mask.

**Method** (`ps_agent/phase2.py`, `phase2_eval.py`):
1. **Traffic.** 20 Mbit/s link, total offered load fixed at 1.1 of the link; only the mix changes. Calls vary over 4–32, gaming flows over 2–8, gaming load over 0.2–1.0 of the link, sometimes with one gaming flow at 2× or 4× its guarantee. Best-effort fills to 1.1, never below 0.1.
2. **Training.** A pool of 48 random mixes on seeds 11–40. The agent observes the epoch's 8-number traffic descriptor (class loads and flow counts) and picks a full configuration. PPO as in phase 1, 300 updates × 40 runs, 3 training seeds, each trained once without and once with the shield. The shielded agent is trained and evaluated on the configuration the shield executes.
3. **Test.** A 12-epoch shifting trajectory, no epoch of which is in the pool, on seeds 1–10. Each epoch is simulated as its own run, so the transient of switching configuration is **not** modelled.
4. **References.** The baseline; the v3 one-setting-for-all (WFQ-GBR, 4 queues per class with per-flow join-shortest-queue by bytes, oldest head of line, arrival order, drop when full, no bucket); and the best configuration per epoch from a candidate set (an oracle that knows each epoch's outcome, so an upper reference, not a policy). The candidate set is the top 25 and top 25 safe configurations of each phase-1 model plus every agent pick. It was checked against an exhaustive search of all 5 280 configurations on two epochs.

**Not finished**: results missing.

## 7. Testbed confirmation of the agent's picks

**Method** (`ps_agent/testbed2.py confirm`). The v3 runner, unchanged, with the same validity checks. Gaming 0.9 and 1.1 of the link, seeds 1–3. Configurations: the baseline, the v3 sweep winner, the agent plateau (2 training seeds each), the exhaustive optimum (EDF niche), and at 1.1 the agent pick that failed the gate in the simulator.

**Not run.** See section 9.

## 8. Processing cost per configuration

**Method** (`ps_agent/testbed2.py cost`). The qdisc's two BPF programs (enqueue, dequeue) are timed by the kernel itself (`kernel.bpf_stats_enabled=1`; new read-only `psctl progstats`, logged in SPEC §11). The run count and total run time are read before and after each run. Gaming 0.7 of the link (not overloaded), seeds 1–2. The baseline is varied one stage at a time (14 variants), plus the v3 recommended configuration and the agent plateau. The counters add a few ns per call to every configuration alike.

**Not run.** See section 9.

## 9. Problems hit, decisions taken alone, and what is not done

**Problems** (each fixed unless stated):
- Machine rebooted on 12 Oct. The cluster's API address 10.40.63.192 and the socket-buffer sysctls were lost; restoring them needs sudo, which only the user can run.
- Phase-2 trainer, first launch: `dict.setdefault` re-computed a per-mix frame table (10 trace builds) on every simulator step, at 78 s per update. Fixed and relaunched: 17 s per update.
- T5 version 1 was unsound (deep per-flow buckets starve best-effort under strict priority) and version 2 had an unchecked fallback. Both were caught by validation before any agent used them (section 5).
- Phase-1 pilot: early stopping on an unchanged pick never triggered, because the pick flips among tying configurations. Replaced by a fixed budget plus a quality-based convergence check; the pilot logs are kept.
- `pkill -f <pattern>` matched my own shell twice and killed it. No data was lost.
- The machine is shared. Another campaign kept the disk at the kubelet eviction line on 11–12 Oct, and memory ran short twice; training processes were throttled to stay clear.

**Decisions taken alone** (flagged):
- Simulator as the agent's environment; testbed only to confirm picks.
- WFQ weights restricted to the three v3 mappings, so the agent's action set equals the sweep's.
- Reward penalty 20 pp and tie-break 0.4; fixed budget of 100 updates in phase 1 and 300 in phase 2; learning rate 1e-3.
- Phase 2: constant total load 1.1, a 48-mix training pool, a hand-made 12-epoch test trajectory, each epoch simulated separately (no switching transient).
- T5 covers exactly the two gate conditions. It is conservative: it excludes EDF across classes entirely, which costs the EDF niche at gaming 0.9 and 1.1.
- Processing cost measured with the kernel's BPF run-time counters at gaming 0.7.
- The user's goal of 13 Oct taken as approval to run on the testbed without a separate go-ahead; the plan was written to the vault first.

**Not done:**
- The switching bound (delay while the configuration changes with backlog in the queues). Phase 2 does not model the switch.
- Phase 2 on the testbed: a 32-call mix needs 32 UEs with both dedicated QoS flows, and only 18 of 30 have them.
- The six fixes to the 7 Oct report; the NOMS paper itself.

## 10. Where everything is

| what | where |
|---|---|
| Agent phase 1: code | `scripts/rl/ps_agent/` (space, pipeline_env, truth, train, evalc, report) |
| Agent phase 1: data and report | `results/pktsched/agent1/` (REPORT_AGENT1.pdf, truth_*.csv.gz, compare.json) |
| Theory T1–T5: code | `scripts/rl/ps_theory/` (t1, t1_sweep, t1_check, t2, t4, t5, t5_sample, report_b) |
| Theory: data and report | `results/pktsched/theory/` (REPORT_THEORY.pdf, t1_*.csv, t2_map.csv, t4_witnesses.json, t5_*.json) |
| Phase 2: code | `scripts/rl/ps_agent/phase2.py`, `phase2_eval.py` |
| Phase 2: data | `results/pktsched/phase2/` (train_*.csv, ppo_*, eval_*.csv.gz, phase2_results.json, figures/) |
| Testbed campaigns of 13 Oct | `scripts/rl/ps_agent/testbed2.py`; `results/pktsched/testbed2/` (tb_confirm.csv, tb_cost.csv, cost_progstats.csv) |
| Raw testbed runs | `results/raw/pktsched/v3_confirm__*`, `v3_cost__*` (meter.npz, meta.json, analysis.json) |
| Scheduler change log | `results/pktsched/SPEC.md` §11 |
| This document | `results/pktsched/handoff/HANDOFF_13OCT.pdf` (+ vault copy) |
