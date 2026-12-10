# Simulator notes: choices where SPEC.md is silent

Code: `scripts/rl/pktsched/`. Tests: `nice -n 19 python3 scripts/rl/pktsched/test_pktsched.py`.
The simulator implements SPEC.md §1–§8 and the §11 amendments of 2026-10-04 (LEW estimator, RED count,
one CoDel drop per attempt, EDF + inner WRR rejected, unmatched traffic = best-effort flow 0). Where the
spec says nothing, the choices below apply. Items marked **[align]** must match what the BPF qdisc does
before a packet-by-packet comparison.

## Time, events, link

1. **Time** is float seconds. The BPF side uses integer ns, so to compare packet by packet, round the
   simulator's times to ns, or feed it the testbed trace's ns timestamps / 1e9. **[align]**
2. **Event order at equal times**: control writes (set_bucket, controller ticks), then arrivals (in trace
   order), then the dequeue opportunity. So a packet arriving exactly when the link becomes free can be
   chosen by that dequeue, and packets that all arrive at t=0 are all queued before the first dequeue.
3. **Dequeue opportunity** at max(T_free, now) whenever something is queued. Link: §1 exactly,
   `T_free ← max(T_free, now − B_link) + 8L/C`. B_link defaults to 2·l_max·8/C with **l_max = 1500 B**
   (configurable as `l_max_bytes`; the N3 frame size on the testbed may be smaller, e.g. 598 B). **[align]**
   After a long idle period, up to 3 packets of size l_max can start at the same instant (the credit of 2
   plus the current one); this is checked in test 11. Packets larger than l_max are accepted.
4. **Departure** = dequeue + 8L/C (end of serialisation at rate C). **Delay** (§9) = departure − arrival;
   **wait** = dequeue − arrival is also reported. A deadline miss uses delay > PDB.
5. The analytic tests (1, 2, 3, 6, 7, 13) set B_link = 0, which makes the link the exact textbook server.

## Trace

6. Trace = (arrival_time_s, flow_id, class, size_bytes, seq_in_flow); class may be a name or 0/1/2.
   It is sorted stably by arrival time; the **global arrival sequence number** (FIFO key and tie-break of
   every ordering) is the sorted position, so packets with the same timestamp keep trace order. Output
   arrays are in the input order of the trace.
7. **Unmatched traffic** (§11): flow_id None/negative or class None/empty/negative becomes best-effort
   flow 0. A flow id that appears with two classes is rejected.

## Token bucket (§6)

8. A new bucket starts **full** (tokens = CBS). Green test `tokens ≥ L − 1e-9` (float slack).
9. One placement is active per run (`bucket_placement`); a packet whose target has no bucket passes.
   `set_bucket` with a different placement raises; on an existing bucket it first refills at the old rate
   up to now, then applies the new CIR/CBS and clips tokens to the new CBS; on a new target it creates a
   full bucket. Writes are scheduled as `controls=[(t, placement, target, cir, cbs)]` or done from a
   periodic `tick=(period, fn)` callback, and act on the next packet. **[align]**
10. `default_bucket_rates()` gives the §6 rates; the "mean GBR demand" defaults to Σ MFBR of the GBR
    flows unless passed in.

## Dispatch (§3) and inner rule (§4)

11. For N_c = 1, no dispatcher and no inner-rule object is ever created (instance counters, test 8); the
    dispatch/inner fields of the config are ignored.
12. Dispatch runs only for packets that passed the bucket. The RR counter counts every such packet,
    including one that is then tail-dropped. Per-flow granularity: the flow chooses at its first packet
    that reaches dispatch.
13. **LEW** follows §11 exactly (svc_B ← svc_B·max(0, 1 − Δt/τ) + L; decayed at comparison time;
    r_q = max(svc_B/τ, 0.01·C/8) B/s; initial svc_B = 0, last = 0). **Spec issue:** §3 says "LEW = JSQ-b
    whenever all queues of a class are served at the same rate". With the measured estimator this is
    not exact: at equal configured rates the estimates still differ between queues at any instant (a
    queue served recently has a higher estimate than one about to be served), so per-packet decisions
    agree with JSQ-b on only **74.9 %** of packets in test 7. The identity holds exactly only if r_q is the
    nominal rate. A non-spec reference mode `lew_rate="nominal"` (r_q = C/8 × the queue's inner-rule share)
    exists to show the identity (test 7: identical on all 300 000 decisions). The spec estimator remains
    the default.
14. Inner RR's pointer starts "before queue 0", so the first service goes to queue 0. OHOL compares the
    enqueue time of each queue's head **as given by the queue's ordering** (under EDF/SPF that is not
    necessarily the oldest packet).
15. WRR = DRR with quantum_q = (w_q / min w) · l_max bytes, deficit reset to 0 when a queue empties, one
    decision per dequeue opportunity (the same sequence as the classic loop). If an AQM drops the head
    after DRR chose the queue and a larger packet is sent instead, the deficit can go negative.

## Ordering and AQM (§5)

16. The red-black tree is a binary heap on the same unique key (key, global seq). Only insert and
    extract-min are used, so the order is identical.
17. **EDF-drop**: a head is dropped when `now > d` at dequeue (strict; the qdisc cannot see the
    serialisation time). Drops repeat within the same queue until a valid head is found or it is empty.
18. **RED**: the RED decision is taken before the tail-drop check (as in Linux sch_red); avg uses the
    queue length before the arriving packet; count starts at −1 and is reset to −1 when avg < min_th
    and to 0 after any drop; p_a = 1 when count·p_b ≥ 1; forced drop when avg ≥ max_th. min_th/max_th are
    25 %/75 % of the **queue's** buffer (B_c/N_c). The coin flips come from Python `random.Random(seed)`,
    so RED drops agree with the BPF only statistically, never packet by packet. **[align if needed]**
19. **CoDel**: an exact transcription of the RFC 8289 state machine, split at each drop because of the §11
    rule (one drop per attempt, then re-select). The rest of the RFC's drop-loop body (dequeue the next
    packet, then exit dropping or advance drop_next) runs at the next attempt on that queue. So with a
    single queue the output is identical to the RFC pseudocode packet by packet: test 13 checks this
    against an independent transcription (identical drops and dequeue times on 3 traces). MTU check:
    queue bytes after the pop ≤ l_max. CoDel is per queue.
