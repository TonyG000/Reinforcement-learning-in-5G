# Packet scheduler — status and handoff (updated 2026-10-12; **for the current state start from [[START HERE — 14 Oct 2026 evening handoff]]**, then [[Status 14 Oct 2026 — adaptive agent and continuous live run]])

Related: [[Packet scheduler — glossary]] · [[Packet scheduler — lessons and testbed traps]] · [[Meeting 9 Oct 2026 — scheduler review and the plan after it]] · [[Context thesis — index]]

## Where things stand
The queueing study ("plan v3", 7 Oct 2026) is **done and reported**: one recommended configuration per traffic type,
every stage tested one at a time, testbed + simulator evidence. It was presented to the professor in a 5-page report
on 9 Oct ([[Queueing report 7 Oct 2026 - fixed configuration and PCF step|text]]); the meeting's decisions and the plan
written after it (theory bounds T1–T5, an RL agent over the whole pipeline, the "traffic shape" story, the PCF action
list due next meeting, NOMS paper by start of November) are in [[Meeting 9 Oct 2026 — scheduler review and the plan after it]].

**Next session should start from that meeting note and the two result notes of 12 Oct**: the study is finished; the PCF
action list is drafted ([[PCF action list — what the PCF can change and where it lands]]); workstream C phase 1 is done
([[Agent over the pipeline — phase 1 results]], `results/pktsched/agent1/REPORT_AGENT1.pdf`); workstream B T1–T4 is done
([[Theory T1–T4 — results]], `results/pktsched/theory/REPORT_THEORY.pdf`). Open: the fixes to the 7 Oct report listed
below, testbed confirmation of the agent picks (plan first), phase 2 of the agent, T5 and the switching bound, the
processing-cost metric, the mix-shift experiment, the NOMS paper.

## Where everything is (repo `/home/g6/Aly/open5gs-k8s-pcf`, branch `pipeline-freeze-2026-09`)
| What | Where |
|---|---|
| **Full v3 report** (29 pp.; answer table first, one section per stage, inconclusive / decisions / problems at the end) | `results/pktsched/v3/REPORT_V3.pdf` (+ `.md`; `REPORT_V3_2reps.pdf` = same, earlier build) |
| Report source text / generated parts / figures | `results/pktsched/v3/text_report.md`, `text_method.md`, `parts/*.md`, `parts/numbers.json`, `figures/*.png` |
| v3 driver (scenarios, configuration names, simulator bridge, testbed runner, per-flow analysis, audit) | `scripts/rl/ps_study3.py` |
| Ranking rule, paired differences, 95 % intervals, simulator equivalence classes | `scripts/rl/ps_study3_an.py` |
| Report builders | `ps_study3_report.py` (tables/figures/numbers) → `ps_study3_pdf.py` (assemble + weasyprint); `ps_study3_parts.py` (table/figure helpers, validated palette) |
| Remaining-stages pipeline (leaders → token bucket → grid 2 → mixes; resumes) | `scripts/rl/ps_study3_pipeline.py` |
| Results CSVs | `v3/tb_grid1.csv` (592 valid testbed runs: queue setup × outer rule, 2–3 reps), `tb_fast.csv` (token bucket + order checks, 2 reps), `tb_mix.csv` (40 mix runs), `tb_pilot.csv`; simulator `sim_grid1.csv` (110 cfg × 10 pts × 10 reps), `sim_tbucket.csv`, `sim_grid2.csv`, `sim_mix.csv` |
| Plans / selections made by the scripts | `v3/grid1_sim_classes.json` (72 behaviours of 110), `grid1_tb_plan.json`, `plan_fast_winner.json`, `bucket_depths.json`, `bucket_depth_curve.json`, `roles.json` |
| Council decision on token-bucket depth | `results/pktsched/decisions/council-transcript-20261007-token-bucket.md` |
| Scheduler changes (all dated in SPEC §11, 2026-10-07) | `scripts/rl/bpfsched/pktsched.bpf.c`, `pktsched_shared.h`, `psctl.c`; simulator `scripts/rl/pktsched/`; checker `ps_audit_check.py` |
| Raw per-run data | `results/raw/pktsched/v3_*/` (meter.npz, meta.json, analysis.json) |

**Git: the v3 work was committed on 11 Oct 2026** (commit `f9f3b1c`: scheduler, ps_study3*.py, results/pktsched/v3,
decisions, the vault). Left uncommitted on purpose: the raw per-run data `results/raw/pktsched/v3_*` and the ~2 700 other
untracked files in the repo (collected_data*, report/, figures/ …), which nobody has sorted yet. Everything from 11–12 Oct (PCF note, plan, agent and theory code, results and reports) is committed.

## The result (from REPORT_V3.pdf; application-data rates, no wire rate, no buffer sizes — by the user's rule)
**One setting for all traffic:** WFQ with weights from guaranteed rates (2.6 / 88.0 / 9.4 %); 4 queues per class, round robin
**per flow** (each flow stays in one queue; the per-flow rules tied), inner rule oldest head of line; arrival order; drop when
full; no token bucket. Only setup passing the ranking gate at all six test points; never starved best-effort; within 0.31 pp of
the best configuration in every traffic mix.

