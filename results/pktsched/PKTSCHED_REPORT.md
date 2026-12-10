# Packet scheduler study on the 5G testbed

*Waterloo 5G testbed, UPF2 N3 interface. Campaign completed 2026-10-05: 465 valid runs. Every number in this document is read from the run files by `scripts/rl/ps_report.py`.*

## 1. What was asked, and the answer in one page

The professor's task: build a downlink packet scheduler for K traffic classes with N queues per class. Each packet is **classified** into a class, passes a **token bucket**, is **dispatched** to one of its class's queues and **ordered** inside that queue. Each time the link is free, an **outer rule** picks a class and an **inner rule** picks one of that class's queues. Then compare the options for each stage (Tasks 1–7), measuring latency, throughput, drops, deadline misses and reordering per class.

**Status: done, on the real testbed.** The whole scheduler runs inside the Linux kernel of the UPF (the 5G user-plane function) on its N3 interface, the link towards the base station. 465 measured runs: 31 configurations × 3 load levels × 5 repetitions with identical traffic. A simulator implementing the same specification is used as a second, independent check. One item is built but not yet exercised on hardware: changing a bucket's rate live in the middle of a run (the PCF interface, §9).

**Main findings (testbed):**

- **Nothing below the outer rule matters for voice and gaming while their traffic fits the link.** Voice and gaming together stay below the link rate in the light and overload regimes, so under strict priority every within-class option gives the same voice and gaming delay, to within 1 ms. The exception is reordering. The options only matter when the gaming class itself is overloaded (regime *gbr-overload*).

- **Dispatch (Task 2) cannot change a class's average delay**, because all queues of a class share one link (conservation law). It changes fairness between flows and packet order. Per-packet JSQ and LEW reorder 33–46 % of a gaming flow's packets, and per-flow dispatch reorders none.

- **Dropping late packets is what saves gaming when it is overloaded (Task 3).** Deadline misses (late or lost) are 51 % with plain FIFO. With the add-ons they are 7.8 % with EDF-drop, 11 % with RED and 29 % with CoDel. EDF on the 3GPP delay budget is identical to FIFO inside one class.

- **Token buckets belong per class, not per flow or per link (Task 6).** At equal total rate, per-flow buckets drop 7.8 % of gaming even in light load, and per-class buckets 1.4 %. A single link bucket drops 2.9 % of voice and 27 % of gaming in overload.

- **Strict priority is the right outer rule here (Task 7).** WFQ with any 3GPP-derived weights raises gaming misses in gbr-overload (51 % → 66–93 %). EDF across classes collapses in overload: voice misses 96 % of its deadlines while best-effort loses 0 %.

## 2. Words used in this document

