# Exact values and formulas for Sections III and IV, read from the code (5 Nov 2026)

*Sources: simulator `scripts/rl/pktsched/` (config.py, sim.py, queues.py, inner.py, dispatch.py, outer.py, bucket.py), eBPF scheduler `scripts/rl/bpfsched/pktsched.bpf.c` and `pktsched_shared.h`, study code `overnight7/multi.py`, `train7.py`, `live7.py`, `fqi_env.py`, `rl_env7.py`, `scripts/rl/ps_testbed.py`. Computed numbers (items 7 to 9) come from `overnight7/multi.py`'s traffic generator, the stored testbed runs under `results/v7/testbed/runs/` and `results/v7/sweep.jsonl`; the scripts that produced them are recorded in the session log. Where the simulator and the eBPF scheduler differ, both are stated.*

---

## 1. Link rate, packet size, queue capacity

**Link rate C.** 20 Mbit/s of wire bits in both. In the simulator `SimConfig.C_bps = 20e6`; a packet of L wire bytes occupies the link for 8L/C with a catch-up credit B_link = 2 × 1514 × 8 / C = 1.21 ms (the shaper may run at most that far ahead). On the testbed the eBPF qdisc on the UPF's N3 interface enforces the same rate itself (`rate_bps = 20 000 000`, `credit_ns = 1 211 200`): it is a software rate shaper inside the scheduler, not a physical link limit, so the UPF's own scheduler is the bottleneck by construction. The qdisc measures `qdisc_pkt_len(skb)`, the N3 frame length.

**Packet size on the wire.** The N3 frame is payload + 86 bytes (Ethernet 14, outer IP 20, UDP 8, GTP-U 16, inner IP 20, inner UDP 8); the payload carries a 16-byte study header (flow id, sequence, send time). Maximum payload 1300 B, so L_max = 1386 B; voice and push-to-talk packets are 200 B payload = 286 B on the wire. The simulator's `l_max_bytes` constant for credit and quanta is 1514 (Ethernet MTU frame), which is also the value the testbed harness programs into `credit_ns` and the DRR quantum; it is not a packet size that occurs.

**Queue capacity (drop-when-full) is in packets.** Class buffer B_c = floor(PDB3GPP_c × C / 8 / L_c), rounded down to a multiple of 8 (24 for best effort), where PDB3GPP_c is the 3GPP packet delay budget and L_c the class's wire packet size (286 B for voice classes, 1386 B otherwise), i.e. the number of packets the class can hold for one 3GPP budget at line rate:

| class | 3GPP PDB | B_c (packets) | per-queue limit, one queue per flow (1pf) | per-queue limit, four queues (4pc) |
|---|---|---|---|---|
| push-to-talk | 75 ms | 648 | 648 (1 flow) | 162 |
| voice | 100 ms | 872 | 218 (4 flows) | 218 |
| gaming | 50 ms | 88 | 22 | 22 |
| conversational video | 150 ms | 264 | 132 (2 flows) | 66 |
| buffered video | 300 ms | 536 | 268 | 134 |
| TCP buffered | 300 ms | 536 | 268 | 134 |
| interactive gaming | 100 ms | 176 | 88 | 44 |
| best effort | 300 ms | 528 | 176 (3 flows) | 132 |

Per-queue limit = max(1, floor(B_c / N_c)) with N_c the class's queue count (`1pc`: 1; `1pf`: min(8, flows of the class); `4pc`: 4). When one video or gaming frame contains more packets than the per-queue limit, the class uses one shared limit B_c over all its queues instead (`climit`); for the testbed table this is not triggered (largest frame: gaming 8 packets, conversational video 21, buffered video 29, all below the limits). Tail drop happens at enqueue when the chosen queue (or the class under a shared limit) holds `limit` packets. The eBPF qdisc also has a 256-packet control FIFO for unmatched traffic (ARP, GTP-U echo), served ahead of every class.

## 2. WFQ implementation and weights

