---
source: "[[Queueing report 7 Oct 2026 - fixed configuration and PCF step.pdf]]"
pages: 5
type: report
date: 2026-10-07
tags: [context-thesis, scheduling, report, pcf]
---

# Queueing report (7 Oct 2026) — "Choosing a Fixed Queueing and Scheduling Configuration for the 5G N3 Link, and the Step to PCF Control"

Original: ![[Queueing report 7 Oct 2026 - fixed configuration and PCF step.pdf]]

*The 5-page report presented at the meeting (Ali Elaswad, Tony Gerges). It condenses the plan-v3 study (`results/pktsched/v3/REPORT_V3.pdf`). A review of it (18 issues, 6 of them errors) is in [[Packet scheduler — status and handoff]] § "Review of the 7 Oct report". Tables and figures are flattened by the text extraction; read the PDF for them.*

## Page 1

```
               Choosing a Fixed Queueing and Scheduling Configuration
                  for the 5G N3 Link, and the Step to PCF Control

                                       Ali Elaswad                 Tony Gerges

                                                   7 October 2026
We tested every stage of the packet scheduler on the link from the 5G core to the base station, one stage at a
time, to find the best fixed configuration for each traffic type. Our goal is to meet the targets of voice and gaming
first, and then to carry as much best-effort traffic as possible. The outer rule matters most: it decides which class
loses when the link is full. Strict priority gives gaming the fewest misses, but it leaves best-effort almost nothing
once gaming offers more than the link can carry. Weighted fair queueing with weights taken from the guaranteed
rates keeps best-effort at its share at every load. Four queues per class, with each flow kept in one queue, limit
the damage from a flow that sends more than its guaranteed rate. A token bucket per class does not. Changing
the order inside a queue does not help. The last section describes how the Policy Control Function (PCF) agent
will be placed on top of this configuration.

1 What was tested
Pipeline. Every downlink packet passes five stages (Figure 1). A configuration is one choice at each stage.
Table 1 lists every option we tested.
                                    Queues +
              Token bucket                                                 Inner rule           Outer rule
                                    dispatch              Order
  packet       limits what                                               which queue of         which class       N3 link
                                   which queue       inside one queue
                  enters                                                 the class sends          sends
                                  a packet joins
       Figure 1: The scheduler pipeline. Packets are first sorted into three classes: voice, gaming and best-effort.

Traffic. The link is 20 Mbit/s. Voice calls send 50 packets per second and have a guaranteed rate of 0.128 Mbit/s
and a 100 ms delay budget. Gaming flows replay a recorded cloud-gaming trace at 60 frames per second, with a
guaranteed rate of 2.2 Mbit/s and a 50 ms budget. Best-effort has no guarantee and a 300 ms budget. Each queue
holds at most one delay budget of packets; a packet that arrives at a full queue is dropped. A flow is well-behaved
if it sends at or below its guaranteed rate and misbehaving if it sends more. Table 2 lists the test points.
Method and metric. We changed one stage at a time and kept the others fixed. A miss is a packet that is lost or
arrives after its delay budget. Configurations were compared in this order: (1) voice must miss at most 1 %; (2)
fewer voice + gaming misses is better; (3) among equals, more best-effort delivered is better. A configuration
that gives best-effort less than 5 % of the link while best-effort has packets waiting counts as starving it. Two
configurations differ only if the 95 % interval of their paired difference excludes zero and the gap is at least 0.5
percentage points (pp). Every configuration ran on the same traffic patterns.
Evidence. A simulator ran all 110 combinations of queue setup and outer rule with 10 repetitions. It found
72 distinct behaviours; one member of each group went to the testbed. The testbed gave 546 valid runs with
2 repetitions per configuration. Queue setup and outer rule rest on the testbed. Token bucket, order inside
the queue, and traffic mixes rest on the simulator, with short testbed checks. Simulator and testbed miss rates
differed by 0.44 pp on average. With 2 repetitions a 95 % interval is very wide, so small testbed differences are
not proven.

2 Results by stage
2.1 Outer rule: who loses when the link is full
 • Strict priority is best while gaming fits on the link. Gaming missed 0.00 % up to 0.8 of the link and
   1.94 % at 0.9, and best-effort still got 1.61 Mbit/s at 0.9. At 1.1 gaming missed 9.89 %, but best-effort fell to
   0.14 Mbit/s: it is served only when no gaming packet waits.
 • WFQ with weights from guaranteed rates is best in overload. At 1.1 best-effort kept 1.87 Mbit/s (9.5 % of
   the link against a 9.4 % weight). The cost is gaming misses of 17.09 % against 9.89 % (+7.2 ± 4.0 pp): what
   best-effort receives, gaming loses.
 • The other rules are worse. Priority-level weights give gaming 35.3 % of the link, so gaming missed 9.26 %

                                                            1
```