| term | meaning |
|---|---|
| flow | the downlink packet stream of one user device (UE); one UE = one flow |
| class | voice, gaming or best-effort; the class decides a flow's priority and delay budget |
| queue | a waiting line of packets inside the scheduler; a class has N ≥ 1 queues |
| N3 | the link from the UPF (core network) to the base station (gNB); the scheduler controls it |
| QFI / 5QI | QoS flow identifier on the 5G tunnel / the 3GPP code of a flow's QoS class (1 voice, 3 gaming, 9 best-effort) |
| PDB | Packet Delay Budget (3GPP TS 23.501 Table 5.7.4-1): the delay a class may see — voice 100 ms, gaming 50 ms, best-effort 300 ms |
| deadline miss | a voice or gaming packet that arrives later than its PDB, or never arrives; reported as % of packets sent |
| token bucket | a policer: tokens fill at rate CIR up to a depth CBS; a packet passes if enough tokens, else it is dropped (two colours: pass / drop) |
| CIR / CBS / GFBR | committed rate (bit/s) / committed burst (bytes) of a bucket / the guaranteed rate 3GPP gives a GBR flow |
| dispatch | choosing which of a class's queues an arriving packet joins (RR, JSQ-p, JSQ-b, LEW; per packet or once per flow) |
| RR / JSQ-p / JSQ-b / LEW | round robin / join the queue with fewest packets / fewest bytes / least expected wait (bytes ÷ measured service rate) |
| ordering | which packet of a queue leaves first: FIFO (arrival order), EDF (earliest deadline), EDF-VC (deadline = virtual clock at the GFBR), SPF (shortest packet) |
| EDF-drop / RED / CoDel | add-ons that drop packets: drop a head packet already past its deadline / random early drop as the average queue grows (Floyd–Jacobson) / drop when packets have waited > 5 ms for 100 ms (RFC 8289) |
| inner rule | which of a class's queues sends next: RR, LQF (longest queue), OHOL (oldest head packet), WRR (weighted round robin) |
| outer rule | which class sends next: SP (strict priority voice > gaming > best-effort), WFQ (weighted fair queueing), EDF across classes |
| W-GBR / W-PRIO / W-PDB | three ways to derive WFQ weights from 3GPP parameters: share of guaranteed rate / 1 ÷ priority level / 1 ÷ PDB |
| ρ (load) | offered traffic ÷ link rate; ρ > 1 means more traffic than the link can carry |
| reordering | packets of one flow arriving out of sending order (RFC 4737); reported for the worst flow |
| BPF qdisc | a Linux packet scheduler written as an eBPF program and loaded into the running kernel |
| rep | one repetition: one 30-second traffic pattern; the same 5 patterns are replayed for every configuration |

## 3. What was built

![pipeline](figures/pipeline.png)

The diagram is the per-packet pipeline (Task 1 = step 1, Task 5 = step 2, Task 2 = step 3, Task 3 = step 4, Task 7 = step 5, Task 4 = step 6). With N = 1 for a class, steps 3 and 6 do not exist.

| piece | what it is |
|---|---|
| scheduler (testbed) | `scripts/rl/bpfsched/pktsched.bpf.c`: all seven steps in one BPF qdisc at the root of UPF2's N3. Every option is picked at run time from a configuration map (no reload) |
| classification | a stock Linux filter writes each UE's flow number into the packet (matching the UE address inside the GTP tunnel); unmatched packets (ARP, tunnel echo) go to a separate control queue served first |
| link | the scheduler paces the link itself at C = 20 Mbit/s (it cannot sit under another rate limiter) |
| control tool | `psctl`: writes the configuration, flows and buckets; reads counters; records every scheduling decision (audit mode) |
| PCF interface | `set_bucket(placement, target, CIR, CBS)`: changes one bucket in place, effective from the next packet |
| traffic | a sender per flow on PC2 replays a fixed packet schedule; a receiver per flow on the UE records every packet's kernel arrival time. Per packet: delivered or lost, one-way delay, order |
| checker | `ps_audit_check.py`: replays the kernel's decision log with its own model of every queue and recomputes every decision |
| simulator | `scripts/rl/pktsched/`: discrete-event simulator of the same specification, 15 tests against queueing theory (M/M/1, M/D/1, priority queues, WFQ bounds, EDF optimality, CoDel vs RFC) |

## 4. How we know the scheduler does what it should

**Controlled tests on the testbed** (traffic with a known right answer):

