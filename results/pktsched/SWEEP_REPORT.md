# Packet scheduler — SLA follow-up on the testbed (revised)

*Waterloo 5G testbed, scheduler on the UPF2 N3 link. Revised 2026-10-06 after review. Every number is read from the run files by `scripts/rl/ps_sweep_report.py`. Task 1: 660 valid runs; Task 2: 660 valid runs; Task 3: 10 valid runs.*

## 1. Glossary (every abbreviation used in this document)

| term | meaning |
|---|---|
| UPF | User Plane Function: the 5G core node that forwards user traffic. Our scheduler runs inside its Linux kernel |
| N3 | the link from the UPF to the base station (gNB). The scheduler decides the order in which packets leave on it |
| C | the N3 link capacity, fixed at 20 Mbit/s in every run. It is never changed; only the offered traffic changes |
| offered load, "gaming 0.8 × C" | the traffic the gaming senders offer, as a fraction of C: 0.8 × 20 = 16 Mbit/s. Above 1.0 the class alone offers more than the link can carry |
| wire rate | bits per second as the link carries them, counting every header (payload + 86 bytes of Ethernet, IP, UDP and GTP tunnel headers) |
| BE | best-effort: the class with no guarantee (web, downloads) |
| 5QI | 5G QoS Identifier: the 3GPP code for a traffic type (TS 23.501 Table 5.7.4-1). Voice = 5QI 1, gaming = 5QI 3, best-effort = 5QI 9 |
| PDB | Packet Delay Budget (3GPP): the delay a class's packets may see. Voice 100 ms, gaming 50 ms, best-effort 300 ms |
| PER | Packet Error Rate (3GPP): the upper bound on the share of packets lost for non-congestion reasons. Voice 10⁻² (1 %), gaming 10⁻³ (0.1 %), best-effort 10⁻⁶ |
| GFBR / MBR | Guaranteed Flow Bit Rate / Maximum Bit Rate of a guaranteed (GBR) flow. Our gaming GFBR: 3.2 Mbit/s per flow; the UPF enforces an MBR before our scheduler |
| late | a packet delivered after its PDB |
| lost | a packet never delivered (within 5 s) |
| late or lost | late + lost, as % of packets sent: an application view (a late gaming packet is as useless as a lost one) |
| SP | Strict Priority: always serve the highest-priority class that has a packet waiting (voice > gaming > best-effort) |
| WFQ | Weighted Fair Queueing: when several classes have packets waiting, share the link in proportion to their weights; an idle class's share goes to the others |
| W-PDB / W-GBR / W-PRIO | three ways of deriving WFQ weights from 3GPP numbers: proportional to 1 / PDB (3 : 6 : 1) / to the guaranteed rate / to 1 / priority level |
| FIFO | First In, First Out: inside a queue, packets leave in arrival order |
| EDF-VC | Earliest Deadline First with a Virtual Clock: inside the queue, each packet gets a deadline as if its flow were sent at its GFBR; earliest deadline leaves first |
| EDF-drop | a packet that reaches the head of the queue already past its PDB is dropped instead of sent |
| RED | Random Early Detection: drop arriving packets with a probability that rises as the average queue length grows (25–75 % of the buffer), forced above 75 % |
| CoDel | Controlled Delay (RFC 8289): drop packets when the queueing delay stays above 5 ms for 100 ms, faster the longer it stays |
| AQM | Active Queue Management: RED and CoDel, policies that drop before the buffer is full |
| tail drop | an arriving packet is dropped because its queue is full |
| N | number of queues per class. N1 = one queue per class; N4 = gaming and best-effort each have four queues (voice keeps one) |
| dispatch | with N4, the rule that picks which of the class's four queues an arriving packet joins |
| RR (dispatch) | Round Robin: packets go to queue 1, 2, 3, 4, 1, 2, … in turn |
| JSQ-b | Join the Shortest Queue, by bytes: the packet joins the queue holding the fewest bytes |
| LEW | Least Expected Wait: the packet joins the queue whose bytes ÷ measured service rate is smallest |
| inner rule | with N4, the rule that picks which of the class's four queues sends the next packet |
| RR (inner) | Round Robin: serve the queues in turn, skipping empty ones |
| OHOL | Oldest Head Of Line: serve the queue whose first packet has waited longest |
| outer rule | the rule that picks which class sends next (SP or WFQ) |
| token bucket, CIR, CBS | a policer that lets traffic through at up to CIR (Committed Information Rate, bit/s) with bursts up to CBS (Committed Burst Size, bytes) and drops the excess |
| PCF | Policy Control Function: the 5G core function that sets QoS policy; here it changes a token bucket's CIR during a run |
| rep | repetition: one 30-second traffic pattern generated from a fixed random seed |
| paired | two configurations compared on the same rep (identical packets, identical times), so traffic randomness cancels |
| pp | percentage points: the difference between two percentages (45 % − 15 % = 30 pp) |
| 95 % CI | 95 % confidence interval: the range that contains the true mean difference with 95 % confidence, from the 10 paired differences |

## 2. What was asked, and what was run

After the first study, the target became SLA protection for voice and gaming:

1. **Task 1.** Under strict priority, raise the gaming load from 0.6 to 1.25 × C with 10 paired reps per point. Compare the gaming queue's policies (order inside the queue, drop policy) and four-queue dispatch / inner rules.

2. **Task 2.** The same with WFQ as the outer rule.

3. **Task 3.** Let the PCF change a token bucket's CIR in the middle of a run, and measure the effect and how fast it shows.

**The link capacity C is the same 20 Mbit/s in every run.** As in 3GPP practice, only the traffic intensity, the offered gaming load, changes. Voice (4 flows) and best-effort (0.5 × C) are held fixed, so the load axis has a single cause (answer A4).

**Configurations (Task 1; Task 2 is identical except that the outer rule is WFQ):**

| short name | outer rule | queues per class (gaming, BE) | dispatch | inner rule | order inside a queue | drop policy | token bucket |
|---|---|---|---|---|---|---|---|
| N1 · FIFO | SP | 1 | — (one queue) | — (one queue) | first in, first out | tail drop when 128 packets queued | none |
| N1 · EDF-VC | SP | 1 | — (one queue) | — (one queue) | earliest virtual-clock deadline | tail drop when 128 packets queued | none |
| N1 · FIFO + EDF-drop | SP | 1 | — (one queue) | — (one queue) | first in, first out | tail drop at 128 + drop a head packet past its PDB | none |
| N1 · FIFO + RED | SP | 1 | — (one queue) | — (one queue) | first in, first out | RED (random early drop), forced above 96 packets | none |
| N1 · FIFO + CoDel | SP | 1 | — (one queue) | — (one queue) | first in, first out | CoDel (sojourn > 5 ms for 100 ms) + tail drop at 128 | none |
| N4 · RR / RR | SP | 4 | RR per packet | RR | first in, first out | tail drop when 32 packets queued (per queue) | none |
| N4 · RR / OHOL | SP | 4 | RR per packet | OHOL | first in, first out | tail drop when 32 packets queued (per queue) | none |
| N4 · JSQ-b / RR | SP | 4 | JSQ-b per packet | RR | first in, first out | tail drop when 32 packets queued (per queue) | none |
| N4 · JSQ-b / OHOL | SP | 4 | JSQ-b per packet | OHOL | first in, first out | tail drop when 32 packets queued (per queue) | none |
| N4 · LEW / RR | SP | 4 | LEW per packet | RR | first in, first out | tail drop when 32 packets queued (per queue) | none |
| N4 · LEW / OHOL | SP | 4 | LEW per packet | OHOL | first in, first out | tail drop when 32 packets queued (per queue) | none |