Per traffic type: gaming ≤ 0.8 C → strict priority with the same queues (0 % gaming misses; 0.9 C is borderline, best-effort at
the 5 % gate); gaming ≥ C → WFQ-GBR (best-effort 1.87 of 1.89 Mbit/s offered vs 0.14 under strict priority; gaming misses
+7.2 ± 4.4 pp — forced: what best-effort gets, gaming loses); light mixes → forced, any configuration.

Stage findings: per-flow queues isolate normal flows from one flow above its guarantee (3.57 → 0.95 % misses at 2×,
11.35 → 2.05 % at 4×); "largest queue first" doubles–triples misses; per-packet dispatch ≡ one queue (round robin per packet
is worse than one queue and reorders 12–18 %); only a **per-flow** token bucket protects normal flows (per-class 3.17 %,
whole-link 9.04 % vs 0.16 %); order inside the queue: EDF-by-send-time ≡ arrival order (same budget ⇒ same order), virtual
clock +10–16 pp, RED/CoDel +1–13 pp, drop-late helps only with one queue per class (−1.4 pp at 1.1 C).

## Ranking rule used (fixed before any run; SPEC §11)
Per test point: fail if voice misses > 1 % or best-effort < 5 % of the link while backlogged; else rank by score = voice miss % +
gaming miss %; best-effort judged by delivered rate. Two configurations differ only if the 95 % interval of the mean paired
difference excludes 0 and |gap| ≥ 0.5 pp. **The 5-rep rule was dropped by the user on 7 Oct** ("overwrite my previous
instruction of 5 reps"); testbed claims rest on 2–3 reps, simulator on 10.

## Review of the 7 Oct report (`tonyqueueing_report`), 11 Oct — fix before reuse
Must fix: (1) per-flow and whole-link token buckets missing (per-flow is the one that works; the report says buckets don't
help); (2) drop-policy stage missing everywhere (RED/CoDel hurt, drop-late only helps with 1 queue per class); (3) "lowest
delay under both outer rules" false under WFQ (1 queue per flow + OHOL is lower at 0.9/2×/4×; 4 queues win only at 1.1 C);
(4) "only two setups were run under strict priority" false (all ten ran; two are shown); (5) "delay not recorded for token
bucket runs" false (p95 in both CSVs; numbers in [[Packet scheduler — glossary#Token-bucket delays]]); (6) "each queue holds
one delay budget" → per **class**, split over its queues. Should fix: ±4.0 vs ±4.4 (different references); 0.9 sits on the
starvation gate; "0.44 pp" excludes EDF-across-classes; the "7 of 23,000 reordered" came from an audit run with CoDel +
per-flow bucket (cite 0 % from the recommended configuration instead); gaming-only 9.8 % is simulator (testbed 8.3 %) and
forced (≥ 9.1 % must be lost at 1.1 C); voice 0.128 is the core's MBR (GBR 0.064); the 5 simulator-check configurations all
matched on the testbed (say so); run count 546 → 592 now; "a weight ≈ 0 for best-effort reproduces strict priority" only
partly (voice/gaming still shared by weight; our mapping floors best-effort at 5 %); Table 7 says MBR sets the bucket rate but
every bucket tested ran at the GFBR; "every rule loses the same total" true in bits only; "Plan." heading stranded.
Also: best-effort delivered rates need the offered rate beside them (offered 7.07 / 5.23 / 3.36 / 1.89 Mbit/s at gaming
0.7 / 0.8 / 0.9 / 1.1 — best-effort only tops the total up to 1.1 C, so its loss at 0.7–0.8 is forced); "misbehaving" →
"above its guarantee" (legal up to the MBR; only loses the delay promise, matters only when the link is full).

## Things the professor asked that are still open
- Pipeline diagram: scheduling = outer rule then inner rule (we had it reversed).
- The end-to-end default (one queue per class, strict priority, FIFO, tail drop, no bucket) stated in the report.
- Check in-band vs out-of-band control in gaming protocols and per-packet priority in 3GPP / IPv6 — decides whether any
  reordering inside a queue is worth keeping (otherwise remove the stage).
- Processing/energy cost per configuration.
- PCF action list from the 3GPP document (GBR, MBR, ARP, 5QI …) — **due next meeting**; drafted 11 Oct: [[PCF action list — what the PCF can change and where it lands]] (needs the user's review before the meeting).

## Testbed state to check first (unchanged rules)
- Disk: kubelet evicts below 20.53 GB free; `node_ok()` requires 21 GB and no disk-pressure taint. Monarch pods refill the
  disk every ~40 min and get evicted; runs pause 5–15 min each time; UPF2 was ranked 2nd for eviction every time (never
  evicted). `df -B1 /` before any run.
- UPF pod `open5gs-upf2-7857cd87dc-f6866` was live on 11 Oct; `pktsched` sha `41f4a488de31b0e5` registered; N3 restored
  (`qdisc noqueue`). 30 tunnels up; 18 of 30 UEs have both dedicated QoS flows (voice QFI 2, gaming QFI 3).
- Host load gate ≤ 0.6 × 32 cores.
