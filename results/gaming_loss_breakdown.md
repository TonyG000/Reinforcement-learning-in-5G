# Where RL-PCF's gaming losses on the testbed come from (30 Nov 2026, read-only)

Nothing was run; every number is read from stored files. Runs: results/v7/testbed/runs/live7_{dqn,dqnpcf}_<dist>_*/ (RL-UPF = dqn_upf_seed0_best, RL-PCF = dqn_pcf_seed2_best_testbed, one rep per distribution, 110 scored windows each).

Sources and what each can and cannot say:
- `metrics7.json` `windows[i].gaming` / `.gaming_heavy` (`sent`, `lost_pct`, `late_pct`): the Fig 4b numbers. Lost = not delivered within 5 s (`scripts/rl/ps_testbed.py:52`, `overnight7/live7.py:507-509`); late = delivered with queueing delay above the 20 ms gaming budget (`live7.py:505, 510`). Per class, no cause.
- `meter.npz` + `schedule.npz`: per packet, per flow (flow ids in `meta.json` `flows[].fid/.cls/.heavy`). Gives the per-flow split. No cause.
- `monitor.txt.gz`: the eBPF scheduler counters sampled about every 0.5 s (`class[2]` = gaming, `flow[<fid>]`), fields `drop_tb`, `drop_buf`, `drop_dl`, `late_p` (`scripts/rl/bpfsched/pktsched.bpf.c:324` token bucket, `:347-348` buffer full, `:688-689` drop-late at dequeue). Counters restart at every re-install, so the run totals below are sums of per-segment increments. These cover the whole run including the settle windows, so they are compared with the all-window meter losses.
- `decisions.jsonl` re-install entries, `info.queued_lost`: packets flushed at a configuration change (`live7.py:369`). Summed over ALL classes; a per-class flush count is not stored.

## 1. Gaming losses by cause, per run

"meter lost" = packets of the gaming class never delivered (all windows; the scored-window value in brackets). Causes from the eBPF counters. "flush/other" = meter lost minus the three counted causes; the only uncounted mechanisms are the re-install flush and the 5-s timeout, and the per-packet logs show 0 packets delivered after more than 5 s in every run, so this remainder is the flush (upper bound, because sampling can miss a few counts).

| arm | dist | gaming meter lost (scored) | (a) token bucket `drop_tb` | (b) buffer full `drop_buf` | (c) drop-late `drop_dl` | (d)+(e) flush / other | re-installs, `queued_lost` all classes |
|---|---|---|---|---|---|---|---|
| RL-UPF | balanced | 15,416 (13,980), all on the heavy flow; compliant flows 1 (1) | 15,402 (heavy flow only) | 0 | 0 | 14 | 2, 683 |
| RL-UPF | gaming-heavy | 190 (187) | 0 | 3 | 138 | 49 | 1, 519 |
| RL-UPF | video-heavy | 32 (27) | 0 | 0 | 0 | 32 | 1, 518 |
| RL-UPF | voice-video | 2 (0) | 0 | 0 | 0 | 2 | 1, 518 |
| RL-PCF | balanced | 26,283 (23,814): heavy flow 26,236 (23,767), compliant 47 (47) | 25,645 (heavy flow only) | 80 (45 heavy, 35 compliant) | 0 | 558 | 26, 9,593 |
| RL-PCF | gaming-heavy | 92,915 (83,019) | 11,337 | 77,808 | 0 | 3,770 | 31, 30,570 |
| RL-PCF | video-heavy | 17,220 (17,217) | 16,598 | 0 | 0 | 622 | 45, 54,251 |
| RL-PCF | voice-video | 2 (2) | 0 | 0 | 0 | 2 | 6, 2,762 |

Per-load breakdown of the RL-PCF gaming class counters (monitor samples binned by `meta.json` `periods[].t0/t1`):
- video-heavy: `drop_tb` 0 / 4,846 / 900 / 2,680 / 8,098 at rho 0.6 / 0.8 / 1.0 / 1.2 / 1.4; no other cause; `late_p` 0.
- gaming-heavy: rho 1.0: `drop_buf` 2,363, `late_p` 9,173; rho 1.2: `drop_buf` 13,693, `late_p` 23,783; rho 1.4: `drop_buf` 61,363, `drop_tb` 10,225, `late_p` 76,631.
- balanced: `drop_tb` 18,218 / 5,941 / 1,486 / 0 / 0, all on the heavy flow; compliant-flow misses are late, not lost (`late_p` 2,313 at rho 1.0).