## 3. Task 1 results — outer rule SP

Arrows mark a configuration whose paired difference to N1 · FIFO has a 95 % CI that excludes zero and is at least 0.5 pp: ↓ lower (better), ↑ higher.

**Gaming, late or lost (% of packets sent):**

| outer rule | queues per class (gaming, BE) | dispatch | inner rule | order inside a queue | drop policy | token bucket | gaming 0.60 × C | gaming 0.80 × C | gaming 0.90 × C | gaming 1.00 × C | gaming 1.10 × C | gaming 1.25 × C |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| SP | 1 | — (one queue) | — (one queue) | first in, first out | tail drop when 128 packets queued | none | 0.0 | 19.8 | 42.0 | 60.4 | 74.8 | 89.8 |
| SP | 1 | — (one queue) | — (one queue) | earliest virtual-clock deadline | tail drop when 128 packets queued | none | 0.0 | 10.7 ↓ | 18.0 ↓ | 26.9 ↓ | 36.0 ↓ | 46.8 ↓ |
| SP | 1 | — (one queue) | — (one queue) | first in, first out | tail drop at 128 + drop a head packet past its PDB | none | 0.0 | 2.0 ↓ | 7.5 ↓ | 13.6 ↓ | 20.5 ↓ | 28.4 ↓ |
| SP | 1 | — (one queue) | — (one queue) | first in, first out | RED (random early drop), forced above 96 packets | none | 0.0 | 2.0 ↓ | 11.5 ↓ | 26.6 ↓ | 43.3 ↓ | 58.0 ↓ |
| SP | 1 | — (one queue) | — (one queue) | first in, first out | CoDel (sojourn > 5 ms for 100 ms) + tail drop at 128 | none | 0.0 | 8.4 ↓ | 25.8 ↓ | 43.5 ↓ | 51.4 ↓ | 66.1 ↓ |
| SP | 4 | RR per packet | RR | first in, first out | tail drop when 32 packets queued (per queue) | none | 0.0 | 19.8 | 42.0 | 60.4 | 74.8 | 89.8 |
| SP | 4 | RR per packet | OHOL | first in, first out | tail drop when 32 packets queued (per queue) | none | 0.0 | 19.7 | 42.0 | 60.4 | 74.6 | 89.8 |
| SP | 4 | JSQ-b per packet | RR | first in, first out | tail drop when 32 packets queued (per queue) | none | 0.0 | 19.5 | 41.8 | 60.1 | 74.3 | 89.6 |
| SP | 4 | JSQ-b per packet | OHOL | first in, first out | tail drop when 32 packets queued (per queue) | none | 0.0 | 19.5 | 41.8 | 60.2 | 74.3 | 89.6 |
| SP | 4 | LEW per packet | RR | first in, first out | tail drop when 32 packets queued (per queue) | none | 0.0 | 19.3 | 41.7 | 60.2 | 74.1 ↓ | 89.4 |
| SP | 4 | LEW per packet | OHOL | first in, first out | tail drop when 32 packets queued (per queue) | none | 0.0 | 17.3 | 40.4 ↓ | 58.9 ↓ | 71.9 ↓ | 87.3 ↓ |

**Gaming, late only (% of packets sent):**

| outer rule | queues per class (gaming, BE) | dispatch | inner rule | order inside a queue | drop policy | token bucket | gaming 0.60 × C | gaming 0.80 × C | gaming 0.90 × C | gaming 1.00 × C | gaming 1.10 × C | gaming 1.25 × C |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| SP | 1 | — (one queue) | — (one queue) | first in, first out | tail drop when 128 packets queued | none | 0.0 | 18.6 | 36.8 | 49.9 | 58.2 | 65.0 |
| SP | 1 | — (one queue) | — (one queue) | earliest virtual-clock deadline | tail drop when 128 packets queued | none | 0.0 | 9.5 ↓ | 12.7 ↓ | 16.4 ↓ | 19.3 ↓ | 22.1 ↓ |
| SP | 1 | — (one queue) | — (one queue) | first in, first out | tail drop at 128 + drop a head packet past its PDB | none | 0.0 | 0.7 ↓ | 2.1 ↓ | 2.9 ↓ | 3.7 ↓ | 3.5 ↓ |
| SP | 1 | — (one queue) | — (one queue) | first in, first out | RED (random early drop), forced above 96 packets | none | 0.0 | 0.5 ↓ | 6.4 ↓ | 16.5 ↓ | 27.2 ↓ | 34.1 ↓ |
| SP | 1 | — (one queue) | — (one queue) | first in, first out | CoDel (sojourn > 5 ms for 100 ms) + tail drop at 128 | none | 0.0 | 7.0 ↓ | 20.5 ↓ | 33.1 ↓ | 35.0 ↓ | 41.7 ↓ |
| SP | 4 | RR per packet | RR | first in, first out | tail drop when 32 packets queued (per queue) | none | 0.0 | 18.6 | 36.7 | 49.9 | 58.2 | 65.1 |
| SP | 4 | RR per packet | OHOL | first in, first out | tail drop when 32 packets queued (per queue) | none | 0.0 | 18.5 | 36.8 | 50.0 | 58.2 | 65.1 |
| SP | 4 | JSQ-b per packet | RR | first in, first out | tail drop when 32 packets queued (per queue) | none | 0.0 | 18.3 | 36.5 | 49.6 | 57.7 | 64.8 |
| SP | 4 | JSQ-b per packet | OHOL | first in, first out | tail drop when 32 packets queued (per queue) | none | 0.0 | 18.2 | 36.5 | 49.7 | 57.7 | 64.8 |
| SP | 4 | LEW per packet | RR | first in, first out | tail drop when 32 packets queued (per queue) | none | 0.0 | 18.1 | 36.5 | 49.7 | 57.4 ↓ | 64.7 |
| SP | 4 | LEW per packet | OHOL | first in, first out | tail drop when 32 packets queued (per queue) | none | 0.0 | 16.1 | 35.3 ↓ | 48.6 ↓ | 55.5 ↓ | 62.8 ↓ |

**Gaming, lost (% of packets sent):**

