---
source: "[[RL_Implementation_Report.pdf]]"
pages: 22
type: extracted-text
tags: [context-thesis]
---

# RL_Implementation_Report

Original: ![[RL_Implementation_Report.pdf]]


## Page 1

                 ​
                 ​
                 ​
                 ​
                 ​
                 ​
RL-Based PCF Policy Control in 5G
     Implementation Report
           25 Jun 2026
   Ali Elaswad & Tony Gerges

## Page 2

   1.​Goals of this report
       This report evaluates a reinforcement learning agent deployed as the Policy Control
Function (PCF) in a real Open5GS 5G core network running on a Kubernetes testbed. The
agent operates in a closed loop with the NWDAF: upon detecting congestion, it dynamically
reduces the MBR of best-effort (non-GBR) traffic to protect the QoS of latency-sensitive
GBR flows. In this work, the agent's action space is restricted to a single lever, reducing the
MBR of best-effort (non-GBR) traffic. This is our initial action space, which can serve as a
baseline to compare with when adding additional actions. The report pursues five objectives:​

           1.​ Demonstrate closed-loop RL-as-PCF on a real network. The agent runs
               against live iperf3 traffic across seven load scenarios spanning low contention
               (3 UEs, ~32 Mbps offered), targeted GBR-vs-best-effort congestion (mixed
               voice/gaming/non-GBR splits under tight link budgets), and extreme
               oversubscription (30 UEs), actively pushing MBR reductions to the UPF
               under real congestion conditions.
           2.​ Benchmark RL against baselines. Three policies are compared: static (no
               throttling), heuristic (a fixed congestion ladder), and the RL agent. Each is
               evaluated across all seven scenarios on per-flow throughput, packet loss,
               one-way delay, and a strict QoS-satisfaction score.
           3.​ Show that GBR SLA protection is achieved over best-effort traffic. The
               gaming flow (5QI-3) is the protected class. We measure whether the agent
               successfully maintains its QoS while best-effort (5QI-9) absorbs the throttling,
               and by how much.
           4.​ Ensure the bottleneck is being enforced. We verify that aggregate goodput
               stays within the n3 link rate across all scenarios.
           5.​ Draw conclusions from the results. We analyze the figures to identify when
               RL helps, when it matches the heuristic, and when neither policy can recover
               QoS. This is to establish the operating envelope within which RL-as-PCF is a
               meaningful improvement over static and heuristic-tuned control.​
               ​

## Page 3

      2.​Experimental Setup

            2.1 Network, flows, and the congestion regime
​      A complete Open5GS 5G Standalone core runs on Kubernetes with a UERANSIM
gNB and UEs generating real downlink traffic. Three QoS flows are used, each mapped to a
standard 5QI:

    Flow            5QI      Type         Guaranteed Rate        Delay Budget

    Voice           1        GBR          64 kbps                150 ms

    Gaming          3        GBR          10 Mbps                50 ms

    Best-effort     9        non-GBR      -                      -

The contended resource is a shared rate limiter on the N3 interface between the UPF and the
gNB. At this bottleneck, flows compete for the same buffer, and a best-effort flood can crowd
the gaming flow below its 10 Mbps guarantee. Best-effort traffic is provisioned with a high
MBR so it can legitimately burst and fill the link when capacity is free.

            2.2 The closed control loop
The PCF operates as a closed-loop controller driven by the UPF data plane. On each
control cycle:

      1.​ The UPF exposes per-flow telemetry for every QoS flow it serves: per-flow
          throughput and packet loss for the voice, gaming, and best-effort flows, read directly
          from its data-plane counters. The NWDAF collects these reports and signals when the
          slice has entered congestion.
      2.​ On congestion, the PCF (the agent) is invoked. It observes the per-flow UPF state: the
          throughput and loss of each flow together with the best-effort flow's current MBR,
          and outputs a single decision: a reduction factor applied to the best-effort MBR.
      3.​ The SMF installs the new MBR as a per-flow shaper at the UPF, immediately
          reshaping live traffic.
      4.​ The reshaped traffic changes the UPF's per-flow counters, which feed back into the
          agent's observation on the next cycle, closing the loop.

GBR flows are never throttled. The agent acts only on the best-effort (5QI-9) MBR.​
Future work can expand this action space to include scheduling priority and per-flow controls
across all traffic classes. We could also look into dynamic QFI reassignment for non-GBR
flows.

