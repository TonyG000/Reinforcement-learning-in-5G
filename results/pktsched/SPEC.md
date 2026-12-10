# Packet scheduler study — formal specification (frozen 2026-10-04, before any result)

The testbed is the primary evidence: the whole pipeline runs as a BPF qdisc at the root of UPF2's N3 interface
(`scripts/rl/bpfsched/`). The discrete-event simulator (`scripts/rl/pktsched/`) implements the same definitions and is
used for analytic verification and for sweeps larger than the testbed; it is never the headline. Changes to this file
after the first result are appended in §11 with a date and reason.

## 1. Objects

- **Flow** f: one UE's downlink stream (one UE = one flow on the testbed). Identified on N3 by the inner destination IP;
  a stock `tc` clsact egress filter (u32 on the inner IP, offset 60 from the outer IP header) writes the flow id into
  `skb->mark` before the root qdisc; the qdisc maps mark → (flow index, class).
- **Class** c ∈ {voice, gaming, best-effort} (K = 3), from the flow's QoS role. On the testbed a UE is given the voice or
  gaming role only if its dedicated QoS flow exists (QFI 2 / QFI 3 measured on N3 before the campaign); every UE has
  the default flow (QFI 1) and can carry best-effort.
- **Queues**: class c has N_c ≥ 1 queues. Buffer: class buffer B_c packets (voice 128, gaming 128, best-effort 1500),
  split evenly across the N_c queues (B_c / N_c each, rounded down, min 1). A packet arriving at a full queue is dropped
  (tail drop) unless the ordering policy says otherwise (§5).
- **Link**: non-preemptive, rate C (wire bits/s, counting the full N3 frame as the qdisc sees it), modelled by the qdisc
  itself: a packet of length L may start when now ≥ T_free; then T_free ← max(T_free, now − B_link) + 8·L / C with
  catch-up credit B_link = 2 maximum-size packet times (bounded burst, exact long-run rate).

## 2. Pipeline, in this order, per packet

1. **Classify** → (flow, class).
2. **Token bucket** (§6) at the configured placement: green → continue; red → dropped (two-colour; no PIR).
3. **Dispatch** (only if N_c > 1) → one of the class's queues (§3).
4. **Enqueue** into that queue under its **within-queue ordering** (§5).
At each dequeue opportunity (the link is free and something is queued):
5. **Outer rule** picks a class among the backlogged ones (§7).
6. **Inner rule** (only if N_c > 1) picks a queue of that class (§4).
7. The queue's head (per its ordering) is transmitted, unless the ordering's dequeue-time drop applies (§5).
If N_c = 1, steps 3 and 6 do not exist (no dispatch or inner-rule state is created).

## 3. Dispatch (N_c > 1)

- **RR**: a per-class counter; packet k of the class goes to queue k mod N_c.
- **JSQ-p** / **JSQ-b**: the queue with the fewest packets / bytes; ties → lowest queue index.
- **LEW** (least expected wait): the queue minimising queued bytes / r_q, where r_q is the queue's measured service rate
  (EWMA, time constant 100 ms, of the bytes the inner rule served from q, floored at 1 % of C to avoid division by 0);
  ties → lowest index. LEW = JSQ-b whenever all queues of a class are served at the same rate.
- **Granularity**: per packet (each packet chooses), and as a reference per flow (a flow chooses once, by the same rule,
  at its first packet, and keeps that queue). Per-packet dispatch can reorder a flow's packets; reordering is reported.
- Not used: fill-queue-1-first (underutilisation, excluded by the task).

## 4. Inner rule (N_c > 1)

- **RR**: next non-empty queue after the last served one (per class pointer).
- **LQF**: the queue with the most queued bytes; ties → lowest index.
- **OHOL**: the queue whose head packet has the earliest enqueue time; ties → lowest index.
- **WRR** (only to create unequal per-queue service rates for the LEW test): deficit round robin with fixed weights.

## 5. Within-queue ordering

Each queue is a red-black tree ordered by a key, then by the global arrival sequence number (stable):
- **FIFO**: key = arrival sequence.
- **EDF**: key = deadline d (§8).
- **SPF**: key = packet length.
Optional add-ons (each a separate configuration):
- **EDF-drop**: at dequeue, a head packet whose deadline has passed is dropped (counted as a deadline drop) and the next
  head is considered (latency classes only).
