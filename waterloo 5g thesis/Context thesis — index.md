---
tags: [context-thesis, index]
created: 2026-10-04
---

# Context thesis — index

The documents from `context thesis.zip` (Downloads, 4 Oct 2026): the meeting decks, progress presentations and reports
of the AUC × University of Waterloo 5G thesis work (Ali Elaswad & Tony Gerges), in date order. Each entry links the
**original PDF** and a **text note** with the document's text page by page (searchable; image-only slides were
transcribed). Folder: `context thesis/` (PDFs) and `context thesis/text/` (notes).

## Timeline

| date | document | what it is | links |
|---|---|---|---|
| 19 Feb 2026 | Meeting updates – post initial project proposal | first UWaterloo meetings: 5G and the NWDAF testbed explained; weekly Thursday meeting with Dr. Noura Limam and Fatemeh (MSc student); open thesis questions (deployment, hardware) | [[Meeting updates - post initial project proposal.pdf\|PDF]] · [[Meeting updates - post initial project proposal\|text]] |
| 5 Mar 2026 | Progress Meeting – QoS Model, Hooks, SLA violations | the 3GPP QoS policy model (TS 23.501/502/503): QoS flow and QFI, 5QI, ARP, AMBR, PDB/PER; PCF → SMF → UPF rule chain; PCC rules; enforcement points; binding; UPF hooks; SLA-violation scenarios | [[Progress Meeting - (QoS Model, Hooks, SLA violations).pdf\|PDF]] · [[Progress Meeting - (QoS Model, Hooks, SLA violations)\|text]] |
| Apr 2026 | Milestone 1 presentation | Phase 1 deliverable: telemetry pipeline + degradation dataset; what Monarch (Prometheus/Thanos/Grafana) gives and lacks; added latency/loss/throughput measurement, 8 traffic scenarios and 6 stress profiles, a tc-netem degradation dataset (15k labelled rows, 22 h, 33 features, 65 % normal / 35 % degraded) | [[MS1_Presentation (1).pptx.pdf\|PDF]] · [[MS1_Presentation (1).pptx\|text]] |
| 7 May 2026 | 5G Focus Meeting – Monitoring completion & RL agent start | monitoring wrapped up (UPF, UE, NWDAF data); first RL design: action space (MBR/GBR UL/DL, ARP, 5QI), state space (delays, throughput, drops, congestion, QoS identity), continuous-margin reward r = 0.5·delay + 0.3·drop + 0.2·throughput | [[5G Meeting 7_5.pdf\|PDF]] · [[5G Meeting 7_5\|text]] |
| 14 May 2026 | RL Agent Design for 5G QoS Control | related work (CLARA constrained RL for slicing; constraint-aware DRL orchestration); critique of the first design (no 5QI/ARP in the action space; no hard SLA term); recommended design with a derivative reward + hard violation penalty; why PPO | [[14_5 Presentation.pptx.pdf\|PDF]] · [[14_5 Presentation.pptx\|text]] |
| 28 May 2026 | 5G Focus Meeting – 4 papers | Liu & Han (CoNEXT 2019, DRL slicing), inter-cell slicing with transfer-learning multi-agent DRL (OJ-COMS; max-min vs log-utility satisfaction reward), Autothrottle (NSDI 24), …; refined action/state/reward | [[28_5_2026 UWXAuc-2.pdf\|PDF]] · [[28_5_2026 UWXAuc-2\|text]] |
| 5 Jun 2026 (+ 11 Jun) | 5G Focus Meeting | per-QFI UPF data, RL implemented; new reward = minimum of delay/drop/throughput margins over the worst class; 3 flows (voice, gaming, non-GBR) in 3 phases; SLA satisfaction: RL 88 % of flow-seconds vs heuristic 53 % vs static 36 %; 11 Jun tasks: per-flow (not per-QFI) telemetry, harsher model, report stress parameters | [[5_6_2026 UWXAuc.pdf\|PDF]] · [[5_6_2026 UWXAuc\|text]] |
| 25 Jun 2026 | RL Implementation Report (22 pp.) | RL agent as the PCF in the real Open5GS/Kubernetes testbed, closed loop with the NWDAF, single lever = best-effort MBR; 7 load scenarios; static vs heuristic vs PPO (max-min reward); e.g. scenario 1: RL recovers 94 % of the gaming guarantee with 11 % gaming loss vs 82 % (static) / 72 % (heuristic) | [[RL_Implementation_Report.pdf\|PDF]] · [[RL_Implementation_Report\|text]] |
| 23 Sep 2026 | 5G Focus Meeting – The Scheduling Stage | token bucket → queues → scheduler: 162 pipelines × 120 traffic situations; 10 traffic models; oracle method; yellow bucket + one queue per class + strict priority matches the oracle in 98 %; professor's 3 queues/class 87 %; RL ≈ simple reacting rule ("RL not necessary"); open questions and next steps | [[Scheduling_Stage-2.pdf\|PDF]] · [[Scheduling_Stage-2\|text (transcribed)]] |
| 7 Oct 2026 | Queueing report – "Choosing a Fixed Queueing and Scheduling Configuration for the 5G N3 Link, and the Step to PCF Control" (5 pp.) | the plan-v3 scheduler study condensed for the meeting: one factor at a time, outer rule / queues / dispatch / inner rule / order / token bucket, recommended configuration per traffic type, PCF action table; full study in `results/pktsched/v3/REPORT_V3.pdf`; review of its errors in [[Packet scheduler — status and handoff]] | [[Queueing report 7 Oct 2026 - fixed configuration and PCF step.pdf\|PDF]] · [[Queueing report 7 Oct 2026 - fixed configuration and PCF step\|text]] |
| 9 Oct 2026 | Meeting transcript – scheduler review and next steps for the PCF (47 min) | Noura's review of the queueing report: scheduling = outer then inner rule; state the end-to-end default; drop in-queue reordering unless packets differ in budget (check in-band gaming control); the paper's story = traffic *shape* ⇒ configuration; RL agent over the whole pipeline vs sweeps; theoretical delay bounds; PCF changes GBR/MBR/ARP (propagate), intelligent data plane adapts the pipeline — compare the two; PCF action list due next meeting; NOMS by start of November | [[Meeting transcript 9 Oct 2026 - scheduler review.pdf\|PDF]] · [[Meeting transcript 9 Oct 2026 - scheduler review\|text]] · plan: [[Meeting 9 Oct 2026 — scheduler review and the plan after it]] |
| undated | Thesis 1 – Progress Meeting (5G part, 27 pp.) | the thesis presentation's 5G part (Ali Elaswad, Tony Gerges; supervisors Dr. Moustafa Youssef (AUC), Dr. Noura Limam and Dr. Raouf Boutaba (UWaterloo)): zero-touch QoS assurance with RL in the PCF — motivation, PCF rules, closed loop with the NWDAF, monitoring, the non-learning heuristic, RL action/state/reward, timeline, abbreviations; appendix: the 3GPP QoS policy model | [[Thesis Presentation.pptx-3.pdf\|PDF]] · [[Thesis Presentation.pptx-3\|text]] |