| outer rule | queues per class (gaming, BE) | dispatch | inner rule | order inside a queue | drop policy | token bucket | gaming 0.60 × C | gaming 0.80 × C | gaming 0.90 × C | gaming 1.00 × C | gaming 1.10 × C | gaming 1.25 × C |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| SP | 1 | — (one queue) | — (one queue) | first in, first out | tail drop when 128 packets queued | none | 0.00 | 1.22 | 5.27 | 10.52 | 16.63 | 24.74 |
| SP | 1 | — (one queue) | — (one queue) | earliest virtual-clock deadline | tail drop when 128 packets queued | none | 0.00 | 1.23 | 5.26 | 10.50 | 16.63 | 24.74 |
| SP | 1 | — (one queue) | — (one queue) | first in, first out | tail drop at 128 + drop a head packet past its PDB | none | 0.00 | 1.36 | 5.41 | 10.68 | 16.80 | 24.86 |
| SP | 1 | — (one queue) | — (one queue) | first in, first out | RED (random early drop), forced above 96 packets | none | 0.00 | 1.42 | 5.12 | 10.09 | 16.13 | 23.95 ↓ |
| SP | 1 | — (one queue) | — (one queue) | first in, first out | CoDel (sojourn > 5 ms for 100 ms) + tail drop at 128 | none | 0.00 | 1.41 | 5.24 | 10.35 | 16.40 | 24.41 |
| SP | 4 | RR per packet | RR | first in, first out | tail drop when 32 packets queued (per queue) | none | 0.00 | 1.21 | 5.24 | 10.47 | 16.56 | 24.70 |
| SP | 4 | RR per packet | OHOL | first in, first out | tail drop when 32 packets queued (per queue) | none | 0.00 | 1.20 | 5.18 | 10.39 | 16.48 | 24.60 |
| SP | 4 | JSQ-b per packet | RR | first in, first out | tail drop when 32 packets queued (per queue) | none | 0.00 | 1.22 | 5.27 | 10.52 | 16.63 | 24.73 |
| SP | 4 | JSQ-b per packet | OHOL | first in, first out | tail drop when 32 packets queued (per queue) | none | 0.00 | 1.22 | 5.27 | 10.53 | 16.62 | 24.73 |
| SP | 4 | LEW per packet | RR | first in, first out | tail drop when 32 packets queued (per queue) | none | 0.00 | 1.22 | 5.24 | 10.49 | 16.62 | 24.73 |
| SP | 4 | LEW per packet | OHOL | first in, first out | tail drop when 32 packets queued (per queue) | none | 0.00 | 1.20 | 5.12 | 10.31 | 16.39 | 24.50 |

![sweep_S_panels_1.png](figures/sweep_S_panels_1.png)

![sweep_S_panels_2.png](figures/sweep_S_panels_2.png)

**3GPP check (gaming): loss vs PER 0.1 % · share delivered within the PDB vs 98 %** (✓ meets, ✗ misses):

| outer rule | configuration (see table above) | gaming 0.60 × C | gaming 0.80 × C | gaming 0.90 × C | gaming 1.00 × C | gaming 1.10 × C | gaming 1.25 × C |
|---|---|---|---|---|---|---|---|
| SP | N1 · FIFO | 0.00 ✓ · 100.0 ✓ | 1.22 ✗ · 80.2 ✗ | 5.27 ✗ · 58.0 ✗ | 10.52 ✗ · 39.6 ✗ | 16.63 ✗ · 25.2 ✗ | 24.74 ✗ · 10.2 ✗ |
| SP | N1 · EDF-VC | 0.00 ✓ · 100.0 ✓ | 1.23 ✗ · 89.3 ✗ | 5.26 ✗ · 82.0 ✗ | 10.50 ✗ · 73.1 ✗ | 16.63 ✗ · 64.0 ✗ | 24.74 ✗ · 53.2 ✗ |
| SP | N1 · FIFO + EDF-drop | 0.00 ✓ · 100.0 ✓ | 1.36 ✗ · 98.0 ✗ | 5.41 ✗ · 92.5 ✗ | 10.68 ✗ · 86.4 ✗ | 16.80 ✗ · 79.5 ✗ | 24.86 ✗ · 71.6 ✗ |
| SP | N1 · FIFO + RED | 0.00 ✓ · 100.0 ✓ | 1.42 ✗ · 98.0 ✓ | 5.12 ✗ · 88.5 ✗ | 10.09 ✗ · 73.4 ✗ | 16.13 ✗ · 56.7 ✗ | 23.95 ✗ · 42.0 ✗ |
| SP | N1 · FIFO + CoDel | 0.00 ✓ · 100.0 ✓ | 1.41 ✗ · 91.6 ✗ | 5.24 ✗ · 74.2 ✗ | 10.35 ✗ · 56.5 ✗ | 16.40 ✗ · 48.6 ✗ | 24.41 ✗ · 33.9 ✗ |
| SP | N4 · RR / RR | 0.00 ✓ · 100.0 ✓ | 1.21 ✗ · 80.2 ✗ | 5.24 ✗ · 58.0 ✗ | 10.47 ✗ · 39.6 ✗ | 16.56 ✗ · 25.2 ✗ | 24.70 ✗ · 10.2 ✗ |
| SP | N4 · RR / OHOL | 0.00 ✓ · 100.0 ✓ | 1.20 ✗ · 80.3 ✗ | 5.18 ✗ · 58.0 ✗ | 10.39 ✗ · 39.6 ✗ | 16.48 ✗ · 25.4 ✗ | 24.60 ✗ · 10.2 ✗ |
| SP | N4 · JSQ-b / RR | 0.00 ✓ · 100.0 ✓ | 1.22 ✗ · 80.5 ✗ | 5.27 ✗ · 58.2 ✗ | 10.52 ✗ · 39.9 ✗ | 16.63 ✗ · 25.7 ✗ | 24.73 ✗ · 10.4 ✗ |
| SP | N4 · JSQ-b / OHOL | 0.00 ✓ · 100.0 ✓ | 1.22 ✗ · 80.5 ✗ | 5.27 ✗ · 58.2 ✗ | 10.53 ✗ · 39.8 ✗ | 16.62 ✗ · 25.7 ✗ | 24.73 ✗ · 10.4 ✗ |
| SP | N4 · LEW / RR | 0.00 ✓ · 100.0 ✓ | 1.22 ✗ · 80.7 ✗ | 5.24 ✗ · 58.3 ✗ | 10.49 ✗ · 39.8 ✗ | 16.62 ✗ · 25.9 ✗ | 24.73 ✗ · 10.6 ✗ |
| SP | N4 · LEW / OHOL | 0.00 ✓ · 100.0 ✓ | 1.20 ✗ · 82.7 ✗ | 5.12 ✗ · 59.6 ✗ | 10.31 ✗ · 41.1 ✗ | 16.39 ✗ · 28.1 ✗ | 24.50 ✗ · 12.7 ✗ |

**Voice:** in every one of the 660 runs, 0 voice packets were late and 0 were lost (`sweep_sp.csv`, voice rows, columns late and lost). Under SP voice is served first, and it needs only 0.46 Mbit/s of the 20.

**Findings, Task 1:**

- **Every configuration loses about the same share of gaming packets once gaming is overloaded.** At 1.0 × C, N1 · FIFO loses 10.5 % and N1 · FIFO + EDF-drop loses 10.7 %. The link is busy all the time in every configuration, so the delivered gaming rate is the same (16.88 against 16.85 Mbit/s), and what is not delivered must be dropped. Drops by cause are in section 6 (answer B1).

- **The configurations differ in which packets they deliver late, and N1 · FIFO + EDF-drop is best.** At 1.0 × C, N1 · FIFO delivers 49.9 % of gaming packets late; N1 · FIFO + EDF-drop delivers 2.9 % late. The reason: the gaming buffer holds 128 packets, which takes about 71 ms to drain at the link rate, longer than the 50 ms PDB. Under FIFO a full queue therefore sends packets that are already late, while EDF-drop discards those and sends packets that can still make it. Its loss is the same, so this gain comes from timing, not from dropping more.

