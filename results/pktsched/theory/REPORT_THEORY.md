# Theory for the N3 scheduling pipeline: delay bounds (T1), feasibility map (T2), reduction lemma (T3), adaptation is necessary (T4), safety shield (T5)

Built 13 October 2026 18:54. Workstream B of the plan of 9 October 2026. Every number comes from the v3 simulator (`scripts/rl/pktsched`) on the v3 traffic patterns, seeds 1–10; the scripts are `scripts/rl/ps_theory/t1.py`, `t1_sweep.py`, `t1_check.py`, `t2.py`, `t4.py`, `t5.py`, `t5_sample.py`.

## Answer

- **T1.** With each class's traffic bounded by a burst σ and a rate ρ, the queueing delay of a guaranteed class is bounded by (σ of the class + bursts of the classes served before it + one packet) / (link rate − rates of the classes served before it) under strict priority, and by σ / (its share of the link) + a small fixed latency under WFQ. Checked against 120 simulator runs with per-flow token buckets of four depths and against the unpoliced runs: the bound held in every run. It is loose by a factor of three to five with a one-frame bucket, as worst-case bounds are.
- **T2.** Without policing, the gaming class has a finite bound only while it offers less than the sum of its guaranteed rates (8 × 2.2 = 17.6 Mbit/s, 0.88 of the link); the bound stays inside the 50 ms budget up to about 0.7 of the link under strict priority and 0.6 under WFQ-GBR, and explodes above 0.88. With a per-flow bucket of one frame the bound is 47 ms under strict priority at every load (feasible) and 52 ms under WFQ-GBR (not quite), at the price of the loss the bucket causes (2.9 % at 0.7, 14 % at 0.9). Deeper buckets give bounds far above the budget; there the class buffer (one delay budget at the link rate) is what caps the delay, and misses turn into loss.
- **T3.** With first-in-first-out queues and oldest-head-of-line as the inner rule, the service order equals one queue per class; the v3 simulator found per-packet dispatch with oldest head of line indistinguishable from one queue per class at every grid point (equivalence classes of the v3 study). Per-flow queues change only where drops fall.
- **T4.** No configuration is best at all 8 traffic models; 9 pairs of models have disjoint best sets (witness table below), and the price of keeping one configuration everywhere is in the matrix.
- **T5.** A shield derived from T1 that guarantees both gate conditions. On every exhaustive run and on 960 sampled phase-2 runs, no shield-safe configuration failed the gate. Its price is the EDF niche at gaming 0.9 and 1.1 (+3.10 and +1.64 pp); elsewhere about zero.

## T1: the bounds

Model. The link has rate C and largest packet L (1 514 bytes). The traffic of class c over any interval of length t is at most σ_c + ρ_c t (an arrival envelope: σ_c is the burst, ρ_c the rate). For a flow behind a two-colour token bucket of rate r and depth D, the green traffic has envelope D + r t exactly; a class of n such flows has σ_c = n D, ρ_c = n r. Without a bucket we measure the trace's own envelope at ρ_c = Σ guaranteed rates: σ_c(ρ) = max over intervals of (bytes sent − ρ × length). Delay is from arrival to the start of transmission, as the simulator measures it.

Strict priority (classes served in fixed order, non-preemptive). Class p sees a rate-latency service curve with rate C − Σ_H ρ_h and latency (Σ_H σ_h + L) / (C − Σ_H ρ_h), H the classes before it. Hence
> **D_p ≤ (σ_p + Σ_H σ_h + L) / (C − Σ_H ρ_h)**, valid when ρ_p + Σ_H ρ_h < C.

Weighted fair queueing (start-time fair queueing, Goyal, Vin and Cheng 1996, a latency-rate server, Stiliadis and Varma 1998). Class c with share w_c is guaranteed rate R_c = w_c C with latency L / R_c + (N − 1) L / C, N the number of classes. Hence
> **D_c ≤ σ_c / R_c + L / R_c + (N − 1) L / C**, valid when ρ_c ≤ R_c.

Buffer. A class buffer of B_c bytes adds the cap D_c ≤ B_c / (rate of the service curve) for the packets it keeps; packets beyond the buffer are lost, not delayed. In v3 the class buffer is one delay budget at the link rate, which is why the measured maxima below sit just under 50 ms whenever the bound is far above it.