- **RED** (Floyd & Jacobson 1993): drop at enqueue with probability rising linearly from 0 to max_p = 0.1 as the EWMA
  queue length (weight 0.002) goes from min_th = 25 % to max_th = 75 % of the queue's buffer; forced drop above max_th.
- **CoDel** (RFC 8289): target 5 ms, interval 100 ms, sojourn-time-based dequeue drop, standard control law.

## 6. Token bucket (two-colour, single rate)

- State per bucket: rate CIR (wire bits/s), depth CBS (bytes), tokens, last update. A packet of length L is green iff
  tokens ≥ L after refill (tokens ← min(CBS, tokens + CIR·Δt / 8)); green consumes L tokens. No PIR.
- **Placement**: per flow (one bucket per flow), per class (one per class, shared by its flows), link (one for all).
- **Rates for the placement comparison**: per-flow rate r_f = the flow's MFBR for GBR flows (voice 0.128, gaming 20
  Mbit/s, as the UPF's QER) and, for best-effort, the PCF-set rate (default: (C − mean GBR demand) / n_BE); a class
  bucket gets Σ r_f over its flows, the link bucket Σ r_f over all flows; CBS = 50 ms of the bucket's rate. Equal total
  token rate across placements, so the comparison measures placement, not rate.
- **PCF interface**: `set_bucket(placement, target_id, cir_bps, cbs_bytes)` updates one bucket in place (a BPF map
  write); it takes effect for the next packet.

## 7. Outer rule

- **SP**: voice > gaming > best-effort.
- **WFQ**: start-time fair queueing across classes (Goyal, Vin & Cheng 1996): class tags S_c, F_c; on serving a packet
  of length L from class c: F_c ← S_c + L / w_c, and if c stays backlogged S_c ← max(V, F_c); a class becoming
  backlogged gets S_c ← max(V, F_c); V = the start tag of the packet in service; serve min S_c (ties → class order).
  Weights (3GPP defines no scheduler weights; three mappings from 5QI parameters are tested):
  - **W-GBR**: w_c = (Σ GFBR of class c) / C for voice and gaming, best-effort gets the remainder (≥ 5 %);
  - **W-PRIO**: w_c ∝ 1 / Default Priority Level (5QI 1: 20, 5QI 3: 30, 5QI 9: 90);
  - **W-PDB**: w_c ∝ 1 / PDB (100, 50, 300 ms).
- **EDF across classes**: the class whose candidate head (the packet the inner rule and ordering would send next) has the
  earliest deadline.

## 8. Deadlines

- A packet's deadline is enqueue time + its class's **Packet Delay Budget** from 3GPP TS 23.501 Table 5.7.4-1: voice
  (5QI 1) 100 ms, gaming (5QI 3) 50 ms, best-effort (5QI 9) 300 ms. The PDB bounds the delay between the UE and the UPF
  terminating N6, which is exactly the path measured (PC2 → UPF → gNB → UE), so the full PDB applies.
- **Rate-bound alternative (EDF-VC)**: d_n = max(a_n, d_{n−1}) + L_n / GFBR_f for GBR flows (virtual clock, Zhang 1990),
  so EDF enforces the guaranteed rate; best-effort keeps the PDB deadline.
- A **deadline miss** is a latency-class packet delivered with one-way queueing delay > PDB, or dropped (any cause);
  both parts are reported separately.

## 9. Metrics (per class, per run, from the UE-side sequenced measurement + qdisc counters)

- delay: mean, p50, p95, p99 of one-way queueing delay of delivered packets (byte-weighted and per packet);
- throughput: delivered payload Mbit/s; drops: bucket / buffer / AQM / deadline (from qdisc counters) and end-to-end loss
  (sequence numbers); the two must reconcile;
- deadline-miss rate (latency classes): late + dropped, over sent;
- reordering: RFC 4737 reordered share and extent ≥ 3 share, per flow (worst flow and class mean);
- per-flow-second SLA (unchanged test) and β = bad ÷ active guaranteed flow-seconds.

## 10. Experimental protocol

- Traffic is generated from a per-(scenario, seed) schedule fixed in advance and replayed identically for every
  configuration (common random numbers); every comparison is paired, rep by rep.
- Testbed: ≥ 5 reps per cell for headline comparisons; a difference counts only if it has the same sign on every rep and
  is ≥ 0.5 pp (rates/shares) or ≥ 1 ms (delays) on each; results per load regime, never averaged across regimes.
- Validity: tc/qdisc rate never above C (1 %); senders complete; no UPF restart; qdisc conservation
  (enqueued = dequeued + dropped + backlog); end-to-end loss = qdisc drops + path loss within 0.5 %; node idle.