## Page 4

       2.3 Policies Compared
       Three policies are evaluated:
          1.​ Static: no throttling. Best-effort traffic floods freely. This is the do-nothing
              reference baseline.
          2.​ Heuristic: a fixed congestion ladder that steps the best-effort MBR down in
              pre-set increments as congestion rises.
          3.​ RL: a PPO agent trained with a max-min fairness reward, maximizing the
              satisfaction of the worst-served flow. Training directly on the live network is
              impractical at the required scale, so the agent is trained in a fast simulator
              calibrated to real testbed measurements, then deployed on the live network for
              evaluation. All results reported in this document are measured on the real
              testbed.

       2.4 Load Scenarios
Seven load scenarios are evaluated, spanning the full operating envelope from low contention
to extreme oversubscription. In each scenario, all three traffic classes are active and the N3
link is deliberately set below the total offered load to create congestion.

 Scenario      Total     Voice      Gaming       Non-GBR         Total      N3 Link       Regime
               UEs        UEs        UEs           UEs          Offered      Cap
     S1          3          1           1             1        ~32 Mbps     14 Mbps         Low
                                                                                         contention
     S2          5          2           2             1        ~44 Mbps     26 Mbps     GBR-heavy,
                                                                                         moderate
     S3          5          1           2             2        ~64 Mbps     18 Mbps     GBR-vs-bes
                                                                                           t-effort
                                                                                         contention
     S4          6          1           2             3        ~84 Mbps     20 Mbps      Non-GBR
                                                                                           flood
     S5          7          1           3             3        ~96 Mbps     22 Mbps     Heavy GBR
                                                                                        + non-GBR
     S6          6          1           1             4        ~92 Mbps     13 Mbps         Heavy
                                                                                          non-GBR
                                                                                         flood, tight
                                                                                             link
     S7         30         10           10           10        ~51 Mbps     20 Mbps       Extreme
                                                                                         oversubscri
                                                                                            ption

## Page 5

       2.5 Metrics

Per-flow:

   ●​ GBR (gaming) throughput and packet loss
   ●​ Non-GBR throughput and packet loss
   ●​ Convex protection score: a strict scoring function that scores 1 when the GBR
      guarantee is met and penalizes violations exponentially. For a flow with target
      throughput T* and measured throughput T, let x = T*/T (so x > 1 means the SLA is
      violated):

​
​
​
​
The parameter k controls how fast the penalty grows with violation severity. The score drops
sharply below zero as soon as the target is missed, making it sensitive to even partial delivery
failures. The score is flat at 1.0 when the SLA is met and decays exponentially once violated.​
​
​
​
​
​
​
​
​
​

                                               ​
                     Fig 1: Plot of the exponential scoring function s(x).

Aggregate:

   ●​ Total RAN throughput and link utilization
   ●​ Drop attribution across the three physical sinks: UPF per-flow MBR shaper (QER),
      shared N3 tc bottleneck, and air/RAN​

## Page 6

       2.6 RL Agent Design

The RL agent is a PPO agent. The observation, action, and reward are defined as follows.

   ●​ Observation space: per-flow UPF telemetry, throughput and packet loss for each of
      the three flow classes, together with the current best-effort MBR.
   ●​ Action space: a single reduction factor in [0, 1] applied to the best-effort MBR. A
      factor of 1.0 means no throttling; lower values progressively reduce the non-GBR
      MBR ceiling enforced at the UPF QER.
   ●​ Reward: the minimum satisfaction margin across all flows and all QoS dimensions:

       where f indexes the flow class, and each margin is the ratio of measured to target,
       capped at 1:

        where Tf is the measured throughput, T*f ​is the throughput QoS target, and so on. A
margin of 1.0 means the flow fully meets its target on that dimension; values below 1.0
indicate a shortfall. The reward is 1.0 only when every flow meets every QoS target, and is
pulled down by the worst violation across all flows and dimensions.

## Page 7

        3.​Results
          Note: All per-flow throughput, loss, and delay figures reported in this document are per-UE
          averages within that flow class, not aggregates summed across UEs of the same class.

          3.1 Scenario 1