Both bounds follow from the rate-latency theorem of network calculus (Cruz 1991; Le Boudec and Thiran 2001, Theorem 1.4.2): delay ≤ horizontal distance between the arrival curve σ + ρ t and the service curve R [t − T]⁺, which is σ / R + T when ρ ≤ R.

### Check 1: controlled bursts (per-flow token bucket at the guaranteed rate, 1 queue per class, arrival order, drop when full)

| gaming load | bucket depth per flow | outer rule | T1 bound, ms | largest measured delay, ms (10 seeds) | bound held, seeds | gaming lost %, mean | gaming late %, mean |
|---|---|---|---|---|---|---|---|
| 0.70 | one frame | strict priority | 46.6 | 8.9 | 10 of 10 | 2.88 | 0.00 |
| 0.70 | one frame | WFQ, weights from guaranteed rates | 52.3 | 10.0 | 10 of 10 | 2.88 | 0.00 |
| 0.70 | 4 frames | strict priority | 183.2 | 8.6 | 10 of 10 | 2.44 | 0.00 |
| 0.70 | 4 frames | WFQ, weights from guaranteed rates | 203.5 | 11.7 | 10 of 10 | 2.44 | 0.00 |
| 0.70 | 0.1 s of GFBR | strict priority | 91.4 | 8.5 | 10 of 10 | 2.70 | 0.00 |
| 0.70 | 0.1 s of GFBR | WFQ, weights from guaranteed rates | 101.9 | 12.2 | 10 of 10 | 2.70 | 0.00 |
| 0.70 | zero-loss (v3) | strict priority | 6095.1 | 9.1 | 10 of 10 | 0.00 | 0.00 |
| 0.70 | zero-loss (v3) | WFQ, weights from guaranteed rates | 6749.7 | 46.2 | 10 of 10 | 0.00 | 0.00 |
| 0.80 | one frame | strict priority | 46.6 | 8.9 | 10 of 10 | 8.18 | 0.00 |
| 0.80 | one frame | WFQ, weights from guaranteed rates | 52.3 | 14.2 | 10 of 10 | 8.18 | 0.00 |
| 0.80 | 4 frames | strict priority | 183.2 | 9.2 | 10 of 10 | 7.31 | 0.00 |
| 0.80 | 4 frames | WFQ, weights from guaranteed rates | 203.5 | 43.9 | 10 of 10 | 7.31 | 0.00 |
| 0.80 | 0.1 s of GFBR | strict priority | 91.4 | 9.0 | 10 of 10 | 7.76 | 0.00 |
| 0.80 | 0.1 s of GFBR | WFQ, weights from guaranteed rates | 101.9 | 25.5 | 10 of 10 | 7.76 | 0.00 |
| 0.80 | zero-loss (v3) | strict priority | 6095.1 | 47.2 | 10 of 10 | 0.32 | 0.00 |
| 0.80 | zero-loss (v3) | WFQ, weights from guaranteed rates | 6749.7 | 52.0 | 10 of 10 | 1.30 | 0.12 |
| 0.90 | one frame | strict priority | 46.6 | 9.6 | 10 of 10 | 14.30 | 0.00 |
| 0.90 | one frame | WFQ, weights from guaranteed rates | 52.3 | 18.9 | 10 of 10 | 14.30 | 0.00 |
| 0.90 | 4 frames | strict priority | 183.2 | 14.7 | 10 of 10 | 13.26 | 0.00 |
| 0.90 | 4 frames | WFQ, weights from guaranteed rates | 203.5 | 50.3 | 10 of 10 | 13.28 | 0.00 |
| 0.90 | 0.1 s of GFBR | strict priority | 91.4 | 11.4 | 10 of 10 | 13.83 | 0.00 |
| 0.90 | 0.1 s of GFBR | WFQ, weights from guaranteed rates | 101.9 | 37.6 | 10 of 10 | 13.83 | 0.00 |
| 0.90 | zero-loss (v3) | strict priority | 6095.1 | 47.0 | 10 of 10 | 2.26 | 0.00 |
| 0.90 | zero-loss (v3) | WFQ, weights from guaranteed rates | 6749.7 | 51.7 | 10 of 10 | 5.86 | 0.35 |