20. Drop causes: bucket, buffer, red (enqueue time); codel, deadline (dequeue time). The drop time is
    when the decision is made. The queue id is −1 only for bucket drops.

## Outer rule (§7) and deadlines (§8)

21. **STFQ** uses integer tags exactly as the BPF side: F_c ← S_c + (L·10^6 // w_c) with relative integer
    weights. **Integer weights [align]:** an explicit all-integer `wfq_weights` dict is used as given;
    any float mapping is normalised to **per-mille** (round(1000·w/Σw), min 1). That gives
    W-PDB = 300/600/100 and W-PRIO = 529/353/118 (voice/gaming/BE). W-GBR depends on the flows'
    GFBRs. The BPF side must use the same integers, or both must be given an explicit integer dict.
22. STFQ V = the start tag of the last packet sent. "Idle" (V ← max_c F_c, Goyal et al.) means no packet
    queued **and** now ≥ T_free. While the link is still serialising the last packet, a class that becomes
    backlogged gets S = max(V, F_c) with V = that packet's start tag. The weights stay fixed for the run.
    When only one class is backlogged the selection is skipped, but its tags are still updated.
23. W-GBR: w = Σ GFBR_c / C for voice and gaming (1 % floor for a class with no flows; it is never
    backlogged anyway), best-effort = max(1 − w_v − w_g, 0.05), no renormalisation (STFQ only uses ratios).
24. **GFBR is not given in the spec** (§6 gives the MFBR only). The default per-class GFBR equals the
    MFBR (voice 0.128, gaming 20 Mbit/s); set `gfbr_bps` / `gfbr_flow_bps` to the testbed's QER values.
    This affects W-GBR and EDF-VC. **[align]**
25. EDF across classes: the candidate of a class is the head of the queue that the inner rule would pick
    (peek, no state change), before any dequeue-time drop. Ties go to class order. EDF + inner WRR is
    rejected (§11).
26. EDF-VC: the deadline is computed at enqueue. The per-flow virtual clock d_{n−1} advances only for
    packets that are actually enqueued (not for bucket, RED or tail drops). Best-effort keeps the PDB.

## Metrics (§9)

27. Reordering (RFC 4737) is computed on each flow's packets in **transmission (dequeue) order**, since
    the path after the qdisc is FIFO. Ordering by departure time would invent reorderings among packets
    started at the same instant under the link credit. Extent (RFC 4737 §4.2.2): e = i − j, where j is
    the first earlier receive index with a larger seq. Worst flow and class mean are reported.
28. Percentiles: the smallest x whose cumulative weight is ≥ q·total. They are given per packet and
    byte-weighted.
29. Throughput uses one duration for all classes: last event − first arrival, unless `duration_s` is
    passed.
30. The deadline-miss rate is computed for every class and flagged `latency_class` (voice, gaming).
    Misses = late + dropped (any cause), over sent (including bucket drops).
31. Loss from sequence numbers (sent − delivered unique seqs − still queued) is reconciled against the
    drop counters (`loss_reconciles`).
32. **Not implemented:** the per-flow-second SLA and β (§9 says "unchanged test", but its definition is
    not in SPEC.md).

## Invariants (checked on every run; InvariantError on violation)

- packets in = delivered + dropped + still queued (and the backlog counter equals the queued packets);
- every delivered packet's dequeue ≥ arrival, and every drop time ≥ arrival;
- link: for every pair i < j of transmissions, Σ_{k=i}^{j−1} 8L_k/C ≤ d_j − d_i + B_link. This follows
  from the §1 recurrence and is checked over all pairs in O(n) with a running minimum;
- per-queue buffer: checked at every enqueue and again by replaying occupancy from the output.

## Spec vs task: JSQ is not better than RR under the spec's pipeline

In the spec, a class's N_c queues share one non-preemptive, work-conserving link through the inner
rule. By Kleinrock's conservation law, every service order that does not use service times gives the same
mean wait. RR dispatch and JSQ-p dispatch (with inner RR) are both such orders, so their mean delay is
the same. Test 7 measures RR 1.9830 ms, JSQ-p 1.9840 ms and JSQ-b 1.9811 ms (ρ = 0.8). The classic
"JSQ < RR" holds for **independent** equal-rate servers: test 7(a2) drives a reference harness of 3
independent C/3 servers with this package's dispatch objects and gets RR 4.114 ms, JSQ-p 2.730 ms,
JSQ-b 2.584 ms. Under the spec, dispatch can therefore change delay only through size-aware orders
(JSQ-b, LQF, SPF), per-queue AQM/buffers, or reordering. It cannot change mean delay through load
balancing.