Total     Voic    Gamin        Non-GB        Voice       Gamin      Non-GB          Total        N3
UEs        e      g UEs         R UEs       Offered        g           R           Offered      Link
          UEs                                            Offere     Offered                     Cap
                                                           d
 3         1          1            1        1x0.12=      1x12 =     1x20 = 20     ~32 Mbps      14
                                              0.12         12         Mbps                      Mbp
                                             Mbps         Mbps                                   s

  Throughput:

                                                    ​
                          Fig 2: Plot of the throughput values in scenario 1.

  As can be seen in Figure 2, RL outperforms both baselines in protecting GBR SLA: it
  recovers 94% of the gaming guarantee (9.4 of 10 Mbps) and fully satisfies the voice SLA,
  while static and heuristic leave gaming far below target. This protection is achieved by
  aggressively throttling best-effort traffic, which carries no SLA requirement and therefore
  absorbs the cost of clearing the link for the guaranteed flows.

  ​
  ​
  ​
  ​
  ​
  ​

## Page 8

Delay:

                                                ​
                         Fig 3: Plot of the delay values in scenario 1.

Delay tells the same story from the latency side. RL keeps the gaming flow at 24 ms,
comfortably inside its 50 ms budget, while carrying nine times the traffic of either baseline.
Static looks fast at 6 ms only because almost nothing is getting through, and the heuristic
bloats to 73 ms, past the budget, as its half-throttled queue fills. Voice tracks gaming under
each policy (24 ms for RL), and best-effort takes the residual queuing delay, which is
acceptable as it carries no latency guarantee.

Loss:

                                                ​
                      Fig 4: Plot of the packet loss values in scenario 1.

The loss figures show where the throughput goes. RL loses only 11% of the gaming packets,
against 82% under static and 72% under the heuristic, the protected flow is actually being
delivered, not merely admitted. The cost is pushed onto best-effort, whose loss rises to 94%
as the agent drops its excess at the per-flow shaper; this is by design, since best-effort has no
delivery guarantee and exists to be squeezed when the guaranteed flows need the capacity.

## Page 9

SLA Scoring Function:

                                               ​
                          Fig 5: SLA scoring function for scenario 1.

Collapsing throughput into the convex SLA score makes the gap stark: RL scores -0.01,
essentially meeting the guarantee, while static and the heuristic sit deep in violation at -0.93
and -0.69. Because the score is +1 only when the GBR is fully served and decays sharply
once it is missed, RL's near-zero value confirms it recovers almost the entire guarantee in this
low-contention regime, where neither baseline comes close.

## Page 10

         3.2 Scenario 2
  Total       Voic    Gamin      Non-GB        Voice      Gamin       Non-GB        Total          N3
  UEs          e      g UEs       R UEs       Offered       g            R         Offered        Link
              UEs                                         Offere      Offered                     Cap
                                                            d
    5          2          2           1       2x0.12=      2x12 =    1x20 = 20     ~44 Mbps       26
                                                0.24         24        Mbps                       Mbp
                                               Mbps         Mbps                                   s

Throughput:

                                                ​
                      Fig 6: Plot of the throughput values in scenario 2.

Scenario 2 introduces a second gaming flow, so 20 Mbps of guaranteed demand now
competes for a 26 Mbps link. RL lifts each gaming flow to 5.4 Mbps (54% of the 10 Mbps
guarantee, and the best of the three) versus 3.0 Mbps under static and just 0.3 Mbps under
the heuristic. The heuristic is instructive here: its fixed ladder under-throttles best-effort,
leaving it at 17.7 Mbps, which starves the gaming flows worse than doing nothing at all. RL
instead drives best-effort down to 0.2 Mbps and keeps voice above its 64 kbps target. With
two GBR flows sharing the link the full guarantee is out of reach, but RL protects them far
more effectively than either baseline.

Delay:

                                                ​
                         Fig 7: Plot of the delay values in scenario 2.

RL also delivers the lowest latency in this scenario: gaming sits at just 4 ms, deep inside the
50 ms budget, while the heuristic balloons to 74 ms as its under-throttled queue saturates.

## Page 11

Static stays low at 6 ms but, as the throughput plot shows, only by leaving most gaming
traffic undelivered. Voice tracks gaming at 5 ms under RL, and best-effort absorbs the
residual delay.

Loss:

                                                ​
                      Fig 8: Plot of the packet loss values in scenario 2.

Gaming loss falls to 38% under RL, against 65% for static and 86% for the heuristic,
consistent with RL delivering the most gaming throughput. The heuristic's high loss follows
directly from its under-throttling: best-effort keeps flooding the link, so the gaming packets
are the ones dropped. RL pushes that loss onto best-effort instead (89%), which is the
intended trade.

SLA Scoring Function:

                                              ​
                         Fig 9: SLA scoring function for scenario 2.