![t1](figures/t1_sweep.png)

Figure 1. Largest gaming queueing delay over 10 seeds (bars) against the T1 bound (dashes) for four bucket depths, three loads, two outer rules. The one-frame bucket is the only depth whose bound fits the 50 ms budget; deeper buckets leave the class buffer as the real cap.

### Check 2: the unpoliced runs of the exhaustive study, bound from the trace's own burst

| traffic model | outer rule | class | burst of the trace at the guaranteed rate, kB (worst seed) | burst bound, ms (worst seed) | buffer cap, ms | effective bound = min, ms | largest measured delay, ms | bound held, seeds | lost %, mean |
|---|---|---|---|---|---|---|---|---|---|
| gaming 0.7 | strict priority | voice | 1 | 0.9 | 528.1 | 0.9 | 0.6 | 10 of 10 | 0.00 |
| gaming 0.7 | strict priority | gaming | 114 | 47.8 | 54.7 | 47.8 | 9.1 | 10 of 10 | 0.00 |
| gaming 0.7 | WFQ, weights from guaranteed rates | voice | 1 | 38.3 | 20628.2 | 38.3 | 9.8 | 10 of 10 | 0.00 |
| gaming 0.7 | WFQ, weights from guaranteed rates | gaming | 114 | 53.9 | 60.6 | 53.9 | 46.2 | 10 of 10 | 0.00 |
| gaming 0.9 | strict priority | voice | 1 | 0.9 | 528.1 | 0.9 | 0.6 | 10 of 10 | 0.00 |
| gaming 0.9 | strict priority | gaming | 6064 | 2490.2 | 54.7 | 54.7 | 47.0 | 10 of 10 | 1.67 |
| gaming 0.9 | WFQ, weights from guaranteed rates | voice | 1 | 38.3 | 20628.2 | 38.3 | 9.9 | 10 of 10 | 0.00 |
| gaming 0.9 | WFQ, weights from guaranteed rates | gaming | 6064 | 2758.3 | 60.6 | 60.6 | 51.7 | 10 of 10 | 5.68 |
| gaming 1.1 | strict priority | voice | 1 | 0.9 | 528.1 | 0.9 | 0.6 | 10 of 10 | 0.00 |
| gaming 1.1 | strict priority | gaming | 19400 | 7964.7 | 54.7 | 54.7 | 48.1 | 10 of 10 | 11.22 |
| gaming 1.1 | WFQ, weights from guaranteed rates | voice | 1 | 38.3 | 20628.2 | 38.3 | 9.9 | 10 of 10 | 0.00 |
| gaming 1.1 | WFQ, weights from guaranteed rates | gaming | 19400 | 8819.9 | 60.6 | 60.6 | 52.7 | 10 of 10 | 18.05 |
| one flow at 2× | strict priority | voice | 1 | 0.9 | 528.1 | 0.9 | 0.6 | 10 of 10 | 0.00 |
| one flow at 2× | strict priority | gaming | 3531 | 1450.4 | 54.7 | 54.7 | 47.2 | 10 of 10 | 0.59 |
| one flow at 2× | WFQ, weights from guaranteed rates | voice | 1 | 38.3 | 20628.2 | 38.3 | 9.8 | 10 of 10 | 0.00 |
| one flow at 2× | WFQ, weights from guaranteed rates | gaming | 3531 | 1606.9 | 60.6 | 60.6 | 52.1 | 10 of 10 | 2.89 |
| one flow at 4× | strict priority | voice | 1 | 0.9 | 528.1 | 0.9 | 0.6 | 10 of 10 | 0.00 |
| one flow at 4× | strict priority | gaming | 18619 | 7644.2 | 54.7 | 54.7 | 47.8 | 10 of 10 | 6.30 |
| one flow at 4× | WFQ, weights from guaranteed rates | voice | 1 | 38.3 | 20628.2 | 38.3 | 9.9 | 10 of 10 | 0.00 |
| one flow at 4× | WFQ, weights from guaranteed rates | gaming | 18619 | 8465.0 | 60.6 | 60.6 | 52.6 | 10 of 10 | 7.97 |
| gaming-heavy mix | strict priority | voice | 1 | 0.9 | 528.1 | 0.9 | 0.6 | 10 of 10 | 0.00 |
| gaming-heavy mix | strict priority | gaming | 922 | 379.4 | 54.7 | 54.7 | 18.1 | 10 of 10 | 0.00 |
| gaming-heavy mix | WFQ, weights from guaranteed rates | voice | 1 | 38.3 | 20628.2 | 38.3 | 9.8 | 10 of 10 | 0.00 |
| gaming-heavy mix | WFQ, weights from guaranteed rates | gaming | 922 | 421.1 | 60.6 | 60.6 | 51.6 | 10 of 10 | 0.29 |
| best-effort-heavy mix | strict priority | voice | 1 | 0.9 | 528.1 | 0.9 | 0.6 | 10 of 10 | 0.00 |
| best-effort-heavy mix | strict priority | gaming | 18 | 8.5 | 54.7 | 8.5 | 6.8 | 10 of 10 | 0.00 |
| best-effort-heavy mix | WFQ, weights from guaranteed rates | voice | 1 | 38.3 | 20628.2 | 38.3 | 7.6 | 10 of 10 | 0.00 |
| best-effort-heavy mix | WFQ, weights from guaranteed rates | gaming | 18 | 19.3 | 121.1 | 19.3 | 15.8 | 10 of 10 | 0.00 |
| voice-heavy mix | strict priority | voice | 2 | 5.1 | 516.8 | 5.1 | 3.5 | 10 of 10 | 0.00 |
| voice-heavy mix | strict priority | gaming | 141 | 396.0 | 99.3 | 99.3 | 18.9 | 10 of 10 | 0.00 |
| voice-heavy mix | WFQ, weights from guaranteed rates | voice | 2 | 13.9 | 1009.3 | 13.9 | 7.4 | 10 of 10 | 0.00 |
| voice-heavy mix | WFQ, weights from guaranteed rates | gaming | 141 | 522.7 | 132.1 | 132.1 | 101.0 | 10 of 10 | 0.06 |