- **RED is nearly as good as EDF-drop at 0.8 × C** (2.0 % against 2.0 % late or lost), because it keeps the average queue short. At 1.25 × C it reaches only 58.0 %, because RED drops arrivals at random instead of the packets that are actually late. EDF-VC and CoDel help less.

- **Four queues instead of one change almost nothing.** The best four-queue configuration, N4 · LEW / OHOL, is 1.5 pp better than N1 · FIFO at 1.0 × C; the others are within 0.5 pp. The four queues share the same 128-packet buffer (32 each) and the same link service, so the class behaves like one queue (answer B2). The four-queue lines overlap in the upper panels for this reason; the bottom row shows their small differences.

- **Against 3GPP's own targets, gaming fails everywhere above 0.6 × C.** Loss exceeds the 0.1 % PER from 0.8 × C upward in every configuration, and below 98 % of packets arrive within the PDB. This is expected: each gaming flow's guaranteed rate is 3.2 Mbit/s, and from 0.8 × C upward each flow offers more than that (answer A2).

## 4. Task 2 results — outer rule WFQ (weights from 1 / PDB: voice 3, gaming 6, best-effort 1)

**Gaming, late or lost (% of packets sent):**

| outer rule | queues per class (gaming, BE) | dispatch | inner rule | order inside a queue | drop policy | token bucket | gaming 0.60 × C | gaming 0.80 × C | gaming 0.90 × C | gaming 1.00 × C | gaming 1.10 × C | gaming 1.25 × C |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| WFQ | 1 | — (one queue) | — (one queue) | first in, first out | tail drop when 128 packets queued | none | 0.0 | 52.9 | 66.4 | 85.7 | 93.0 | 95.8 |
| WFQ | 1 | — (one queue) | — (one queue) | earliest virtual-clock deadline | tail drop when 128 packets queued | none | 0.0 | 22.7 ↓ | 31.1 ↓ | 41.9 ↓ | 49.7 ↓ | 57.5 ↓ |
| WFQ | 1 | — (one queue) | — (one queue) | first in, first out | tail drop at 128 + drop a head packet past its PDB | none | 0.0 | 10.0 ↓ | 16.5 ↓ | 24.2 ↓ | 31.5 ↓ | 38.4 ↓ |
| WFQ | 1 | — (one queue) | — (one queue) | first in, first out | RED (random early drop), forced above 96 packets | none | 0.0 | 27.7 ↓ | 47.9 ↓ | 65.7 ↓ | 76.8 ↓ | 88.3 ↓ |
| WFQ | 1 | — (one queue) | — (one queue) | first in, first out | CoDel (sojourn > 5 ms for 100 ms) + tail drop at 128 | none | 0.0 | 34.5 ↓ | 50.6 ↓ | 65.8 ↓ | 78.6 ↓ | 81.7 ↓ |
| WFQ | 4 | RR per packet | RR | first in, first out | tail drop when 32 packets queued (per queue) | none | 0.0 | 52.9 | 66.3 | 85.6 | 93.0 | 95.8 |
| WFQ | 4 | RR per packet | OHOL | first in, first out | tail drop when 32 packets queued (per queue) | none | 0.0 | 52.8 | 66.2 | 85.6 | 93.0 | 95.8 |
| WFQ | 4 | JSQ-b per packet | RR | first in, first out | tail drop when 32 packets queued (per queue) | none | 0.0 | 52.6 | 66.1 | 85.2 | 92.9 | 95.7 |
| WFQ | 4 | JSQ-b per packet | OHOL | first in, first out | tail drop when 32 packets queued (per queue) | none | 0.0 | 52.6 | 66.1 | 85.2 | 92.9 | 95.7 |
| WFQ | 4 | LEW per packet | RR | first in, first out | tail drop when 32 packets queued (per queue) | none | 0.0 | 52.6 | 66.0 | 85.0 ↓ | 92.9 | 95.7 |
| WFQ | 4 | LEW per packet | OHOL | first in, first out | tail drop when 32 packets queued (per queue) | none | 0.0 | 51.8 ↓ | 64.8 ↓ | 83.9 ↓ | 92.3 ↓ | 95.4 |

**Gaming, late only (% of packets sent):**

| outer rule | queues per class (gaming, BE) | dispatch | inner rule | order inside a queue | drop policy | token bucket | gaming 0.60 × C | gaming 0.80 × C | gaming 0.90 × C | gaming 1.00 × C | gaming 1.10 × C | gaming 1.25 × C |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| WFQ | 1 | — (one queue) | — (one queue) | first in, first out | tail drop when 128 packets queued | none | 0.0 | 45.4 | 53.0 | 65.2 | 65.6 | 60.9 |
| WFQ | 1 | — (one queue) | — (one queue) | earliest virtual-clock deadline | tail drop when 128 packets queued | none | 0.0 | 15.2 ↓ | 17.8 ↓ | 21.4 ↓ | 22.3 ↓ | 22.6 ↓ |
| WFQ | 1 | — (one queue) | — (one queue) | first in, first out | tail drop at 128 + drop a head packet past its PDB | none | 0.0 | 2.3 ↓ | 2.9 ↓ | 3.5 ↓ | 4.0 ↓ | 3.4 ↓ |
| WFQ | 1 | — (one queue) | — (one queue) | first in, first out | RED (random early drop), forced above 96 packets | none | 0.0 | 20.5 ↓ | 35.1 ↓ | 46.1 ↓ | 50.5 ↓ | 54.4 ↓ |
| WFQ | 1 | — (one queue) | — (one queue) | first in, first out | CoDel (sojourn > 5 ms for 100 ms) + tail drop at 128 | none | 0.0 | 27.1 ↓ | 37.4 ↓ | 45.8 ↓ | 51.7 ↓ | 47.2 ↓ |
| WFQ | 4 | RR per packet | RR | first in, first out | tail drop when 32 packets queued (per queue) | none | 0.0 | 45.5 | 53.1 | 65.3 | 65.6 | 60.9 |
| WFQ | 4 | RR per packet | OHOL | first in, first out | tail drop when 32 packets queued (per queue) | none | 0.0 | 45.5 | 53.1 | 65.5 | 65.8 | 61.0 |
| WFQ | 4 | JSQ-b per packet | RR | first in, first out | tail drop when 32 packets queued (per queue) | none | 0.0 | 45.2 | 52.8 | 64.8 | 65.5 | 60.9 |
| WFQ | 4 | JSQ-b per packet | OHOL | first in, first out | tail drop when 32 packets queued (per queue) | none | 0.0 | 45.2 | 52.7 | 64.8 | 65.5 | 60.8 |
| WFQ | 4 | LEW per packet | RR | first in, first out | tail drop when 32 packets queued (per queue) | none | 0.0 | 45.1 | 52.6 | 64.6 ↓ | 65.5 | 60.8 |
| WFQ | 4 | LEW per packet | OHOL | first in, first out | tail drop when 32 packets queued (per queue) | none | 0.0 | 44.6 ↓ | 51.8 ↓ | 63.9 ↓ | 65.4 | 60.8 |

**Gaming, lost (% of packets sent):**