On the convex score RL leads at -0.10, ahead of static (-0.24) and well clear of the heuristic
(-0.98). No policy reaches +1, because the two gaming flows cannot both be fully served on
this link, but RL's score is closest to the boundary, it comes nearest to honouring both
guarantees at once.

## Page 12

         3.3 Scenario 3
  Total       Voic    Gamin      Non-GB        Voice      Gamin      Non-GB         Total          N3
  UEs          e      g UEs       R UEs       Offered       g           R          Offered        Link
              UEs                                         Offere     Offered                      Cap
                                                            d
    5          1          2          2        1x0.12=     2x12 =     2x20 = 40    ~64 Mbps        18
                                                0.12        24         Mbps                       Mbp
                                               Mbps        Mbps                                    s

Throughput:

                                               ​
                     Fig 10: Plot of the throughput values in scenario 3.

Scenario 3 is the first infeasible case: two gaming flows demand 20 Mbps of guaranteed rate
from an 18 Mbps link, so no policy can serve the full GBR. Within that hard limit RL still
delivers 3.0 Mbps per gaming flow ( about ten times the static (0.3 Mbps) and heuristic (0.4
Mbps) results) by throttling the two best-effort floods to 0.2 Mbps, and it keeps voice at 0.07
Mbps above its 64 kbps floor. The point is not that RL meets the guarantee here (it cannot)
but that it extracts far more of it from an over-committed link than either baseline.

Note that aggregate goodput is consistently slightly below the configured N3 link rate, this is
expected, since goodput measures only delivered application-layer bytes and excludes
protocol and scheduling overhead.

Delay:

                                                ​
                        Fig 11: Plot of the delay values in scenario 3.

## Page 13

Despite carrying far more guaranteed traffic, RL holds gaming delay to 25 ms, inside the 50
ms budget, while the heuristic runs at 69 ms, beyond it. Static's 15 ms is again a by-product
of near-zero delivery rather than good scheduling. Voice mirrors gaming at 26 ms under RL,
and best-effort takes the queuing penalty.

Loss:

                                                ​
                      Fig 12: Plot of the packet loss values in scenario 3.

Gaming loss under RL is 52%, high in absolute terms, but far below the 86% suffered under
both baselines, and the difference is exactly the throughput RL recovers. Because the link
genuinely cannot carry all the guaranteed demand, some gaming loss is unavoidable; RL
minimises it by clearing best-effort (whose loss rises to 91%) rather than letting it compete.

SLA Scoring Function:

                                              ​
                         Fig 13: SLA scoring function for scenario 3.

The convex score places RL at -0.25, far above static (-0.98) and the heuristic (-0.95), both
near total violation. RL cannot reach +1 on an infeasible link, but its score shows it delivers a
substantial fraction of the guarantee where the baselines deliver essentially none.

## Page 14

         3.4 Scenario 4
  Total       Voic    Gamin      Non-GB        Voice      Gamin      Non-GB         Total       N3
  UEs          e      g UEs       R UEs       Offered       g           R          Offered     Link
              UEs                                         Offere     Offered                   Cap
                                                            d
    6          1          2          3        1x0.12=     2x12 =     3x20 = 60    ~84 Mbps     20
                                                0.12        24         Mbps                    Mbp
                                               Mbps        Mbps                                 s

Throughput:

                                               ​
                     Fig 14: Plot of the throughput values in scenario 4.

Scenario 4 keeps the two gaming flows but adds a third best-effort flood (84 Mbps offered
into 20 Mbps), and the guaranteed demand again equals the link, leaving no headroom for the
full GBR. RL still delivers 2.3 Mbps per gaming flow against 0.2–0.4 Mbps for the baselines,
throttling the three best-effort flows to a combined 0.5 Mbps. Voice is now squeezed for
every policy as the contention grows. As in Scenario 3, RL extracts the most guaranteed
throughput available, but the link cannot supply the full guarantee.

Delay:

                                                ​
                        Fig 15: Plot of the delay values in scenario 4.

RL keeps gaming at 27 ms, within budget, while the heuristic sits at 61 ms, past it. Static's 2
ms again reflects an almost-empty pipe rather than protection. Best-effort, throttled hard, sees
very low delay because little of it is admitted.

## Page 15

Loss:

                                               ​
                     Fig 16: Plot of the packet loss values in scenario 4.