## T2: feasibility map

A configuration is feasible for a traffic model when every guaranteed class's T1 bound is within its delay budget (voice 100 ms, gaming 50 ms) and the stability condition holds. The map below uses the worst seed's burst. Best-effort has no bound (it is served from what remains).

![t2](figures/t2_map.png)

Figure 2. T1 bound on the gaming delay against the gaming load (8 equal flows, 4 calls, best-effort topping up to 1.1 of the link). Left: no policing, burst measured on the traffic itself at the guaranteed rate; the bound exists only below 0.88 of the link, where the class's rate exceeds its guarantee. Right: per-flow bucket of one frame; the bound is flat because the bucket fixes the burst, and the load only changes how much the bucket drops.

| traffic model | assumption | gaming bound under strict priority, ms | gaming bound under WFQ-GBR, ms | voice bound SP / WFQ-GBR, ms | feasible: SP / WFQ-GBR |
|---|---|---|---|---|---|
| gaming 0.50 | trace | 8.7 | 10.5 | 0.9 / 38.3 | yes / yes |
| gaming 0.50 | per-flow bucket, depth one frame | 46.6 | 52.3 | 1.1 / 42.7 | yes / no |
| gaming 0.60 | trace | 10.5 | 12.5 | 0.9 / 38.3 | yes / yes |
| gaming 0.60 | per-flow bucket, depth one frame | 46.6 | 52.3 | 1.1 / 42.7 | yes / no |
| gaming 0.7 | trace | 47.8 | 53.9 | 0.9 / 38.3 | yes / no |
| gaming 0.7 | per-flow bucket, depth one frame | 46.6 | 52.3 | 1.1 / 42.7 | yes / no |
| gaming 0.75 | trace | 379.4 | 421.1 | 0.9 / 38.3 | no / no |
| gaming 0.75 | per-flow bucket, depth one frame | 46.6 | 52.3 | 1.1 / 42.7 | yes / no |
| gaming 0.80 | trace | 1427.7 | 1581.9 | 0.9 / 38.3 | no / no |
| gaming 0.80 | per-flow bucket, depth one frame | 46.6 | 52.3 | 1.1 / 42.7 | yes / no |
| gaming 0.85 | trace | 1331.7 | 1475.5 | 0.9 / 38.3 | no / no |
| gaming 0.85 | per-flow bucket, depth one frame | 46.6 | 52.3 | 1.1 / 42.7 | yes / no |
| gaming 0.88 | trace | 2003.5 | 2219.2 | 0.9 / 38.3 | no / no |
| gaming 0.88 | per-flow bucket, depth one frame | 46.6 | 52.3 | 1.1 / 42.7 | yes / no |
| gaming 0.9 | trace | 2490.2 | 2758.3 | 0.9 / 38.3 | no / no |
| gaming 0.9 | per-flow bucket, depth one frame | 46.6 | 52.3 | 1.1 / 42.7 | yes / no |
| gaming 0.95 | trace | 4250.2 | 4707.1 | 0.9 / 38.3 | no / no |
| gaming 0.95 | per-flow bucket, depth one frame | 46.6 | 52.3 | 1.1 / 42.7 | yes / no |
| gaming 1.00 | trace | 4975.7 | 5510.3 | 0.9 / 38.3 | no / no |
| gaming 1.00 | per-flow bucket, depth one frame | 46.6 | 52.3 | 1.1 / 42.7 | yes / no |
| gaming 1.1 | trace | 7964.7 | 8819.9 | 0.9 / 38.3 | no / no |
| gaming 1.1 | per-flow bucket, depth one frame | 46.6 | 52.3 | 1.1 / 42.7 | yes / no |
| one flow at 2× | trace | 1450.4 | 1606.9 | 0.9 / 38.3 | no / no |
| one flow at 2× | per-flow bucket, depth one frame | 46.6 | 52.3 | 1.1 / 42.7 | yes / no |
| one flow at 4× | trace | 7644.2 | 8465.0 | 0.9 / 38.3 | no / no |
| one flow at 4× | per-flow bucket, depth one frame | 46.6 | 52.3 | 1.1 / 42.7 | yes / no |
| gaming-heavy mix | trace | 379.4 | 421.1 | 0.9 / 38.3 | no / no |
| gaming-heavy mix | per-flow bucket, depth one frame | 46.6 | 52.3 | 1.1 / 42.7 | yes / no |
| best-effort-heavy mix | trace | 8.5 | 19.3 | 0.9 / 38.3 | yes / yes |
| best-effort-heavy mix | per-flow bucket, depth one frame | 23.9 | 53.0 | 1.1 / 42.7 | yes / no |
| voice-heavy mix | trace | 396.0 | 522.7 | 5.1 / 13.9 | no / no |
| voice-heavy mix | per-flow bucket, depth one frame | 60.8 | 59.9 | 11.2 / 25.9 | no / no |
| balanced mix | trace | 9.8 | ∞ | 1.2 / ∞ | yes / no |
| balanced mix | per-flow bucket, depth one frame | 50.2 | ∞ | 2.0 / ∞ | no / no |