| outer rule | queues per class (gaming, BE) | dispatch | inner rule | order inside a queue | drop policy | token bucket | gaming 0.60 × C | gaming 0.80 × C | gaming 0.90 × C | gaming 1.00 × C | gaming 1.10 × C | gaming 1.25 × C |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| WFQ | 1 | — (one queue) | — (one queue) | first in, first out | tail drop when 128 packets queued | none | 0.00 | 7.49 | 13.36 | 20.47 | 27.39 | 34.90 |
| WFQ | 1 | — (one queue) | — (one queue) | earliest virtual-clock deadline | tail drop when 128 packets queued | none | 0.00 | 7.49 | 13.37 | 20.45 | 27.40 | 34.91 |
| WFQ | 1 | — (one queue) | — (one queue) | first in, first out | tail drop at 128 + drop a head packet past its PDB | none | 0.00 | 7.69 | 13.61 | 20.67 | 27.53 | 35.01 |
| WFQ | 1 | — (one queue) | — (one queue) | first in, first out | RED (random early drop), forced above 96 packets | none | 0.00 | 7.18 | 12.80 ↓ | 19.61 ↓ | 26.35 ↓ | 33.95 ↓ |
| WFQ | 1 | — (one queue) | — (one queue) | first in, first out | CoDel (sojourn > 5 ms for 100 ms) + tail drop at 128 | none | 0.00 | 7.40 | 13.12 | 19.98 | 26.91 | 34.52 |
| WFQ | 4 | RR per packet | RR | first in, first out | tail drop when 32 packets queued (per queue) | none | 0.00 | 7.40 | 13.28 | 20.35 | 27.33 | 34.88 |
| WFQ | 4 | RR per packet | OHOL | first in, first out | tail drop when 32 packets queued (per queue) | none | 0.00 | 7.29 | 13.11 | 20.14 | 27.13 | 34.75 |
| WFQ | 4 | JSQ-b per packet | RR | first in, first out | tail drop when 32 packets queued (per queue) | none | 0.00 | 7.48 | 13.35 | 20.44 | 27.37 | 34.89 |
| WFQ | 4 | JSQ-b per packet | OHOL | first in, first out | tail drop when 32 packets queued (per queue) | none | 0.00 | 7.48 | 13.35 | 20.43 | 27.39 | 34.89 |
| WFQ | 4 | LEW per packet | RR | first in, first out | tail drop when 32 packets queued (per queue) | none | 0.00 | 7.47 | 13.35 | 20.40 | 27.37 | 34.91 |
| WFQ | 4 | LEW per packet | OHOL | first in, first out | tail drop when 32 packets queued (per queue) | none | 0.00 | 7.22 | 13.01 | 20.00 | 26.97 | 34.61 |

![sweep_W_panels_1.png](figures/sweep_W_panels_1.png)

![sweep_W_panels_2.png](figures/sweep_W_panels_2.png)

![spwfq](figures/sweep_sp_vs_wfq.png)

**3GPP check (gaming), WFQ:**

| outer rule | configuration (see table above) | gaming 0.60 × C | gaming 0.80 × C | gaming 0.90 × C | gaming 1.00 × C | gaming 1.10 × C | gaming 1.25 × C |
|---|---|---|---|---|---|---|---|
| WFQ | N1 · FIFO | 0.00 ✓ · 100.0 ✓ | 7.49 ✗ · 47.1 ✗ | 13.36 ✗ · 33.6 ✗ | 20.47 ✗ · 14.3 ✗ | 27.39 ✗ · 7.0 ✗ | 34.90 ✗ · 4.2 ✗ |
| WFQ | N1 · EDF-VC | 0.00 ✓ · 100.0 ✓ | 7.49 ✗ · 77.3 ✗ | 13.37 ✗ · 68.9 ✗ | 20.45 ✗ · 58.1 ✗ | 27.40 ✗ · 50.3 ✗ | 34.91 ✗ · 42.5 ✗ |
| WFQ | N1 · FIFO + EDF-drop | 0.00 ✓ · 100.0 ✓ | 7.69 ✗ · 90.0 ✗ | 13.61 ✗ · 83.5 ✗ | 20.67 ✗ · 75.8 ✗ | 27.53 ✗ · 68.5 ✗ | 35.01 ✗ · 61.6 ✗ |
| WFQ | N1 · FIFO + RED | 0.00 ✓ · 100.0 ✓ | 7.18 ✗ · 72.3 ✗ | 12.80 ✗ · 52.1 ✗ | 19.61 ✗ · 34.3 ✗ | 26.35 ✗ · 23.2 ✗ | 33.95 ✗ · 11.7 ✗ |
| WFQ | N1 · FIFO + CoDel | 0.00 ✓ · 100.0 ✓ | 7.40 ✗ · 65.5 ✗ | 13.12 ✗ · 49.4 ✗ | 19.98 ✗ · 34.2 ✗ | 26.91 ✗ · 21.4 ✗ | 34.52 ✗ · 18.3 ✗ |
| WFQ | N4 · RR / RR | 0.00 ✓ · 100.0 ✓ | 7.40 ✗ · 47.1 ✗ | 13.28 ✗ · 33.7 ✗ | 20.35 ✗ · 14.4 ✗ | 27.33 ✗ · 7.0 ✗ | 34.88 ✗ · 4.2 ✗ |
| WFQ | N4 · RR / OHOL | 0.00 ✓ · 100.0 ✓ | 7.29 ✗ · 47.2 ✗ | 13.11 ✗ · 33.8 ✗ | 20.14 ✗ · 14.4 ✗ | 27.13 ✗ · 7.0 ✗ | 34.75 ✗ · 4.2 ✗ |
| WFQ | N4 · JSQ-b / RR | 0.00 ✓ · 100.0 ✓ | 7.48 ✗ · 47.4 ✗ | 13.35 ✗ · 33.9 ✗ | 20.44 ✗ · 14.8 ✗ | 27.37 ✗ · 7.1 ✗ | 34.89 ✗ · 4.3 ✗ |
| WFQ | N4 · JSQ-b / OHOL | 0.00 ✓ · 100.0 ✓ | 7.48 ✗ · 47.4 ✗ | 13.35 ✗ · 33.9 ✗ | 20.43 ✗ · 14.8 ✗ | 27.39 ✗ · 7.1 ✗ | 34.89 ✗ · 4.3 ✗ |
| WFQ | N4 · LEW / RR | 0.00 ✓ · 100.0 ✓ | 7.47 ✗ · 47.4 ✗ | 13.35 ✗ · 34.0 ✗ | 20.40 ✗ · 15.0 ✗ | 27.37 ✗ · 7.1 ✗ | 34.91 ✗ · 4.3 ✗ |
| WFQ | N4 · LEW / OHOL | 0.00 ✓ · 100.0 ✓ | 7.22 ✗ · 48.2 ✗ | 13.01 ✗ · 35.2 ✗ | 20.00 ✗ · 16.1 ✗ | 26.97 ✗ · 7.7 ✗ | 34.61 ✗ · 4.6 ✗ |

**Findings, Task 2:**

- **WFQ hurts gaming compared with SP, because it reserves part of the link for best-effort.** With one FIFO queue, gaming is late or lost 52.9 % of the time at 0.8 × C under WFQ, against 19.8 % under SP. Best-effort gains only 0.51 Mbit/s at 1.0 × C in exchange.

- **Under WFQ the queue policies matter more, because gaming is overloaded earlier. The ranking stays the same.** At 1.0 × C, EDF-drop cuts late or lost from 85.7 % to 24.2 %, and EDF-VC to 41.9 %.

