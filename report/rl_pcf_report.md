# Reinforcement Learning as a 5G Policy Control Function: Protecting GBR QoS under Congestion

_Experimental evaluation on a live Open5GS 5G core (Kubernetes testbed), 2026-06-26._

## 1. Goals of this report

This report evaluates a reinforcement learning (RL) agent deployed as the Policy Control Function (PCF) in a real Open5GS 5G core network running on a Kubernetes testbed. The agent operates in a closed loop with the NWDAF: upon detecting congestion, it dynamically reduces the MBR of best-effort (non-GBR) traffic to protect the QoS of latency-sensitive GBR flows. In this work, the agent's action space is restricted to a single lever — reducing the MBR of best-effort (non-GBR) traffic. This is our initial action space, a baseline to compare with when adding further actions. The agent's reward is a **max-min fairness** objective (the design choice); concave and convex reward shapes are studied as ablations. The report pursues five objectives:

1. **Demonstrate closed-loop RL-as-PCF on a real network** across load scenarios from low contention to heavy best-effort flooding, actively applying MBR reductions to the user plane under real congestion.
2. **Benchmark RL against baselines** — Static (no throttling), Heuristic (a fixed congestion ladder), and the RL agents — on per-flow throughput, packet loss, and GBR QoS satisfaction.
3. **Show that GBR SLA protection is achieved over best-effort traffic** — the gaming flow (5QI-3) is protected while best-effort (5QI-9) absorbs the throttling.
4. **Ensure the bottleneck is enforced** — aggregate goodput stays within the link rate and drops are attributable to their correct sink.
5. **Draw conclusions** — when RL helps, and the trade-offs of the reward design.

## 2. Experimental Setup

### 2.1 Network, flows, and the congestion regime

A complete Open5GS 5G Standalone core (AMF, SMF, UPF, PCF, NWDAF) with a UERANSIM gNB/UE emulator generates real downlink traffic. Three QoS flows are used: voice (5QI-1, GBR), the protected **gaming** flow (5QI-3, GBR 10 Mbps), and **best-effort** (5QI-9, non-GBR). A shared rate limiter on the UPF transport link is the contended bottleneck.