What the map says about the v3 crossover. v3 found strict priority best up to gaming 0.8 of the link and borderline at 0.9 (best-effort at the 5 % gate), WFQ-GBR above. The map says: below 0.88 strict priority gives the gaming class the whole link minus voice, and its bound is the smallest of all rules; above 0.88 no deterministic promise exists for gaming at all, so the choice of rule is no longer about keeping gaming's promise but about who loses, which is exactly the regime in which v3's ranking switched to WFQ-GBR (best-effort protected by its weight). The bound is conservative: the measured maxima at 0.7 are 9 ms under strict priority and 46 ms under WFQ-GBR against bounds of 48 and 54 ms.

## T3: reduction lemma

Claim. Within one class, with first-in-first-out order inside each queue and the inner rule 'oldest head of line', the packet served next is always the oldest packet of the class, whatever the dispatch rule, so the service order equals that of one FIFO queue per class. Proof: the oldest packet of the class is at the head of its queue (FIFO), and oldest-head-of-line picks the queue whose head is oldest, which is that packet. Consequently the per-class delay sequence is identical; what changes is the drop pattern, because each queue has its own share of the class buffer (per-flow queues drop the bursting flow's packets instead of everyone's).

Evidence. The v3 simulator's equivalence classes (`results/pktsched/v3/grid1_sim_classes.json`, 10 points × 10 seeds): one queue per class with strict priority is indistinguishable from 4 queues per class with per-packet dispatch (round robin or join-the-shortest-queue) and oldest head of line; the same holds under WFQ-GBR. Per-flow assignment differs from one queue only in where the drops fall (v3 report, stage 2), and the total class buffer did not grow with the queue count (gaming 88 packets, split 22 per queue).

