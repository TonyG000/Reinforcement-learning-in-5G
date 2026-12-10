---
tags: [packet-scheduler, pcf, plan, noms]
date: 2026-10-11
---

# 5G thesis: plan to the NOMS deadline

Tony Gerges and Ali Elaswad, with Noura Limam. Written 11 October 2026. PDF of this note: `Plan to NOMS — 11 Oct 2026.pdf`.

Related: [[Meeting 9 Oct 2026 — scheduler review and the plan after it]] · [[PCF action list — what the PCF can change and where it lands]] · [[Packet scheduler — status and handoff]]

## 1. Where we are

The queueing study is finished, reported and, as of 11 October, committed (repo `open5gs-k8s-pcf`, branch `pipeline-freeze-2026-09`, commits f9f3b1c and 8ecf1cf). Its result: one setting serves all traffic (weighted fair queueing with weights from guaranteed rates, 4 queues per class assigned per flow, oldest head of line, arrival order, drop when full, no token bucket); strict priority is better while gaming stays at or below 0.8 of the link; only a per-flow token bucket protects normal flows.

On 9 October the professor accepted those results and set the direction. The focus stays on an **intelligent PCF**. The PCF cannot change the pipeline; it changes GBR, MBR, ARP and similar parameters that propagate into it. A second agent that adapts the pipeline itself (an intelligent data plane) is a contribution to **compare** against the PCF agent. She asked for theoretical delay bounds, a story about **traffic shape** rather than load, the processing cost of a complex pipeline, and a list of what the PCF can change from the 3GPP document.

The PCF action list is drafted (vault note "PCF action list — what the PCF can change and where it lands", 11 October). It found that only MBR and Session-AMBR reach the data plane today. GBR, 5QI and the delay budgets never reach our N3 scheduler; its weights and deadlines are typed into the study scripts.

## 2. Deadlines and deliverables

Two dates drive everything: the next weekly meeting, and the NOMS paper at the **start of November 2026** (the professor said the deadline may be extended; confirm the exact date on the call for papers).

| Due | Deliverable | State on 11 October |
|---|---|---|
| Next weekly meeting | PCF action list from the 3GPP document, one table, plain English | Drafted in the vault; needs Tony's review and the open checks in §3 |
| Next weekly meeting | Start of the pipeline-adapting agent (phase 1, fixed traffic), at least the plan | **Phase 1 done 12 Oct** (simulator): [[Agent over the pipeline — phase 1 results]] |
| Before the paper | Theory T1–T4 with the v3 numbers checked against the bounds | **Done 12 Oct**: [[Theory T1–T4 — results]] |
| Before the paper | Mix-shift experiment and a processing-cost measurement (the traffic-shape story) | Not started |
| Before the paper | Corrected version of the 7 October report (six must-fix errors) | List of fixes written, not applied |
| Start of November | NOMS paper | Not started |

## 3. Workstream A: finish the PCF action list for the meeting

The draft is done; what remains is a review and a few checks. No testbed time is needed.

- [ ] Tony reads the vault note and cuts or reorders rows. The meeting wants one table, so the full PCC-rule sweep may move to an appendix.
- [ ] Decide the message for the professor: the PCF moves numbers inside a configuration (rates, weights, class membership, which flows exist); the data-plane agent moves the configuration itself. Only MBR and Session-AMBR are wired end to end today.
- [ ] Verify in the UPF source that the congestion flag of the QER enforcement is always off (the draft says so from reading `gtp-path.c`). If GBR-only policing can be switched on, say what it would do to the v3 picture.
- [ ] Answer the two side questions from the meeting: do gaming protocols carry control in-band or out-of-band, and do 3GPP or IPv6 allow per-packet priority inside one flow. The answer decides whether any reordering inside a queue stays in the pipeline.
- [ ] Export the table as a one-page PDF for the meeting.

## 4. Workstream B: theory T1–T4, checked against the v3 numbers