- Verification before experiments: the qdisc's decision log (audit mode) is replayed by an independent checker that
  recomputes every enqueue/dequeue decision from the logged state.

## 11. Changes after freezing

- 2026-10-04 (before any result, while implementing): **LEW service-rate estimate** made exact: per queue, on every packet
  served from it, svc_B ← svc_B·max(0, 1 − Δt/τ) + L (Δt since the queue's last service, τ = 100 ms); r_q = max(svc_B/τ,
  1 % of C) when compared, with svc_B decayed to the comparison time by the same factor. **RED** keeps the standard
  per-queue count since the last drop: p_a = p_b / (1 − count·p_b); the average is updated at every arrival with the
  instantaneous queue length (no idle-time correction). **CoDel** drops at most one packet per dequeue attempt, then the
  scheduler re-selects (class and queue) for the next packet. **EDF across classes is not combined with inner WRR.**
  **Unmatched traffic** (no flow mark, e.g. GTP-U echo) is best-effort flow 0.
- 2026-10-04 (before any testbed result; the qdisc had not yet carried traffic): **testbed scenario and bucket rates
  fixed.** Link C = 20 Mbit/s (wire). Flows: 4 voice (50 packets/s, 200 B payload = 286 B on the wire, GFBR 128 kbit/s),
  4 gaming (60 frames/s from the cloud-gaming trace, mean 2.5 Mbit/s payload per flow, fragments of ≤ 1300 B payload,
  GFBR 3.2 Mbit/s wire = 1.2 × mean wire rate), 6 best-effort (Poisson, 1300 B payload, rate weights 3:1:1:1:1:1).
  The tunnel MTU is 1400 B, so payloads above 1372 B are impossible; 1300 B is used. Two load regimes, by offered wire
  rate / C: light ρ = 0.70, overload ρ = 1.25 (best-effort volume is what changes). **Bucket rates for the placement
  comparison (replaces the MFBR rule in §6):** r_f = GFBR_f for voice and gaming, r_f = (C − Σ GFBR) / n_BE for each
  best-effort flow, so Σ r_f = C; class bucket = Σ r_f of its flows; link bucket = C; CBS = 50 ms of the bucket's rate.
  Reason: with MFBR (gaming 20 Mbit/s per flow) every class and link bucket would exceed C and never bind, which would
  make the granularity comparison degenerate. WFQ weight W-GBR therefore = (voice 2.56 %, gaming 64 %, best-effort
  33.44 %); W-PRIO = 9 : 6 : 2; W-PDB = 3 : 6 : 1. N_c = 4 for gaming and best-effort in the dispatch / inner-rule
  experiments (voice keeps N = 1); buffers split per §1. Per run: 3 s near-idle pre-phase (one small packet per flow
  every 20 ms; gives each flow's one-way-delay floor on an idle link), 2 s warm-up, 30 s measured, all from one
  per-(regime, rep) schedule replayed identically for every configuration.
- 2026-10-04: **EDF within a per-class queue with the PDB deadline is FIFO by construction** (deadline = arrival + a
  per-class constant is monotone in arrival time). It is still run, as a check that it reproduces FIFO; the ordering
  comparison that can differ inside a class is FIFO vs EDF-VC vs SPF.
- 2026-10-04 (after the first SIMULATOR results, before any testbed result): **third load regime "gbr-overload"**:
  gaming mean 4.0 Mbit/s payload per flow (4 flows ≈ 17.8 Mbit/s wire = 0.89 C, so the mean fits the link and the
  trace's bursts do not), voice unchanged, best-effort filling to ρ = 1.25. Reason: in "light" and "overload" voice + gaming stay below C, so under SP no within-class policy (ordering,
  add-ons, dispatch, inner rule) can change anything for the latency classes; the simulator confirmed it (every voice /
  gaming delay difference < 1 ms except reordering). The new regime is the one where the gaming class itself exceeds its
  service, which Tasks 2–4 need in order to test anything for a latency class. Nothing else changes.
- 2026-10-04 (after the first SIMULATOR results, before any testbed result): **per-flow dispatch tie-break.** At
  per-flow granularity a flow's queue is chosen at its first packet; ties of JSQ-p / JSQ-b / LEW now go to the queue
  with the fewest flows already assigned, then the lowest index (per-packet dispatch keeps "lowest index"). Reason: the
  simulator showed every flow's first packet arrives with all queues empty (the near-idle pre-phase), so the frozen tie
  rule sent EVERY flow to queue 0: per-flow JSQ / LEW became one queue with a quarter of the class buffer, and their
  lower delay was a smaller-buffer effect, not a dispatch effect. Same change in the qdisc, the simulator and the checker.
- 2026-10-04 (after the first SIMULATOR results, before any testbed result): **loss timeout.** A packet counts as
  delivered only if it arrives within 5 s of being sent; otherwise it is lost (testbed and simulator alike; the UE-side
  meter listens 5.5 s past the last send, so every packet's 5 s window is observed). Reason: under gbr-overload SP
  leaves best-effort packets in the 1500-packet buffer for up to ~18 s; without one fixed timeout the testbed (whose
  meter stops) and the simulator (which drains every queue) would count those packets differently.
- 2026-10-05 (after the testbed campaign; found by the testbed-vs-simulator comparison): **OHOL exact-time ties** are
  broken by arrival order, not queue index. In the simulator the fragments of one gaming frame share one timestamp, so
  "lowest index" scrambled them (55 % reordering), while on the testbed they arrive nanoseconds apart and OHOL keeps
  them in order (0 %). Arrival order is what "earliest enqueue time" means at the qdisc's ns resolution. Simulator only;
  the qdisc already behaves this way.
- 2026-10-05 (after the testbed campaign; found by the testbed-vs-simulator comparison): **the qdisc's CoDel now follows
  RFC 8289 exactly**, as the simulator always did. The first qdisc version capped the control law at count = 256 (drop
  spacing never below interval/16, so overload drops saturated at ~160/s), restored count on re-entry as count − 2
  instead of count − lastcount, and advanced drop_next even when the next packet ended the dropping state. The
  checker had mirrored those choices, so the audit could not see them. The 15 CoDel cells were re-run; the old rows are
  kept, marked superseded.
- 2026-10-05 (after the testbed campaign; root cause of the "data-path stalls"): **unmatched traffic is no longer
  best-effort flow 0; it goes to a control FIFO served before every class** (link time only, no bucket, no class state,
  limit 256 packets). Reason: the UPF's own ARP probes for the gNB leave through n3 and so through the scheduler; as
  best-effort they waited behind seconds of best-effort backlog whenever gaming starved best-effort (gbr-overload,
  and overload under some configurations). The kernel's neighbour entry then failed, and while it re-resolved, every flow lost
  packets for exactly 1.000 s (the ARP retransmit time) BEFORE the qdisc, with no interface counter recording it.
  Measured signature: 59 % of gbr-overload rep-3 attempts, ~0 % in light load, one simultaneous 1.000 s blackout per
  hit run, period ≈ the 30 s ± 50 % ARP reachable-time timer. Runs hit by it were already excluded by the validity
  check; the valid runs carried only a handful of these packets in the best-effort class.
- 2026-10-05 (gaming-load sweep, Task 1, before any sweep result was analysed): **"node idle" validity gate raised
  from 1-minute load ≤ 0.35 × cores (11.2) to ≤ 0.6 × cores (19.2).** Reason: another user's training jobs (8
  single-core processes) keep the load at ~11.5 for hours. The old threshold came from a load of 40 on 32 cores (radio
  emulator delayed every flow by ~550 ms, D10); 19.2 leaves ≥ 12 cores idle. Each run now records the host load
  (meta.json host_loadavg), and the sweep analysis reports whether voice delay under SP depends on it.
- 2026-10-05: the per-class Jain fairness index of best-effort is undefined (reported as NaN) when every flow of the
  class is fully starved (0/0); it crashed the analysis of 31 runs at gaming 1.25 C, which were re-analysed from
  their saved raw data, not re-run.
- 2026-10-07 (plan v3, approved by the user; before any v3 result): **new within-queue order EDF-by-send-time**
  (`ORD_EDFSEND`): deadline = the packet's own send time (read by the qdisc from our payload header: flow id, sequence,
  send ns, 72 bytes after the outer IP header) + the class PDB, mapped to the host's monotonic clock with the run's measured
  PC2 clock offset (`send_base_ns`). If the header cannot be read or its flow id differs from the mark, the deadline falls
  back to arrival + PDB and `n_sendmiss` counts it. The existing EDF (arrival + PDB) and EDF-VC (virtual clock) are kept and
  named separately. New counter `ooo_p`: packets queued ahead of an earlier arrival of the same queue (how often the order
  differs from arrival order). The checker accepts the logged send-time deadline if it lies within [arrival + PDB − 1 s,
  arrival + PDB + 20 ms] (the send time is not in the audit record).