## T4: adaptation is necessary

Claim. At constant total load, no single configuration is both feasible and best for best-effort across all traffic shapes. Proof by witnesses: two traffic models whose sets of best configurations (not distinguishable from the exhaustive optimum by the v3 rule, seeds 1–10) are disjoint.

Configurations best at every one of the 8 traffic models: **0**.

| traffic model | exhaustive optimum | configurations equivalent to it |
|---|---|---|
| gaming 0.7 | weighted fair queueing, weights from guaranteed rates; 1 queue per class, no dispatch rule, no inner rule; arrival order; drop when the buffer is full; no token bucket | 1241 |
| gaming 0.9 | earliest deadline first across classes (deadline = arrival + delay budget); 4 queues per class, dispatch round robin per packet, inner rule oldest head of line; arrival order; controlled delay (CoDel); no token bucket | 4 |
| gaming 1.1 | earliest deadline first across classes (deadline = arrival + delay budget); 1 queue per flow, inner rule round robin; arrival order; drop packets already past their deadline; no token bucket | 2 |
| one flow at 2× | strict priority (voice before gaming before best-effort); 1 queue per flow, inner rule round robin; arrival order; drop when the buffer is full; token bucket per flow at its guaranteed rate | 226 |
| one flow at 4× | strict priority (voice before gaming before best-effort); 1 queue per flow, inner rule oldest head of line; arrival order; drop when the buffer is full; token bucket per flow at its guaranteed rate | 1116 |
| gaming-heavy mix | strict priority (voice before gaming before best-effort); 1 queue per class, no dispatch rule, no inner rule; arrival order; drop when the buffer is full; no token bucket | 1209 |
| best-effort-heavy mix | weighted fair queueing, weights from guaranteed rates; 4 queues per class, dispatch join the shortest queue (packets) per packet, inner rule largest queue first; arrival order; drop when the buffer is full; no token bucket | 3477 |
| voice-heavy mix | strict priority (voice before gaming before best-effort); 1 queue per class, no dispatch rule, no inner rule; arrival order; drop when the buffer is full; no token bucket | 2814 |

Disjoint pairs (witnesses): gaming 0.7 vs gaming 0.9; gaming 0.7 vs gaming 1.1; gaming 0.9 vs gaming 1.1; gaming 0.9 vs one flow at 2×; gaming 0.9 vs one flow at 4×; gaming 1.1 vs one flow at 2×; gaming 1.1 vs one flow at 4×; gaming 1.1 vs gaming-heavy mix; gaming 1.1 vs voice-heavy mix.

Price of a fixed configuration: each row keeps the optimum of one traffic model and pays, at every other model, the paired difference in voice + gaming misses against that model's optimum (pp, 95 % interval); 'fails' = fails the gate there.

