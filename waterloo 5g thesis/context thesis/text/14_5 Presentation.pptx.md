---
source: "[[14_5 Presentation.pptx.pdf]]"
pages: 6
type: extracted-text
tags: [context-thesis]
---

# 14_5 Presentation.pptx

Original: ![[14_5 Presentation.pptx.pdf]]


## Page 1

                     01

RL Agent Design
for 5G QoS Control

## Page 2

CLARA: A Constrained RL-Based Resource Allocation Framework for                                                                                            02
Network Slicing
Yongshuai Liu , Jiaxin Ding , Zhi-Li Zhang , Xin Liu

 Problem              Dynamic bandwidth allocation across slices on a            Constraints          Cumulative: dissatisfaction ratio ≤ threshold per
                      shared base station                                                             slice
                                                                                                      Instantaneous: latency ≤ limit (implicit, learned)
 State                Active user count per slice — (n_Video, n_VoLTE,           Algorithm            PPO + Interior-Point Policy Optimization (IPO) +
                      n_URLLC)                                                                        softmax projection layer for instantaneous
                                                                                                      bandwidth constraint
 Action               Bandwidth per slice, continuous, summing to total
                      bandwidth

 Reward               Total throughput = Σ min(b_i, t_i), where t_i is
                      demand

  Relevance
  CLARA is the closest our reward design: it separates reward (throughput) from constraints (latency, dissatisfaction) using a CMDP formulation. Our
  violation penalty V in the reward plays a similar role to its cost functions.

## Page 3

Constraint-Aware Deep RL for End-to-End Resource Orchestration in                                                                           03
Mobile Networks
Liu, Choi, Han

 Problem         End-to-end resource orchestration across RAN for      Constraints   Statistical: 90th-percentile latency ≤ SLA threshold
                 eMBB/URLLC slices                                                   Instantaneous: Σ resources ≤ capacity (constraint
                                                                                     network)
 State           Per-slice: avg traffic, queue length, served users,   Algorithm     DDPG (actor-critic)
                 resource usage, latency                                             Offline training then online fine-tuning on real
                                                                                     testbed.
 Action          4-dim per slice: UL PRB, DL PRB, transport
                 bandwidth (continuous)

 Reward          Minimize total resource usage. SLA constraints
                 enforced separately

## Page 4

                                                                                                                                              05
 Our Proposal: last week
State space                                                            Action space & reward

✓ DL / UL / RTT packet delay                                           ✓ GBR DL/UL, MBR DL/UL

✓ Congestion flag {high, low, unsigned}                                ✗ 5QI in action space — changes scheduler class mid-session

✓ 5QI, ARP priority, scheduling priority, PDB, PER                     ✗ ARP in action space, disrupts inter-slice preemption

✓ Current MBR and GBR (from QER state)                                 ✓ Weighted reward: delay + drop + throughput margins

                                                                       ✗ No hard constraint term, agent can trade SLA violations for throughput
✗ UL/DL throughput as raw bps, scale varies wildly per QFI
✗ Delay ratios (delay/PDB) — PDB is a fixed constant; dividing by it
    adds no information

## Page 5

                                                                                                                     06
Recommended design

          Raw measurements, z-score                        dlPacketDelay ulPacketDelay rtrPacketDelay
                                                           dlAveThroughput ulAveThroughput
          normalized at runtime                            dlEgressDropPackets ulEgressDropPackets
 State    (running mean/variance                           dlCongestion ulCongestion (categorical)
                                                           5QI arpPriorityLevel resourceType
                                                           packetDelayBudgetMs packetErrorRate (context scalars)
          SafeSlicing & PPO LB approach)                   mbrUplinkBps mbrDownlinkBps gbrUplinkBps gbrDownlinkBps

          Like last time: all continuous bps, clipped to   gbrDownlinkBps gbrUplinkBps
          [GBR_min, MBR_hard_cap]                          mbrDownlinkBps mbrUplinkBps

 Action

          Derivative reward + hard violation penalty       r = w₁·Δthroughput + w₂·(−Δdelay) + w₃·(−Δdrop) − λ·V
          Prevents trading SLA violations for throughput
                                                           Δ = Margin
Reward                                                     λ ≈ 5–10×
                                                           V=1 if SLA violations happen

## Page 6

                                                                                                                                                         07
Algorithm selection: why PPO

                     DQN                                          DDPG / TD3                                                   PPO
                                                                                                              Continuous action space natively (Gaussian
✗ Requires discrete action space: our GBR/MBR is   ✓ Handles continuous action space natively                 policy)
    continuous bps
                                                                                                          ✓
                                                                                                              Clipped objective prevents abrupt policy
                                                   ✗ Notoriously unstable: sensitive to                       changes
                                                       hyperparameters
                                                                                                          ✓
                                                                                                              GAE (Generalized Advantage Estimation)
                                                   ✗ SafeSlicing used DDPG but required a separate            handles delayed rewards — PFCP push +
                                                       constraint network just to keep actions feasible
                                                                                                          ✓   scheduler reaction lag