## Page 2

```
                   Table 1: Every option tested, by stage. The baseline is the first option of each stage.

Stage               Option                             What it does
Outer rule          Strict priority                    Voice always first, then gaming, then best-effort.
                    WFQ, weights from guaran-          Weighted fair queueing: each class gets a fixed share of the link when
                    teed rates                         classes compete. Shares voice / gaming / best-effort: 2.6 / 88.0 / 9.4 %.
                    WFQ, weights from 3GPP             Shares 52.9 / 35.3 / 11.8 % (from levels 20, 30, 90).
                    priority levels
                    WFQ, weights from delay            Shares 30 / 60 / 10 % (from 100, 50, 300 ms).
                    budgets
                    Earliest deadline first across     The class whose next packet has the earliest deadline (arrival + delay
                    classes                            budget) sends.
Queues per class    1 queue per class                  No dispatch rule and no inner rule exist.
                    4 queues per class                 Needs a dispatch rule and an inner rule.
                    1 queue per flow                   Each flow owns a queue; needs an inner rule only.
Dispatch rule       Round robin                        Queues are used in turn.
(4 queues only)
                    Join the shortest queue, by        The arriving packet joins the queue holding the least.
                    packets or by bytes
                    Per packet or per flow             Each rule is applied to every packet, or once when a flow starts; a flow
                                                       then stays in its queue.
Inner rule          Round robin                        The class’s queues take turns.
                    Largest queue first                The queue holding the most sends.
                    Oldest head of line                The queue whose first packet has waited longest sends.
Order inside a      Arrival order                      First in, first out.
queue
                    Earliest deadline first            Sorted by send time + delay budget.
                    Virtual clock                      Each flow’s packets are spaced at its guaranteed rate; the queue is
                                                       sorted by that spacing.
Token bucket        None                               No rate limit.
                    Per class                          One bucket per class, at the sum of its flows’ guaranteed rates.
                                                       Packets above that rate are dropped.

                                   Table 2: Test points. Loads are fractions of the link rate.

Test point               Traffic
Gaming load sweep        4 voice calls (0.02); 8 gaming flows offering 0.7, 0.8, 0.9 or 1.1 in total; 6 best-effort flows that
                         raise the total to 1.1, so best-effort always waits. Each gaming flow sends 0.68, 0.80, 0.91 or 1.25
                         times its guaranteed rate. The 1.1 point is the overload reference.
Misbehaving flow         As above, but one gaming flow sends 2 times its guaranteed rate (4 times as overload reference)
                         and the other 7 send 0.8 times. Gaming results count the 7 well-behaved flows only.
Traffic mixes            Gaming-heavy (gaming 0.75), best-effort-heavy (gaming 0.20), balanced (12 calls, gaming 0.45),
                         voice-heavy (6 Mbit/s link, 24 calls 0.46, gaming 0.25), gaming only, voice only. Each at a total
                         load of 0.9 and 1.1.

   already at 0.7. Delay-budget weights give gaming 60 %, so it missed 9.49 % at 0.9. Earliest deadline first
   across classes makes voice wait behind best-effort: voice missed about 60 % at 0.7.

2.2 Queue setup, dispatch rule and inner rule
Best setup: 4 queues per class, each flow kept in one queue, inner rule oldest head of line. Under both outer rules
it has the lowest delay, it matches or beats 1 queue per class on misses at every load, and it cuts the misses of
well-behaved flows when one flow misbehaves (WFQ: 3.57 % to 0.95 % at 2×; strict priority: 6.58 % to 1.46 %
at 4×). The dispatch rule itself does not matter when applied per flow: all three rules place 2 flows on each
queue. “Largest queue first” should not be used. With 2 repetitions the misbehaving-flow gain is not proven on
the testbed; the simulator (10 repetitions) shows it clearly.



                                                                2
```

## Page 3