| fixed = optimum of ↓, evaluated at → | gaming 0.7 | gaming 0.9 | gaming 1.1 | one flow at 2× | one flow at 4× | gaming-heavy mix | best-effort-heavy mix | voice-heavy mix |
|---|---|---|---|---|---|---|---|---|
| gaming 0.7 | +0.00 ± 0.00 | +3.52 ± 0.79 | +3.19 ± 0.54 | +3.17 ± 1.77 | +8.72 ± 5.15 | +0.32 ± 0.31 | +0.00 ± 0.00 | +2.00 ± 3.66 |
| gaming 0.9 | +0.24 ± 0.23 | +0.00 ± 0.00 | fails; -3.71 ± 0.38 | +1.26 ± 0.62 | fails; +11.02 ± 1.80 | +0.30 ± 0.27 | +0.13 ± 0.30 | +0.02 ± 0.04 |
| gaming 1.1 | +3.89 ± 1.22 | +5.16 ± 0.86 | +0.00 ± 0.00 | +1.28 ± 0.47 | +0.03 ± 0.02 | +4.77 ± 1.46 | +0.00 ± 0.00 | fails; +4.09 ± 2.36 |
| one flow at 2× | +0.00 ± 0.00 | fails; -0.13 ± 0.55 | fails; +11.23 ± 1.46 | +0.00 ± 0.00 | +0.00 ± 0.00 | +0.00 ± 0.00 | +0.00 ± 0.00 | +0.00 ± 0.00 |
| one flow at 4× | +0.00 ± 0.00 | fails; -0.24 ± 0.56 | fails; -2.40 ± 1.10 | +0.00 ± 0.00 | +0.00 ± 0.00 | +0.00 ± 0.00 | +0.00 ± 0.00 | +0.00 ± 0.00 |
| gaming-heavy mix | +0.00 ± 0.00 | fails; -0.91 ± 0.30 | fails; -5.08 ± 0.28 | fails; +0.59 ± 0.49 | fails; +6.30 ± 4.23 | +0.00 ± 0.00 | +0.00 ± 0.00 | +0.00 ± 0.00 |
| best-effort-heavy mix | +0.01 ± 0.02 | +16.91 ± 2.82 | +23.06 ± 1.23 | +11.66 ± 4.04 | +27.86 ± 5.43 | +2.47 ± 2.29 | +0.00 ± 0.00 | +1.68 ± 3.04 |
| voice-heavy mix | +0.00 ± 0.00 | fails; -0.91 ± 0.30 | fails; -5.08 ± 0.28 | fails; +0.59 ± 0.49 | fails; +6.30 ± 4.23 | +0.00 ± 0.00 | +0.00 ± 0.00 | +0.00 ± 0.00 |

## T5: a safety shield for the agent, derived from T1

Claim. For traffic whose voice flows conform to their envelope (voice is constant bit rate), a configuration that passes the checks below meets both conditions of the v3 gate: voice within its 100 ms budget with no voice loss to policing, and best-effort at least 5 % of the link in every 0.5 s window in which it is backlogged.

- The outer rule is strict priority or WFQ, both latency-rate servers (T1). Earliest deadline first across classes has no latency-rate guarantee for voice, so it is excluded.
- Voice's T1 bound is at most 100 ms. Under strict priority it is (σ_v + L) / C. Under WFQ with voice share w_v it is σ_v / R_v + L / R_v + 2 L / C with R_v = w_v C, and needs ρ_v ≤ R_v.
- There is no whole-link token bucket. A shared bucket can drop voice because of other classes' bursts, and T1 covers only traffic that passes the bucket.
- Best-effort gets at least 5 %. WFQ guarantees best-effort its weight, and all three v3 mappings give at least 5 % unless the guaranteed rates exceed the link. Under strict priority the higher classes must be policed (bucket per flow or per class, rate ρ_H, depth σ_H). Over any window τ they then take at most σ_H + ρ_H τ, so best-effort keeps 5 % in every window of the gate's length (τ = 0.5 s) if and only if σ_H ≤ τ (0.95 C − ρ_H).
- **Shield.** An unsafe action is replaced by the nearest safe one: EDF becomes WFQ with guaranteed-rate weights; a whole-link bucket becomes a per-class bucket; strict priority without a per-flow or per-class bucket gets a per-class bucket. If the result is still unsafe, the shield tries WFQ with guaranteed-rate, then delay-budget, then priority-level weights. Every returned configuration is checked.

How it was checked, and two errors the checks caught:

1. **First version: unsound.** It lacked the burst condition. On the exhaustive phase-1 runs, 664 runs at gaming 0.9 and 2 640 at 1.1 failed the gate under shield-safe configurations. All of them were best-effort starved under strict priority with per-flow buckets, whose depth is 1.86 MB per gaming flow. Adding the σ_H condition fixed it.
2. **Second version: an unchecked fallback.** On phase-2 mixes whose guaranteed rates exceed the link, the fallback (WFQ with guaranteed-rate weights) gave voice less than its rate. Sampling 240 shielded runs found 8 failures. Replacing the fallback with the checked search fixed it.

Final version, on every exhaustive phase-1 run (5 280 configurations × 10 seeds per traffic model):