- 2026-10-07 (plan v3): **optional shared class buffer limit** (`climit`): one packet limit for all queues of a class instead
  of per-queue limits. Used only when the largest frame of a well-behaved gaming flow does not fit in one per-flow queue
  (user rule; the misbehaving flow is excluded from the test because its frames not fitting is the intended policing).
  Same change in the simulator and the checker.
- 2026-10-07 (plan v3): **scenario and parameters of the v3 study** (scripts/rl/ps_study3.py): gaming GFBR 2.2 Mbit/s per flow
  (8 flows: Σ GFBR incl. 4 voice = 18.1 < 20 Mbit/s); class buffers = the class's delay budget at the full link rate,
  rounded down to split evenly (20 Mbit/s: voice 872, gaming 88, best-effort 528 packets; 6 Mbit/s: 256 / 24 / 144);
  best-effort offered so that the total is 1.1 C (never below 0.1 C); queue setups 1 per class / 1 per flow (≤ 8 per class) /
  4 per class; LEW removed; token buckets police voice and gaming only (best-effort unpoliced, except by the whole-link
  bucket), rate = GFBR (flow) / Σ GFBR (class) / C (link), depth = zero-loss depth of the bucket's well-behaved traffic on
  held-out seeds 6–15, +20 %, never below the largest frame (decisions/council-transcript-20261007-token-bucket.md).