- **SP with EDF-drop stays the best combination at every load.** At 1.0 × C it gives 13.6 %, against 24.2 % for WFQ with EDF-drop.

- **Four queues still change almost nothing.** Every four-queue configuration is within 2 pp of one queue.

- **Voice is never late or lost under WFQ either.** Voice's weight share (3 of 10, about 6 Mbit/s) far exceeds its 0.46 Mbit/s.

## 5. Task 3 — the PCF changes a CIR in the middle of a run

**Set-up.**

- **Traffic:** WFQ with W-GBR weights (best-effort weight 33 %, so best-effort really competes); gaming at 0.6 × C; best-effort offered at 0.5 × C.

- **The bucket:** the best-effort class has a token bucket with CIR 1 Gbit/s, which never limits anything.

- **The change:** at t = 20 s the PCF interface calls `set_bucket(class = best-effort, CIR = 2 Mbit/s, CBS = 50 ms of that rate)`.

- **Pairing:** 5 runs with the change and 5 control runs, identical traffic without the change.

- **Why 0.6 × C:** the first choice, 0.8 × C, was dropped after a simulator check showed gaming misses its PDB at that load even with the whole link.

|  | runs with the CIR change | control runs (no change) |
|---|---|---|
| gaming late or lost %, 10–20 s (before) | 45.2 | 45.2 |
| gaming late or lost %, 22–32 s (after) | 12.7 | 43.4 |
| gaming 95th-percentile delay ms, before | 46.6 | 46.4 |
| gaming 95th-percentile delay ms, after | 4.7 | 39.2 |
| best-effort delivered Mbit/s, before | 7.50 | 7.50 |
| best-effort delivered Mbit/s, after | 1.88 | 7.44 |
| voice 95th-percentile delay ms, before | 6.0 | 5.6 |
| voice 95th-percentile delay ms, after | 3.1 | 5.4 |

**Findings, Task 3:**

- **The new CIR is enforced about 0.13 s after the PCF call.** The call returns 0.075 s after it starts, and the first best-effort packet dropped by the new bucket rate is seen 0.127 s after it, from the scheduler's drop counter sampled every 100 ms. From then on best-effort is held to 1.88 Mbit/s, the new 2 Mbit/s rate in wire terms.

- **Gaming's SLA improves, but only after about 3.2 s.** Per change run: 3.7, 3.8, 3.8, 1.1, 3.7 s until gaming's 95th-percentile delay stays below the 50 ms PDB. The cap stops new best-effort traffic at once, but the best-effort packets already queued (up to 1,500) keep their WFQ share until they have drained.

- **Measured against the paired control, gaming's late-or-lost share falls by 30.7 pp** after the change (per rep: -23.1, -15.8, -31.6, +0.0, -83.2 pp). In one rep, both runs had 0 misses after t = 20 s, because gaming happened to be calm then, so the change had nothing to fix. Voice is unaffected, under its PDB throughout.

![pcf](figures/pcf_live.png)

## 6. Answers to the review questions

### Part A — explanations

**A1. Why voice is above gaming under SP, but WFQ gives gaming the larger weight.**

The two rules are built from two different 3GPP parameters.

- **SP** ranks classes by the 3GPP *Default Priority Level* (TS 23.501 Table 5.7.4-1: voice 20, gaming 30, best-effort 90; lower number = higher priority). The order is set in `cfg_kv` (`sp_order=0,1,2`, ps_testbed.py) and applied in `outer_pick` (pktsched.bpf.c line 458).

- **WFQ with W-PDB** gives each class a weight proportional to 1 / PDB (voice 1/100, gaming 1/50, best-effort 1/300, i.e. 3 : 6 : 1; ps_testbed.py line 67). Gaming has the tighter delay budget, so it gets the larger weight.

This is not a contradiction. A WFQ weight is a *share of the link when several classes are waiting*, not a priority: voice uses only 0.46 Mbit/s, far below its 3/10 share (about 6 Mbit/s), so it is never short of service and its packets barely wait. The other 3GPP mapping, W-PRIO (9 : 6 : 2), does put voice above gaming; it was tested in the first study. W-PDB was my choice for Task 2, as the 3GPP mapping that served gaming best there.

**A2. PER vs PDB, and why loss was judged against the PDB.**

3GPP gives both. They answer different questions, and I should have reported both separately, not only the combined "late or lost":

- **The PER** (gaming 10⁻³ = 0.1 %, voice 10⁻² = 1 %) bounds the share of packets *lost*. TS 23.501 defines it for packets not delivered by the link layer and calls it an upper bound for *non-congestion-related* loss. Scheduler drops in overload are congestion losses, so strictly the PER is not their target. It is still the only loss target 3GPP gives, so it is the right yardstick to report.

- **The PDB** bounds *delay*. For a guaranteed flow, 3GPP asks that 98 % of packets arrive within the PDB, *provided the flow does not exceed its GFBR* (TS 23.501 clause 5.7.3.4).

"Late or lost" (sections 3–4) is an application view, because a late gaming frame is as useless as a lost one; it is not a 3GPP metric. The new 3GPP-check tables report loss against the PER and the share within the PDB against 98 %, separately.

They also expose a framing problem in my sweep. Each gaming flow's GFBR is 3.2 Mbit/s, and from 0.8 × C upward each flow offers 4 Mbit/s or more, which is above its GFBR, where 3GPP makes no delay promise. Only the 0.6 × C point is inside the 3GPP contract. The higher points show how the scheduler degrades when admission has let too much gaming traffic in.

**A3. The four-queue (N4) design, step by step.**

With N4, the gaming class and the best-effort class each get four queues; voice keeps one. Each packet goes through two decisions:

1. **Dispatch: which queue does an arriving packet join?** (pktsched.bpf.c `dispatch`, line 176)

    - **RR (Round Robin):** packets go to queue 1, 2, 3, 4, 1, … in turn.

    - **JSQ-b (Join the Shortest Queue, by bytes):** the packet joins the queue holding the fewest bytes.

    - **LEW (Least Expected Wait):** the packet joins the queue with the smallest queued bytes ÷ measured service rate, the queue expected to send it soonest.

2. **Inner rule: when the class may send, which of its four queues sends?** (`inner_pick`, line 391)

    - **RR (Round Robin):** the queues take turns.

    - **OHOL (Oldest Head Of Line):** the queue whose first packet has waited longest sends.

Inside each queue, packets leave in FIFO order. The outer rule (SP or WFQ) decides between classes first. These rules come from the professor's task specification ("N queues per class", dispatch and inner-rule options); the sweep tests whether they help gaming's SLA.

**A4. What a paired rep is, and why only gaming load varies.**

A rep is one 30-second traffic pattern generated from a fixed random seed: exactly which packets are sent and when. "Paired" means every configuration is run on the *same* rep, so when two configurations differ, the difference comes from the configuration, not from one getting luckier traffic. There are 10 reps, so each point is 10 runs per configuration.

Only gaming load varies because Task 1 asked for a gaming-load sweep. Holding voice and best-effort fixed means that, along the load axis, the one thing that changes is how much gaming traffic there is. Within a rep, the gaming pattern is the same trace scaled up or down, and the voice and best-effort packets are identical at every load. A change along the axis is therefore caused by gaming load alone.