| traffic model | shield-safe configurations | runs under safe configurations failing the gate | unsafe configurations that fail the gate | price of safety: best safe − optimum, pp (95 %) |
|---|---|---|---|---|
| gaming 0.7 | 2640 of 5280 | 0 of 26400 | 408 of 2640 | +0.00 ± 0.00 (same as optimum) |
| gaming 0.9 | 2640 of 5280 | 0 of 26400 | 900 of 2640 | +3.10 ± 0.61 |
| gaming 1.1 | 2640 of 5280 | 0 of 26400 | 2174 of 2640 | +1.64 ± 0.12 |
| one flow at 2× | 2640 of 5280 | 0 of 26400 | 584 of 2640 | +0.02 ± 0.02 |
| one flow at 4× | 2640 of 5280 | 0 of 26400 | 450 of 2640 | +0.00 ± 0.01 (same as optimum) |
| gaming-heavy mix | 2640 of 5280 | 0 of 26400 | 370 of 2640 | +0.29 ± 0.27 (same as optimum) |
| best-effort-heavy mix | 2640 of 5280 | 0 of 26400 | 360 of 2640 | +0.00 ± 0.00 (same as optimum) |
| voice-heavy mix | 1584 of 5280 | 0 of 15840 | 2194 of 3696 | +0.15 ± 0.27 (same as optimum) |

**0 of 200640 runs under shield-safe configurations fail the gate.** Safety costs nothing measurable except at gaming 0.9 and 1.1, where the shield excludes the EDF niche: +3.10 and +1.64 pp.

On the phase-2 training mixes: 960 uniformly random configurations on random mixes and seeds. Of these, 424 were already safe (0 failed the gate), 536 were shielded (0 failed), and 0 had no safe variant. Without the shield, 97 of the same 960 configurations failed the gate, 97 of them among the 536 the shield had flagged.

## Related work (checked 11 October 2026)

- Network calculus and rate-latency servers: Cruz, 'A calculus for network delay' (IEEE Trans. IT 1991); Le Boudec and Thiran, *Network Calculus* (Springer 2001); Stiliadis and Varma, 'Latency-rate servers' (IEEE/ACM ToN 1998) — WFQ, virtual clock, SCFQ, WRR, DRR are all latency-rate servers, which is what makes the single WFQ bound above apply to our start-time fair queueing. Goyal, Vin and Cheng, 'Start-time fair queueing' (SIGCOMM 1996) gives the latency used here.
- Network calculus for configuring time-sensitive networks: 'Improved Network Calculus Delay Bounds in Time-Sensitive Networks' ([arXiv 2204.10906](https://arxiv.org/pdf/2204.10906)), and the WRR bounds under constrained cross-traffic ([arXiv 2202.08381](https://arxiv.org/pdf/2202.08381)). These configure shapers and schedulers from bounds, as T2/T5 propose, but for fixed industrial flows, not for a changing traffic shape.
- Shielded reinforcement learning: Alshiekh et al., 'Safe reinforcement learning via shielding' (AAAI 2018); Könighofer et al., 'Shields for safe reinforcement learning' ([TU Graz](https://pure.tugraz.at/ws/portalfiles/portal/93576031/Shields_for_Safe_Reinforcement_Learning.pdf)); action masking for safe RL in configurable non-stationary environments (October 2025). T5 (mask the agent with the T2 map) is a shield whose safety specification is a network-calculus feasibility set; we found no prior work with that combination (two searches, not a systematic review).

## Choices nobody asked for (flagged)

- The WFQ latency term uses the start-time-fair-queueing form L / R_c + (N − 1) L / C; a tighter per-implementation constant exists but changes the bounds by at most 2 ms here.
- The unpoliced check measures the burst on the traffic itself at the guaranteed rate; that is a description of the trace, not a guarantee — only the bucketed rows are guarantees.
- Bucket depths in the controlled check: one frame (13.9 kB), four frames, 0.1 s of the guaranteed rate, and the v3 zero-loss depth; voice buckets one packet deep (voice is constant-rate).
- The feasibility criterion is the worst seed's burst over seeds 1–10, i.e. the bound covers the traffic patterns we have, not all possible traffic.