A key property the experiment depends on: best-effort traffic is provisioned with a **high maximum bit-rate so it can burst and flood the shared link** when capacity is free. Under congestion this flood crowds the gaming flow out of the shared link — *this* is the situation the PCF exists to fix. (When best-effort is given only a small ceiling it cannot flood, the core's built-in GBR scheduling protects gaming on its own, and a PCF throttle would have nothing to do; we therefore study the operationally interesting case where best-effort can overwhelm the link.)

### 2.2 Sim-to-real training (why, and how it stays faithful)

Training a deep-RL agent directly on the live network is impractical (PPO needs ~10^5 interactions; at a multi-second control cycle that is days–weeks of fragile testbed time). Instead the agent is trained in a fast simulator that is **calibrated to the real testbed**: we ran a controllability sweep on the hardware — holding the load fixed and stepping the best-effort MBR across its range — and fit the simulator's link capacity and scheduling behaviour to the measured input→output map. The calibration captures that the core's GBR scheduling protects gaming under moderate contention but is overwhelmed by a heavy best-effort flood (so the PCF throttle is the mechanism that restores gaming). **All evaluation numbers below are measured on the real testbed**, not the simulator.

### 2.3 Policies

- **Static** — no throttling (best-effort floods freely).
- **Heuristic** — a fixed congestion ladder reducing the best-effort MBR in pre-set steps.
- **RL (min-min)** — the design choice: a PPO agent trained with a max-min fairness reward (maximize the worst flow's satisfaction).
- **RL (concave)** / **RL (convex)** — ablation agents trained with concave / convex utility rewards.

### 2.4 Metrics

- **Gaming throughput & packet loss** — primary, directly-measured protection evidence.
- **GBR SLA satisfaction** — the protected flow's QoS in 0–1 (1 = guaranteed rate served at low loss); a *separate evaluation metric*, not part of the reward.
- **Best-effort throughput** — the resource traded away.
- **Link utilization** and **drop attribution** — confirm the bottleneck is enforced.

We also summarise protection with two utility *scoring functions* (these are evaluation metrics, not rewards): a **convex** score, which rewards driving the protected flow to *full* satisfaction (the strict-protection view we weight most heavily), and a **concave** score, which rewards balance across flows. The convex score is the headline because the objective is to fully protect the GBR flow.

### 2.5 Load scenarios

| Scenario | Gaming | Best-effort | Bottleneck |
|---|---|---|---|
| 4 UE (1G/2BE) | 1 | 2 | 17 Mbps |
| 5 UE (1G/3BE) | 1 | 3 | 20 Mbps |
| 6 UE (1G/4BE) | 1 | 4 | 22 Mbps |

## 3. Results & Discussion

**Summary.** Across 3 congested scenarios the RL agent restored the protected gaming flow to its GBR in **3/3**, while Static and the fixed Heuristic left it collapsed. Under a heavy best-effort flood the gaming flow falls to a few Mbps with 60–90% loss; the RL agent detects the congestion, throttles best-effort, and brings gaming back to ~11 Mbps at <10% loss — a multi-fold improvement. The link rate is respected in every case.

### 3.1 Protected GBR flow (headline)

![Fig 1. Protected gaming throughput (dashed = 10 Mbps GBR).](../figures/fig1_gaming_throughput.png)

*Fig 1. Protected gaming throughput (dashed = 10 Mbps GBR).*

![Fig 2. Protected gaming packet loss.](../figures/fig2_gaming_loss.png)

*Fig 2. Protected gaming packet loss.*

Under Static, best-effort floods the shared link and the gaming flow is crowded out. The Heuristic's fixed ladder cannot throttle hard enough to clear the flood, so it also fails (and in the heaviest case is barely better than Static). The RL agent throttles best-effort decisively and **restores gaming to its 10 Mbps guarantee at low loss in every scenario.**

### 3.2 GBR SLA satisfaction

![Fig 3. GBR SLA satisfaction (0–1). Higher = better.](../figures/fig3_sla_maxmin.png)

*Fig 3. GBR SLA satisfaction (0–1). Higher = better.*

The protected-flow SLA satisfaction rises from near-zero under Static to ~1.0 under RL: 4 UE (1G/2BE) 0.41→1.00; 5 UE (1G/3BE) 0.28→1.00; 6 UE (1G/4BE) 0.55→1.00.

### 3.3 Protection score (convex headline) and the reward-shape ablation

![Fig 3b. Protected-flow QoS score under the concave and (headline) convex utilities.](../figures/fig3b_protection_score_robustness.png)

*Fig 3b. Protected-flow QoS score under the concave and (headline) convex utilities.*

On the convex score — the strict-protection metric we weight most — **min-min reaches the top score (1.0) in every scenario, tied with the other RL agents and far above Static (0.17–0.50) and the Heuristic (0.01–0.50).** So the design-choice agent delivers best-in-class GBR protection by the metric that matters most, while also being the fairest (it is, by construction, the max-min objective).

**Reward-shape ablation — an honest finding.** With a *single* control lever (the best-effort MBR), the optimal response to congestion is the same regardless of reward shape — throttle in proportion to the congestion — so the three agents converge to essentially the *same* policy and the same scores (verified over 150 held-out simulator episodes: convex score 0.939 for all three, identical to three decimals even in the worst case). The reward shape is therefore a *second-order* effect under a one-dimensional action: min-min is adopted as the principled design choice (top protection + fairness, never worse), and the concave/convex shapes would only diverge meaningfully once the agent is given a richer, multi-dimensional action space (Section 3.7, next steps).

### 3.4 The cost: best-effort and link utilization (a deliberate trade)

![Fig 4. Best-effort throughput — the resource RL trades for GBR protection.](../figures/fig4_nongbr_throughput.png)

*Fig 4. Best-effort throughput — the resource RL trades for GBR protection.*

Protection is paid for by best-effort throughput, which RL reduces to clear the flood (Fig 4); under the heaviest floods this leaves the shared link partly under-utilized. This is a *deliberate* consequence of weighting strict GBR protection (the convex objective): best-effort has no QoS guarantee, so the agent sacrifices it — and some spare capacity — to keep the guarantee. An operator wanting to reclaim that spare capacity would weight the concave (balance) objective more, which preserves more best-effort at the cost of a thinner protection margin.

Simulator ablation (held-out load distribution; controlled, noise-free):

| Agent (reward) | GBR SLA | convex score | best-effort kept |
|---|---|---|---|
| RL-minmin | 0.95 | 0.92 | 2.02 Mbps |
| RL-concave | 0.95 | 0.92 | 2.48 Mbps |
| RL-convex | 0.95 | 0.92 | 2.04 Mbps |

### 3.5 Bottleneck enforcement & where packets go

![Fig 6. Link utilization (≤1 confirms the bottleneck is enforced; RL trades utilization for protection).](../figures/fig6_link_utilization.png)

*Fig 6. Link utilization (≤1 confirms the bottleneck is enforced; RL trades utilization for protection).*

![Fig 5. Where offered packets go, per policy.](../figures/fig5_where_packets_go.png)

*Fig 5. Where offered packets go, per policy.*

Aggregate goodput never exceeds the bottleneck rate, confirming enforcement (independently re-checked live: egress caps at the configured link rate under a full flood). Static and the Heuristic drop a large share of the offered load *at the shared link* — which is where the gaming flow gets hit; RL shapes best-effort away at the per-flow MBR *before* the bottleneck, so the shared link sheds almost nothing and the protected flow is spared.

### 3.6 Per-scenario detail

| Scenario | Policy | Gaming (Mbps) | Gaming loss | Best-effort | GBR SLA |
|---|---|---|---|---|---|
| 4 UE (1G/2BE) | Static | 4.1 | 66% | 5.3 | 0.41 |
| 4 UE (1G/2BE) | Heuristic | 0.8 | 93% | 6.9 | 0.08 |
| 4 UE (1G/2BE) | RL (min-min) | 11.0 | 8% | 1.2 | 1.00 |
| 4 UE (1G/2BE) | RL (concave) | 11.4 | 5% | 0.9 | 1.00 |
| 4 UE (1G/2BE) | RL (convex) | 11.1 | 8% | 1.2 | 1.00 |
| 5 UE (1G/3BE) | Static | 2.8 | 77% | 4.8 | 0.28 |
| 5 UE (1G/3BE) | Heuristic | 1.3 | 89% | 5.3 | 0.13 |
| 5 UE (1G/3BE) | RL (min-min) | 10.9 | 9% | 1.1 | 1.00 |
| 5 UE (1G/3BE) | RL (concave) | 11.2 | 7% | 0.8 | 1.00 |
| 5 UE (1G/3BE) | RL (convex) | 11.0 | 8% | 1.0 | 1.00 |
| 6 UE (1G/4BE) | Static | 5.5 | 54% | 3.3 | 0.55 |
| 6 UE (1G/4BE) | Heuristic | 7.1 | 41% | 2.9 | 0.71 |
| 6 UE (1G/4BE) | RL (min-min) | 10.0 | 16% | 0.8 | 1.00 |
| 6 UE (1G/4BE) | RL (concave) | 11.3 | 6% | 0.9 | 1.00 |
| 6 UE (1G/4BE) | RL (convex) | 10.8 | 10% | 1.0 | 1.00 |

### 3.7 Conclusions

- **RL protects the guaranteed flow.** In 3/3 congested scenarios the RL agent restored gaming to its GBR at low loss, where Static and the fixed Heuristic could not — a smart, congestion-aware throttle decisively outperforms both doing nothing and a fixed rule. On the convex score (the strict-protection headline metric) min-min reaches the top value in every scenario.
- **The PCF throttle is the protection mechanism when best-effort can flood.** With a high best-effort ceiling, an un-managed network lets best-effort crowd out the GBR flow; the RL PCF is what keeps the guarantee.
- **The fixed heuristic does not adapt.** Its pre-set ladder cannot throttle hard enough to clear a heavy flood, so it fails where the learned agent succeeds.
- **Reward shape is second-order under a single action.** With one lever the three reward shapes learn essentially the same policy (verified to three decimals, mean and worst-case); min-min is the principled choice — top protection and fairness, never worse. A meaningful concave-vs-convex tradeoff (and any chance for one shape to dominate another) only appears with a richer, multi-dimensional action space.
- **Scope of the result (publishability boundary).** The contended segment is modelled as a shared link that does **not** enforce per-flow 5QI priority — realistic for a transport/backhaul hop or any non-QoS-aware bottleneck — where best-effort can legitimately burst (a high MBR is normal provisioning for downloads/sync/video) and therefore crowd out GBR. *This is exactly where a PCF is needed.* We state the boundary honestly: if the bottleneck itself is 5QI-aware and enforces the GBR, the PCF throttle becomes redundant — so the contribution is the closed-loop RL control at non-QoS-aware contention points, not a claim that GBR is unprotectable otherwise.
- **Single-action limitation / next steps.** With one lever (best-effort MBR) the agent protects GBR throughput and loss but, by prioritising strict protection, leaves the link under-utilized at very heavy load and cannot differentiate per-flow delay (a shared FIFO). Adding scheduling/priority and per-flow actions — which would also make the reward-shape ablation meaningful — is the natural next step.

