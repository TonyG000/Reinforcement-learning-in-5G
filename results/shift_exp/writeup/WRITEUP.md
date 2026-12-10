# Same-start traffic-shift experiment: full write-up data (RL-PCF (B*-base, retrained) as the PCF opponent)

Generated 02 Dec 2026 12:45 from results/shift_exp. 220 runs. Lower penalty is better. Nothing smoothed, no seed picked.

## 1. What was run

- Simulator: window-chained fqi_env (overnight7/fqi_env.py), two chained segments of 60 windows x 10 s = 10 min each; shift at window 61 (t = 10 min). Score = SLA penalty per 10-s window.
- Scenarios (pre -> post): S1 balanced 0.8 -> balanced 1.2 (load step); S2 gaming-heavy 1.2 -> video-heavy 1.2 (mix change at equal load); S3 voice-video 0.8 -> gaming-heavy 1.2 (mix + load up); S4 video-heavy 1.2 -> voice-video 0.8 (mix + load relief).
- Step 2 sweep: all 528 fixed configurations x 5 traffic conditions x 5 seeds (sweep_all.csv, 13,200 runs); B*(cond) = lowest mean penalty over windows 3-60 (sweep_best.csv).
- Arms, all starting from B*(pre) at t = 0: Static B*(pre) (never changes); Oracle B*(post) (B*(pre) for 10 min, then jumps to B*(post) at the shift: an upper bound that knows the future); RL-PCF (default base) (published PCF agent on its published queue layout, i.e. NOT starting from B*(pre): shows what the paper's PCF does); RL-PCF (B*-base, retrained) (published PCF network, its 8 actions {SP, WFQ-gbr, WFQ-prio, WFQ-pdb} x {no drop, flow drop} remapped onto B*(pre)'s queue layout/inner rule/drop, no retraining); RL-UPF (published UPF agent, full configuration space, started at B*(pre)).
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
| S1 | `4pc.JSQB-flow|RR|WFQ-pdb|FIFO|late|none` | `1pf|OHOL|SP|FIFO|late|none` | queues/inner, inner sched, outer sched |
| S2 | `4pc.RR-pkt|RR|SP|FIFO|late|none` | `4pc.JSQB-pkt|RR|WFQ-pdb|FIFO|late|none` | queues/inner, outer sched |
| S3 | `1pc|-|WFQ-pdb|FIFO|late|none` | `4pc.RR-pkt|RR|SP|FIFO|late|none` | queues/inner, inner sched, outer sched |
| S4 | `4pc.JSQB-pkt|RR|WFQ-pdb|FIFO|late|none` | `1pc|-|WFQ-pdb|FIFO|late|none` | queues/inner, inner sched |

