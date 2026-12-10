# Open questions and assumptions

Status, 2026-10-05: the testbed campaign is complete: 465 valid runs (31 configurations × 3 load regimes × 5 paired
reps) on the BPF qdisc at UPF2's N3. The numbers below are **testbed** means over the 5 reps; the simulator (30 reps,
same schedules and definitions) reaches the same verdict in 1,222 of 1,350 paired comparisons. In 124 it resolves a
difference the 5-rep testbed rule does not; 3 are testbed-only; 1 is opposite (gaming reordering, LEW under inner
WRR, light load). See summary_testbed.csv / summary_sim.csv.

## Assumptions (each is a choice the task statement does not fix)

| # | Assumption | Why this value | Where it is used |
|---|---|---|---|
| A1 | One UE = one flow; a flow is identified on N3 by its inner destination IP | One downlink stream per UE on the testbed | classification (mark) |
| A2 | A UE gets the voice or gaming role only if its QFI 2 / QFI 3 flow exists on N3. DSCP is not used (Open5GS sets outer DSCP 0) | The core's QoS flows must match the scheduler's classes | `ps_testbed.roles` |
| A3 | Deadline = arrival + the full 3GPP PDB: 100 ms voice (5QI 1), 50 ms gaming (5QI 3), 300 ms best-effort (5QI 9) | The PDB bounds the UE↔N6-UPF path, which is exactly the measured path | EDF, EDF-drop, miss rate |
| A4 | GFBR: voice 128 kbit/s; gaming 3.2 Mbit/s = 1.2 × its mean wire rate | Not given; it must cover the mean rate | EDF-VC, W-GBR, buckets |
| A5 | Bucket rates for the placement test: GBR flows at their GFBR, best-effort shares the rest, Σ = C (amended from MFBR, SPEC §11) | With MFBR, class and link buckets exceed C and never act | Task 6 |
| A6 | WFQ weights: W-GBR = 2.56 / 64 / 33.44 %, W-PRIO = 9 : 6 : 2, W-PDB = 3 : 6 : 1 | 3GPP defines no scheduler weights; three mappings from 5QI parameters | Task 7 |
| A7 | Buffers 128 / 128 / 1500 packets per class, split evenly across the class's queues | SPEC §1 | all |
| A8 | CBS = 50 ms of the bucket rate | SPEC §6 | Task 6 |
| A9 | C = 20 Mbit/s of N3 wire bytes (a 1300 B payload is a 1386 B frame), paced by the qdisc itself with 2 maximum packets of catch-up credit | A BPF qdisc can only be root (not under HTB), so it must pace the link itself | all |
| A10 | Traffic: voice 50 packets/s × 200 B; gaming 60 frames/s sized from a real cloud-gaming trace, fragmented into ≤ 1300 B; best-effort Poisson 1300 B with one heavy flow (weights 3:1:1:1:1:1) | Tunnel MTU 1400 limits the payload; the trace gives real frame-size variation | schedules |
| A11 | Three load regimes: light (ρ 0.70), overload (ρ 1.25, the excess is best-effort), gbr-overload (ρ 1.25, gaming at 0.89 C with bursts above C) | gbr-overload was added after the first simulator results; reason in SPEC §11 | all |
| A12 | A packet not delivered within 5 s of being sent is lost | Testbed and simulator must count the same way | loss, delay |
| A13 | Per-flow dispatch decides at the flow's first packet; ties go to the queue with the fewest flows (SPEC §11) | Otherwise every flow joins queue 0 when all queues are empty | Task 2 |

## Open questions for the professor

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

## Results that hold by construction (stated, not measured)

- EDF with the PDB deadline inside a per-class queue is FIFO: the deadline is arrival plus a per-class constant. Simulator and checker confirm identical outputs.
- RR dispatch with an RR inner rule keeps a class's packets in order, because packets are dealt out and collected in lockstep. Reordering appears only once drops desynchronise the queues.
- Under SP with voice + gaming < C (light and overload), nothing below the outer rule can change voice or gaming. Every within-class difference is below 1 ms except reordering.

## Testbed findings about the testbed itself (all handled; listed so a repeat does not trip on them)

- **Control traffic must bypass the classes.** The UPF's ARP probes leave through n3 and so through the scheduler; as
  best-effort they waited behind seconds of backlog, the neighbour entry failed, and every flow lost exactly 1.000 s of
  packets before the qdisc (59 % of the burstiest gbr-overload attempts). Unmatched traffic now uses a control FIFO
  served first (SPEC §11); 0 of 7 repeats of the worst cell failed afterwards.
- **The UPF's per-flow MBR (QER) polices gaming at about 20.7 Mbit/s (wire) before the qdisc**, so controlled tests
  keep gaming below it.
- **UDP SndbufErrors of the UPF equal the qdisc's drops** (the kernel counts a qdisc drop as a socket error); hidden
  socket drops = SndbufErrors − qdisc drops = 0 in every run.
- **Disk at the kubelet threshold (5 % = 20.5 GB on this node) causes eviction storms**, data-path stalls and finally
  the UPF's eviction; the campaign gates on free disk and recent evictions.