**A5. Paired difference, why FIFO, and the CI. Example: N1 · FIFO + EDF-drop against N1 · FIFO at 1.0 × C, gaming late or lost:**

| rep (traffic pattern) | N1 · FIFO: late or lost % | N1 · FIFO + EDF-drop: late or lost % | difference (pp) |
|---|---|---|---|
| 1 | 53.7 | 13.0 | -40.7 |
| 2 | 57.5 | 11.7 | -45.8 |
| 3 | 85.4 | 21.4 | -64.0 |
| 4 | 44.2 | 9.4 | -34.9 |
| 5 | 78.4 | 20.3 | -58.1 |
| 6 | 48.2 | 12.8 | -35.3 |
| 7 | 47.7 | 12.8 | -34.8 |
| 8 | 60.0 | 6.9 | -53.1 |
| 9 | 60.5 | 13.5 | -47.0 |
| 10 | 68.8 | 14.3 | -54.5 |

- **Paired difference:** for each rep, take (EDF-drop) − (FIFO) on that same traffic; there are 10 such numbers.

- **Mean:** the average of the 10 differences is -46.82 pp.

- **Spread:** their standard deviation is 10.44 pp.

- **95 % CI half-width:** t × sd / √10 = 2.262 × 10.44 / 3.162 = 7.47 pp. The cell therefore reads -46.8 ± 7.5: EDF-drop is between 39.4 and 54.3 pp better, with 95 % confidence.

FIFO is the reference because it is the plain baseline, with one queue, arrival order and tail drop only. Every other row adds exactly one mechanism to it. FIFO has nothing special to do with the CI; the CI is computed from the paired differences to whatever row is the reference.

**A6. Why these traffic numbers, and what "wire rate" means.**

- **Voice, 4 flows × 50 packets/s × 200 bytes.** Speech codecs send one frame every 20 ms, hence 50 packets/s. 200 bytes of payload keeps one call at 91 kbit/s at the IP level, under the 128 kbit/s MBR the core network enforces for voice. Four calls is a moderate cell. The flow count is limited because only 27 of the 30 test phones have the dedicated voice and gaming QoS flows.

- **Gaming, 4 flows at 60 frames/s from a real cloud-gaming trace.** Cloud gaming streams video at 60 frames/s. Frame sizes come from recorded PS Now / Stadia sessions, scaled to the target load, so bursts are realistic. Four flows let the dispatch and inner rules spread different flows over queues.

- **Best-effort, 6 flows at 0.5 × C in total (one flow 3× heavier).** Under WFQ, best-effort must always have packets waiting for the outer rule to matter; 0.5 × C ensures that. Six unequal flows let fairness between best-effort flows be measured.

- **Wire rate:** the rate counted with every header the N3 link carries: the payload plus 86 bytes of Ethernet, IP, UDP and GTP tunnel headers per packet (ps_testbed.py line 49). The scheduler paces the link in wire bits, so loads are stated in wire bits too.

- **Why not one flow per class:** with one flow, the dispatch and inner rules have only one flow to place, so the four-queue options (Task 1) become nearly meaningless. One flow per class is still a useful *reference* and is in the Part D plan, with one limitation: a single gaming flow above about 1.0 × C would exceed the UPF's per-flow MBR (A7).

**A7. "Gaming loss before the scheduler: 0".**

Packets pass through the UPF's own QoS enforcement before they reach our scheduler. The UPF applies each flow's MBR, and we measured it cutting a single gaming flow at about 20.7 Mbit/s (verification test V3: 25 Mbit/s offered, 20.72 Mbit/s reached the scheduler). If a gaming flow peaked above that, the UPF would drop packets before the scheduler, and the loss would be blamed on the wrong component.

The sweep's per-flow peaks stay below 11 Mbit/s even at 1.25 × C, and the counters confirm it. `lost_pre_qdisc` (packets sent by PC2 minus packets the scheduler received, per class) is 0 in every run (`sweep_sp.csv` / `sweep_wfq.csv`, column `lost_pre_qdisc`; computed in ps_testbed.py line 734). So every gaming loss in the tables happened inside the scheduler.

**A8. Why sweep gaming load, why under SP, why these configurations.**

The target is SLA protection for voice and gaming. Under SP voice is always served first, so it cannot be hurt by the other classes; gaming is the class at risk. Raising gaming's own load until it exceeds the link is how gaming gets into trouble even under SP, which is why the sweep runs to 1.25 × C. The configuration list was yours (Task 1): the within-queue orders and drop policies of the first study, and the four-queue dispatch / inner-rule pairs.

**A9. The gaming buffer.**

It is the limit on how many gaming packets may wait inside the scheduler (the BPF qdisc on N3): 128 packets (`BUF`, ps_testbed.py line 62, from SPEC §1). With N4 it is split evenly: 4 queues × 32 packets (ps_testbed.py line 272), so the total stays 128. A packet arriving at a full queue is dropped (tail drop, pktsched.bpf.c line 330). 128 packets × 1,386 bytes × 8 bits / 20 Mbit/s ≈ 71 ms of link time, more than gaming's 50 ms PDB.

### Part B — results checked

**B1. Identical loss across configurations.**

The counts below come from the scheduler's own drop counters, by cause (mean of 10 reps, SP, gaming):

| gaming load | configuration | packets sent | tail drops | deadline drops (EDF-drop) | RED drops | CoDel drops | all scheduler drops (whole run) | lost (measured 30 s) | gaming delivered, Mbit/s |
|---|---|---|---|---|---|---|---|---|---|
| 0.80 × C | N1 · FIFO | 46418 | 570 | 0 | 0 | 0 | 570 | 569 | 14.78 |
| 0.80 × C | N1 · EDF-VC | 46418 | 571 | 0 | 0 | 0 | 571 | 570 | 14.78 |
| 0.80 × C | N1 · FIFO + EDF-drop | 46418 | 0 | 637 | 0 | 0 | 637 | 631 | 14.76 |
| 0.80 × C | N1 · FIFO + RED | 46418 | 0 | 0 | 667 | 0 | 667 | 659 | 14.73 |
| 0.80 × C | N1 · FIFO + CoDel | 46418 | 166 | 0 | 0 | 496 | 663 | 653 | 14.73 |
| 1.00 × C | N1 · FIFO | 57259 | 6143 | 0 | 0 | 0 | 6143 | 6024 | 16.88 |
| 1.00 × C | N1 · EDF-VC | 57259 | 6133 | 0 | 0 | 0 | 6133 | 6015 | 16.88 |
| 1.00 × C | N1 · FIFO + EDF-drop | 57259 | 232 | 6018 | 0 | 0 | 6250 | 6118 | 16.85 |
| 1.00 × C | N1 · FIFO + RED | 57259 | 34 | 0 | 5870 | 0 | 5904 | 5780 | 16.78 |
| 1.00 × C | N1 · FIFO + CoDel | 57259 | 2647 | 0 | 0 | 3402 | 6049 | 5925 | 16.82 |
| 1.25 × C | N1 · FIFO | 70444 | 17863 | 0 | 0 | 0 | 17863 | 17442 | 17.77 |
| 1.25 × C | N1 · EDF-VC | 70444 | 17862 | 0 | 0 | 0 | 17862 | 17442 | 17.77 |
| 1.25 × C | N1 · FIFO + EDF-drop | 70444 | 4696 | 13271 | 0 | 0 | 17967 | 17523 | 17.75 |
| 1.25 × C | N1 · FIFO + RED | 70444 | 158 | 0 | 17149 | 0 | 17307 | 16879 | 17.68 |
| 1.25 × C | N1 · FIFO + CoDel | 70444 | 8713 | 0 | 0 | 8925 | 17637 | 17208 | 17.72 |