**Implementation: start-time fair queueing (STFQ, Goyal, Vin and Cheng 1996) across the eight classes, with integer tags**, identical in the simulator and the eBPF code: every class keeps a start tag S_c and a finish tag F_c; the scheduler serves the backlogged class with the smallest S_c (ties by class index, i.e. 3GPP priority order). On serving a packet of L bytes from class c: V ← S_c (virtual time = start tag of the packet in service), F_c ← S_c + L × 10^6 / w_c (integer division), and if c stays backlogged S_c ← max(V, F_c). A class that becomes backlogged gets S_c ← max(V, F_c). One difference: when the whole scheduler was idle the simulator sets V ← max_c F_c (Goyal et al.) while the eBPF code keeps its V; the next class to arrive gets S = max(V, F) in both, so the difference only affects the first packets after an idle period. There is no DRR or byte quantum in the outer rule.

**Weights** (`pktsched/outer.py: float_weights`, then `integer_weights`), computed for the mix's flows and installed with the configuration (`live7.kv7` writes `wfq_w`):

- `WFQ-gbr`: for a GBR class (push-to-talk, voice, gaming, conversational video, buffered video) w_c = max(Σ_{f∈c} GFBR_f / C, 0.01); the non-GBR classes (TCP buffered, interactive gaming, best effort) share max(1 − Σ_GBR w_c, 0.05) equally.
- `WFQ-prio`: w_c = 1 / priority level, with the 3GPP priority levels 7, 20, 30, 40, 50, 60, 70, 90.
- `WFQ-pdb`: w_c = 1 / budget_c with the UPF delay budget in seconds (15, 20, 20, 30, 60, 60, 20, 300 ms).
- Integer tags: w_c^int = max(1, round(1000 × w_c / Σ w)) (per-mille), used in L × 10^6 / w_c^int.

For the balanced mix at intensity 1.0 (GFBR sums: push-to-talk 0.128, voice 0.512, gaming 5.828, conversational video 4.857, buffered video 3.886 Mbit/s):

| weights | ptt | voice | gaming | cvideo | bvideo | tcp | igame | be |
|---|---|---|---|---|---|---|---|---|
| WFQ-gbr (float) | 0.010 | 0.026 | 0.291 | 0.243 | 0.194 | 0.079 | 0.079 | 0.079 |
| WFQ-gbr (integer) | 10 | 26 | 291 | 243 | 194 | 79 | 79 | 79 |
| WFQ-prio (integer) | 456 | 160 | 106 | 80 | 64 | 53 | 46 | 35 |
| WFQ-pdb (integer) | 233 | 174 | 174 | 116 | 58 | 58 | 174 | 12 |

Strict priority (`SP`) serves classes in the fixed order push-to-talk, voice, gaming, conversational video, buffered video, TCP buffered, interactive gaming, best effort (`sp_order` 0..7).

## 3. Inner rules and four-queue dispatch