Gaming loss is 57% under RL versus 86% for both baselines. The heavier best-effort flood
makes the link more contended than in Scenario 3, so absolute loss rises for everyone, but RL
still loses far fewer guaranteed packets by shifting the drops onto best-effort (89%).

SLA Scoring Function:

                                             ​
                        Fig 17: SLA scoring function for scenario 4.

RL scores -0.33 on the convex metric, comfortably above static (-0.99) and the heuristic
(-0.96). The score is more negative than in the lighter scenarios because the link is more
heavily over-committed, but RL remains the only policy that registers meaningful protection.

## Page 16

         3.5 Scenario 5
  Total       Voic    Gamin      Non-GB        Voice      Gamin       Non-GB        Total          N3
  UEs          e      g UEs       R UEs       Offered       g            R         Offered        Link
              UEs                                         Offere      Offered                     Cap
                                                            d
    7          1          3           3       1x0.12=      3x12 =    3x20 = 60     ~96 Mbps       22
                                                0.12         36        Mbps                       Mbp
                                               Mbps         Mbps                                   s

Throughput:

                                                ​
                      Fig 18: Plot of the throughput values in scenario 5.

Scenario 5 is the most over-committed of the GBR-heavy cases: three gaming flows demand
30 Mbps from a 22 Mbps link, 136% of capacity. Full protection is impossible, and it shows:
RL delivers 0.9 Mbps per gaming flow, the baselines only 0.2 Mbps. RL is still roughly five
times better, throttling best-effort to 0.9 Mbps to get there, but with guaranteed demand so far
above the link even the learned policy can recover only a small fraction of the GBR.

Delay:

                                                ​
                        Fig 19: Plot of the delay values in scenario 5.

RL holds gaming delay to 35 ms, the lowest of the three and within the 50 ms budget, while
the heuristic reaches 70 ms. Static is also elevated here (41 ms) because the link is saturated
regardless of policy. That RL keeps both the highest throughput and the lowest delay under
such extreme GBR contention is notable.

## Page 17

Loss:

                                               ​
                     Fig 20: Plot of the packet loss values in scenario 5.

Gaming loss is 75% under RL against 91% for both baselines. With demand far above
capacity these are all high, but RL's lower figure is the same throughput advantage seen in the
previous plot; best-effort absorbs the difference at 83% loss.

SLA Scoring Function:

                                              ​
                         Fig 21: SLA scoring function for scenario 5.

Here the convex score begins to saturate: static and the heuristic both bottom out at the -1.00
floor, while RL is still distinguishable at -0.71. The score cannot reward an unservable
guarantee, but the gap shows RL alone delivers enough gaming throughput to register above
the floor.

## Page 18

         3.6 Scenario 6
  Total       Voic   Gamin      Non-GB        Voice     Gamin       Non-GB      Total           N3
  UEs          e     g UEs       R UEs       Offered      g            R       Offered         Link
              UEs                                       Offere      Offered                    Cap
                                                          d
    6          1          1         4        1x0.12=     1x12 =    4x20 = 80   ~92 Mbps        13
                                               0.12        12        Mbps                      Mbp
                                              Mbps        Mbps                                  s

Throughput:

                                               ​
                     Fig 22: Plot of the throughput values in scenario 6.

Scenario 6 pairs a single gaming flow with the heaviest best-effort flood in the study, four
flows offering 80 Mbps into the tightest 13 Mbps link. The guarantee is nominally feasible
(10 Mbps < 13 Mbps), but the sheer volume of best-effort makes it hard to clear: RL recovers
3.3 Mbps of gaming, roughly six times the baselines' 0.5–0.6 Mbps, by throttling the four
flows to a combined 0.12 Mbps. This is the case where RL's single lever is most strained,
even fully throttling best-effort leaves gaming short of its guarantee, which motivates the
richer actions discussed in Section 4, yet it still protects the flow far better than either
baseline. Voice is squeezed for every policy at this contention.

Delay:

                                               ​
                       Fig 23: Plot of the delay values in scenario 6.

Gaming delay under RL is 28 ms, within the 50 ms budget. The heuristic's delay is lower at 5
ms, but only because it barely delivers the gaming flow (0.5 Mbps), so its queue stays short

## Page 19

by default. Static, which also fails to protect gaming, sits at 34 ms. RL is the only policy
combining a within-budget delay with substantial delivered throughput.

Loss:

                                                ​
                      Fig 24: Plot of the packet loss values in scenario 6.

