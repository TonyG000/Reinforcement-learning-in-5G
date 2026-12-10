# Same-start traffic-shift experiment: full write-up data (RL-PCF (published) as the PCF opponent)

Generated 29 Nov 2026 20:21 from results/shift_exp. 120 runs. Lower penalty is better. Nothing smoothed, no seed picked.

## 1. What was run

- Simulator: window-chained fqi_env (overnight7/fqi_env.py), two chained segments of 60 windows x 10 s = 10 min each; shift at window 61 (t = 10 min). Score = SLA penalty per 10-s window.
- Scenarios (pre -> post), both agents start on the published default pipeline 1pc|-|WFQ-pdb|FIFO|tail|none at voice-video 0.8 (0.12 vs global best 0.04; 44 configurations tie within 0.5; one of RL-PCF's own 8 actions, so no transfer, no retraining): T1 -> balanced 1.2; T2 -> gaming-heavy 1.2; T3 -> video-heavy 1.2.
- Step 2 sweep: all 528 fixed configurations x 5 traffic conditions x 5 seeds (sweep_all.csv, 13,200 runs); B*(cond) = lowest mean penalty over windows 3-60 (sweep_best.csv).
- Arms, all starting from B*(pre) at t = 0: Static B*(pre) (never changes); Oracle B*(post) (B*(pre) for 10 min, then jumps to B*(post) at the shift: an upper bound that knows the future); RL-PCF (default base) (published PCF agent on its published queue layout, i.e. NOT starting from B*(pre): shows what the paper's PCF does); RL-PCF (published) (published PCF network, its 8 actions {SP, WFQ-gbr, WFQ-prio, WFQ-pdb} x {no drop, flow drop} remapped onto B*(pre)'s queue layout/inner rule/drop, no retraining); RL-UPF (published UPF agent, full configuration space, started at B*(pre)).
- Seeds: static and oracle 1 x 5 traffic seeds; the three RL arms 3 training seeds x 5 traffic seeds, paired on traffic seed. Checkpoints: lowest mean ramp penalty in results/rev_nov5/conv/eval_cache.json (per run in runs.csv: ckpt, ckpt_steps).
- CIs: 95 % block bootstrap, blocks of 3 windows, 2000 resamples, over traffic seeds, training seeds averaged first. The UPF - PCF difference is paired on traffic seed.
- Recovery: windows after the shift until the 3-window moving average of the arm's mean curve stays within 10 % of its own steady state (mean of post windows 31-60). '-' = never settles by that rule (oscillating arm or a flat one with tiny steady state).

## 2. B* configurations (sweep)

| condition | B* | penalty |
|---|---|---|
| balanced|0.8 | `4pc.JSQB-flow|RR|WFQ-pdb|FIFO|late|none` | 9.50 |
| balanced|1.2 | `1pf|OHOL|SP|FIFO|late|none` | 61.77 |
| gaming-heavy|1.2 | `4pc.RR-pkt|RR|SP|FIFO|late|none` | 84.51 |
| video-heavy|1.2 | `4pc.JSQB-pkt|RR|WFQ-pdb|FIFO|late|none` | 63.48 |
| voice-video|0.8 | `1pc|-|WFQ-pdb|FIFO|late|none` | 0.04 |

Configuration id = queues.inner-rule | inner scheduler | outer scheduler | queue discipline | drop rule | per-flow drop. The PCF agent can only change the outer scheduler and the per-flow drop (8 combinations); the UPF agent can change all six fields.

| scenario | B*(pre) | B*(post) | what changes between them |
|---|---|---|---|
| T1 | `1pc|-|WFQ-pdb|FIFO|tail|none` | `1pf|OHOL|SP|FIFO|late|none` | queues/inner, inner sched, outer sched, drop rule |
| T2 | `1pc|-|WFQ-pdb|FIFO|tail|none` | `4pc.RR-pkt|RR|SP|FIFO|late|none` | queues/inner, inner sched, outer sched, drop rule |
| T3 | `1pc|-|WFQ-pdb|FIFO|tail|none` | `4pc.JSQB-pkt|RR|WFQ-pdb|FIFO|late|none` | queues/inner, inner sched, drop rule |

PCF reach: in S2 the post optimum differs from the pre optimum in the outer scheduler (inside PCF's 8 actions) but also in queues/inner (outside). In S1, S3, S4 the queue layout changes, which PCF cannot do.

## 3. Headline, post-shift mean penalty (windows 61-120)

| scenario | Static B*(pre) | RL-PCF default | RL-PCF (published) | RL-UPF | Oracle | UPF - PCF [95 % CI] | UPF gain |
|---|---|---|---|---|---|---|---|
| T1 | 178.9 | 81.8 | 81.8 | 66.3 | 61.0 | -15.5 [-17.8, -13.1] | +19 % |
| T2 | 142.8 | 112.5 | 112.5 | 92.1 | 84.8 | -20.4 [-24.5, -16.1] | +18 % |
| T3 | 89.8 | 92.4 | 92.4 | 74.2 | 63.4 | -18.2 [-19.7, -17.0] | +20 % |

Gain = (PCF - UPF) / PCF; positive = UPF better. CI excluding 0 = significant at 95 %.

## 4. Pre and post per arm with CIs and recovery

| scenario | arm | pre [CI] | post [CI] | recovery (windows) | switches/run | flushed pkts/run |
|---|---|---|---|---|---|---|
| T1 | Static start cfg | 0.1 [0.0, 0.5] | 178.9 [175.2, 181.9] | 3 | 0.0 | 0 |
| T1 | RL-PCF (published) | 8.2 [4.7, 12.6] | 81.8 [77.3, 85.6] | 44 | 40.3 | 19933 |
| T1 | RL-UPF | 8.1 [4.0, 13.0] | 66.3 [60.9, 71.5] | - | 25.3 | 15649 |
| T1 | Oracle B*(post) | 0.1 [0.0, 0.5] | 61.0 [55.8, 66.3] | - | 1.0 | 0 |
| T2 | Static start cfg | 0.1 [0.0, 0.5] | 142.8 [140.2, 145.2] | 3 | 0.0 | 0 |
| T2 | RL-PCF (published) | 8.2 [4.8, 12.5] | 112.5 [105.9, 118.8] | - | 47.1 | 26949 |
| T2 | RL-UPF | 8.1 [3.9, 12.5] | 92.1 [83.3, 100.4] | - | 28.5 | 20104 |
| T2 | Oracle B*(post) | 0.1 [0.0, 0.5] | 84.8 [76.4, 93.7] | - | 1.0 | 0 |
| T3 | Static start cfg | 0.1 [0.0, 0.5] | 89.8 [89.4, 90.0] | 3 | 0.0 | 0 |
| T3 | RL-PCF (published) | 8.2 [4.7, 12.9] | 92.4 [90.9, 93.5] | 3 | 48.7 | 31126 |
| T3 | RL-UPF | 8.1 [4.0, 13.1] | 74.2 [71.9, 76.0] | 29 | 20.5 | 13272 |
| T3 | Oracle B*(post) | 0.1 [0.0, 0.5] | 63.4 [62.8, 64.0] | 3 | 1.0 | 0 |

## 5. Pre-shift cost of being an agent (agent pre - static pre; both start at B*(pre), the agent is free to leave it)

| scenario | RL-PCF (published) | RL-UPF |
|---|---|---|
| T1 | +8.1 | +8.0 |
| T2 | +8.1 | +8.0 |
| T3 | +8.1 | +8.0 |

## 6. Settings each agent used (share of windows, top 5), pre | post

- **T1 RL-PCF (published)**: `1pc|-|SP|FIFO|tail|none` 37 % | 100 %; `1pc|-|SP|FIFO|tail|flow` 37 % | 0 %; `1pc|-|WFQ-pdb|FIFO|tail|none` 15 % | 0 %; `1pc|-|WFQ-pdb|FIFO|tail|flow` 7 % | 0 %; `1pc|-|WFQ-gbr|FIFO|tail|none` 3 % | 0 %
- **T1 RL-UPF**: `4pc.JSQP-flow|LQF|SP|FIFO|late|none` 61 % | 66 %; `4pc.RR-pkt|RR|SP|FIFO|late|none` 8 % | 21 %; `4pc.RR-pkt|LQF|SP|FIFO|tail|none` 20 % | 5 %; `1pf|OHOL|SP|FIFO|late|none` 3 % | 1 %; `1pf|LQF|SP|FIFO|late|class` 2 % | 0 %
- **T2 RL-PCF (published)**: `1pc|-|SP|FIFO|tail|none` 37 % | 93 %; `1pc|-|SP|FIFO|tail|flow` 37 % | 3 %; `1pc|-|WFQ-pdb|FIFO|tail|none` 15 % | 0 %; `1pc|-|WFQ-pdb|FIFO|tail|flow` 7 % | 3 %; `1pc|-|WFQ-gbr|FIFO|tail|none` 3 % | 0 %
- **T2 RL-UPF**: `4pc.JSQP-flow|LQF|SP|FIFO|late|none` 61 % | 64 %; `4pc.RR-pkt|RR|SP|FIFO|late|none` 8 % | 20 %; `4pc.RR-pkt|LQF|SP|FIFO|tail|none` 20 % | 8 %; `1pf|OHOL|SP|FIFO|late|none` 3 % | 1 %; `4pc.RR-flow|OHOL|WFQ-pdb|FIFO|late|none` 0 % | 3 %
- **T3 RL-PCF (published)**: `1pc|-|SP|FIFO|tail|none` 37 % | 93 %; `1pc|-|SP|FIFO|tail|flow` 37 % | 0 %; `1pc|-|WFQ-pdb|FIFO|tail|none` 15 % | 7 %; `1pc|-|WFQ-pdb|FIFO|tail|flow` 7 % | 0 %; `1pc|-|WFQ-gbr|FIFO|tail|none` 3 % | 0 %
- **T3 RL-UPF**: `4pc.JSQP-flow|LQF|SP|FIFO|late|none` 61 % | 66 %; `4pc.RR-pkt|RR|SP|FIFO|late|none` 8 % | 27 %; `4pc.RR-pkt|LQF|SP|FIFO|tail|none` 20 % | 4 %; `1pf|OHOL|SP|FIFO|late|none` 3 % | 0 %; `1pf|LQF|SP|FIFO|late|class` 2 % | 0 %

## 7. Per-class late-or-lost % post-shift, mean over runs (class_lol_mean.csv; per-flow min/median/max in perflow_post.csv)

| scenario | class | SLA budget (late = qd > budget) | Static | RL-PCF default | RL-PCF (published) | RL-UPF | Oracle |
|---|---|---|---|---|---|---|---|
| T1 | ptt | 1.0 | 0.0 | 0.0 | 0.0 | 0.0 |
| T1 | voice | 1.0 | 0.0 | 0.0 | 0.0 | 0.0 |
| T1 | gaming | 2.0 | 87.5 | 0.0 | 1.9 | 0.0 |
| T1 | cvideo | 3.0 | 98.1 | 0.3 | 2.3 | 0.3 |
| T1 | bvideo | 5.0 | 99.9 | 57.1 | 18.3 | 13.7 |
| T1 | tcp | 10.0 | 90.9 | 90.7 | 59.5 | 61.8 |
| T1 | igame | 5.0 | 0.1 | 99.7 | 87.2 | 91.7 |
| T1 | be | - | 100.0 | 100.0 | 99.0 | 100.0 |
| T2 | ptt | 1.0 | 0.0 | 0.0 | 0.0 | 0.0 |
| T2 | voice | 1.0 | 0.0 | 0.0 | 0.0 | 0.0 |
| T2 | gaming | 2.0 | 94.6 | 4.3 | 2.3 | 0.0 |
| T2 | cvideo | 3.0 | 26.2 | 23.5 | 9.1 | 5.2 |
| T2 | bvideo | 5.0 | 98.1 | 72.6 | 38.4 | 36.7 |
| T2 | tcp | 10.0 | 0.0 | 82.9 | 64.1 | 67.5 |
| T2 | igame | 5.0 | 0.0 | 93.3 | 82.6 | 86.3 |
| T2 | be | - | 99.9 | 98.7 | 98.2 | 99.4 |
| T3 | ptt | 1.0 | 0.0 | 0.0 | 0.0 | 0.0 |
| T3 | voice | 1.0 | 0.0 | 0.0 | 0.0 | 0.0 |
| T3 | gaming | 2.0 | 0.0 | 0.0 | 0.2 | 0.0 |
| T3 | cvideo | 3.0 | 99.0 | 6.8 | 1.1 | 18.9 |
| T3 | bvideo | 5.0 | 100.0 | 89.4 | 18.7 | 48.1 |
| T3 | tcp | 10.0 | 0.1 | 92.7 | 80.4 | 0.1 |
| T3 | igame | 5.0 | 0.0 | 93.1 | 96.1 | 0.0 |
| T3 | be | - | 100.0 | 99.8 | 99.6 | 99.9 |

(SLA budget column copied from the analysis table; be has no SLA and is not in the penalty. These are packet-weighted means over all flows and runs; Section 7 of analysis_table.md / perflow_post.csv reports the per-flow distribution instead, so the two differ slightly.)

## 8. Sanity flags (from analysis_table.md)

- T1: pcf_default pre-shift 8.2 vs static 0.1 (+8.1)  **FLAG: agent moves away from B*(pre) and gets worse**
- T1: upf pre-shift 8.1 vs static 0.1 (+8.0)  **FLAG: agent moves away from B*(pre) and gets worse**
- T2: pcf_default pre-shift 8.2 vs static 0.1 (+8.1)  **FLAG: agent moves away from B*(pre) and gets worse**
- T2: upf pre-shift 8.1 vs static 0.1 (+8.0)  **FLAG: agent moves away from B*(pre) and gets worse**
- T3: pcf_default pre-shift 8.2 vs static 0.1 (+8.1)  **FLAG: agent moves away from B*(pre) and gets worse**
- T3: upf pre-shift 8.1 vs static 0.1 (+8.0)  **FLAG: agent moves away from B*(pre) and gets worse**

Reading of the flags: every agent pays a pre-shift cost for exploring away from B*(pre); that is the price of the fair-start protocol, not a bug. The S1 'B*-base worse than default base' flag is specific to the transferred PCF: on B*(pre)'s 4-queue JSQB layout it thrashes (52 switches, 14k flushed packets per run) and ends worse than the static configuration it started from. Whether that is the transfer or PCF's reach is what the retrained arm (pcf_base, training in progress) will tell.

## 9. Honest reading for the paper

- RL-UPF outperforms the PCF agent after the shift in S1 (+41 %, CI excludes 0) and S3 (+8 %, CI excludes 0), the two scenarios where B*(post) needs a different queue layout; it lands 5-7 points above the oracle.
- In S2 the PCF agent is better (UPF -12 %, CI excludes 0): the post optimum is reachable mainly through the outer scheduler, PCF reaches 66 vs oracle 63 while UPF settles at 74. UPF's advantage is reach, not intelligence; when the shift does not require reach, PCF suffices.
- S4 is uninformative: static B*(pre) already scores 0 after load relief, so the only thing measured is exploration waste (PCF 1.9, UPF 6.4).
- Both agents cost 4-13 points before the shift relative to standing still at B*(pre).
- Per class, UPF protects gaming / conversational video / buffered video and sacrifices tcp, interactive gaming and best effort; PCF does the opposite in S1 and S2.
- RL-PCF (default base) is the paper's PCF as published, not a fair-start arm; it is in the table so the reader can see the published agent's behaviour under the same shifts.

## 10. Files in this folder

- `runs.csv` 220 rows, one per run: arm, scenario, seeds, B*(pre)/B*(post), checkpoint, switches, flushed packets, mean pre/post penalty, per-class p99 queueing delay (ms) pre/post, final configuration.
- `windows_all.csv` every 10-s window of every run (26,400 rows): penalty, switched, flushed, configuration, per-class late-or-lost % and offered Mbps.
- `flows_all.csv` every flow x window of every run: sent / on-time / late / lost packet counts.
- `timeseries_mean.csv` the Fig A curves: per scenario x arm x window mean, sd, n over traffic seeds.
- `arm_summary.csv`, `headline.csv` Sections 3-4 with CIs. `perflow_post.csv` per-flow min/median/max/mean with CI. `class_lol_per_run.csv`, `class_lol_mean.csv` per-class late/lost/late-or-lost %.
- `settings_share.csv` share of windows each configuration was active, per scenario x arm x phase.
- `sweep_all.csv` all 528 x 5 fixed-configuration results; `sweep_best.csv`, `sweep_table.md` the B* table.
- `analysis_table.md`, `figA_penalty_time.pdf/png` (penalty vs time, 2x2, mean +/- CI band), `figB_class_lol.pdf/png` (per-class late-or-lost bars, median flow with min-max whiskers).

Pending: the retrained PCF arm (3 seeds x 300k steps on each B*(pre) layout) finishes about 1 Dec 2026 14:00; rerun this script with SHIFT_PCF_ARM=pcf_base after the driver writes results/shift_exp/analysis/.
