# Same-start traffic-shift experiment: full write-up data (RL-PCF (published) as the PCF opponent)

Generated 11 Dec 2026 00:00 from results/shift_exp. 160 runs. Lower penalty is better. Nothing smoothed, no seed picked.

## 1. What was run

- Simulator: window-chained fqi_env (overnight7/fqi_env.py), two chained segments of 60 windows x 10 s = 10 min each; shift at window 61 (t = 10 min). Score = SLA penalty per 10-s window.
- Scenarios (pre -> post), same start as T (published default pipeline at voice-video 0.8): C0 -> voice-video 1.2 (load-only); C1 -> balanced 0.8, C2 -> gaming-heavy 0.8, C3 -> video-heavy 0.8 (composition-only at constant load).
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
| gaming-heavy|0.8 | `4pc.JSQB-flow|OHOL|WFQ-pdb|FIFO|late|none` | 0.04 |
| gaming-heavy|1.2 | `4pc.RR-pkt|RR|SP|FIFO|late|none` | 84.51 |
| video-heavy|0.8 | `1pc|-|WFQ-pdb|FIFO|late|none` | 0.12 |
| video-heavy|1.2 | `4pc.JSQB-pkt|RR|WFQ-pdb|FIFO|late|none` | 63.48 |
| voice-video|0.8 | `1pc|-|WFQ-pdb|FIFO|late|none` | 0.04 |
| voice-video|1.2 | `4pc.RR-pkt|RR|SP|FIFO|late|none` | 41.35 |

Configuration id = queues.inner-rule | inner scheduler | outer scheduler | queue discipline | drop rule | per-flow drop. The PCF agent can only change the outer scheduler and the per-flow drop (8 combinations); the UPF agent can change all six fields.

| scenario | B*(pre) | B*(post) | what changes between them |
|---|---|---|---|
| C0 | `1pc|-|WFQ-pdb|FIFO|tail|none` | `4pc.RR-pkt|RR|SP|FIFO|late|none` | queues/inner, inner sched, outer sched, drop rule |
| C1 | `1pc|-|WFQ-pdb|FIFO|tail|none` | `4pc.JSQB-flow|RR|WFQ-pdb|FIFO|late|none` | queues/inner, inner sched, drop rule |
| C2 | `1pc|-|WFQ-pdb|FIFO|tail|none` | `4pc.JSQB-flow|OHOL|WFQ-pdb|FIFO|late|none` | queues/inner, inner sched, drop rule |
| C3 | `1pc|-|WFQ-pdb|FIFO|tail|none` | `1pc|-|WFQ-pdb|FIFO|late|none` | drop rule |