**Inner rules (which of a class's queues to serve), one packet per decision, no byte quantum:**

- `RR`: a per-class pointer; the next non-empty queue after the last served one is served; the pointer then moves past it (also when the served head turns out to be a late packet that is dropped).
- `LQF`: the queue with the most queued **bytes** (`len_b`); ties to the lowest queue index.
- `OHOL`: the queue whose head packet has the earliest enqueue time (oldest head of line); exact-time ties go to the earlier arrival (lower sequence), which matters because the packets of one video frame share one send timestamp.
- (A deficit round robin with a 1514-byte quantum exists in the code but is not part of the 528 configurations.)

**Dispatch (which queue an arriving packet joins when N_c > 1):**

- `RR`: packet k of the class goes to queue k mod N_c (per-class counter).
- `JSQP`: the queue with the fewest queued packets; `JSQB`: the fewest queued bytes; ties to the lowest index.
- Granularity `pkt`: every packet chooses. Granularity `flow`: a flow chooses once, at its first packet, and keeps that queue; ties of the rule go to the queue with the fewest flows already assigned, then lowest index. (The flow-to-queue map is reset when the queue count of the class changes at a re-install.)
- Layout `1pf` (one queue per flow) is implemented as `JSQP` with flow granularity over min(8, flows) queues, so with at most 8 flows per class every flow gets its own queue. Layout `1pc` has one queue and no dispatch or inner rule.

## 4. Drop-late: checked at dequeue

The deadline of a packet is set at enqueue: deadline = enqueue time + budget_c (UPF budget, e.g. 20 ms for gaming). Queues are FIFO (ordering key = arrival sequence) in all 528 configurations. With `late` (EDF-drop add-on, applied to every class except best effort), the check happens **at dequeue**: when the outer rule has picked a class and the inner rule a queue, the head is removed; if now > deadline the packet is dropped (counted `drop_dl`) and the scheduler re-selects from scratch (outer rule, then inner rule); one such drop per selection, at most 16 consecutive drops per dequeue call before the qdisc reschedules itself. A packet dequeued after its deadline would count as late (`late_p`), but with `late` on it is dropped instead, so under drop-late the late-or-lost of a class is its drops. With `tail` the only drop is at enqueue when the queue is full; packets then wait as long as the queue takes, and are counted late at dequeue when now > deadline (delivered late also counts as late-or-lost in the score). Best effort never uses drop-late (not a latency class), so its queueing delay is unbounded below its 528-packet buffer.

## 5. Token bucket: depth and the fate of non-conforming packets

Two-colour single-rate bucket per flow (`flow`) or per class (`class`), applied at enqueue before dispatch, for GBR classes only (non-GBR flows pass). CIR = the guaranteed rate: per flow GFBR_f, per class Σ GFBR_f over the class's flows. Tokens refill at CIR, capped at the depth CBS; a packet of L bytes is green and consumes L tokens if tokens ≥ L. The eBPF code keeps tokens in units of 10^-9 byte in integer arithmetic; the simulator in float with a 10^-9-byte slack.

**A non-conforming packet is dropped at enqueue** (`DROP_TB` / `CAUSE_BUCKET`). It is not demoted or served last; there is no yellow queue. (An earlier draft of the methodology said "served last"; that was wrong and is corrected.)

**Depth CBS** (`multi.depths`): for each GBR class, the reference traffic is the mix's compliant flows sent at 0.8 × GFBR for one 35-s run; the zero-loss fluid backlog of that traffic served at exactly its guarantee is computed (max over time of arrivals minus service); CBS = max(1.2 × that backlog, the largest frame in bytes). Per flow: the worst flow of the class served at GFBR_f; per class: the aggregate of the class served at Σ GFBR_f. For balanced at intensity 1.0: push-to-talk 343 B, voice 343 B per flow / 669 B per class, gaming 1,032,586 B per flow / 85,951 B per class (the gaming trace is bursty at the frame level and the per-flow fit is dominated by its worst flow), conversational video 32,505 / 43,908 B, buffered video 47,540 / 51,031 B. Buckets are installed per flow id (indices 1..63) or per class (indices 64..71) with the configuration.

## 6. Observation: windows and normalisation

**Testbed (deployed controller, `live7.py`).** The scheduler's counters (per class and per flow: enqueued and dequeued packets and bytes, late and dropped counts, queued bytes per queue) are read every 0.5 s through one long-lived exec of `psctl stats`. At every decision (every 10 s) the controller computes per-flow offered rates over the last **30 s** (`OBS_S`): Σ enqueued bytes between consecutive samples in the window × 8 / window length; sample pairs across a re-install (counters reset) are skipped, so a window can span a switch. From these rates `train7.state_feats` builds the 19 traffic features: achieved QoS load = Σ rates of the seven non-best-effort classes / C; per-class offered load = Σ rates of the class / C (8); per-class flow count / 8 (8, from the SMF's rules, constant in a run); heavy flag = 1 if the largest gaming flow exceeds 1.8 × the median of the other gaming flows (with at least two gaming flows); largest gaming flow rate / C. Then 21 one-hot features of the installed configuration (8 layouts, 4 inner, 4 outer, 2 drop, 3 bucket), then 8 numbers: queued bytes per class from the **latest 0.5-s sample** (sum over the class's queues) / 10^5. Total 48. The decision is installed immediately (deep RL arms) and the reward of that decision is the SLA penalty of the **next 10-s window** (so the testbed's reward window is 10 s while its rate window is 30 s).

