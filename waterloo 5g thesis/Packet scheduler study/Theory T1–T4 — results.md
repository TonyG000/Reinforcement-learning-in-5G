---
tags: [packet-scheduler, theory, network-calculus, workstream-b, results]
date: 2026-10-12
---

# Theory T1–T4 — results, 11–12 Oct 2026

Related: [[Plan to NOMS — 11 Oct 2026]] · [[Meeting 9 Oct 2026 — scheduler review and the plan after it]] · [[Agent over the pipeline — phase 1 results]] · [[Packet scheduler — glossary]]
Report: `results/pktsched/theory/REPORT_THEORY.pdf` (copy: [[REPORT_THEORY.pdf]]). Code: `scripts/rl/ps_theory/` (t1, t1_sweep, t1_check, t2, t4, report_b). Data: `results/pktsched/theory/` (t1_sweep.csv, t1_check.csv, t2_map.csv, t4_witnesses.json).

## T1 — delay bounds (network calculus, rate-latency servers)
- Traffic of class c bounded by burst σ_c and rate ρ_c (a token bucket of depth D and rate r gives exactly σ = D, ρ = r per flow; without a bucket we measure the trace's own σ at ρ = Σ GFBR).
- **Strict priority**, class p behind classes H: D_p ≤ (σ_p + Σ_H σ_h + L) / (C − Σ_H ρ_h), valid when ρ_p + Σ_H ρ_h < C.
- **WFQ (start-time fair queueing)**, class c with share w_c, R_c = w_c C: D_c ≤ σ_c / R_c + L / R_c + (N − 1) L / C, valid when ρ_c ≤ R_c.
- **Buffer cap**: a class buffer of B_c bytes adds D_c ≤ B_c / (service rate); in v3 the buffer is one delay budget at C, which is why measured maxima sit just under 50 ms (gaming) when the burst bound is far above. Effective bound = min(burst bound, buffer cap).
- **Checks:** 120 controlled simulator runs (per-flow buckets of 4 depths × 3 loads × 2 rules × 10 seeds): the bound held in every run; loose by 3–5× with a one-frame bucket. Unpoliced runs of the exhaustive study (8 models × 2 rules × voice and gaming × 10 seeds): the effective bound held in every run. Delay = arrival to start of transmission, as the simulator measures.

## T2 — feasibility map
- Without policing, the gaming class has a **finite bound only below 0.88 of the link** (8 × 2.2 = 17.6 Mbit/s, the sum of its guarantees); it fits the 50 ms budget up to about **0.7 under strict priority and 0.6 under WFQ-GBR** (the trace's burst at 0.75 is already 379 ms). Above 0.88 no deterministic promise exists for gaming at all: the choice of rule is then about who loses, which is the regime where v3's ranking switched from strict priority to WFQ-GBR.
- **Per-flow bucket of one frame:** gaming bound 46.6 ms under strict priority at every load (feasible), 52.3 ms under WFQ-GBR (not quite), at the cost of the bucket's loss (2.9 % at 0.7, 8.2 % at 0.8, 14.3 % at 0.9 of the link). Deeper buckets (4 frames, 0.1 s, the v3 zero-loss depth) give bounds far above the budget; the buffer then caps the delay and misses become loss.
- Voice: bound 0.9 ms under strict priority, 38 ms under WFQ-GBR (its 2.6 % share), always within 100 ms.
- The bound is conservative: measured maxima at 0.7 are 9 ms (strict priority) and 46 ms (WFQ-GBR) against bounds of 48 and 54 ms.

## T3 — reduction lemma
FIFO queues + oldest head of line ⇒ the class's oldest packet is always served next ⇒ the service order equals one FIFO per class, whatever the dispatch rule; only the drop pattern changes (each queue owns a share of the class buffer). Evidence: the v3 simulator's equivalence classes (1 queue per class ≡ 4 queues per class with per-packet dispatch and oldest head of line, under strict priority and under WFQ-GBR); total class buffer unchanged with the queue count.

## T4 — adaptation is necessary
From the exhaustive truth (5 280 configurations × 8 traffic models × 10 seeds): **no configuration is best (equivalent to the optimum) at all 8 traffic models**; 9 pairs of models have **disjoint** best sets, e.g. gaming 0.7 vs 0.9, 0.9 vs 1.1, 0.9 vs one flow at 2×, 1.1 vs the gaming-heavy mix. The report has the price-of-fixing matrix (regret of each model's optimum at every other model).

## Related work (checked, two searches, not systematic)
Cruz 1991; Le Boudec & Thiran 2001; Stiliadis & Varma 1998 (latency-rate servers); Goyal, Vin & Cheng 1996 (SFQ); network calculus for TSN configuration (arXiv 2204.10906, 2202.08381); shielded RL (Alshiekh et al. 2018; Könighofer et al.; action masking in configurable non-stationary environments, Oct 2025). T5 = a shield whose safety set is a network-calculus feasibility set; no prior work found with that combination.

## Flagged choices
SFQ latency form L / R_c + (N − 1) L / C; the unpoliced check describes the trace, only bucketed rows are guarantees; bucket depths and the one-packet voice bucket; worst seed over seeds 1–10 as the feasibility criterion.

## Next
T5 (mask the agent with the T2 feasible set, i.e. require a per-flow bucket at the guaranteed rate whenever gaming's bound must hold), then the switching bound. The cost metric (processing per packet) is still open.