| check | measured | expected | tolerance | unit | result |
|---|---|---|---|---|---|
| V1 pacing: delivered wire rate | 20.0 | 20.0 | 0.04 | Mbit/s | pass |
| V2 bucket: green bytes | 16592163 | 16592545 | 2011 | B | pass |
| V3 SP: gaming delivered | 14.7814 | 15.0 | 0.1 | Mbit/s | fail |
| V3 SP: best-effort = C - gaming - voice | 5.1055 | 4.8856 | 0.1 | Mbit/s | fail |
| V3 SP: voice queueing delay p99 | 1.25 | <= 1.21 + radio jitter | — | ms | pass |
| V4 WFQ eq: gaming share | 0.5 | 0.5 | 0.005 | of link | pass |
| V4 WFQ eq: total | 20.0 | 20.0 | 0.04 | Mbit/s | pass |
| V4 WFQ 1to2: gaming share | 0.3333 | 0.3333 | 0.005 | of link | pass |
| V4 WFQ 1to2: total | 20.0 | 20.0 | 0.04 | Mbit/s | pass |
| V5 inner RR: one flow per queue | [0, 1, 2, 3] | a permutation of 0..3 | — |  | pass |
| V5 inner RR: flow 0 (queue 0) | 4.999 | 5.0 | 0.1 | Mbit/s | pass |
| V5 inner RR: flow 1 (queue 1) | 4.999 | 5.0 | 0.1 | Mbit/s | pass |
| V5 inner RR: flow 2 (queue 2) | 4.9985 | 5.0 | 0.1 | Mbit/s | pass |
| V5 inner RR: flow 3 (queue 3) | 4.999 | 5.0 | 0.1 | Mbit/s | pass |
| V5 inner WRR: one flow per queue | [0, 1, 2, 3] | a permutation of 0..3 | — |  | pass |
| V5 inner WRR: flow 0 (queue 0) | 1.9997 | 2.0 | 0.1 | Mbit/s | pass |
| V5 inner WRR: flow 1 (queue 1) | 4.0 | 4.0 | 0.1 | Mbit/s | pass |
| V5 inner WRR: flow 2 (queue 2) | 6.0008 | 6.0 | 0.1 | Mbit/s | pass |
| V5 inner WRR: flow 3 (queue 3) | 7.9994 | 8.0 | 0.1 | Mbit/s | pass |

The two V3 failures are explained by a 1.000 s blackout of every flow inside those runs. Its cause was found later (§8, ARP fault) and fixed. Measured over the stretch of each re-run without the blackout, strict priority is exact:

| window (s) | gaming Mbit/s | best-effort Mbit/s | expected gaming / best-effort |
|---|---|---|---|
| 5.0–14.5 | 15.000 | 4.886 | 15.000 / 4.886 |
| 5.0–23.7 | 15.000 | 4.885 | 15.000 / 4.886 |
| 5.0–19.0 | 15.001 | 4.885 | 15.000 / 4.886 |
| 5.0–14.2 | 15.001 | 4.885 | 15.000 / 4.886 |
| 12.9–25.0 | 15.000 | 4.886 | 15.000 / 4.886 |

**Decision audit.** The kernel logged every enqueue, dequeue and drop decision: 1,534,119 events in all 31 configurations under overload traffic. The independent checker recomputed each one from its own model, giving 0 mismatches in the 30 non-CoDel configurations. The CoDel mismatches came from an off-by-one table in the checker, and later from a real deviation of the first CoDel version from RFC 8289 (§8). On the final scheduler:

| configuration | decisions logged | mismatches | records lost |
|---|---|---|---|
| FIFO · SP · no bucket | 49,630 | 0 | 0 |
| FIFO + CoDel | 54,651 | 0 | 0 |

**Offline tests**: simulator 15/15 analytic tests; checker 0 mismatches on emulated logs of all 31 configurations, and every deliberate corruption detected; the testbed analysis code and the simulator's metric code (written separately) give identical numbers on identical packet data.

**Every run is checked before it counts.** A run is rejected if any of these fails:

- packet conservation in the scheduler (in = out + dropped + still queued);

- no packet loss outside the scheduler (at most 0.5 %, and 0 voice packets lost before it);

- link rate never above C + 1 %;

- no restart of the UPF;

- no packet drops in the UPF's socket;

- free disk and no pod evictions on the node.

Rejected runs were repeated: 532 runs were made for the 465 kept.

## 5. Experiment design