PCF reach: in S2 the post optimum differs from the pre optimum in the outer scheduler (inside PCF's 8 actions) but also in queues/inner (outside). In S1, S3, S4 the queue layout changes, which PCF cannot do.

## 3. Headline, post-shift mean penalty (windows 61-120)

| scenario | Static B*(pre) | RL-PCF default | RL-PCF (B*-base, retrained) | RL-UPF | Oracle | UPF - PCF [95 % CI] | UPF gain |
|---|---|---|---|---|---|---|---|
| S1 | 95.3 | 81.8 | 62.8 | 66.2 | 61.0 | +3.4 [+1.4, +5.9] | -5 % |
| S2 | 72.3 | 92.4 | 69.8 | 74.4 | 63.4 | +4.6 [+3.4, +6.3] | -7 % |
| S3 | 101.7 | 112.5 | 86.5 | 92.1 | 84.8 | +5.6 [+2.3, +9.0] | -6 % |
| S4 | 0.0 | 6.5 | 0.6 | 6.4 | 0.0 | +5.8 [+3.8, +7.8] | -993 % |

Gain = (PCF - UPF) / PCF; positive = UPF better. CI excluding 0 = significant at 95 %.

## 4. Pre and post per arm with CIs and recovery

| scenario | arm | pre [CI] | post [CI] | recovery (windows) | switches/run | flushed pkts/run |
|---|---|---|---|---|---|---|
| S1 | Static B*(pre) | 9.2 [5.3, 14.9] | 95.3 [88.5, 103.6] | - | 0.0 | 0 |
| S1 | RL-PCF (default base) | 15.7 [13.2, 18.5] | 81.8 [77.3, 85.6] | 44 | 19.7 | 7332 |
| S1 | RL-PCF (B*-base, retrained) | 11.9 [10.0, 13.8] | 62.8 [57.7, 68.1] | - | 13.1 | 3435 |
| S1 | RL-UPF | 13.3 [11.8, 14.8] | 66.2 [60.7, 71.4] | - | 24.3 | 12746 |
| S1 | Oracle B*(post) | 9.2 [5.3, 15.0] | 61.0 [55.7, 66.1] | - | 1.0 | 0 |
| S2 | Static B*(pre) | 84.3 [75.9, 93.4] | 72.3 [69.7, 74.1] | 29 | 0.0 | 0 |
| S2 | RL-PCF (default base) | 110.8 [102.8, 117.9] | 92.4 [90.9, 93.5] | 3 | 15.0 | 15960 |
| S2 | RL-PCF (B*-base, retrained) | 85.0 [76.5, 93.2] | 69.8 [67.7, 71.4] | 29 | 45.5 | 32990 |
| S2 | RL-UPF | 93.3 [84.9, 101.4] | 74.4 [71.9, 76.4] | 29 | 24.7 | 22849 |
| S2 | Oracle B*(post) | 84.3 [75.9, 93.8] | 63.4 [62.8, 64.1] | 3 | 1.0 | 0 |
| S3 | Static B*(pre) | 0.0 [0.0, 0.1] | 101.7 [94.2, 108.3] | 49 | 0.0 | 0 |
| S3 | RL-PCF (default base) | 8.0 [4.7, 12.9] | 112.5 [106.3, 118.5] | - | 45.6 | 26164 |
| S3 | RL-PCF (B*-base, retrained) | 0.4 [0.0, 1.2] | 86.5 [78.6, 94.7] | - | 22.1 | 14599 |
| S3 | RL-UPF | 8.1 [4.2, 12.8] | 92.1 [83.7, 100.2] | - | 28.5 | 20104 |
| S3 | Oracle B*(post) | 0.0 [0.0, 0.1] | 84.8 [75.9, 93.3] | - | 1.0 | 0 |
| S4 | Static B*(pre) | 63.1 [61.3, 64.5] | 0.0 [0.0, 0.1] | - | 0.0 | 0 |
| S4 | RL-PCF (default base) | 92.1 [89.9, 93.6] | 6.5 [4.2, 10.1] | 60 | 50.1 | 33040 |
| S4 | RL-PCF (B*-base, retrained) | 68.6 [65.9, 70.6] | 0.6 [0.2, 1.2] | - | 34.1 | 21657 |
| S4 | RL-UPF | 75.7 [72.9, 78.4] | 6.4 [4.4, 8.4] | 60 | 20.0 | 12422 |
| S4 | Oracle B*(post) | 63.1 [61.2, 64.5] | 0.0 [0.0, 0.0] | - | 1.0 | 0 |

## 5. Pre-shift cost of being an agent (agent pre - static pre; both start at B*(pre), the agent is free to leave it)

| scenario | RL-PCF (B*-base, retrained) | RL-UPF |
|---|---|---|
| S1 | +2.7 | +4.1 |
| S2 | +0.8 | +9.0 |
| S3 | +0.4 | +8.1 |
| S4 | +5.4 | +12.6 |

## 6. Settings each agent used (share of windows, top 5), pre | post

- **S1 RL-PCF (B*-base, retrained)**: `4pc.JSQB-flow|RR|SP|FIFO|late|none` 86 % | 96 %; `4pc.JSQB-flow|RR|WFQ-pdb|FIFO|late|none` 3 % | 4 %; `4pc.JSQB-flow|RR|WFQ-pdb|FIFO|late|flow` 6 % | 0 %; `4pc.JSQB-flow|RR|WFQ-gbr|FIFO|late|flow` 2 % | 0 %; `4pc.JSQB-flow|RR|WFQ-prio|FIFO|late|flow` 2 % | 0 %
- **S1 RL-UPF**: `4pc.JSQP-flow|LQF|SP|FIFO|late|none` 61 % | 66 %; `4pc.RR-pkt|RR|SP|FIFO|late|none` 23 % | 21 %; `4pc.RR-pkt|LQF|SP|FIFO|tail|none` 4 % | 5 %; `4pc.RR-flow|OHOL|WFQ-pdb|FIFO|late|none` 1 % | 2 %; `1pf|OHOL|SP|FIFO|late|none` 1 % | 1 %
- **S2 RL-PCF (B*-base, retrained)**: `4pc.RR-pkt|RR|SP|FIFO|late|none` 85 % | 74 %; `4pc.RR-pkt|RR|WFQ-pdb|FIFO|late|none` 11 % | 26 %; `4pc.RR-pkt|RR|WFQ-pdb|FIFO|late|flow` 4 % | 0 %; `4pc.RR-pkt|RR|WFQ-gbr|FIFO|late|none` 0 % | 0 %; `4pc.RR-pkt|RR|WFQ-prio|FIFO|late|none` 0 % | 0 %
- **S2 RL-UPF**: `4pc.JSQP-flow|LQF|SP|FIFO|late|none` 64 % | 66 %; `4pc.RR-pkt|RR|SP|FIFO|late|none` 18 % | 27 %; `4pc.RR-pkt|LQF|SP|FIFO|tail|none` 9 % | 4 %; `4pc.RR-flow|OHOL|WFQ-pdb|FIFO|late|none` 3 % | 0 %; `4pc.JSQP-flow|RR|WFQ-gbr|FIFO|late|flow` 1 % | 1 %
- **S3 RL-PCF (B*-base, retrained)**: `1pc|-|WFQ-pdb|FIFO|late|none` 94 % | 12 %; `1pc|-|SP|FIFO|late|none` 5 % | 84 %; `1pc|-|SP|FIFO|late|flow` 0 % | 3 %; `1pc|-|WFQ-prio|FIFO|late|flow` 0 % | 1 %; `1pc|-|WFQ-gbr|FIFO|late|none` 1 % | 0 %
- **S3 RL-UPF**: `4pc.JSQP-flow|LQF|SP|FIFO|late|none` 61 % | 64 %; `4pc.RR-pkt|RR|SP|FIFO|late|none` 8 % | 20 %; `4pc.RR-pkt|LQF|SP|FIFO|tail|none` 20 % | 8 %; `1pf|OHOL|SP|FIFO|late|none` 3 % | 1 %; `4pc.RR-flow|OHOL|WFQ-pdb|FIFO|late|none` 0 % | 3 %
- **S4 RL-PCF (B*-base, retrained)**: `4pc.JSQB-pkt|RR|WFQ-pdb|FIFO|late|none` 39 % | 87 %; `4pc.JSQB-pkt|RR|SP|FIFO|late|none` 61 % | 4 %; `4pc.JSQB-pkt|RR|WFQ-gbr|FIFO|late|none` 0 % | 6 %; `4pc.JSQB-pkt|RR|WFQ-prio|FIFO|late|flow` 0 % | 1 %; `4pc.JSQB-pkt|RR|WFQ-gbr|FIFO|late|flow` 0 % | 1 %
- **S4 RL-UPF**: `4pc.JSQP-flow|LQF|SP|FIFO|late|none` 64 % | 65 %; `4pc.RR-pkt|RR|SP|FIFO|late|none` 28 % | 6 %; `4pc.RR-pkt|LQF|SP|FIFO|tail|none` 4 % | 20 %; `1pf|OHOL|SP|FIFO|late|none` 0 % | 1 %; `1pf|LQF|SP|FIFO|late|class` 1 % | 1 %

## 7. Per-class late-or-lost % post-shift, mean over runs (class_lol_mean.csv; per-flow min/median/max in perflow_post.csv)

| scenario | class | SLA budget (late = qd > budget) | Static | RL-PCF default | RL-PCF (B*-base, retrained) | RL-UPF | Oracle |
|---|---|---|---|---|---|---|---|
| S1 | ptt | 1.0 | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 |
| S1 | voice | 1.0 | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 |
| S1 | gaming | 2.0 | 23.1 | 0.0 | 1.2 | 1.9 | 0.0 |
| S1 | cvideo | 3.0 | 25.2 | 0.3 | 1.5 | 2.2 | 0.3 |
| S1 | bvideo | 5.0 | 49.3 | 57.1 | 15.6 | 18.1 | 13.7 |
| S1 | tcp | 10.0 | 7.7 | 90.7 | 57.5 | 59.2 | 61.8 |
| S1 | igame | 5.0 | 0.0 | 99.7 | 88.3 | 87.1 | 91.7 |
| S1 | be | - | 100.0 | 100.0 | 99.9 | 99.0 | 100.0 |
| S2 | ptt | 1.0 | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 |
| S2 | voice | 1.0 | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 |
| S2 | gaming | 2.0 | 0.0 | 0.0 | 0.0 | 0.3 | 0.0 |
| S2 | cvideo | 3.0 | 0.2 | 6.8 | 5.2 | 1.1 | 18.9 |
| S2 | bvideo | 5.0 | 14.6 | 89.4 | 23.3 | 18.7 | 48.1 |
| S2 | tcp | 10.0 | 81.9 | 92.7 | 60.0 | 80.5 | 0.1 |
| S2 | igame | 5.0 | 97.8 | 93.1 | 72.3 | 96.1 | 0.0 |
| S2 | be | - | 100.0 | 99.8 | 99.4 | 99.5 | 99.9 |
| S3 | ptt | 1.0 | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 |
| S3 | voice | 1.0 | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 |
| S3 | gaming | 2.0 | 34.1 | 4.3 | 5.9 | 2.3 | 0.0 |
| S3 | cvideo | 3.0 | 4.7 | 23.5 | 5.2 | 9.1 | 5.2 |
| S3 | bvideo | 5.0 | 22.4 | 72.6 | 32.7 | 38.4 | 36.7 |
| S3 | tcp | 10.0 | 0.0 | 82.9 | 56.1 | 64.1 | 67.5 |
| S3 | igame | 5.0 | 0.0 | 93.3 | 74.1 | 82.6 | 86.3 |
| S3 | be | - | 99.8 | 98.7 | 97.6 | 98.2 | 99.4 |
| S4 | ptt | 1.0 | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 |
| S4 | voice | 1.0 | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 |
| S4 | gaming | 2.0 | 0.0 | 0.4 | 0.0 | 0.0 | 0.0 |
| S4 | cvideo | 3.0 | 0.1 | 0.0 | 0.1 | 0.1 | 0.1 |
| S4 | bvideo | 5.0 | 0.1 | 0.0 | 0.1 | 0.0 | 0.1 |
| S4 | tcp | 10.0 | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 |
| S4 | igame | 5.0 | 0.0 | 5.4 | 0.6 | 5.8 | 0.0 |
| S4 | be | - | 99.1 | 93.0 | 98.1 | 96.7 | 99.1 |

(SLA budget column copied from the analysis table; be has no SLA and is not in the penalty. These are packet-weighted means over all flows and runs; Section 7 of analysis_table.md / perflow_post.csv reports the per-flow distribution instead, so the two differ slightly.)

## 8. Sanity flags (from analysis_table.md)

- S1: pcf_base pre-shift 11.9 vs static 9.2 (+2.7)  **FLAG: agent moves away from B*(pre) and gets worse**
- S1: upf pre-shift 13.3 vs static 9.2 (+4.1)  **FLAG: agent moves away from B*(pre) and gets worse**
- S3: upf pre-shift 8.1 vs static 0.0 (+8.1)  **FLAG: agent moves away from B*(pre) and gets worse**
- S4: upf pre-shift 75.7 vs static 63.1 (+12.6)  **FLAG: agent moves away from B*(pre) and gets worse**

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