**Simulator (`fqi_env.py`, used for training and evaluation).** The same 48 numbers, but the per-flow rates are the bytes that arrived in the **10-s window just completed** × 8 / 10 s, and queued bytes are read at the decision instant. So the simulator's load features average over 10 s where the testbed's average over 30 s; everything else is identical. The reward is 1 − P/315 with P the next 10-s window's penalty (training signal only); windows count a packet in the window of its arrival; a packet still queued at the end of the window counts as lost for that window.

**Normalisations:** loads by C; counts by 8; queued bytes by 10^5 B; one-hot features are 0/1; no further scaling inside the networks (stable-baselines3 MlpPolicy without observation normalisation).

## 7. Per-class traffic at intensity 1.0 on the testbed table

How rates scale (`multi.mix`): voice and push-to-talk are constant, 50 packets/s of 200 B payload = 114.4 kbit/s on the wire per flow (GFBR 128 kbit/s). The elastic QoS load is ρ × C − (n_ptt + n_voice) × 114.4 kbit/s, split by the distribution's shares among gaming, conversational video, buffered video, TCP buffered and interactive gaming, then equally among the class's flows; the guaranteed rate of a GBR flow is its rate at ρ = 1.0 (so above 1.0 every flow exceeds its guarantee by the factor (ρC − fixed)/(C − fixed)); the balanced mix's heavy gaming flow sends 2 × its guarantee at every ρ. Best effort fills to 1.1 C: total BE = max(0.1 C, 1.1 C − offered QoS load), shared by the 3 BE flows (2.0 Mbit/s total at ρ = 1.0, i.e. 0.67 Mbit/s per flow). Measured over the 30-s measurement window of the generator (one seed), wire bits:

| distribution | class | flows | mean per flow (Mbit/s) | GFBR per flow | packets/s per flow | peak 1-s rate per flow | peak 100-ms rate per flow | largest burst (bytes in one frame) |
|---|---|---|---|---|---|---|---|---|
| balanced | push-to-talk | 1 | 0.114 | 0.128 | 50 | 0.114 | 0.137 | 286 |
| balanced | voice | 4 | 0.114 | 0.128 | 50 | 0.117 | 0.137 | 286 |
| balanced | gaming (incl. the 2× heavy flow) | 4 | 1.821 (total 7.284) | 1.457 | 192 | 4.210 | 5.334 | 10,972 |
| balanced | conversational video | 2 | 2.429 | 2.429 | 232 | 2.766 | 5.014 | 28,346 |
| balanced | buffered video | 2 | 1.940 | 1.943 | 185 | 2.405 | 5.905 | 39,969 |
| balanced | TCP buffered | 2 | 0.992 | none | 89 | 1.198 | 2.218 | 1,386 |
| balanced | interactive gaming | 2 | 1.457 | none | 157 | 1.878 | 2.311 | 4,918 |
| balanced | best effort | 3 | 0.671 | none | 60 | 0.887 | 1.885 | 1,386 |
| gaming-heavy | gaming | 4 | 2.310 | 2.429 | 234 | 3.603 | 4.445 | 9,162 |
| gaming-heavy | conversational video | 2 | 1.943 | 1.943 | 188 | 2.211 | 3.998 | 22,731 |
| gaming-heavy | buffered video | 2 | 1.456 | 1.457 | 142 | 1.804 | 4.434 | 29,998 |
| gaming-heavy | TCP buffered | 2 | 0.504 | none | 45 | 0.621 | 1.331 | 1,386 |
| gaming-heavy | interactive gaming | 2 | 0.970 | none | 111 | 1.232 | 1.465 | 3,171 |
| video-heavy | gaming | 4 | 0.972 | 0.971 | 114 | 2.452 | 3.399 | 12,375 |
| video-heavy | conversational video | 2 | 3.400 | 3.400 | 320 | 3.873 | 7.019 | 39,695 |
| video-heavy | buffered video | 2 | 2.914 | 2.914 | 273 | 3.611 | 8.887 | 60,222 |
| video-heavy | TCP buffered | 2 | 0.992 | none | 89 | 1.198 | 2.218 | 1,386 |
| video-heavy | interactive gaming | 2 | 0.486 | none | 58 | 0.617 | 0.732 | 1,628 |
| voice-video | push-to-talk / voice | 2 / 6 | 0.114 | 0.128 | 50 | 0.117 | 0.137 | 286 |
| voice-video | gaming | 2 | 1.363 | 1.431 | 148 | 2.002 | 2.368 | 6,382 |
| voice-video | conversational video | 3 | 2.227 | 2.227 | 214 | 2.538 | 4.589 | 28,231 |
| voice-video | buffered video | 3 | 1.590 | 1.590 | 154 | 1.971 | 4.827 | 32,741 |
| voice-video | TCP buffered | 2 | 0.976 | none | 88 | 1.209 | 2.218 | 1,386 |
| voice-video | interactive gaming | 2 | 1.433 | none | 155 | 1.844 | 2.268 | 4,837 |