```
                                                                                                                                                         Best-effort delivered (Mbit/s)
                                                                              Gaming delay, 95th pct. (ms)
    Gaming packets missed (%)
                                                                                                             60                                                                            6
                                20

                                                                                                             40                                                                            4

                                10
                                                                                                             20                                                                            2

                                                                                                                                                                                                      5 % of link
                                0                                                                            0                                                                             0
                                     0.7      0.8   0.9               1.1                                          0.7   0.8       0.9            1.1                                          0.7     0.8      0.9           1.1
                                     Gaming load (fraction of link)                                                Gaming load (fraction of link)                                              Gaming load (fraction of link)
                                                    Strict priority         WFQ guaranteed rates                                   WFQ delay budgets                                      WFQ priority levels

Figure 2: Outer rules on the testbed (mean of 2 repetitions; 4 queues per class assigned per flow, oldest head of line, arrival
order). The dashed lines mark gaming’s 50 ms delay budget and 5 % of the link. Voice missed 0.00 % under all four rules.
Earliest deadline first across classes is not drawn because it fails voice (see text).
Table 3: Queue setups on the testbed (mean of 2 repetitions). All rows: arrival order. p95 delay is the 95th percentile of
gaming packet delay. In the misbehaving columns, gaming means the 7 well-behaved flows. Under strict priority only two
setups were run on these test points.

                                                                                                                                                 Gaming packets missed (%)                                            p95 delay (ms)
Outer rule                                 Queues         Dispatch rule                                              Inner rule                   0.9    1.1                                   2×             4×       0.9          1.1
WFQ                                        1 per class    none                                                       none                 6.05 19.97 3.57                                                   11.35     48.4      49.7
                                           1 per flow     none                                                       round robin          5.54 36.13 0.10                                                    0.09     42.5     202.4
                                           1 per flow     none                                                       oldest head of line 5.41 20.08 0.44                                                     0.47     36.8      49.7
                                           1 per flow     none                                                       largest queue first 11.27 37.50 2.95                                                    4.80     51.1     105.4
                                           4 per class    shortest queue, per flow                                   round robin          5.58 17.24 0.64                                                    0.61     45.3      46.9
                                           4 per class    shortest queue, per flow                                   oldest head of line 5.41 17.09 0.95                                                     2.05     41.1      42.3
                                           4 per class    shortest queue, per flow                                   largest queue first 13.36 30.28 8.05                                                   27.86     54.6      61.3
                                           4 per class    shortest queue, per pkt.                                   oldest head of line 5.54 17.76 3.13                                                    11.41     46.8      48.3
Strict priority 1 per class none                     none                                                                                        1.87   9.89 0.48                                            6.58 42.7          44.8
                4 per class shortest queue, per flow oldest head of line                                                                         1.94   9.89 0.29                                            1.46 36.5          37.9

2.3 Token bucket per class
Table 4: Token bucket per class against no bucket, with one misbehaving gaming flow. Simulator, 10 repetitions; testbed
(2 repetitions) in brackets where it was run. All rows: arrival order. Delay was not recorded for the token bucket runs.

                                                                                                                                         Well-behaved flows missed (%)                                        Best-effort (Mbit/s)
Outer rule and queues                                                                                             Token bucket                  2×                                                    4×        2×                  4×
Strict priority, 1 queue per class                                                                                none                   0.59 (0.48)                                                 6.30     2.40              0.42
                                                                                                                  per class              3.17 (3.62)                                                 7.56     3.09              1.88
WFQ, 1 queue per flow, round robin                                                                                none                          0.07                                                 0.07     3.04              1.85
                                                                                                                  per class                     3.17                                                 7.56     3.07              1.88

Conclusion: a token bucket per class does not protect well-behaved flows from a misbehaving one. At 2× it
raised their misses from 0.59 % to 3.17 % (+2.58 ± 1.42 pp). The bucket hands out tokens in arrival order, so
the misbehaving flow’s bursts use up tokens the other flows need. Its one benefit is that it caps the gaming class,
which leaves more for best-effort under strict priority (0.42 to 1.88 Mbit/s at 4×). WFQ already gives best-effort
that share without a bucket.

2.4 Order inside the queue
Conclusion: keep arrival order. Earliest deadline first gives the same order, because all packets of a class share
one budget and arrive in the order they were sent (on the testbed 7 of about 23,000 packets differed). The virtual
clock pushes back any flow that briefly sends above its guaranteed rate, and bursty video does that all the time,
so gaming packets arrive late.



                                                                                                                               3
```

## Page 4