- 2026-10-07 (plan v3): **ranking rule** (fixed before any v3 run): per test point, a configuration fails if voice misses
  (late or lost) > 1 % or best-effort, while backlogged, receives < 5 % of the link; passing configurations are ranked by
  voice miss % + gaming miss %; best-effort is judged by its delivered rate. Two configurations differ only if the 95 %
  interval of their mean paired difference excludes 0 and the gap is ≥ 0.5 pp; every final claim rests on 5 reps.
- **2026-10-13 (tool, not the qdisc):** `psctl <pin> progstats` added — read-only; prints run count and total run time
  (ns) of every loaded BPF program named `ps_*` (the qdisc's enqueue/dequeue struct_ops programs), from
  `bpf_obj_get_info_by_fd`. Needs `kernel.bpf_stats_enabled=1`. Used for the processing-cost measurement (cost per packet
  of each configuration). The qdisc object `pktsched.bpf.o` is unchanged; psctl's change re-triggers `install()` once
  because `obj_sha()` hashes psctl too.
- **2026-10-13 (qdisc + simulator): outer rule EDFV = voice first, then earliest deadline first between gaming and
  best-effort** (`OUTER_EDFV = 3`; `outer_pick` returns voice whenever voice has a packet, otherwise the EDF loop runs
  over the other classes; simulator `OuterEDFVoiceFirst`, outer `"edfv"`; driver name "EDFV"). Why: on the testbed (13 Oct,
  coverage campaign) plain EDF across classes lost 35–47 % of voice: under overload EDF holds voice packets just under
  their 100 ms deadline (44–54 % of delivered voice within the last 10 ms), and real timing noise pushes them over; the
  simulator, without that noise, showed 21–28 %. EDFV keeps EDF's gaming-vs-best-effort order (the 1.64 pp gain at gaming
  1.1 of the link is unchanged in the simulator) with voice's strict-priority bound. The existing outer rules are unchanged.
  The new object is built to `bpfsched/staging/` and installed only after the 13 Oct cost and confirmation campaigns.
- **2026-10-13 (simulator only; the qdisc is the reference): drop-late semantics aligned with the qdisc.** At dequeue the
  qdisc drops ONE late head, then re-runs the outer rule and the inner rule (its `inner_pick(commit=true)` has already moved
  the round-robin pointer past that queue). The simulator dropped every late head of the selected queue and sent the next
  packet from the same queue. Found by an audit replay (the qdisc's logged arrivals fed to the simulator): with 4 queues per
  class + round robin + drop-late, 68 % of voice decisions agreed (testbed 863 voice drops, simulator 617); after the fix
  97.1 % (863 vs 883); 1 queue per class 99.3 %. `EdfDropQueue.dequeue` now returns DROPPED after one drop and
  `InnerRule.dropped(q)` advances the round-robin pointer. Every simulator result with drop-late and several queues per class
  produced before this change is superseded (exhaustive truth recomputed for the 792-configuration space).