Voice, push-to-talk, TCP buffered and best effort rows of the other distributions equal the balanced ones. The balanced mix's achieved QoS load at ρ = 1.0 is 1.073 because of the heavy flow; the other three are 1.000.

**Packet sizes (wire bytes, balanced ρ = 1.0).** Voice classes: 286 B constant. Gaming: mean 1187, median 1386, 70 % full 1386-B fragments (frame tails are smaller). Conversational video: mean 1309, 88 % full. Buffered video: mean 1307, 87 % full. Interactive gaming: mean 1160, 64 % full. TCP buffered and best effort: 1386 B always (Poisson arrivals of full packets). Frame models: gaming and interactive gaming replay the cloud-gaming trace at 60 frames/s scaled to the target rate; conversational video 30 frames/s and buffered video 25 frames/s with lognormal frame sizes (σ 0.35 and 0.50, mean 1), each frame fragmented into ≤ 1300-B payloads sent at the same timestamp; "largest burst" above is the largest such frame.

## 8. Maximum queueing delay per window

**Simulator** (balanced, one 30-s measurement window per intensity split into three 10-s windows; queueing delay = dequeue − arrival, excluding the packet's own serialisation; max over the window, with the window-to-window range):

| intensity | configuration | ptt | voice | gaming (20) | cvideo (30) | bvideo (60) | tcp (60) | igame (20) | best effort (300) |
|---|---|---|---|---|---|---|---|---|---|
| 1.0 | fixed `1pf|OHOL|WFQ-pdb|FIFO|late|none` | 0.6 | 0.6 | 20.0 | 30.0 | 60.0 | 48 to 60 | 5.3 to 5.7 | 10,000 to 11,500 |
| 1.0 | DQN's `4pc.JSQP-flow|OHOL|SP|FIFO|late|none` | 0.6 | 0.6 | 4.0 to 4.6 | 24 to 26 | 49 to 58 | 59.6 to 59.9 | 20.0 | 10,100 to 19,300 |
| 1.0 | vendor default `1pc|-|SP|FIFO|tail|none` | 0.6 | 0.6 | 4.1 to 4.5 | 26 to 28 | 49 to 58 | 129 to 258 | 1,627 to 3,191 | 30,258 |
| 1.2 | fixed | 0.6 | 0.6 | 20.0 | 30.0 | 60.0 | 60.0 | 6.2 to 7.1 | 10,100 to 13,000 |
| 1.2 | DQN's | 0.6 | 0.6 | 3.8 to 4.9 | 29.9 to 30.0 | 59.9 to 60.0 | 60.0 | 19.7 to 19.8 | 7,400 to 30,200 |

Reading: with `late` the maximum queueing delay of a class is exactly its budget (the packet that would exceed it is dropped), so the bound in Section IV holds by construction for every class but best effort; with `tail` (vendor default) the low-priority classes wait seconds. Voice classes stay below 1 ms under strict priority and under WFQ-pdb alike. Best effort has no drop-late and queues for 10 to 30 s at its 528-packet buffer under overload.

**Testbed** (queueing delay = one-way delay minus the run's baseline, where the baseline is the 10-s-bin minimum one-way delay over all flows smoothed by a 3-point median, as in `analyse7`; p99 / max in ms per ramp segment at ρ 0.6, 0.8, 1.0, 1.2, 1.4; packets later than 5 s count as lost and are excluded):

| run | class (budget) | 0.6 | 0.8 | 1.0 | 1.2 | 1.4 |
|---|---|---|---|---|---|---|
| fixed, balanced | ptt (15) | 2 / 4 | 2 / 5 | 2 / 5 | 2 / 5 | 1 / 6 |
| fixed, balanced | voice (20) | 2 / 5 | 2 / 5 | 2 / 9 | 2 / 5 | 2 / 9 |
| fixed, balanced | gaming (20) | 7 / 21 | 20 / 24 | 21 / 24 | 21 / 24 | 21 / 24 |
| fixed, balanced | cvideo (30) | 11 / 21 | 22 / 31 | 30 / 31 | 30 / 33 | 31 / 34 |
| fixed, balanced | bvideo (60) | 28 / 61 | 58 / 61 | 60 / 62 | 61 / 62 | 61 / 63 |
| fixed, balanced | tcp (60) | 7 / 16 | 16 / 41 | 49 / 61 | 60 / 63 | 61 / 64 |
| fixed, balanced | igame (20) | 6 / 10 | 4 / 10 | 11 / 19 | 7 / 17 | 13 / 21 |
| fixed, balanced | best effort (300) | 1,866 / 2,430 | 4,528 / 4,999 | 4,981 / 5,000 | (all lost) | 4,943 / 4,984 |
| rule, balanced | gaming (20) | 7 / 21 | 20 / 21 | 20 / 22 | 20 / 23 | 20 / 22 |
| rule, balanced | cvideo (30) | 11 / 22 | 22 / 31 | 30 / 34 | 30 / 33 | 31 / 35 |
| rule, balanced | bvideo (60) | 28 / 58 | 57 / 61 | 60 / 61 | 60 / 64 | 60 / 62 |
| DQN RL-UPF, balanced | ptt (15) | 2 / 12 | 2 / 6 | 2 / 4 | 2 / 5 | 1 / 8 |
| DQN RL-UPF, balanced | voice (20) | 2 / 15 | 2 / 8 | 2 / 7 | 2 / 6 | 2 / 10 |
| DQN RL-UPF, balanced | gaming (20) | 5 / 18 | 6 / 8 | 4 / 10 | 6 / 12 | 5 / 12 |
| DQN RL-UPF, balanced | cvideo (30) | 9 / 18 | 13 / 26 | 17 / 30 | 22 / 30 | 27 / 32 |
| DQN RL-UPF, balanced | bvideo (60) | 21 / 52 | 28 / 58 | 54 / 61 | 60 / 61 | 60 / 62 |
| DQN RL-UPF, balanced | tcp (60) | 16 / 29 | 46 / 61 | 59 / 61 | 60 / 61 | 60 / 61 |
| DQN RL-UPF, balanced | igame (20) | 17 / 21 | 20 / 22 | 20 / 22 | 21 / 21 | 20 / 21 |
| DQN RL-UPF, balanced | best effort (300) | 1,348 / 1,576 | 4,788 / 5,000 | 4,913 / 5,000 | 4,318 / 4,331 | 3,785 / 3,785 |
| PPO RL-PCF, balanced (`1pc|-|SP|FIFO|tail|none`) | gaming (20) | 4 / 10 | 6 / 14 | 4 / 10 | 6 / 11 | 5 / 10 |
| PPO RL-PCF, balanced | cvideo (30) | 8 / 13 | 13 / 26 | 17 / 32 | 23 / 45 | 38 / 74 |
| PPO RL-PCF, balanced | bvideo (60) | 18 / 33 | 28 / 68 | 141 / 280 | 2,373 / 2,758 | 3,598 / 4,543 |
| PPO RL-PCF, balanced | tcp (60) | 18 / 28 | 72 / 281 | 4,554 / 4,999 | 4,691 / 5,000 | 3,555 / 3,562 |
| PPO RL-PCF, balanced | igame (20) | 20 / 53 | 1,310 / 2,395 | 2,906 / 4,474 | 2,963 / 3,577 | (all lost) |
| fixed, video-heavy | gaming (20) | 2 / 6 | 7 / 10 | 5 / 18 | 7 / 13 | 10 / 16 |
| fixed, video-heavy | cvideo (30) | 11 / 19 | 20 / 31 | 29 / 32 | 30 / 32 | 31 / 33 |
| fixed, video-heavy | bvideo (60) | 27 / 50 | 50 / 61 | 60 / 64 | 61 / 63 | 61 / 64 |
| DQN RL-UPF, video-heavy | cvideo (30) | 8 / 37 | 11 / 22 | 18 / 30 | 21 / 30 | 26 / 31 |
| DQN RL-UPF, video-heavy | bvideo (60) | 21 / 37 | 29 / 54 | 55 / 61 | 60 / 61 | 61 / 64 |
| DQN RL-UPF, video-heavy | igame (20) | 18 / 40 | 20 / 22 | 20 / 25 | 21 / 21 | 12 / 13 |

Reading: on the testbed the drop-late bound holds within about 1 to 4 ms of the budget (the 0.5-ms sampling of the baseline and the scheduler's dequeue granularity account for the overshoot: gaming maxima of 21 to 24 ms against a 20-ms budget, buffered video 61 to 64 against 60). The PCF-reachable configuration (tail drop) lets buffered video, TCP buffered and interactive gaming queue for seconds at ρ ≥ 1.0, which is where its SLA penalties come from. Push-to-talk and voice stay at 2 ms p99 in every run. The full tables are in `results/v7/maxdelay_testbed7.json` and `results/v7/maxdelay_sim7.json`.

## 9. Example: the best PCF-reachable configuration breaks an SLA a UPF configuration meets

From the 21 Oct sweep (`results/v7/sweep.jsonl`, rep 1), choosing in each set the configuration with the lowest SLA objective (penalties plus the 0.2 × late-or-lost tie-breaker).

**Balanced, intensity 1.0.** Best PCF-reachable: `1pc|-|SP|FIFO|tail|none` (objective 37.4) breaks TCP buffered (late-or-lost 12.7 % against the 10 % threshold, penalty 5) and interactive gaming (99.1 % against 5 %, penalty 10). Best UPF configuration: `1pc|-|SP|FIFO|late|none` (objective 22.6), the same layout and outer rule with drop-late instead of tail drop, keeps TCP buffered at 5.2 % and reduces interactive gaming to 58.0 % (still above 5 %). Per class (PCF / UPF late-or-lost %): push-to-talk 0 / 0, voice 0 / 0, gaming 0 / 0, conversational video 0 / 0, buffered video 0 / 0, interactive gaming 99.1 / 58.0, TCP buffered 12.7 / 5.2, best effort 100 / 100. The only difference between the two is the drop rule, which a PCF cannot set.

**Balanced, intensity 1.2.** Best PCF-reachable `1pc|-|SP|FIFO|tail|none` (82.1) breaks buffered video (35.3 % against 5 %, penalty 20), interactive gaming (100 %) and TCP buffered (100 %). Best UPF `1pc|-|SP|FIFO|late|none` (48.5) keeps buffered video at 4.4 % (SLA met) and TCP buffered at 65.4 %, interactive gaming 97.2 %. Per class (PCF / UPF): gaming 0 / 0, conversational video 0.19 / 0.19, buffered video 35.3 / 4.4, interactive gaming 100 / 97.2, TCP buffered 100 / 65.4.

**Gaming-heavy, intensity 1.2 (the trade the UPF can make and the PCF cannot).** Best PCF-reachable `1pc|-|SP|FIFO|tail|none` (120.0) protects gaming (0 %) and breaks conversational video (25.5 %), buffered video (73.5 %), interactive gaming (97.7 %) and TCP buffered (78.2 %). Best UPF `1pc|-|WFQ-prio|FIFO|late|none` (91.1) gives up gaming (41.8 %, penalty 50) to meet buffered video (2.9 %), interactive gaming (0.07 %) and TCP buffered (0 %), and halves conversational video (10.9 %); best effort 0 % against 100 %. Here the outer rule is PCF-reachable but the drop rule is not.

In 5 of the 15 pre-registered ramp points the best PCF-reachable configuration breaks at least one SLA that the best UPF configuration meets (balanced 1.0 and 1.2, gaming-heavy 1.2 and 1.4, video-heavy 1.4); in every one of them the UPF configuration differs from the PCF one by the drop-late rule.