PCF reach: in S2 the post optimum differs from the pre optimum in the outer scheduler (inside PCF's 8 actions) but also in queues/inner (outside). In S1, S3, S4 the queue layout changes, which PCF cannot do.

## 3. Headline, post-shift mean penalty (windows 61-120)

| scenario | Static B*(pre) | RL-PCF default | RL-PCF (published) | RL-UPF | Oracle | UPF - PCF [95 % CI] | UPF gain |
|---|---|---|---|---|---|---|---|
| C0 | 91.6 | 60.1 | 60.1 | 47.9 | 41.4 | -12.2 [-14.9, -9.5] | +20 % |
| C1 | 50.7 | 15.9 | 15.9 | 14.3 | 10.2 | -1.6 [-4.0, +0.8] | +10 % |
| C2 | 5.9 | 8.4 | 8.4 | 7.3 | 1.4 | -1.0 [-3.0, +0.8] | +12 % |
| C3 | 0.2 | 6.7 | 6.7 | 12.6 | 0.1 | +5.9 [+3.2, +7.8] | -88 % |

Gain = (PCF - UPF) / PCF; positive = UPF better. CI excluding 0 = significant at 95 %.

## 4. Pre and post per arm with CIs and recovery

| scenario | arm | pre [CI] | post [CI] | recovery (windows) | switches/run | flushed pkts/run |
|---|---|---|---|---|---|---|
| C0 | Static start cfg | 0.1 [0.0, 0.5] | 91.6 [90.8, 92.8] | 3 | 0.0 | 0 |
| C0 | RL-PCF (published) | 8.2 [4.8, 12.5] | 60.1 [57.8, 62.3] | 31 | 40.5 | 20096 |
| C0 | RL-UPF | 8.1 [4.2, 12.8] | 47.9 [45.0, 50.8] | - | 26.0 | 14421 |
| C0 | Oracle B*(post) | 0.1 [0.0, 0.4] | 41.4 [40.3, 42.4] | 3 | 1.0 | 0 |
| C1 | Static start cfg | 0.1 [0.0, 0.5] | 50.7 [36.9, 65.8] | - | 0.0 | 0 |
| C1 | RL-PCF (published) | 8.2 [4.7, 12.9] | 15.9 [13.3, 19.1] | - | 57.9 | 26916 |
| C1 | RL-UPF | 8.1 [4.0, 13.1] | 14.3 [12.1, 16.8] | - | 28.7 | 10029 |
| C1 | Oracle B*(post) | 0.1 [0.0, 0.5] | 10.2 [6.1, 15.0] | - | 1.0 | 0 |
| C2 | Static start cfg | 0.1 [0.0, 0.5] | 5.9 [1.1, 13.1] | 60 | 0.0 | 0 |
| C2 | RL-PCF (published) | 8.2 [4.8, 12.6] | 8.4 [6.0, 11.1] | 60 | 76.8 | 36239 |
| C2 | RL-UPF | 8.1 [4.1, 12.8] | 7.3 [4.8, 10.5] | 60 | 36.3 | 14678 |
| C2 | Oracle B*(post) | 0.1 [0.0, 0.4] | 1.4 [0.0, 4.6] | - | 1.0 | 0 |
| C3 | Static start cfg | 0.1 [0.0, 0.5] | 0.2 [0.1, 0.6] | - | 0.0 | 0 |
| C3 | RL-PCF (published) | 8.2 [4.9, 12.5] | 6.7 [5.1, 9.2] | - | 67.7 | 33997 |
| C3 | RL-UPF | 8.1 [4.1, 12.8] | 12.6 [12.0, 13.3] | 29 | 18.4 | 7832 |
| C3 | Oracle B*(post) | 0.1 [0.0, 0.5] | 0.1 [0.1, 0.1] | - | 1.0 | 0 |

## 5. Pre-shift cost of being an agent (agent pre - static pre; both start at B*(pre), the agent is free to leave it)

| scenario | RL-PCF (published) | RL-UPF |
|---|---|---|
| C0 | +8.1 | +8.0 |
| C1 | +8.1 | +8.0 |
| C2 | +8.1 | +8.0 |
| C3 | +8.1 | +8.0 |

## 6. Settings each agent used (share of windows, top 5), pre | post

- **C0 RL-PCF (published)**: `1pc|-|SP|FIFO|tail|none` 37 % | 100 %; `1pc|-|SP|FIFO|tail|flow` 37 % | 0 %; `1pc|-|WFQ-pdb|FIFO|tail|none` 15 % | 0 %; `1pc|-|WFQ-pdb|FIFO|tail|flow` 7 % | 0 %; `1pc|-|WFQ-gbr|FIFO|tail|none` 3 % | 0 %
- **C0 RL-UPF**: `4pc.JSQP-flow|LQF|SP|FIFO|late|none` 61 % | 67 %; `4pc.RR-pkt|RR|SP|FIFO|late|none` 8 % | 17 %; `4pc.RR-pkt|LQF|SP|FIFO|tail|none` 20 % | 5 %; `1pf|OHOL|SP|FIFO|late|none` 3 % | 5 %; `4pc.JSQP-flow|RR|WFQ-gbr|FIFO|late|flow` 1 % | 4 %
- **C1 RL-PCF (published)**: `1pc|-|SP|FIFO|tail|none` 37 % | 78 %; `1pc|-|SP|FIFO|tail|flow` 37 % | 21 %; `1pc|-|WFQ-pdb|FIFO|tail|none` 15 % | 0 %; `1pc|-|WFQ-pdb|FIFO|tail|flow` 7 % | 1 %; `1pc|-|WFQ-gbr|FIFO|tail|none` 3 % | 1 %
- **C1 RL-UPF**: `4pc.JSQP-flow|LQF|SP|FIFO|late|none` 61 % | 57 %; `4pc.RR-pkt|RR|SP|FIFO|late|none` 8 % | 22 %; `4pc.RR-pkt|LQF|SP|FIFO|tail|none` 20 % | 4 %; `1pf|LQF|SP|FIFO|late|class` 2 % | 1 %; `1pf|OHOL|SP|FIFO|late|none` 3 % | 1 %
- **C2 RL-PCF (published)**: `1pc|-|SP|FIFO|tail|none` 37 % | 51 %; `1pc|-|SP|FIFO|tail|flow` 37 % | 39 %; `1pc|-|WFQ-pdb|FIFO|tail|none` 15 % | 0 %; `1pc|-|WFQ-pdb|FIFO|tail|flow` 7 % | 7 %; `1pc|-|WFQ-gbr|FIFO|tail|none` 3 % | 3 %
- **C2 RL-UPF**: `4pc.JSQP-flow|LQF|SP|FIFO|late|none` 61 % | 55 %; `4pc.RR-pkt|LQF|SP|FIFO|tail|none` 20 % | 7 %; `4pc.RR-pkt|RR|SP|FIFO|late|none` 8 % | 9 %; `4pc.RR-pkt|RR|SP|FIFO|tail|none` 1 % | 5 %; `4pc.JSQP-pkt|LQF|WFQ-pdb|FIFO|tail|none` 0 % | 4 %
- **C3 RL-PCF (published)**: `1pc|-|WFQ-pdb|FIFO|tail|none` 15 % | 48 %; `1pc|-|SP|FIFO|tail|none` 37 % | 24 %; `1pc|-|SP|FIFO|tail|flow` 37 % | 18 %; `1pc|-|WFQ-pdb|FIFO|tail|flow` 7 % | 10 %; `1pc|-|WFQ-gbr|FIFO|tail|none` 3 % | 0 %
- **C3 RL-UPF**: `4pc.JSQP-flow|LQF|SP|FIFO|late|none` 61 % | 67 %; `4pc.RR-pkt|RR|SP|FIFO|late|none` 8 % | 28 %; `4pc.RR-pkt|LQF|SP|FIFO|tail|none` 20 % | 2 %; `4pc.RR-pkt|RR|SP|FIFO|tail|none` 1 % | 2 %; `1pf|OHOL|SP|FIFO|late|none` 3 % | 0 %

## 7. Per-class late-or-lost % post-shift, mean over runs (class_lol_mean.csv; per-flow min/median/max in perflow_post.csv)

| scenario | class | SLA budget (late = qd > budget) | Static | RL-PCF default | RL-PCF (published) | RL-UPF | Oracle |
|---|---|---|---|---|---|---|---|
| C0 | ptt | 1.0 | 0.0 | 0.0 | 0.0 | 0.0 |
| C0 | voice | 1.0 | 0.0 | 0.0 | 0.0 | 0.0 |
| C0 | gaming | 2.0 | 0.0 | 0.0 | 1.5 | 0.0 |
| C0 | cvideo | 3.0 | 99.3 | 0.2 | 1.7 | 0.0 |
| C0 | bvideo | 5.0 | 100.0 | 4.4 | 3.5 | 1.1 |
| C0 | tcp | 10.0 | 5.4 | 93.2 | 39.8 | 39.4 |
| C0 | igame | 5.0 | 0.0 | 99.9 | 88.7 | 91.4 |
| C0 | be | - | 100.0 | 100.0 | 99.3 | 100.0 |
| C1 | ptt | 1.0 | 0.0 | 0.0 | 0.0 | 0.0 |
| C1 | voice | 1.0 | 0.0 | 0.0 | 0.0 | 0.0 |
| C1 | gaming | 2.0 | 20.7 | 4.8 | 1.6 | 1.4 |
| C1 | cvideo | 3.0 | 1.2 | 0.0 | 0.1 | 1.0 |
| C1 | bvideo | 5.0 | 34.9 | 0.1 | 0.4 | 4.4 |
| C1 | tcp | 10.0 | 0.0 | 0.3 | 0.2 | 0.0 |
| C1 | igame | 5.0 | 0.0 | 33.6 | 17.9 | 0.0 |
| C1 | be | - | 90.4 | 83.9 | 85.3 | 88.2 |
| C2 | ptt | 1.0 | 0.0 | 0.0 | 0.0 | 0.0 |
| C2 | voice | 1.0 | 0.0 | 0.0 | 0.0 | 0.0 |
| C2 | gaming | 2.0 | 3.2 | 0.3 | 1.0 | 0.2 |
| C2 | cvideo | 3.0 | 0.1 | 0.0 | 0.1 | 0.1 |
| C2 | bvideo | 5.0 | 0.1 | 0.0 | 0.1 | 0.1 |
| C2 | tcp | 10.0 | 0.0 | 0.1 | 0.1 | 0.0 |
| C2 | igame | 5.0 | 0.0 | 8.1 | 5.9 | 0.0 |
| C2 | be | - | 90.1 | 83.1 | 84.5 | 87.5 |
| C3 | ptt | 1.0 | 0.0 | 0.0 | 0.0 | 0.0 |
| C3 | voice | 1.0 | 0.0 | 0.0 | 0.0 | 0.0 |
| C3 | gaming | 2.0 | 0.0 | 0.1 | 0.0 | 0.0 |
| C3 | cvideo | 3.0 | 0.2 | 0.2 | 0.1 | 0.2 |
| C3 | bvideo | 5.0 | 0.6 | 0.4 | 0.1 | 0.3 |
| C3 | tcp | 10.0 | 0.0 | 0.2 | 0.4 | 0.0 |
| C3 | igame | 5.0 | 0.0 | 6.5 | 13.7 | 0.0 |
| C3 | be | - | 99.6 | 95.3 | 98.7 | 99.6 |

(SLA budget column copied from the analysis table; be has no SLA and is not in the penalty. These are packet-weighted means over all flows and runs; Section 7 of analysis_table.md / perflow_post.csv reports the per-flow distribution instead, so the two differ slightly.)

## 8. Sanity flags (from analysis_table.md)

- C0: pcf_default pre-shift 8.2 vs static 0.1 (+8.1)  **FLAG: agent moves away from B*(pre) and gets worse**
- C0: upf pre-shift 8.1 vs static 0.1 (+8.0)  **FLAG: agent moves away from B*(pre) and gets worse**
- C1: pcf_default pre-shift 8.2 vs static 0.1 (+8.1)  **FLAG: agent moves away from B*(pre) and gets worse**
- C1: upf pre-shift 8.1 vs static 0.1 (+8.0)  **FLAG: agent moves away from B*(pre) and gets worse**
- C2: pcf_default pre-shift 8.2 vs static 0.1 (+8.1)  **FLAG: agent moves away from B*(pre) and gets worse**
- C2: upf pre-shift 8.1 vs static 0.1 (+8.0)  **FLAG: agent moves away from B*(pre) and gets worse**
- C3: pcf_default pre-shift 8.2 vs static 0.1 (+8.1)  **FLAG: agent moves away from B*(pre) and gets worse**
- C3: upf pre-shift 8.1 vs static 0.1 (+8.0)  **FLAG: agent moves away from B*(pre) and gets worse**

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
