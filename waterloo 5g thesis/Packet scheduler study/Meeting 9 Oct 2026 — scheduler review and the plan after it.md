---
tags: [packet-scheduler, meeting, plan, pcf, noms]
date: 2026-10-09
---

# Meeting 9 Oct 2026 — scheduler review and the plan after it

Related: [[Packet scheduler — status and handoff]] · [[Packet scheduler — glossary]] · [[Packet scheduler — lessons and testbed traps]] · [[Context thesis — index]]
Sources: transcript [[Meeting transcript 9 Oct 2026 - scheduler review|text]] / [[Meeting transcript 9 Oct 2026 - scheduler review.pdf|PDF]]; the report presented [[Queueing report 7 Oct 2026 - fixed configuration and PCF step|text]] / [[Queueing report 7 Oct 2026 - fixed configuration and PCF step.pdf|PDF]].
(The exact meeting date is not in the transcript; it is the weekly meeting after the 7 Oct report.)

## 1. What the professor (Noura) said — the decisions

| topic | decision / remark | time |
|---|---|---|
| Pipeline diagram | "Scheduling" is one stage containing the **outer rule (pick the class) then the inner rule (pick the queue in that class)**; our diagram had the inner rule first. Rework it. | 2:58–4:34 |
| Default configuration | There must be one **end-to-end default** (one queue per class) that every experiment changes one thing from. It was missing from the report. Put it in. | 14:47–16:06 |
| Order inside a queue | Deadline reordering inside one queue is pointless when all packets share one delay budget: **remove it**, unless packets *within a flow* have different budgets or priorities (in-band control packets, e.g. RTCP vs RTP). **Action: check whether gaming protocols use in-band or out-of-band control, and whether 3GPP / IPv6 allow per-packet priority.** | 6:22–9:41, 17:26–20:40 |
| The story for the paper | Not "more load ⇒ adapt" (trivial) but **"the traffic shape changed ⇒ a different configuration is efficient"**: same total load, different mix (gaming-heavy / voice-heavy / best-effort-heavy) ⇒ different best configuration. Degradation is not only congestion. Also count the **cost of a complex pipeline** (processing time, energy): if one queue does the job, why four? | 26:20–33:45 |
| RL over the pipeline | Run an **RL agent that sets every stage** (token bucket, dispatch, queues, inner, outer) for one fixed traffic model (fixed intensity and mix) and see whether it reaches the same configuration as our sweeps. Then train offline, run long with a changing mix, and watch it adapt. | 34:27–37:53 |
| Theory | Add **theoretical delay bounds** (input rate, queue size, drain rate ⇒ upper bound on queueing delay per scheduler) so the result is not purely experimental. | 37:54–40:46 |
| PCF vs data plane | The **PCF cannot change the pipeline configuration**; it changes GBR, MBR, ARP … which *propagate* into the pipeline (e.g. WFQ weights from GBR). Adapting the pipeline itself is an **intelligent data plane** — a second agent, which can be **compared** with the intelligent PCF ("an excellent contribution"). Focus stays on the intelligent PCF. | 41:08–43:00 |
| Next meeting | **List what the PCF can change (GBR, ARP, MBR, …) from the 3GPP document we work with**, and start the pipeline-adapting agent in parallel. | 43:40–45:35 |
| NOMS | Paper ready by the **start of November 2026** (deadline may be extended). | 45:40–46:30 |

Results she accepted as presented: per-flow token bucket best; no single best configuration (strict priority up to gaming 0.9 of the link, WFQ with guaranteed-rate weights above it; one setting for all = WFQ-GBR, 4 queues per class, round robin per flow, oldest head of line, FIFO).

## 2. The plan we wrote after the meeting

(Our proposal; T2–T5 and the switching bound are our own novelty angles, not from the meeting, and not yet checked against the literature. Bounds cover only traffic that passes the token bucket.)

### 1. Theoretical guarantees (headline contribution)
- **T1 — delay bound per configuration.** Model each flow's token bucket as an arrival envelope (burst σ, rate ρ) and each outer rule as a service curve. Link rate C, max packet L:
  - WFQ, class c with guaranteed share g_c: delay ≤ σ_c / g_c + L / C, valid when ρ_c ≤ g_c.
  - Strict priority, class p: delay ≤ (Σσ of p and higher + L) / (C − Σρ of higher).