## The thread through these documents (5G part)

1. **Feb–Apr: understanding and measuring.** 5G QoS model and where policy is enforced → a telemetry pipeline and a
   labelled degradation dataset on the Open5GS testbed.
2. **May: designing the RL-PCF.** Action space narrowed from {MBR, GBR, ARP, 5QI} to rates only; reward moved from a
   weighted margin sum to a worst-flow, worst-metric (max-min) score; constraint-based RL (CLARA) identified as the closest
   design.
3. **Jun: RL as the PCF on the real testbed.** One lever (best-effort MBR), closed loop with the NWDAF; RL beats the static
   and heuristic policies on protecting gaming.
4. **Sep: the user-plane pipeline.** Which admission / queueing / scheduling design the PCF's rates act on; a
   hand-written rule matches RL for the scheduler. (Continued 30 Sep in the repository: the pipeline was frozen and put on
   the testbed — `results/FULL_REPORT.pdf`.)

## Notes on this import

- The zip's macOS metadata (`__MACOSX/`, `._*` files) was not imported.
- `Scheduling_Stage-2.pdf` has no text layer; its text note is a transcription read from the slides, marked like the few
  image-only slides of the thesis presentation: *(image-only slide; transcribed)*.
- The thesis presentation is kept as its 5G part only (27 of 64 slides); the indoor-localization slides were removed
  (the full original is still in `~/Downloads/context thesis.zip`).

5. **Oct: the queueing study finished.** Plan v3 (one factor at a time, simulator → testbed): WFQ with guaranteed-rate weights, 4 queues per class assigned per flow, oldest head of line, FIFO, no bucket as the one-setting-for-all; per-flow bucket the only protective one. Reviewed 9 Oct; next: PCF action list, theory bounds, RL over the pipeline, NOMS paper (start of November).

## Packet scheduler study
- [[Meeting 9 Oct 2026 — scheduler review and the plan after it]] ← **start here**
- [[Packet scheduler — status and handoff]]
- [[Packet scheduler — lessons and testbed traps]]
- [[Packet scheduler — glossary]]
- [[PCF action list — what the PCF can change and where it lands]] (draft for the next meeting, 11 Oct 2026)
- [[Plan to NOMS — 11 Oct 2026]] (plan of work to the paper deadline; PDF beside it)
- [[Agent over the pipeline — phase 1 results]] (workstream C, 12 Oct 2026: agent vs exhaustive optimum vs sweep; PDF beside it)
- [[Theory T1–T4 — results]] (workstream B, 12 Oct 2026: bounds, feasibility map, reduction lemma, witnesses; PDF beside it)