Summary: RL-PCF's gaming losses are (a) token-bucket drops in video-heavy (16,598 of 17,220, 96 %) and on the heavy flow in balanced (25,645 of 26,283), (b) buffer-full tail drops in gaming-heavy (77,808 of 92,915, 84 %, plus 11,337 token-bucket drops at rho 1.4). Drop-late drops are zero under RL-PCF because its configurations all carry `tail` (section 4). Re-install flushes are a small remainder (at most 558 / 3,770 / 622 gaming packets).

## 2. Which gaming flows

Per-flow meter losses, scored windows (`meta.json` `flows[]`; the heavy flow exists only in balanced, `overnight7/multi.py:64` HEAVY = 2.0, offered at 2 x its GFBR, `multi.py:103-104`):

| arm | dist | flows (fid: lost / sent) |
|---|---|---|
| RL-PCF | balanced | heavy 6: 23,767 / 313,973 (7.57 %); compliant 7: 28, 8: 2, 9: 17 of about 177k each (0.03 % together) |
| RL-UPF | balanced | heavy 6: 13,979 / 313,973 (4.45 %); compliant 7: 0, 8: 1, 9: 0 |
| RL-PCF | gaming-heavy | all compliant: 6: 21,152, 7: 29,104, 8: 6,227, 9: 26,536 of about 268k each (2.3 to 11.0 %) |
| RL-PCF | video-heavy | all compliant: 6: 1,453, 7: 5,146, 8: 5,107, 9: 5,511 of about 128k each (1.1 to 4.2 %) |
| RL-PCF | voice-video | 9: 1, 10: 1 |

So in balanced the losses are almost entirely the heavy flow. In gaming-heavy and video-heavy there is no heavy flow and the losses are on the compliant flows. Those "compliant" flows are compliant at rho 1 only: offered rate scales with rho while the GFBR does not (`multi.py:92, 102`), e.g. video-heavy flow 7 offers 1,171,400 bit/s at rho 1.2 and 1,371,400 at rho 1.4 against a GFBR of 971,400 (`meta.json` `periods[].rates["7"]`, `flows[].gfbr`). With a per-flow bucket installed, those packets above the GFBR are policed.

## 3. How the scorer treats the heavy flow's bucket drops

- The heavy flow is NOT part of the gaming class in the metrics. `live7.py:470` maps a heavy flow to the pseudo-class `gaming_heavy`; `live7.py:471` adds it to CLS; the `gaming` entry of every window therefore contains only the three compliant flows. Same split in the simulator: `multi.py:340-342` (`groups["gaming"]` excludes heavy flows, `groups["gaming_heavy"]` holds them).
- The penalty never reads `gaming_heavy`: `multi.py:383-384` `score_sla` sums the SLA term over the keys of `SLA` (`multi.py:373`: ptt, voice, gaming, cvideo, bvideo, igame, tcp) and the linear term over `SCORED` (`multi.py:56`: gaming, cvideo, bvideo, tcp, igame). Neither contains `gaming_heavy`. A packet of the heavy flow dropped by its bucket is therefore not a miss for the gaming class and carries no penalty.
- Consequently Fig 4b's gaming bar (results/rev_nov5/paper_ci/fig4b_mean_ci.csv lines 12-13: RL-PCF 3.725 %, RL-UPF 0.006 %) and the overall penalty gap already are the compliant-only numbers. No recomputation is needed and none was done. The heavy flow's own late-or-lost (balanced only, `windows[].gaming_heavy`): RL-PCF 7.57 % lost + 0.31 % late, RL-UPF 4.45 % lost + 0 late.
- Which bucket: the testbed bucket is a single-rate bucket at the flow's GFBR, not an MFBR (results/rev_nov5/eval_parameters.md section 2: "Rate CIR = GFBR of the flow (multi.py:299-300)"; there is no MFBR in the study). Under RL-UPF the heavy flow still loses 4.45 % although RL-UPF installs no bucket (section 4): with per-flow queues and OHOL the heavy flow is served at its GFBR share and its excess is dropped by its own full queue; the counters attribute it to `drop_tb` only for the 9 windows (rho 0.6) in which RL-UPF ran `4pc.JSQB-flow|OHOL|WFQ-pdb|FIFO|tail|flow` (balanced `windows[].running`; monitor `drop_tb` 15,402 at rho 0.6 only).