- **T2 — feasibility map.** A configuration is feasible for a mix when every class's bound is within its delay budget. Derive the region each configuration provably serves and the boundary where strict priority hands over to WFQ. It should predict the 0.9 crossover; if not, the crossover comes from burstiness or buffers.
- **T3 — reduction lemma.** With FIFO queues and oldest head of line, the oldest packet of the class is always at the head of some queue, so the *service order* equals one FIFO per class; the gain from four queues then comes only from buffering and drops. Check whether total buffer grows with queue count.
  - *Already checked against our data (11 Oct):* holds. The simulator found per-packet dispatch + oldest head of line **identical** to one queue per class; per-flow assignment differs only in **where drops fall** (each flow's burst fills its own quarter-size queue). Total buffer did **not** grow with the queue count (gaming 88 packets, split 22 per queue). So the four-queue gain is a buffer-partition (drop-placement) effect, exactly as T3 predicts.
- **T4 — adaptation is necessary.** At constant total load, no single configuration is both feasible and best for best-effort across all mixes (two mixes with different winners suffice).
- **T5 — guaranteed-safe agent.** Use the feasibility map to mask the agent's actions so it only picks configurations with a proven bound.
- **Stretch — switching.** Bound the delay during a configuration change with backlog in the queues (hardest, most original).
- **Related-work check first:** network-calculus configuration for time-sensitive networking; shielded RL.

### 2. RL agent over the full pipeline
- **Phase 1, fixed traffic:** one traffic model (intensity + mix), agent sets every stage; repeat for gaming-heavy, voice-heavy, best-effort-heavy. Compare three ways: agent vs our sweeps vs the T2 map (agreement of all three = strong result).
- **Phase 2, changing traffic:** train offline, run long with a shifting mix, compare the agent with and without the T5 mask.

### 3. The paper's story: traffic shape, not just load
- **Mix-shift experiment:** same total load, changing mix, a fixed configuration degrades (empirical side of T4).
- **Cost metric:** processing time or energy per configuration; T3 is the argument for fewer queues.

### 4. PCF action list (due next meeting)
- Find the source document for what the PCF can change: GBR, ARP, MBR (the 5 Mar 2026 QoS-model deck in the vault lists the 3GPP PCC-rule parameters: [[Progress Meeting - (QoS Model, Hooks, SLA violations)|text]]).
- Map each parameter to the theory: GBR and MBR set ρ, σ and the weights g_c in T1. The PCF moves the numbers *inside* a configuration; the data-plane agent changes the configuration itself.

### Suggested order
1. Check T3 against the code (done, see above).
2. Finish the PCF list (§4) — due first.
3. Theory (T1–T4) and the Phase-1 agent in parallel, one person each.
4. Mix-shift experiment and cost metric once T4 and Phase 1 are in place.
5. T5 and Phase 2, then the switching bound if time allows before the start-of-November target.

## 3. Facts from the v3 study that the theory/RL work should use

- Guaranteed rates: voice 0.128 Mbit/s (= the core's MBR for voice; its GBR is 0.064), gaming 2.2 Mbit/s per flow (our choice so 8 × 2.2 + 4 × 0.128 = 18.1 < C = 20). Delay budgets 100 / 50 / 300 ms (3GPP TS 23.501 Table 5.7.4-1). Class buffer = one delay budget at C (voice 872, gaming 88, best-effort 528 packets), split over the class's queues.
- Token-bucket depth needed for zero loss of a *well-behaved* gaming flow at rate = GFBR: ≈ 1.86 MB (≈ 6.7 s of the rate) — the trace exceeds its mean for seconds; one-frame depth (13.9 kB) loses 3.4 % (worst flow 14.6 %). This is the σ for T1 if the bucket is per flow at GFBR.
- Strict-priority / WFQ crossover: at gaming 0.9 C strict priority left best-effort exactly at the 5 % gate (4.9 % with one queue per class); at 1.1 C it starves it (0.14 of 1.89 Mbit/s offered). T2 should reproduce this.
- "Misbehaving" was the wrong word: above the guaranteed rate a flow is legal (up to the MBR); it only loses its delay promise (TS 23.501 §5.7.3.4) and matters only when the link is full.
