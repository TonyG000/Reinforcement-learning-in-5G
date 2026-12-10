# Packet scheduler — glossary (updated 2026-10-11)

Related: [[Packet scheduler — status and handoff]] · [[Meeting 9 Oct 2026 — scheduler review and the plan after it]]

| term | meaning |
|---|---|
| UPF | User Plane Function: 5G core node forwarding user traffic; our scheduler runs in its kernel (BPF qdisc `pktsched`) |
| N3 | link UPF → base station (gNB); the scheduler orders packets on it |
| C | link capacity, 20 Mbit/s (6 Mbit/s in the voice-heavy mix), never changed within a test |
| wire rate | bits on the link incl. headers (payload + 86 B/packet). **Not reported in v3** (user's rule); rates = application data |
| offered load "0.8 × C" | traffic a class sends, as a fraction of C |
| 5QI | 3GPP QoS class code: voice 1, gaming 3, best-effort 9 |
| PDB / delay budget | Packet Delay Budget: voice 100 ms, gaming 50 ms, best-effort 300 ms (TS 23.501 Table 5.7.4-1) |
| PER | Packet Error Rate bound: voice 1 %, gaming 0.1 %, best-effort 10⁻⁶ |
| GFBR / MBR | guaranteed / maximum flow bit rate. v3: gaming GFBR 2.2 Mbit/s per flow (our choice: 8 × 2.2 + 4 × 0.128 < C); voice 0.128 (= the core's voice MBR; its GBR is 0.064); gaming MBR in the core 20 Mbit/s |
| within / above its guarantee | a flow sending ≤ / > its GFBR. Above it is legal (up to the MBR) but loses the delay promise (TS 23.501 §5.7.3.4); the v3 report's word "misbehaving" is to be replaced |
| miss | a packet lost, or delivered after its delay budget (late). Lost = never arrived or arrived > 5 s after sending |
| score | voice miss % + gaming miss % (the v3 ranking metric; best-effort judged by delivered rate) |
| gate | a configuration fails a test point if voice misses > 1 % or best-effort gets < 5 % of C while it has packets waiting (starvation) |
| differs | 95 % interval of the mean paired difference over reps excludes 0 and |gap| ≥ 0.5 pp |
| rep / paired | one fixed traffic pattern (seed) / configurations compared on identical patterns |
| pp | percentage points |
| baseline (default) | strict priority; 1 queue per class (no dispatch, no inner rule); arrival order; drop when full; no token bucket |
| outer rule | which class sends next: SP (strict priority voice > gaming > best-effort), WFQ (start-time fair queueing; weights W-GBR 2.6/88.0/9.4 %, W-PRIO 52.9/35.3/11.8 %, W-PDB 30/60/10 % — our mappings, 3GPP defines none), EDF across classes |
| queues per class | 1 per class (`1pc`), 4 per class (`4pc`), 1 per flow (`1pf`, ≤ 8) |
| dispatch | which queue of the class an arriving packet joins: RR, JSQ-p (fewest packets), JSQ-b (fewest bytes); **per packet** (every packet chooses) or **per flow** (chosen once at the flow's first packet, flow stays). LEW removed in v3 |
| inner rule | which queue of the chosen class sends: RR, LQF (largest queue first), OHOL (oldest head of line) |
| order inside a queue | FIFO (arrival), EDFSEND (deadline = send time + PDB, read from the packet header; new in v3), EDF (arrival + PDB; the old one), EDF-VC (virtual clock at GFBR) |
| drop policy | tail (drop when full), late-drop (drop head past its deadline), RED, CoDel (RFC 8289) |
| token bucket | two-colour policer: none / per flow (rate GFBR) / per class (Σ GFBR) / whole link (C); depth = zero-loss depth of the well-behaved traffic on held-out seeds + 20 % (gaming per flow 1.86 MB, class 31 kB, link 30 kB), never below the largest frame |
| climit | shared class buffer limit (new in v3): used when a well-behaved gaming frame does not fit a per-flow queue |
| class buffer | one delay budget at C: voice 872, gaming 88, best-effort 528 packets (6 Mbit/s: 256/24/144), split over the class's queues. **Not reported** in v3 tables (user's rule) |
| ooo_p | qdisc counter: packets queued ahead of an earlier arrival of the same queue (how often the order differs from arrival) |
| test points | gaming load sweep g0.70 / 0.80 / 0.90 / 1.10 (8 equal flows, 4 calls, best-effort tops up to 1.1 C); m2x / m4x (one gaming flow at 2× / 4× its GFBR, 7 at 0.8×); mixes gaming-heavy, best-effort-heavy, balanced, voice-heavy (6 Mbit/s link, 24 calls), gaming-only, voice-only at total 0.9 and 1.1 C |
| configuration id | `setup|inner|outer[-weights]|order|drop|bucket`, e.g. `4pc.RR-flow|OHOL|WFQ-gbr|FIFO|tail|none`; `S.full_name()` spells it out |
| T1–T5 | the theory items of the post-meeting plan (delay bounds, feasibility map, reduction lemma, adaptation-necessity, safe agent) — see the meeting note |

## Token-bucket delays (p95 of the well-behaved gaming flows, ms; simulator 10 reps, testbed 2 reps in brackets)
| outer / queues | none | per flow | per class | whole link |
|---|---|---|---|---|
| SP, 1 per class, 2× | 32.6 (29.3) | 15.6 (5.5) | 5.9 (5.6) | 5.0 (4.9) |
| SP, 1 per class, 4× | 43.9 | 4.7 | 6.4 | 6.7 |
| WFQ-GBR, 1 per flow RR, 2× | 11.2 | 7.5 | 7.5 | 5.4 |
| WFQ-GBR, 1 per flow RR, 4× | 11.6 | 5.8 | 6.6 | 5.9 |
Shared buckets lower delay by dropping (3.2 % / 9.0 % loss); the per-flow bucket lowers both delay and loss.