## 4. Why RL-UPF loses fewer gaming packets: the configurations

Configuration string = queues | inner rule | outer rule | FIFO | drop rule | bucket (`overnight7/train7.py:29-33`). Scored-window counts from `metrics7.json` `windows[].running`:

| arm | dist | configurations (windows) |
|---|---|---|
| RL-UPF | balanced | `4pc.JSQP-flow|OHOL|SP|FIFO|late|none` 101, `4pc.JSQB-flow|OHOL|WFQ-pdb|FIFO|tail|flow` 9 |
| RL-UPF | gaming-heavy, video-heavy, voice-video | `4pc.JSQP-flow|OHOL|SP|FIFO|late|none` 110 each |
| RL-PCF | balanced | `1pc|-|SP|FIFO|tail|none` 89, `1pc|-|WFQ-pdb|FIFO|tail|flow` 14, `1pc|-|SP|FIFO|tail|flow` 7 |
| RL-PCF | gaming-heavy | `1pc|-|WFQ-pdb|FIFO|tail|flow` 53, `1pc|-|SP|FIFO|tail|none` 53, `1pc|-|WFQ-prio|FIFO|tail|none` 3, `1pc|-|SP|FIFO|tail|flow` 1 |
| RL-PCF | video-heavy | `1pc|-|WFQ-pdb|FIFO|tail|flow` 57, `1pc|-|SP|FIFO|tail|none` 50, `1pc|-|WFQ-pdb|FIFO|tail|none` 3 |
| RL-PCF | voice-video | `1pc|-|SP|FIFO|tail|none` 69, `1pc|-|WFQ-pdb|FIFO|tail|flow` 41 |

RL-PCF's action space is outer rule x bucket on a fixed base (`overnight7/rl_env7.py:81` MultiDiscrete([4, 2]); `rl_env7.py:48-53` cid_of_pcf with base `1pc|-|SP|FIFO|tail|none`), so every RL-PCF configuration has one queue per class, no inner rule, tail drop, and either no bucket or a per-flow bucket. The three differences that produce the gaming losses:
1. Bucket. RL-PCF installs the per-flow GFBR bucket in 14 / 54 / 57 / 41 windows; that bucket is what drops the compliant flows' above-GFBR packets at rho > 1 in video-heavy (16,598 `drop_tb`) and at rho 1.4 in gaming-heavy (10,225). RL-UPF runs `none` in 431 of 440 windows.
2. Queues and inner rule. RL-PCF has one FIFO per class (`1pc`), so in gaming-heavy at rho >= 1.2 the class queue fills and tail-drops 77,808 gaming packets (`drop_buf`, `pktsched.bpf.c:347`), with 109,913 more delivered late. RL-UPF has per-flow queues inside the class (`4pc.JSQP-flow`, join-shortest-queue by flow) served OHOL (oldest head-of-line first), so one flow's burst cannot occupy the class buffer; its gaming `drop_buf` is 3.
3. Drop rule. RL-UPF uses `late` (drop a packet whose deadline has passed at dequeue, `pktsched.bpf.c:688-689`), which removed 138 gaming packets in gaming-heavy and kept the delivered ones inside the budget (gaming late 0.007 %); RL-PCF's `tail` cannot shed stale packets, which is why its gaming-heavy misses are half late deliveries (8.9 %).
The outer rule (SP in RL-UPF, SP or WFQ-pdb in RL-PCF) is not the driver: RL-PCF's loss segments occur under both outers (the bucket windows in video-heavy are WFQ-pdb, the buffer drops in gaming-heavy occur under both).

## 5. Limits
- The per-class flush count at re-installs is not stored (`live7.py:369` sums `qlen_p` over all queues); the flush share above is a remainder.
- eBPF counters are sampled about every 0.5 s and restart at re-installs; packets enqueued and dropped between the last sample of a segment and the re-install are missed, which is why the remainders are upper bounds on the flush.
- One rep per arm and distribution on the testbed; no CI is possible on these per-cause counts.