```
Table 5: Change in voice + gaming misses (pp) against arrival order. Simulator, 10 repetitions. All rows: WFQ with
weights from guaranteed rates, 4 queues per class with each flow kept in one queue, oldest head of line. Positive is worse.

                                                                                  Gaming load        One flow misbehaving
Order inside the queue                                                              0.9        1.1      2×                4×
Arrival order                                                                       0            0       0                 0
Earliest deadline first (send time + budget)                                     0.00         0.00    0.00              0.00
Virtual clock                                                                   +9.90       +16.29   +1.92             +3.28

2.5 Traffic mixes
For the best-effort-heavy, balanced and voice-only mixes, voice and gaming together offer at most 0.52 of the
link. Every configuration then delivers them with 0.00 % misses, and best-effort gets what is left. These results
follow from arithmetic, so the configuration does not matter there. In the gaming-heavy mix, gaming missed
0.31 % under the recommended WFQ configuration and 0.00 % under the baseline; the gap is below our thresh-
old. In the voice-heavy mix on the 6 Mbit/s link, voice missed 0.00 % under both, because guaranteed-rate
weights give voice 51 % of that link. Delay-budget weights would give voice only 30 %, which is one more
reason not to use them. With gaming alone at 1.1, about 9.8 % is missed under every configuration, since the
excess over the link has to be lost.

3 Recommended configuration
                   Table 6: Best configuration per traffic type. All rows: arrival order inside the queue.

Traffic type                   Best configuration                                            Against the baseline
Voice and gaming well be-      Any configuration; the baseline is enough.                    No difference: every configura-
low the link rate (all light                                                                 tion delivers them on time.
mixes)
Gaming up to 0.9 of the link   Strict priority; 4 queues per class, each flow kept in one    Same misses (+0.07 ± 0.17 pp),
                               queue; oldest head of line.                                   same best-effort rate, lower de-
                                                                                             lay (36.5 against 42.7 ms).
Gaming above the link rate     WFQ with weights from guaranteed rates; 4 queues per          Best-effort     1.87      against
(1.1)                          class, each flow kept in one queue; oldest head of line.      0.14 Mbit/s;    gaming misses
                                                                                             +7.2 ± 4.4 pp.

If one setting must serve all traffic: WFQ with weights from guaranteed rates; 4 queues per class with each
flow kept in one queue; inner rule oldest head of line; arrival order. It kept voice at 0.00 % misses and best-effort
at its share at all six test points, and in every traffic mix it stays within 0.31 pp of the best configuration. Testbed
results use 2 repetitions per configuration, so the key comparisons should be repeated with 5 before publication.

4 Next step: integrating the PCF
A good scheduler protects guaranteed traffic without an agent. The PCF agent is needed for the cases a fixed
configuration cannot solve.
Where a fixed configuration is not enough. Our results name three such cases:
1. The best outer rule depends on load. Strict priority is best below 0.9 of the link, WFQ above it. A fixed
   choice pays either a starved best-effort class at 1.1 or about 3.5 pp of gaming misses at 0.9. An agent can
   move between them.
2. Overload is a decision about who loses. At 1.1 every rule loses the same total. The weights decide whether
   gaming or best-effort pays. This is a policy choice, and it should follow the operator’s objective.
3. A misbehaving flow must be found and limited. Separate queues contain it but do not stop it, and a per-class
   bucket punishes the whole class. Only a decision about that one flow, such as lowering its maximum rate,
   removes the cause.
Action space. Each PCF parameter now has a stage where it takes effect (Table 7). The stages our tests showed
to be useless or harmful stay fixed and are kept out of the action space: arrival order, per-flow assignment and
oldest head of line.
Plan.

                                                              4
```

## Page 5

```
                                  Table 7: PCF actions and the stage each one controls.

PCF parameter                     Stage                        What the agent sets
Guaranteed bit rate (GBR)         Outer rule                   The WFQ weights, since they are derived from the
                                                               guaranteed rates. A weight close to 0 for best-effort
                                                               reproduces strict priority.
Maximum bit rate (MBR)            Token bucket                 The rate, and possibly the depth, of the bucket that limits a
                                                               class or a single flow.
5QI / QoS flow identifier         Queues                       The class a flow belongs to, and with it its queue set and
                                                               delay budget.
Allocation and retention prior-   Before the pipeline          Which flows are admitted or pre-empted when the
ity (ARP)                                                      guaranteed rates add up to more than the link.

1. Expose WFQ weights and token bucket rate and depth through the path from the PCF through the SMF to the
   UPF, and check that a change takes effect within one control step.
2. Use the best fixed configuration of Table 6 as the baseline the agent must beat. This replaces the weak
   single-queue baselines of the earlier report.
3. Train and test in the three cases above, changing one factor at a time: a load ramp across 0.8 to 1.1; a flow
   that starts to misbehave mid-run; and guaranteed rates that add up to more than the link (admission).
4. Measure the transient as well as the steady state: how long the agent takes to react and what is missed in that
   time.
5. Run 5 repetitions on the testbed for every claim, with the simulator used for wide sweeps. The simulator, the
   testbed driver and the ranking rule form the gym planned for the IEEE NOMS submission.




                                                           5
```