Goal: the paper's headline is a provable statement, not only a sweep. Each item ends with a check against numbers we already have, so no testbed time is needed until T4.

| Item | What to prove | Check against v3 | Done when |
|---|---|---|---|
| T1, delay bound per configuration | Each flow's token bucket is an arrival envelope (burst σ, rate ρ); each outer rule is a service curve. WFQ class c with share g_c: delay ≤ σ_c / g_c + one packet time, valid when ρ_c ≤ g_c. Strict priority class p: delay ≤ (bursts of p and higher + one packet) / (C − rates of higher classes). | Gaming at 0.7, 0.8 and 0.9 of the link under strict priority (0 % misses) and under WFQ with guaranteed-rate weights (+7.2 pp misses at 1.1) | The bound is above every measured p95 and below the delay budget wherever the testbed showed 0 % misses |
| T2, feasibility map | A configuration is feasible for a mix when every class's bound fits its budget. Draw the region each configuration provably serves and the boundary where strict priority hands over to WFQ. | Must reproduce the hand-over at gaming 0.9 of the link. If it does not, the crossover comes from burstiness or buffering, and the note says which. | A figure of mix versus configuration with the measured points on it |
| T3, reduction lemma | FIFO queues with oldest head of line serve in the same order as one FIFO per class; four queues only move where drops fall. | Checked 11 October in the simulator: identical order, total buffer unchanged, drops move to the heavy flow's own queue. | Written up with the simulator evidence, one paragraph |
| T4, adaptation is necessary | At constant total load, no single configuration is both feasible and best for best-effort across all mixes. Two mixes with different winners suffice. | The v3 mixes give the two witnesses if the gap passes the 0.5 pp rule; otherwise one new simulator sweep. | A short proof plus the two witness rows |