Gaming loss falls to 47% under RL versus roughly 80% for both baselines, again tracking the
throughput recovery. Best-effort loss is the highest in the study (94%), reflecting how
aggressively RL must throttle four simultaneous floods to free room for the single guaranteed
flow.

SLA Scoring Function:

                                              ​
                         Fig 25: SLA scoring function for scenario 6.

RL scores -0.21 on the convex metric, far above static (-0.87) and the heuristic (-0.88).
Because the guarantee is feasible in principle, RL's score is closer to the boundary than in the
infeasible scenarios, but the extreme best-effort pressure keeps it from reaching +1 with a
throttle-only action.

## Page 20

         3.7 Scenario 7
  Total       Voic   Gamin       Non-GB       Voice      Gamin      Non-GB         Total          N3
  UEs          e     g UEs        R UEs      Offered       g           R          Offered        Link
              UEs                                        Offere     Offered                      Cap
                                                           d
    30         10       10          10        10x0.12     10x2 =    10x3 = 30    ~51 Mbps         20
                                               = 1.20       20        Mbps                        Mbp
                                               Mbps        Mbps                                    s

Throughput:

                                               ​
                     Fig 26: Plot of the throughput values in scenario 7.

Scenario 7 stresses the system with thirty flows, ten of each class, sharing the 20 Mbps link.
At this fan-out every policy collapses: RL delivers 0.14 Mbps per gaming flow and the
baselines 0.06 Mbps, so RL is still more than twice as good, but all are around 1% of the
guarantee. With aggregate demand several times the link capacity, throttling best-effort
cannot create enough room, the problem here is one of admission, not shaping, which is why
this scenario chiefly motivates the future extensions in Section 4.

Delay:

                                                ​
                        Fig 27: Plot of the delay values in scenario 7.

Even here RL makes a visible difference to latency: gaming delay is 47 ms under RL versus
73 ms under both baselines, a consequence of RL clearing some of the best-effort backlog
that otherwise bloats the shared queue. It is the one dimension on which RL still clearly helps
at this extreme load, though with throughput so low the practical benefit is limited.

## Page 21

Loss:

                                               ​
                     Fig 28: Plot of the packet loss values in scenario 7.

Gaming loss is 74% under RL against 84% for the baselines. The improvement is real but
modest, with thirty flows contending for the link, the great majority of every flow's packets
are dropped regardless of policy.

SLA Scoring Function:

                                              ​
                         Fig 29: SLA scoring function for scenario 7.

The convex SLA score, which is +1 when the guarantee is met and decays to a floor of -1 as
the shortfall grows, saturates completely in this scenario: gaming throughput is so far below
the 10 Mbps guarantee for every policy that all three score -1.00, and the metric can no
longer tell them apart. The underlying throughput still favours RL (0.14 Mbps versus 0.06
Mbps), but the honest conclusion is that at this level of oversubscription, no policy can
protect the GBR by shaping alone. So maybe future RL actions can solve this problem.

## Page 22

   4.​Discussion & Future Extensions
The reinforcement-learning PCF protects the guaranteed flows far better than both a
do-nothing static policy and a fixed heuristic, recovering most of the gaming guarantee
wherever the link can physically serve it (Scenario 1) and degrading gracefully where it
cannot (Scenarios 3–5 and 7). Two limits recur. First, where guaranteed demand exceeds the
link the guarantee is simply unservable and the convex score saturates for every policy.
Second, even where it is feasible, a single uniform throttle cannot always clear enough room
when many best-effort flows compete (Scenario 6). Both point in the same direction: give the
agent more to work with. Several extensions follow naturally.

Expanding the action space. The agent currently emits one scalar, a single reduction applied
uniformly to all best-effort traffic. A richer action space would let it set per-flow and per-slice
MBRs independently, tune scheduler priorities and weights, adjust the GBR allocation itself,
and combine several of these at once, turning a single lever into a full resource-allocation
policy. This is the most direct way to address the cases where one uniform throttle was not
enough.

Admission and congestion control under extreme load. In Scenario 7 the link is
oversubscribed several times over, so shaping best-effort cannot create room and every policy
collapses. Allowing the agent to admit, defer, or temporarily block flows would let it protect
a subset of guarantees rather than failing them all.

Fairness across multiple guaranteed flows. Where several gaming flows compete
(Scenarios 2–5) the agent protects them in aggregate but cannot fully serve each. A
max-min-fair objective, combined with the per-flow actions above, would let it balance the
guarantees rather than optimise their sum.