- **Every kind of drop is counted as lost.** "Lost" comes from end-to-end sequence numbers, and it matches the sum of all drop counters. The counters run over the whole 37-second run (start-up and tail included) and "lost" over the 30 measured seconds, which explains the small remaining difference.

- **The causes differ completely:** FIFO drops only at the tail, EDF-drop mostly late heads, RED and CoDel their own drops.

- **At 0.8 × C the totals do differ:** EDF-drop, RED and CoDel lose slightly more than FIFO, as you expected.

- **In overload the totals converge, and this is correct, not a counting bug.** The link is busy all the time in every configuration, so the scheduler delivers the same number of gaming bits per second. Delivered gaming rate is the same within 0.2 Mbit/s, last column. The rest of what was offered has to be dropped somewhere. A policy only chooses *which* packets are dropped and *when*. EDF-drop drops packets already past their deadline (which FIFO would have delivered late) instead of new arrivals. Its total loss is the same, but its late share is far lower.

- **EDF-VC delivers late packets instead of dropping them, yet loses the same as FIFO.** It has the same 128-packet buffer and the same tail drop, and EDF-VC only reorders packets inside the queue.

**B2. Four queues "do almost nothing".**

- **The total buffer is the same** (128 = 4 × 32), and the drop rule is the same per-queue tail drop. The drop counts confirm both: at 1.0 × C, 6,143 tail drops with one queue and 6,034–6,148 with four.

- **N4 was not expected to add room or capacity.** All four queues are served by the same class share of the link, so whatever the dispatch, the class drains at the same rate (a conservation law). Splitting one buffer into four only moves packets around.

- **Four queues can help in two ways:**

    1. **Isolation with per-flow dispatch.** Each flow keeps its own queue, so one flow's burst does not delay the others. In the first study this cut gaming misses from 51 % to 38 % in its gaming-overload regime. This sweep used per-packet dispatch (the spec's default; an assumption I flagged at the start), which gives no isolation.

    2. **More total buffer.** That would test buffer size, not queueing, and makes delay worse past the PDB.

- **The test could show an effect and did:** N4 · LEW / OHOL is 1.5–2.9 pp better, with a CI that excludes zero. The verdict marks are not what hid effects. Per-packet dispatch also scrambles packet order: N4 · LEW / RR reorders up to 52 % of a gaming flow's packets.

- **A fair test of four queues would use per-flow dispatch.** It is added to the Part D plan.

**B3. What exactly each row is (like-for-like).**

"FIFO" in the earlier report was ambiguous. The explicit table in section 2 now shows that N1 · FIFO and every N4 row have the same order inside each queue (FIFO), the same outer rule, the same total buffer (128), no AQM and no token bucket. An N4 row differs from N1 · FIFO only in having four queues plus a dispatch rule and an inner rule. You are right that FIFO and JSQ are not alternatives: they decide different things. N4 · JSQ-b / RR is "FIFO inside four queues, joined by JSQ-b, served round robin", and the comparison measures what the queue split plus those two rules add.

## 7. Problems found and what was done

| problem | effect | what was done |
|---|---|---|
| disk at the eviction edge; my gate allowed down to 19.6 GB, below the kubelet's 20.53 GB | runs could start inside the eviction zone | gate raised to 21 GB; campaign pauses during eviction storms and stops if the UPF pod is replaced |
| another user's 8 training jobs kept the host load near 11.5 (gate 11.2) | campaign paused for hours | gate raised to 0.6 × cores = 19.2 (SPEC §11). The 16 runs above 11.2 have voice 99th-percentile delay 1.502 ms, against 1.494 ms in the other 577 (spread 0.035 ms, correlation 0.11): no effect |
| fairness index divided 0 by 0 when best-effort was fully starved (1.25 × C, SP) | 31 runs crashed in analysis | metric made undefined when every flow is starved; the 31 runs re-analysed from saved raw data, not re-run |
| results file lost its header line when the first launch was stopped | file unreadable by column name | header restored; data rows intact |
| the QFI-check helper on PC2 stayed up 25 s and answered the first run's handshake | first run after each campaign start crashed and was retried | helper stopped after the check; analysis ignores packets outside a flow's schedule |
| I said Task 3 would start automatically after Task 2; I had not set that up | testbed idle about 3 h | Task 3 started by hand |
| the first version of this report was hard to follow | configurations hidden behind short labels, overlapping lines, undefined terms | this revision: explicit columns, glossary, split-panel figures with legends, full-sentence findings |

## 8. Part D — proposed additional experiments (not started; waiting for approval)

All runs use the same scheduler, link capacity (20 Mbit/s) and analysis, with 10 paired reps per point and about 55 s per run, including set-up.

| experiment | what varies | configurations | runs | time |
|---|---|---|---|---|
| D1 voice stress | number of voice flows 4, 8, 16, 23 (23 = all phones with a voice QoS flow, given 4 gaming flows); gaming 0.8 × C, best-effort 0.5 × C fixed | SP + N1 · FIFO; WFQ W-GBR + N1 · FIFO; WFQ W-PDB + N1 · FIFO; WFQ W-GBR + N1 · FIFO + EDF-drop | 4 × 4 × 10 = 160 | ≈ 2.5 h |
| D2 single class | gaming only at 0.6–1.25 × C; voice only with 4, 8, 16, 23 flows; best-effort only at 0.5, 1.0, 1.25 × C | gaming: N1 · FIFO and N1 · FIFO + EDF-drop; voice and best-effort: N1 · FIFO (with one class the outer rule plays no part) | 120 + 40 + 30 = 190 | ≈ 3 h |
| D3 one flow per class | 1 voice + 1 gaming + 1 best-effort; gaming 0.6, 0.8, 0.9, 1.0 × C | SP with N1 · FIFO, EDF-VC, EDF-drop, RED, CoDel | 4 × 5 × 10 = 200 | ≈ 3 h |
| D4 four queues with per-flow dispatch (from B2) | gaming 0.6–1.25 × C | SP, N4, per-flow RR / JSQ-b / LEW × inner RR / OHOL | 6 × 6 × 10 = 360 | ≈ 5.5 h |

**Limits of the testbed for D1 and D3, stated before running:**

- **D1 cannot push voice to its PDB under SP.** The core caps each voice flow at 128 kbit/s, and at most 27 phones have voice QoS flows, so voice can offer at most about 3 Mbit/s, 0.15 × C. Under SP voice is always first, so it will not miss its PDB. D1 therefore stresses voice through WFQ, where its weight share can be smaller than its load: W-GBR gives voice 2.56 % ≈ 0.5 Mbit/s. Making voice miss under SP would need the subscriber profile's voice MBR raised. That is a change to the 5G core configuration, and only with your approval.

- **D3 stops at 1.0 × C for the same reason on gaming:** one gaming flow above about 20.7 Mbit/s exceeds its MBR in the UPF, before the scheduler.

Total if all four are approved: about 910 runs, about 14 h of testbed time.