Related-work check first, one afternoon: network-calculus configuration for time-sensitive networking, and shielded reinforcement learning (for T5). T5 (mask the agent's actions with the feasibility map) and the switching bound wait until T2 exists.

Inputs already fixed: guaranteed rates voice 0.128 and gaming 2.2 Mbit/s per flow; delay budgets 100 / 50 / 300 ms; class buffer of one delay budget at the link rate; bucket depth for a well-behaved gaming flow of several seconds of its rate. Bounds cover only traffic that passes the token bucket.

## 5. Workstream C: the RL agent over the whole pipeline, phase 1

Goal: for one fixed traffic model, an agent that sets every stage (token bucket, queues per class, dispatch, inner rule, outer rule and weights) should land on the same configuration our sweeps found. Agreement of agent, sweeps and the T2 map is the strong result.

1. **Environment.** The v3 simulator is the environment (`scripts/rl/pktsched/sim.py`, driven by `ps_study3.py`); it reproduced the testbed within 0.44 pp on average and the five check configurations matched. One episode = one traffic pattern (seed) at one mix; the action is one configuration out of the 110 v3 configurations (or the factorised stages); the reward is the v3 ranking rule (fail on voice misses above 1 % or best-effort starved below 5 % of the link; otherwise minus the sum of voice and gaming miss percentages, with best-effort delivered rate as the tie-break).
2. **Three traffic models**, run one at a time: gaming-heavy, voice-heavy, best-effort-heavy, each at total 0.9 and 1.1 of the link (the v3 mix points).
3. **Comparison.** For each model: the agent's chosen configuration, the sweep's winner (REPORT_V3 answer table), and the T2 feasible set. Report agreement or the gap in the v3 metric, with the paired 95 % interval.
4. **Testbed confirmation**, only at the end: the agent's pick and the sweep's pick for each model, 2 to 3 reps, same traffic patterns. Send a short plan before running anything on the testbed.

Phase 2 (train offline, run long with a changing mix, with and without the T5 mask) starts only after phase 1 agrees with the sweeps.

Choice to flag: using the simulator as the training environment rather than the testbed. The testbed takes minutes per run and the simulator seconds; the simulator's agreement with the testbed is documented in the v3 report.

## 6. Workstream D: the paper's story, traffic shape not load

1. **Mix-shift experiment.** Same total load, the mix changes over the run (gaming-heavy, then voice-heavy, then best-effort-heavy); the one-setting-for-all configuration and the per-mix winners are compared on the same traffic. This is the empirical side of T4. Simulator first, then one testbed confirmation.
2. **Cost metric.** Processing time per packet for 1 queue per class versus 4 queues per class versus 1 queue per flow, measured in the BPF qdisc (cycles or nanoseconds per enqueue and dequeue) on the UPF. Energy follows if a counter is available. T3 is the argument that fewer queues can do the same job.
3. **The pipeline figure** for the paper: scheduling as one stage with the outer rule (choose the class) before the inner rule (choose the queue), as the professor asked, with the end-to-end default stated (strict priority, one queue per class, arrival order, drop when full, no token bucket).

## 7. Plumbing needed before the PCF versus data-plane comparison

Found while writing the PCF list. None of these is research, but the comparison the professor called "an excellent contribution" cannot run without them.

| Gap | What exists | What is needed |
|---|---|---|
| GBR to scheduler weights | GBR reaches the UPF's QER; the qdisc's weights are typed in the scripts | Read GBR from the QER (or the SMF's rule) and write the weights into the qdisc map through `psctl` |
| 5QI / QFI to class | The qdisc classifies by inner destination IP from a roles file | Classify by QFI from the GTP-U extension header, or feed the flow-to-class map from the SMF |
| Token bucket rate from MBR or GBR | The bucket rate is set by the study script; the UPF polices at MBR before the qdisc | One source of truth: either the UPF's QER or the qdisc bucket, not both |
| One PCF action per flow | The patched PCF scales every rule's MBR and the Session-AMBR by one factor | Per-rule decisions in the SmPolicyDecision so the agent can act on one flow |
| Admission step for ARP | Nothing enforces ARP; the SMF only copies it | Only if an admission experiment is wanted: an admission check in front of the pipeline |

## 8. Fixes to the 7 October report and the professor's open questions

Must fix before the report is reused in the paper (full list in the status note): the per-flow and whole-link token buckets are missing; the drop-policy stage is missing; "lowest delay under both outer rules" is false under WFQ; "only two setups were run under strict priority" is false; "delay not recorded for token-bucket runs" is false; "each queue holds one delay budget" should read per class. Also: state offered rates beside delivered best-effort rates, replace "misbehaving" with "above its guarantee", and give the reference of every ± interval.

Open from the meeting: the pipeline diagram order (outer then inner); the end-to-end default stated in the report; in-band versus out-of-band control in gaming protocols and per-packet priority in 3GPP / IPv6; processing or energy cost per configuration.

## 9. Order of work, who does what, and the rules

Suggested order (the professor's: PCF list first, then theory and the agent in parallel, one person each):

1. **This week, before the meeting:** Workstream A review and checks (Tony); the related-work afternoon for Workstream B; the Workstream C environment wrapper started (Ali or Tony, whoever is not on A).
2. **Week after the meeting:** T1 and T2 written and checked against the v3 numbers; phase-1 agent trained on the three fixed traffic models in the simulator.
3. **Following week:** T4 proof with its two witnesses; mix-shift experiment in the simulator; cost metric measured on the UPF; the GBR-to-weights plumbing if the comparison is to be in the paper.
4. **Last week of October:** testbed confirmations (agent picks, mix shift), report fixes applied, paper drafted around T1–T4 and the agent-versus-sweep agreement.
5. **Start of November:** NOMS submission. T5, phase 2 and the switching bound only if time remains.

Who does what is a suggestion, not a decision; the professor said one person each on theory and the agent.

Rules every session follows: one factor at a time; name every configuration in full; plain English; no wire rates or buffer sizes in results; separate "forced" (follows from arithmetic) from findings; flag any choice nobody asked for; send a short plan before running anything on the testbed; pair configurations on the same traffic and state the reference of every interval.