| item | value |
|---|---|
| link | C = 20 Mbit/s of N3 frames (payload + 86 B of headers) |
| flows | 4 voice (50 packets/s × 200 B), 4 gaming (60 frames/s sized from a real cloud-gaming trace, ≤ 1300 B fragments), 6 best-effort (random arrivals, 1300 B, one flow 3× heavier) |
| load regimes | light: ρ = 0.70 · overload: ρ = 1.25, the excess is best-effort · gbr-overload: ρ = 1.25 with gaming alone at 0.89 C and bursts above C |
| queues | N = 1 per class, or N = 4 for gaming and best-effort (voice keeps 1); buffers 128 / 128 / 1500 packets per class, split over the class's queues |
| GFBR | voice 128 kbit/s, gaming 3.2 Mbit/s (1.2 × its mean rate) |
| bucket rates (Task 6) | per flow = GFBR (best-effort shares the rest); per class = sum; link = C; depth CBS = 50 ms of the rate — equal total rate in every placement |
| WFQ weights | W-GBR (256, 6400, 3344), W-PRIO 9 : 6 : 2, W-PDB 3 : 6 : 1 (voice : gaming : best-effort) |
| run | 3 s near-idle start (gives each flow's minimum delay), 2 s warm-up, 30 s measured; a packet not delivered within 5 s counts as lost |
| repetitions | 5 traffic patterns per regime, the same patterns for every configuration (paired comparison), configurations in random order |
| verdict rule | a configuration differs from its task's reference only if the difference has the same sign in all 5 reps and is ≥ 0.5 percentage points / ≥ 1 ms / ≥ 0.1 Mbit/s in each |

In the tables below a value is the mean over the 5 reps; **bold ✓** = better than the task's reference by the verdict rule, ✗ = worse, no mark = no difference shown. Delays are queueing delays in ms; 'miss' = deadline miss %. 'worst-flow ratio' = the lowest delivered ÷ offered among best-effort flows (1 = nothing lost).

## 6. Results per task (testbed)

### Task 2 — dispatch (N = 4, inner RR, SP, FIFO)

| configuration | overload<br>gaming mean delay | overload<br>gaming reordered % | gbr-overload<br>gaming miss % | overload<br>best-effort mean delay | overload<br>best-effort worst-flow ratio |
|---|---|---|---|---|---|
| RR / packet (reference) | 2.44 | 0.0 | 50.9 | 1765 | 0.644 |
| RR / flow | 2.51 | 0.0 | **38.4** ↓ ✓ | **1175** ↓ ✓ | 0.440 ✗ |
| JSQ-p / packet | 2.44 | 33.2 ✗ | 51.0 | 1765 | 0.644 |
| JSQ-p / flow | 2.50 | 0.0 | **38.5** ↓ ✓ | **1174** ↓ ✓ | 0.440 ✗ |
| JSQ-b / packet | 2.43 | 33.3 ✗ | 50.3 | 1765 | 0.645 |
| JSQ-b / flow | 2.51 | 0.0 | **38.5** ↓ ✓ | **1159** ↓ ✓ | 0.439 ✗ |
| LEW / packet | 2.45 | 37.4 ✗ | 50.2 | **1758** ↓ ✓ | 0.642 |
| LEW / flow | 2.51 | 0.0 | **38.4** ↓ ✓ | **1174** ↓ ✓ | 0.439 ✗ |

Reading: per-packet rules leave the class mean unchanged and scramble packet order. Per-flow placement gives each gaming flow its own queue: no reordering, and fewer gaming deadline misses when gaming is overloaded, because one flow's burst no longer delays the others. The cost is a lower share for the heaviest best-effort flow. With flows that start together on an idle link, every per-flow rule makes the same placement.

![t2](figures/t2.png)

Under unequal queue service (inner WRR 1:2:3:4), the case LEW is designed for:

| configuration | gbr-overload<br>gaming mean delay | gbr-overload<br>gaming p99 delay | gbr-overload<br>gaming miss % | overload<br>best-effort p99 delay |
|---|---|---|---|---|
| RR (WRR inner) (reference) | 15.0 | 130 | 15.6 | 4347 |
| JSQ-b (WRR inner) | 35.3 ✗ | 167 ✗ | 30.4 ✗ | 4373 |
| LEW (WRR inner) | 23.0 ✗ | **48** ↓ ✓ | **5.9** ↓ ✓ | **1918** ↓ ✓ |

### Task 3 — ordering inside a queue and drop add-ons (N = 1, SP)

| configuration | gbr-overload<br>gaming mean delay | gbr-overload<br>gaming miss % | gbr-overload<br>gaming loss % | overload<br>gaming reordered % | overload<br>best-effort mean delay | overload<br>best-effort loss % |
|---|---|---|---|---|---|---|
| FIFO · SP · no bucket (reference) | 36.3 | 51.0 | 5.7 | 0.0 | 1765 | 34.7 |
| EDF (PDB) | 36.3 | 51.0 | 5.7 | 0.0 | 1765 | 34.7 |
| EDF-VC | 36.4 | **23.1** ↓ ✓ | 5.7 | 0.0 | 1765 | 34.7 |
| SPF | 36.2 | 48.5 | 5.7 | 75.1 ✗ | 1765 | 34.7 |
| FIFO + EDF-drop | **26.0** ↓ ✓ | **7.8** ↓ ✓ | 5.8 | 0.0 | 1765 | 34.7 |
| FIFO + RED | **20.6** ↓ ✓ | **11.0** ↓ ✓ | 5.6 | 0.0 | **1320** ↓ ✓ | 35.9 ✗ |
| FIFO + CoDel | **25.5** ↓ ✓ | **29.2** ↓ ✓ | 5.6 | 0.0 | **692** ↓ ✓ | 36.4 |

Reading:

- **EDF on the PDB** equals FIFO, because inside one class every packet gets the same budget.

- **SPF** reorders frames: a frame's small last fragment overtakes the earlier fragments.

- **EDF-VC** spreads gaming's misses differently: fewer misses, but a long tail.

- **The drop add-ons** cut gaming deadline misses sharply, because dropping late or excess packets keeps the queue short for the packets behind them; EDF-drop does this most directly.

- **For best-effort in overload**, CoDel and RED trade about 1 percentage point of loss for 0.4–1 s less delay.

![t3](figures/t3.png)

### Task 4 — inner rule × dispatch (N = 4, SP, FIFO)

| configuration | gbr-overload<br>gaming miss % | gbr-overload<br>gaming loss % | overload<br>gaming reordered % | overload<br>best-effort p99 delay |
|---|---|---|---|---|
| RR / packet (reference) | 50.9 | 5.7 | 0.0 | 2794 |
| JSQ-b / packet | 50.3 | 5.7 | 33.3 ✗ | 2793 |
| LEW / packet | 50.2 | 5.7 | 37.4 ✗ | **2780** ↓ ✓ |
| LQF × RR | 50.4 | 5.6 | 15.3 ✗ | 4201 ✗ |
| LQF × JSQ-b | 50.3 | 5.7 | 26.9 ✗ | 4726 ✗ |
| LQF × LEW | **6.2** ↓ ✓ | 6.2 | 32.1 ✗ | **761** ↓ ✓ |
| OHOL × RR | 50.8 | 5.7 | 0.0 | 2790 |
| OHOL × JSQ-b | 50.3 | 5.7 | 0.0 | 2791 |
| OHOL × LEW | 48.2 | 5.6 | 0.0 | 2760 |

Reading:

- **OHOL (oldest head first)** across FIFO queues is global first-come-first-served: it keeps packet order with any dispatch.

- **LQF × LEW** looks best for gaming misses, but the mechanism is a feedback loop, not smart scheduling. LQF serves the queue LEW sees as fastest, so LEW keeps sending to it, and traffic collapses into one queue. That queue holds only a quarter of the class buffer, so delay drops and loss rises. It is a buffer-size effect (open question 2).

- **LQF × JSQ-b** starves short queues, which shows up in best-effort's p99 delay.

![t4](figures/t4.png)

### Task 6 — where the token bucket sits (equal total rate; N = 1, SP, FIFO)

| configuration | light<br>gaming loss % | overload<br>voice loss % | overload<br>gaming loss % | overload<br>best-effort Mbit/s | overload<br>best-effort mean delay | overload<br>best-effort worst-flow ratio |
|---|---|---|---|---|---|---|
| FIFO · SP · no bucket (reference) | 0.0 | 0.0 | 0.0 | 8.33 | 1765 | 0.645 |
| per-flow buckets | 7.8 ✗ | 0.0 | 7.8 ✗ | 6.23 ✗ | **3** ↓ ✓ | 0.217 ✗ |
| per-class buckets | 1.4 | 0.0 | 1.4 | 6.27 ✗ | **12** ↓ ✓ | 0.481 ✗ |
| one link bucket | 0.0 | 2.9 | 26.7 ✗ | **10.90** ↑ ✓ | **77** ↓ ✓ | **0.850** ↑ ✓ |

Reading:

- **Per-flow buckets** police each gaming flow at its guaranteed rate, and the trace's frames are burstier than a 50 ms burst allowance, so gaming loses packets even in light load.

- **Per-class buckets** let gaming flows share the allowance (statistical multiplexing): about 5× less gaming loss.

- **One link bucket** cannot tell classes apart. In overload it drops voice and gaming along with best-effort, ahead of the strict-priority scheduler that should have protected them.

- **All buckets** cut best-effort's delay from seconds to milliseconds, because they drop the excess instead of queueing it.

![t6](figures/t6.png)

### Task 7 — outer rule across classes (N = 1, FIFO, no bucket)

| configuration | light<br>voice p99 delay | overload<br>voice miss % | overload<br>gaming miss % | gbr-overload<br>gaming miss % | overload<br>best-effort loss % | gbr-overload<br>best-effort loss % |
|---|---|---|---|---|---|---|
| FIFO · SP · no bucket (reference) | 1.57 | 0.0 | 0.0 | 51.0 | 34.7 | 69.9 |
| WFQ W-GBR | 4.65 ✗ | 0.0 | 22.1 | 93.2 ✗ | 33.7 | **0.6** ↓ ✓ |
| WFQ W-PRIO | 1.66 | 0.0 | 0.0 | 87.2 ✗ | 34.7 | **16.4** ↓ ✓ |
| WFQ W-PDB | 1.63 | 0.0 | 0.0 | 65.8 ✗ | 34.7 | **60.8** ↓ ✓ |
| EDF across classes | 7.41 ✗ | 95.9 ✗ | 97.3 ✗ | 91.7 ✗ | **0.0** ↓ ✓ | **0.0** ↓ ✓ |

Reading:

- **WFQ weights from 3GPP parameters** take service from gaming exactly when gaming needs more than its weight. W-GBR gives gaming the smallest effective share and does worst.

- **WFQ** does protect best-effort from starvation.

- **EDF across classes** serves the oldest deadline first. In overload, old best-effort packets (300 ms budget) go ahead of new voice and gaming packets, so every class misses. Classic EDF overload collapse.

![t7](figures/t7.png)

## 7. Testbed vs simulator

The simulator ran the same configurations on the same traffic patterns (and 25 more patterns). Of 1,350 paired verdicts (configuration × regime × class × metric):

- 1,222 agree;

- 124 are differences only the simulator resolves (30 reps against 5);

- 3 are testbed-only;

- 1 points the opposite way.

Delays on the testbed are higher by a near-constant 0.6–1 ms: the radio emulator and host timing, which the simulator does not model. Loss and throughput match to the packet in most cells. The largest remaining gap is the link bucket: on the testbed, packets arrive in sub-millisecond clumps, and that changes which packet finds a token.

## 8. Problems found on the hardware, and what was done

| problem | how it showed | fix |
|---|---|---|
| kernel verifier rejected the scheduler | load failed: unbounded array index | index masks made opaque to the compiler |
| UPF evicted by the node (disk at 95 %) | eviction storm, 0.8 s stalls, UPF pod killed | space freed (approved deletions); runs gate on free disk and recent evictions |
| the UPF's own ARP probes went through the scheduler as best-effort | every flow lost exactly 1.000 s of packets, invisible to all counters, in up to 59 % of runs under heavy load | control queue for unmatched traffic, served first; 0 of 7 repeats failed afterwards |
| first CoDel version deviated from RFC 8289 (drop rate capped at ~160/s) | testbed vs simulator: best-effort CoDel drops 4,990 vs 13,576 | RFC 8289 state machine; 15 CoDel runs repeated; audit 0 mismatches |
| dropped packets were also counted as 'uncounted' | validity check flagged every run with drops | counter fixed (packet handling was already correct) |
| validity rule diluted outages by gaming's volume | 32 runs with an outage passed as valid | rule tightened (0 voice packets lost before the scheduler); the 32 repeated |
| simulator tie-breaking for 'oldest head' | simulator 55 % reordering vs testbed 0 % | ties by arrival order (as the testbed does at ns resolution) |
| all flows joined queue 0 under per-flow dispatch | simulator: identical numbers for every per-flow rule | ties go to the queue with fewest flows (before any testbed result) |

Every change to the frozen specification is recorded with its date and reason in SPEC.md §11.

## 9. What is not done

- **Live bucket changes (Task 5's PCF interface).** `set_bucket` works and is what configured every bucket run, but changing CIR/CBS in the middle of a running experiment has not yet been measured on the testbed.

- **Reordering threshold.** Whether a given amount of reordering is acceptable for gaming is an open question below; the numbers are reported but not judged.

## 10. Open questions for the professor

1. **What should dispatch optimise (Task 2)?** All of a class's queues share one link, so by the conservation law no dispatch rule can change the class's mean delay. RR, JSQ-p and JSQ-b agree within 0.05 % (simulator test 7; on the testbed the class means differ by < 0.1 ms in light and overload). Dispatch changes only three things:
    - per-flow fairness and isolation;
    - how the split buffer is used;
    - reordering: per-packet JSQ / LEW reorder 33–46 % of a gaming flow's packets on the testbed; per-flow dispatch reorders none.

    If reordering is unacceptable for gaming, per-packet dispatch is ruled out for latency classes, and dispatch is a per-flow placement question. Which objective is intended?

2. **Part of the delay gains in Tasks 2 and 4 are buffer effects.** Rules that concentrate traffic into one queue (LQF × LEW collapses into a single queue) or isolate flows (per-flow dispatch) shorten the effective buffer from B_c to B_c / N. Delay and deadline misses then fall, and loss rises: in gbr-overload, LQF × LEW gives 6.2 % gaming misses vs 50.9 %, with loss 6.2 % vs 5.7 %. Should buffers be per queue (B_c / N, as specified) or shared per class?

3. **EDF across classes collapses in overload.** With every class backlogged, EDF serves the oldest deadline first, so old best-effort packets go ahead of new gaming packets. In overload, voice misses 96 % and gaming 97 %, while best-effort loses 0.0 %. EDF across classes is only safe with admission control or deadline-drop. Should it be evaluated only together with one of those?

4. **Bucket rates (Task 6).** We used GFBR rates that sum to C, because MFBR rates would make class and link buckets inert (A5). With GFBR, a per-flow bucket drops 7.8 % of gaming packets even in light load, since the trace's frames are burstier than a 50 ms CBS. Is GFBR the intended rate, or should CBS scale with the frame size?

5. **WFQ weights from 3GPP.** W-GBR gives gaming the smallest effective share once voice's unused share is redistributed, so it does worst for gaming in every overload regime. Is a mapping that ignores redistribution what is wanted, or should weights be renormalised to the active classes?

6. **Is gbr-overload in scope?** Admission control should keep admitted GBR load below its share, which makes this regime "admission failed". It is the only regime where within-class ordering and add-ons matter for the latency classes.

## Appendix A — the 31 configurations

| name | queues v/g/b | dispatch | ordering | inner | outer | bucket |
|---|---|---|---|---|---|---|
| RR / packet | 1/4/4 | RR/pkt | FIFO | RR | SP | none |
| RR / flow | 1/4/4 | RR/flow | FIFO | RR | SP | none |
| JSQ-p / packet | 1/4/4 | JSQP/pkt | FIFO | RR | SP | none |
| JSQ-p / flow | 1/4/4 | JSQP/flow | FIFO | RR | SP | none |
| JSQ-b / packet | 1/4/4 | JSQB/pkt | FIFO | RR | SP | none |
| JSQ-b / flow | 1/4/4 | JSQB/flow | FIFO | RR | SP | none |
| LEW / packet | 1/4/4 | LEW/pkt | FIFO | RR | SP | none |
| LEW / flow | 1/4/4 | LEW/flow | FIFO | RR | SP | none |
| RR (WRR inner) | 1/4/4 | RR/pkt | FIFO | WRR | SP | none |
| JSQ-b (WRR inner) | 1/4/4 | JSQB/pkt | FIFO | WRR | SP | none |
| LEW (WRR inner) | 1/4/4 | LEW/pkt | FIFO | WRR | SP | none |
| FIFO · SP · no bucket | 1/1/1 | RR | FIFO | — | SP | none |
| EDF (PDB) | 1/1/1 | RR | EDF | — | SP | none |
| EDF-VC | 1/1/1 | RR | EDFVC | — | SP | none |
| SPF | 1/1/1 | RR | SPF | — | SP | none |
| FIFO + EDF-drop | 1/1/1 | RR | FIFO+EDFDROP | — | SP | none |
| FIFO + RED | 1/1/1 | RR | FIFO+RED | — | SP | none |
| FIFO + CoDel | 1/1/1 | RR | FIFO+CODEL | — | SP | none |
| LQF × RR | 1/4/4 | RR/pkt | FIFO | LQF | SP | none |
| LQF × JSQ-b | 1/4/4 | JSQB/pkt | FIFO | LQF | SP | none |
| LQF × LEW | 1/4/4 | LEW/pkt | FIFO | LQF | SP | none |
| OHOL × RR | 1/4/4 | RR/pkt | FIFO | OHOL | SP | none |
| OHOL × JSQ-b | 1/4/4 | JSQB/pkt | FIFO | OHOL | SP | none |
| OHOL × LEW | 1/4/4 | LEW/pkt | FIFO | OHOL | SP | none |
| per-flow buckets | 1/1/1 | RR | FIFO | — | SP | flow |
| per-class buckets | 1/1/1 | RR | FIFO | — | SP | class |
| one link bucket | 1/1/1 | RR | FIFO | — | SP | link |
| WFQ W-GBR | 1/1/1 | RR | FIFO | — | WFQ-gbr | none |
| WFQ W-PRIO | 1/1/1 | RR | FIFO | — | WFQ-prio | none |
| WFQ W-PDB | 1/1/1 | RR | FIFO | — | WFQ-pdb | none |
| EDF across classes | 1/1/1 | RR | FIFO | — | EDF | none |

## Appendix B — files

| file | content |
|---|---|
| results/pktsched/SPEC.md | the frozen specification and every dated change |
| results/pktsched/testbed_runs.csv | one row per run and class (valid and rejected runs, with the reason) |
| results/pktsched/sim_runs.csv | the simulator's runs, same columns |
| results/pktsched/RESULTS.md | every table with paired verdicts, both sources |
| results/raw/pktsched/<run>/ | per run: every packet's send / receive time (meter.npz), scheduler counters, configuration |
| scripts/rl/ps_testbed.py, ps_verify.py, ps_audit_check.py, ps_sim.py, ps_analyze.py, ps_report.py | driver, verification, checker, simulator bridge, tables, this report |