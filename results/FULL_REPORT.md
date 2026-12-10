# The downlink pipeline study: everything that was done, explained from zero

*Written 2026-09-30 for readers who were not part of the work. Every technical word is explained the first time it is
used, and again in the glossary at the end (Appendix A). Every number comes from a results file in the repository; the
file is named next to the number. This document is also the source for the slides (Appendix C).*

*Status: complete. The end-to-end configuration grid (§12.3) finished on 2026-09-30 at 16:32.*

---

## 0. How to read this document

- **Structure.** §1 says in plain language what the project is about. §2 teaches every concept needed later (mobile
  networks, quality of service, queues, schedulers, token buckets, reinforcement learning, statistics). §3 describes the
  system we study. §4 describes the tools (two simulators and a real testbed). §5 defines every metric. §6 is the project
  history before this phase. §7–§12 are the studies and their results, in the order they were done. §13 lists the
  problems we hit on the testbed and how they were handled. §14 lists every decision taken, §15 the limits and open
  questions. Appendices: glossary, file map, slide outline.
- **Numbers.** "%" is a share (e.g. 95 % of seconds). "pp" (percentage points) is a difference between two percentages:
  going from 90 % to 95 % is +5 pp. "Mbps" (also written Mbit/s) is megabits per second, a rate. "ms" is milliseconds.
- **Brackets.** `95.8 [92.9, 98.3]` means: the average is 95.8, and the 95 % confidence interval (§2.9) is 92.9 to 98.3.
  On the testbed, where we repeat each experiment only 3–5 times, brackets are instead `[lowest, highest]` over the
  repetitions.
- **Bold** in a results table marks a difference that passes our pre-fixed effect-size rule (§2.9).

---

## 1. What this project is about, in one page

A mobile network (4G, 5G) carries many kinds of traffic at once to the same phone or to phones in the same cell: a voice
call, an online game, a video, a file download. At some point on the path from the internet to the phone there is a link
that cannot carry everything that arrives: the **bottleneck**. When too much traffic arrives, something must decide
**what gets through, what waits, and what is thrown away**.

Some traffic has a **guarantee**: the operator promised a voice call and a cloud-gaming session a minimum rate and a
maximum delay. Other traffic has no guarantee (**best-effort**: web, video, downloads); it should get as much as possible
of whatever is left, but never at the expense of the guarantees.

That decision is made by three mechanisms, one after the other, which together we call the **downlink pipeline**
("downlink" = towards the phone):

1. **Admission** — decides how much of each flow is allowed in at all (a "token bucket", §2.7).
2. **Queueing** — decides where admitted packets wait, and which are dropped when a waiting area is full (§2.5).
3. **Scheduling** — decides which waiting packet is sent next (§2.6).

**The research goal of the larger project** is an **RL-PCF**: a controller that uses **reinforcement learning (RL)**
(§2.8) inside the 5G **Policy Control Function (PCF)** (§2.1) to set, for every flow, the rates the network enforces.
The PCF can only set a few numbers per flow (a guaranteed rate and a maximum rate, §2.2); it cannot change how the
network's queues and scheduler are built. So before building the RL-PCF we had to answer: **which queues and which
scheduler should the network use, and which admission mechanism, so that the PCF's two numbers are the right knobs?**
That is this phase: study the pipeline, choose ("freeze") the best design, put it on the real testbed, and give the
RL-PCF agent a clean interface to it.

**The answer, in short** (details in §7–§12):

- **Scheduler: strict priority** (voice first, then gaming, then best-effort). It protects the guarantees best in every
  study. Rules that give best-effort a fixed share (a "floor", weighted round robin, FIFO) always cost the guaranteed
  traffic, badly when gaming is bursty.
- **Queues: one queue per flow**, with the class's flows served in turn (round robin). On real hardware a single shared
  queue per class lets one gaming flow fall far behind the others.
- **Admission: a standard three-colour token bucket per phone (RFC 2698), switched off by default**, whose two rates
  (CIR, PIR) the PCF sets. With strict priority, admission never changes whether the guarantees are met; it only decides
  how much best-effort gets through, which is exactly what the RL-PCF will control.
- **No separate queue for "excess" packets**: it reorders 17–50 % of a flow's packets on real hardware (the limit fixed in
  advance was 1 %).
- **No fixed best-effort floor**: on hardware with bursty gaming it cost the worst gaming flow 8–23 points of SLA on every
  repetition.
- **Is RL needed for the scheduler?** No: a simple hand-written rule matches the RL agent, in simulation (pre-registered
  test) and on the testbed. This is marked **provisional**: the real RL question is for the PCF, and there the reward
  design is still open (§11).
- **End-to-end grid on the testbed** (25 configurations × 4 scenarios, §12.3): strict priority is the only scheduler
  that protects the guarantees on its own; the pre-registered rule picks "two-colour bucket · FIFO per class · strict
  priority" by a margin that is not consistent across reps, while it consistently costs best-effort, so the frozen design
  stands (D18).
- The frozen pipeline runs on the testbed, and the PCF's knob `set_rates(ue_ip, cir, cbs, pir, pbs)` was verified end to
  end with live traffic (41 of 42 checks pass, §12.2).

---

## 2. Background, from zero

### 2.1 The mobile network and its parts

- **UE (User Equipment)**: the phone or device. In our experiments each UE carries exactly one **flow**.
- **Flow**: one stream of packets between one application and one UE (e.g. one voice call). A **packet** is one unit of
  data sent over the network (here 512 bytes of application data, called the **payload**, plus headers).
- **gNB**: the 5G base station (the antenna site). It sends data to the UE over the radio.
- **Core network**: the servers behind the base stations that route traffic and apply policy. In 5G it is split into
  **network functions (NFs)**, each a program with one job:
  - **UPF (User Plane Function)**: the router that every data packet of a UE passes through; it is where rates are
    enforced and where our queues and scheduler live.
  - **SMF (Session Management Function)**: sets up each UE's data session and tells the UPF what to enforce.
  - **PCF (Policy Control Function)**: decides the policy (which quality of service each flow gets, with which rates).
    The **RL-PCF** is our planned learning version of it.
  - **AMF**: handles UE registration and mobility. **NWDAF**: network analytics (used in earlier phases, §6).
- **Downlink** = from the network to the UE (what we study); **uplink** = from the UE to the network.
- **User plane** = the data packets themselves; **control plane** = the signalling that configures the network.
- **N3**: the name of the link between the UPF and the gNB. On our testbed N3 is the **bottleneck**: every downlink packet
  of every UE crosses it, and we set its capacity.
- **GTP-U**: the tunnelling protocol on N3: each user packet is wrapped in extra headers. A 512-byte payload becomes a
  **598-byte frame** on N3 (measured on 2026-09-29); every rate we set on N3 is scaled by 598/512 for this reason.
- **Open5GS**: the open-source 5G core software we run. **UERANSIM**: open-source software that emulates the gNB and the
  UEs (the radio is simulated in software, not real radio).

### 2.2 Quality of service (QoS) in 5G

- **QoS flow**: 5G's unit of treatment; every packet belongs to one. It is identified by a **QFI** (QoS Flow Identifier)
  and has a **5QI** (a standardised class number describing delay and loss targets).
- **GBR flow (Guaranteed Bit Rate)**: a QoS flow with a promised minimum rate. **Non-GBR**: no promise (best-effort).
- **GFBR (Guaranteed Flow Bit Rate)**: the promised minimum rate of a GBR flow.
- **MFBR / MBR (Maximum Flow / Bit Rate)**: the most the flow may use; traffic above it is cut.
- **PDB (Packet Delay Budget)**: the maximum delay the class should see.
- **QER (QoS Enforcement Rule)**: the rule the SMF installs in the UPF to enforce these rates for one flow.
- **PCC rule**: the policy rule the PCF sends; it carries the 5QI, GFBR, MFBR for a flow.
- **What the PCF controls**: per flow, essentially **GFBR and MFBR** (plus the class and a priority). It does **not**
  control how many queues the UPF has or how the UPF's scheduler works: those are implementation choices of the vendor.
  That is why this study freezes the queues and scheduler and leaves the per-flow rates as the PCF's knob.

### 2.3 Our three traffic classes and their SLA

A **class** is a group of flows treated the same way. We use three:

| class | stands for | rate each flow sends | guaranteed rate (GFBR) | maximum (MBR) | delay budget | loss allowed |
|---|---|---|---|---|---|---|
| voice | a voice call | 0.12 Mbps | 0.064 Mbps | 0.128 Mbps | 100 ms | 2 % |
| gaming | a cloud-gaming stream | 12 Mbps | 10 Mbps | 20 Mbps | 50 ms | 10 % |
| best-effort (BE) | web, video, downloads | 20 Mbps (mean) | none | none | none | none |

Note that voice and gaming send more than their guarantee (0.12 > 0.064, 12 > 10): the guarantee covers most, not all,
of their traffic. This matters for weighted schedulers (§7.2).

**SLA (Service Level Agreement)**: the promise to a guaranteed flow. We check it **every second, per flow**: a
**flow-second** (one voice or gaming flow in one second) **meets its SLA** if in that second (a) it delivered at least 99 %
of min(what it sent, its guaranteed rate), (b) its average queueing delay was within the budget, and (c) it lost no more
than the allowed share of the traffic within its MBR. Best-effort has no SLA; for it we measure how much gets through and
whether it **starves** (a second in which it gets less than 10 % of what it asked for).

### 2.4 The bottleneck, load and feasibility

- **Link capacity (C)**: how many Mbps the bottleneck can carry. We set it per experiment.
- **Offered load**: the total rate all flows send. **ρ (rho) = offered load ÷ capacity**. ρ = 1.2 means 20 % more traffic
  arrives than the link can carry, so something must be dropped or delayed. ρ < 1 is **light load**.
- **Residual capacity**: capacity minus the mean voice + gaming demand, i.e. what is left for best-effort.
- **Feasible scenario**: the link can carry the mean voice + gaming demand (residual ≥ 0). **Infeasible**: it cannot (the
  gaming flows alone ask for more than the link), so **no design can meet every guarantee**; there we can only compare
  how badly designs fail. Of our 200 standard scenarios, 161 are feasible and 39 infeasible (mostly "gaming-heavy").
- **Regimes** (a coarser grouping of the traffic models of §4.6): *light* (light load), *near-capacity* (voice-heavy,
  gaming heavy hitter), *overload* (the other seven).

### 2.5 Packets, queues and buffers

- **Queue**: a waiting line of packets in front of the link. **FIFO (First In, First Out)**: packets leave in the order
  they arrived.
- **Buffer**: the memory for a queue, counted in packets. Standard class buffers here: voice 128, gaming 128,
  best-effort 1500 packets. When a buffer is full, an arriving packet is thrown away: **tail drop**.
- **Backlog**: packets waiting. **Queueing delay**: time a packet waits in queues. **One-way delay**: time from sender to
  receiver (we measure it on the testbed; the fixed propagation part is subtracted).
- **p95 / p99**: the 95th / 99th percentile: 95 % of values are below it. "Gaming p95 delay 12 ms" = 95 % of gaming
  traffic waited less than 12 ms.
- **Jitter**: variation of delay. **Reordering**: packets of one flow arriving in a different order than sent. A packet is
  **reordered with extent ≥ 3** if at least 3 later packets overtook it; that is what makes TCP (the protocol behind most
  best-effort traffic) think a packet was lost and resend it needlessly, cutting its speed.
- **Queue structures we compare** (for each class):
  - **Q1 — one FIFO per class**: all flows of the class share one queue.
  - **Q2 — one FIFO per flow**: every flow has its own queue; the class's queues take turns (round robin, §2.6).
  - **K2 / K3 / K4 — K queues per class** when there are more flows than queues: flow i goes to queue i mod K (i.e.
    flows are dealt out to the queues like cards); flows landing in the same queue share it as a FIFO.
  - **Buffer policy**: `split` = the class buffer divided among its queues; `full` = every queue gets the whole class
    buffer (more memory); `scaled` = one class queue with n × the buffer (same memory as per-flow `full`).

### 2.6 Schedulers

A **scheduler** decides which queue sends next. Ours has **two levels**:

- **Outer rule** — how the three classes share the link:
  - **SP (strict priority)**: always serve voice first; gaming only when voice is empty; best-effort only when both are
    empty. Label `O-SP`.
  - **SPF (strict priority + floor)**: the same, but best-effort is guaranteed a **floor** of 10 % of the link even when
    gaming is busy. Label `O-SPF`.
  - **WRR (weighted round robin) / WFQ (weighted fair queueing)**: classes take turns, each getting a share proportional
    to its **weight**. With equal weights both reduce to plain **round robin**. Labels `O-WRR`, `O-WFQ`. **DRR (deficit
    round robin)** is the packet-level implementation of WRR we use on hardware.
  - **FIFO**: no class distinction at all, one line for everybody. Label `O-FIFO`.
- **Inner rule** — how the queues of one class share the class's turn: FIFO (only one queue), round robin, or strict
  priority by flow number.
- **Work-conserving**: the link never idles while any packet waits. **Starvation**: a class or flow getting (almost)
  nothing for a long time, e.g. best-effort under strict priority when gaming fills the link.

### 2.7 Admission: token buckets, CIR and PIR

- **Token bucket**: a counter that fills with "tokens" at a fixed **rate** up to a maximum **depth** (the **burst**
  allowance). A packet may pass if there are enough tokens, and uses them up. It lets a flow send at the rate on average,
  plus short bursts up to the depth.
- **Police vs shape**: a **policer** drops packets that find no tokens; a **shaper** holds them in a small queue until
  tokens arrive (delays instead of drops).
- **Two-colour bucket**: one rate. Packets within it are **green** (pass), the rest **red** (dropped). Label `ADM-2P`.
- **Three-colour bucket, RFC 2698 trTCM** (Two-Rate Three-Colour Marker, an internet standard): two buckets, checked in
  this order:
  1. the **PIR** bucket (**Peak Information Rate**, depth **PBS**, Peak Burst Size): a packet that does not fit is
     **red** and dropped;
  2. the **CIR** bucket (**Committed Information Rate**, depth **CBS**, Committed Burst Size): a packet that fits is
     **green**; otherwise it is **excess** (passed but marked).
  So at most PIR gets through, of which up to CIR is green. We state every bucket in these four numbers per flow: CIR
  and PIR in Mbps, CBS and PBS in bytes. ("Colour-blind" = the marker ignores any colour the packet already had.)
- **Mapping to 5G**: **CIR ↔ GFBR** (what is guaranteed) and **PIR ↔ MFBR/MBR** (what is admitted at most). So the
  three-colour bucket's two rates are exactly the PCF's two knobs.
- **Excess queue**: an optional separate queue, served last, where excess packets wait instead of in the flow's own
  queue. It splits one flow over two queues, which is why it can reorder packets.
- Older names we no longer use: the "yellow tier/yellow bucket" of earlier reports = excess packets kept in a
  lowest-priority queue. "LEGACY-OVF" = the older two-colour bucket that kept its red packets in such a queue instead of
  dropping them (§7.4). The "chained" variant = an older, non-standard three-colour implementation in which the PIR
  bucket only saw the excess; it is kept only so old results can be reproduced exactly.
- `ADM-0` = no bucket at all.

### 2.8 Reinforcement learning (RL) and controllers

- **Controller**: a program that watches the network and changes a setting. Ours act every **5 s** (the PCF's
  cadence): they look at the last 5 s and choose the pipeline (or the rates) for the next 5 s.
- **RL (reinforcement learning)**: a way to *learn* a controller by trial and error in a simulator. The **agent** sees
  an **observation** (numbers describing the last 5 s), takes an **action** (e.g. which pipeline to use), and receives a
  **reward** (a number saying how good the result was). Training adjusts the **policy** (the mapping from observation
  to action) to get more reward over time.
- **PPO (Proximal Policy Optimization)**: the RL training algorithm we use (library stable-baselines3).
- **Training seed**: the random starting point of one training run; different seeds give different agents.
  **Checkpoint**: a saved trained agent. **Model-selected**: the checkpoint chosen using training traffic only.
- **Hand-written rules** we compare RL against (§7.5): the **spec simple rule** (turn the 10 % floor on when best-effort
  starves), a **tuned** version of it, and the **SLA-keyed rule** (turn the floor on only while voice/gaming are already
  missing their SLA).
- **Lagrangian (constrained) reward**: a reward of the form "best-effort delivered, minus λ × how far the SLA is below its
  target", where the weight **λ (lambda)** is itself adjusted during training (raised while the SLA target is missed).
  This turns "maximise best-effort subject to the SLA" into one number without a fixed trade-off. **Converged**: training
  settled (the SLA target is met and the reward stopped changing).

### 2.9 Statistics and how we decide

- **Scenario**: one concrete traffic situation: how many flows of each class, their traffic shapes, and the link
  capacity. A **traffic model** is a recipe that generates scenarios; a **seed** picks one scenario from a model.
- **Run**: one experiment, 65 s long; the first 5 s are **warm-up** (not scored). **Rep (repetition)**: the same run
  repeated on the testbed.
- **Paired comparison**: two designs are run on exactly the same scenarios and we look at the difference scenario by
  scenario (removes most noise).
- **95 % bootstrap confidence interval (CI)**: a range that, by resampling the scenarios 2000 times, contains the true
  average with about 95 % probability. If the CI of a difference **excludes 0**, the difference is unlikely to be chance.
- **Effect-size rule** (fixed before the final studies): a simulator difference counts only if it is **≥ 2 pp with a CI
  excluding 0**; a testbed difference counts only if it has **the same sign on every rep and is ≥ 0.5 pp** on each.
  Anything else is reported as "no difference / inconclusive".
- **Pre-registration**: writing down the hypothesis, the test and the pass rule **before** running the experiment, so the
  result cannot be tuned after the fact. Our pre-registered decisions are in `DECISIONS.md` (§14) and
  `results/PREREGISTRATION.md`.
- **Seen / unseen**: *seen* scenarios use best-effort traffic shapes that appeared in RL training; *unseen* ones replace
  the best-effort shape with held-out shapes (Pareto bursts or a real Amazon Prime trace) never used in training.
- **Oracle**: for each scenario, the best fixed design chosen after the fact (within 2 pp of the best worst-flow SLA, then
  most best-effort). An upper reference, not a real controller.
- **Pareto front**: when two goals conflict (SLA vs best-effort), the set of designs that no other design beats on both.
  We plot SLA on one axis and best-effort on the other (`results/figures/pareto2_*.png`) instead of adding them.

---

## 3. The system we study

### 3.1 The pipeline

```
 downlink packets for all UEs (from the internet, via the UPF)
      │
      ▼
 ┌──────────────────────────┐   per best-effort UE: no bucket / two-colour / three-colour (CIR, CBS, PIR, PBS)
 │ 1. ADMISSION             │   red → dropped;  green / excess → passed on
 └──────────────────────────┘
      │
      ▼
 ┌──────────────────────────┐   Q1 one FIFO per class | Q2 one FIFO per flow | K queues per class
 │ 2. QUEUEING              │   (+ optional excess queue for three-colour excess packets)
 └──────────────────────────┘
      │
      ▼
 ┌──────────────────────────┐   inner rule: between the queues of one class (round robin, ...)
 │ 3. SCHEDULING            │   outer rule: between classes (SP, SPF, WRR/WFQ, FIFO)
 └──────────────────────────┘
      │
      ▼
 N3 link (the bottleneck, capacity C)  →  gNB  →  radio  →  UEs
```

**Why this order and why together.** Admission decides *what* enters, queueing decides *where it waits and what is dropped
when a buffer is full*, scheduling decides *who goes next*. Each stage can fail alone (a bucket can drop best-effort the
link could have carried; a shared queue can let one flow's burst push out another's packets; a scheduler can starve a
class), and the stages interact. So every result below is for a **full pipeline**, not one stage in isolation.

### 3.2 Design labels used in tables

A design is written `admission|queues[/buffer]|outer rule`, for example `ADM-0|Q2/split|O-SP` = no bucket, one queue per
flow with the class buffer split, strict priority. In the testbed grid (§12.3) the same thing is spelled out in words,
e.g. "no bucket · FIFO per flow · strict priority".

### 3.3 The two teams' parts

The work is split between two developers who share one pipeline and one set of scenarios: **Dev A (Aly)** owns
admission (token buckets); **Dev B (Tony)** owns queueing and scheduling. In this phase the admission conclusions of Dev A
were re-derived on the shared scenarios (§10) so that both halves rest on the same evidence.

---

## 4. The tools

### 4.1 The fluid simulator

A **fluid model** treats traffic as a continuous flow of bits rather than individual packets. Every 10 ms step it
computes, for each flow, what arrives, what the bucket admits, how the queues fill and drain, and what the scheduler
serves. It is fast (thousands of runs per hour), so it is used for the large comparisons: 200 scenarios per design, many
designs. Code: `scripts/rl/pl_sim.py`, `scheduler.py`, `admission.py`. Its known weakness: inside a shared FIFO it
shares service in proportion to arrivals, which real packets do not do (§7.1, §8).

### 4.2 The packet-level simulator

The same arrivals replayed as individual 576-byte packets with real tail-drop FIFOs, packet-by-packet round robin and a
non-preemptive link (`scripts/rl/pl_packet.py`). It checks which fluid conclusions survive when packet timing matters:
random timing within each step, perfectly periodic timing, and 60-frames-per-second gaming bursts.

### 4.3 The testbed (real hardware)

- **PC1** (32 CPU cores) runs a one-node **Kubernetes** cluster (software that runs programs in isolated containers
  called **pods**). The pods include the Open5GS network functions (AMF, SMF, **UPF2**, PCF, …) and UERANSIM (one gNB and
  one UE pod that emulates **30 UEs**, each with its own tunnel interface `uesimtunN` and IP address `10.42.0.x`).
- **PC2** (`192.168.100.2`) is the traffic source: it sends the downlink streams towards the UEs.
- The **bottleneck is the UPF2 pod's `n3` interface** (the N3 link towards the gNB). Linux **tc (traffic control)**, the
  kernel's queueing system, builds our pipeline on it: an **htb** (hierarchical token bucket) at the root sets the link
  capacity; under it a `prio` qdisc implements strict priority (or `drr` for WRR, an htb class tree for the floor); under
  each class a `drr` gives one `pfifo` (packet FIFO) per flow; **policers** (`tc police`) at the root implement the token
  buckets. (A **qdisc** is one tc queueing element.)
- Earlier phases also used the PCF's live control loop and NWDAF on this testbed (§6).

### 4.4 The live measurement engine (built in this phase)

To get exact, per-second, per-flow data on hardware (instead of tool summaries such as iperf's):

- Every flow is a **sequenced UDP stream** from PC2: each packet carries the second it was sent in, a sequence number and
  a send timestamp. (UDP is a simple transport protocol with no retransmission, so what we measure is what the network
  did.)
- On the UE side a receiver per flow counts, **per sender second**, the packets received, the exact losses (from gaps in
  the sequence numbers), each packet's **one-way delay** (receive time − send time, with the clock offset between PC1 and
  PC2 removed) and reordering (packets arriving behind a higher sequence number).
- Once per second the tc counters on the UPF are sampled (per-UE packets offered, policer colours, per-queue sent / dropped
  / backlog), as an independent cross-check.
- Controllers run the **same code as in the simulator** on these live records every 5 s and rebuild the tc tree when
  they switch pipeline.
- Output per run: `results/raw/testbed_live/<run>/persecond_flows.csv` (one row per flow per second),
  `persecond_tc.csv`, `decisions.csv`, `meta.json`. These raw files are the "not aggregated" data.

### 4.5 Validity checks (a run is thrown away and retried if any fails)

Every sender reported all its seconds; the emulated radio dropped no packets; no radio link failure; PC1/PC2 clocks agree
within 50 ms; the tc root never sent above its configured rate (so the bottleneck was really enforced); the node is not
under **disk pressure** and not overloaded (CPU load ≤ 0.35 × cores), because UERANSIM's software radio slows down and
adds delay when the CPU is busy; and (added in this phase, §13) **the UPF container did not restart during the run** and
the tc sampler covered the whole run. A run that fails is retried once, then logged.

### 4.6 Traffic models and scenarios

Ten traffic models (`scripts/rl/traffic_model.py`); each seed draws the number of flows, the split between classes
(random around the model's mix), the load ρ and the traffic shapes:

| traffic model | flows | class mix voice : gaming : BE | load ρ | best-effort shapes | gaming shapes |
|---|---|---|---|---|---|
| balanced, smooth | 5–9 | 1 : 2 : 2 | 1.1–1.4 | constant | constant |
| balanced, bursty | 5–9 | 1 : 2 : 2 | 1.1–1.4 | on/off, Pareto | on/off, trace |
| gaming-heavy, smooth | 5–9 | 1 : 6 : 1 | 1.1–1.4 | constant | constant |
| gaming-heavy, bursty | 5–9 | 1 : 6 : 1 | 1.1–1.4 | on/off, Netflix trace | trace, on/off |
| best-effort-heavy, streaming | 5–9 | 1 : 1 : 6 | 1.1–1.4 | Netflix, Amazon traces | constant, trace |
| best-effort-heavy, downloads | 5–9 | 1 : 1 : 6 | 1.1–1.4 | download trace, constant | constant |
| voice-heavy | 8–14 | 6 : 1 : 1 | 1.0–1.3 | on/off, constant | constant, on/off |
| gaming heavy hitter | 6–10 | 1 : 3 : 2 | 1.0–1.3 | on/off, constant | constant, trace (some gaming flows 2–4 × larger) |
| best-effort heavy hitter | 6–10 | 1 : 2 : 3 | 1.1–1.4 | constant, download trace | constant, on/off (some BE flows 3–6 × larger) |
| light load, bursty | 5–9 | 1 : 2 : 2 | 0.8–1.05 | on/off, Pareto, Netflix | on/off, trace |

- **Shapes**: *constant* = steady rate; *on/off* = alternating bursts and silence; *Pareto* = heavy-tailed random bursts;
  *traces* = recorded real sessions: best-effort from a production 5G network (Netflix, Amazon Prime, file downloads;
  UCC 5G dataset), gaming from real cloud-gaming captures (PlayStation Now, Stadia) at 10 ms resolution.
- **Standard set**: 10 models × 20 seeds = **200 scenarios**, each in a seen and an unseen version. Fresh sets for
  confirmation: seeds 20–59 and 60–99 (400 scenarios each). RL training uses only seeds ≥ 1000 and only seen shapes.
- **Colour-contention scenario** (built in this phase, §8.2): 2 voice, 4 gaming, 5 best-effort flows (one greedy
  40 Mbps constant, four modest 3 Mbps on/off flows with random phase); voice + gaming take 80 % ("moderate") or 92 %
  ("tight") of the link; gaming constant or a real trace.

---

## 5. Metrics (exact definitions)

| metric | definition | how to read it |
|---|---|---|
| **β (one SLA value per run)** | bad voice/gaming flow-seconds ÷ active voice/gaming flow-seconds (pooled); **SLA met ⇔ β ≤ 0.05** | 0 = perfect, 1 = every guaranteed flow-second failed; best-effort has no β (§12.4) |
| **worst-flow SLA %** | for each voice/gaming flow, the % of its seconds that met the SLA (§2.3); then the **lowest** over all voice/gaming flows of the run | the headline guarantee metric: 100 = every guaranteed flow met its SLA every second. We use the worst flow because an average can hide one starved flow |
| voice / gaming SLA % | % of all flow-seconds of that class that met the SLA | per class |
| GBR flows meeting SLA | count of voice/gaming flows whose own SLA % ≥ 95 % | "how many SLAs were satisfied" |
| **best-effort delivered %** | best-effort bytes delivered ÷ offered, whole run | 0–100 |
| **starved seconds %** | seconds in which best-effort got < 10 % of its demand | lower is better; "starvation rate" |
| BE flow-seconds starved | the same test per best-effort flow | counts |
| BE max-min attainment | how close the best-effort flows are to a fair (water-filling) split of what best-effort got; the worst flow's attainment | fairness among best-effort flows |
| worst modest BE flow | delivered share of the smallest best-effort flow | fairness |
| gaming p95 delay | 95th percentile of gaming queueing delay (byte-weighted) | against the 50 ms budget |
| reordering (extent ≥ 3) % | share of a best-effort flow's packets that at least 3 later packets overtook; worst flow of the run | limit fixed in advance: 1 % |

**Why no single score.** Earlier slides showed an RL "score" above 1.0 (e.g. 1.056, 1.103). That was the RL *reward*
(SLA margin + 0.25 × best-effort − starvation), which can exceed 1 and lets a design with no SLA and full best-effort
look like one with full SLA and no best-effort. **It is no longer reported anywhere.** Every result now shows the SLA,
best-effort and starvation separately; RL is still *trained* on a single number but *judged* only on the separate
metrics.

---

## 6. Project history before this phase (from the project notes)

1. **RL as the PCF on the testbed (June 2026).** The original PCF used a fixed "congestion ladder": when the NWDAF
   reported congestion, it multiplied the non-GBR (best-effort) MBR by a factor down to 0.4. We replaced the ladder by an
   RL agent trained in a simulator calibrated on testbed measurements, fixed several Open5GS bugs on the way (a UPF packet
   classification bug that sent gaming traffic into the best-effort flow; a PCF that compounded the reduction every cycle;
   a PCF file-descriptor leak; per-flow reporting errors), and added a real shared bottleneck (tc on N3), without which
   throttling best-effort could not free capacity for gaming. Result: on congested scenarios the RL agent protected the
   gaming flow better than the static policy in 7 of 7 scenarios and better than the heuristic in 5 of 7.
2. **Queue stage (Sep 16).** A three-queue round-robin design ("rr3", one queue per class, per-flow round robin inside)
   was built in the simulator and on tc and validated: at ρ = 1.4 gaming went from 1.74 Mbps (86 % loss) under the old
   two-queue strict design to 9.77 Mbps (19 % loss), within a few percent of the model.
3. **Admission stage (Sep 22, Dev A).** Large simulator grids (54 traffic cells × 131 bucket configurations × 8 seeds, on
   synthetic and on real traces) produced four rules for which bucket to use in which situation; these are the "claims
   (a)–(d)" re-checked in §10.
4. **Scheduler stage and review loop (Sep 23–29).** The queue/scheduler catalogue, the 200-scenario comparison, the RL
   chooser and its pre-registered tests went through eight rounds of internal review; this is the basis of §7.
5. **This phase (Sep 29–30).** The professor's checklist from the Waterloo meeting was audited item by item, the token
   bucket was re-expressed as a standard RFC 2698 bucket in CIR/PIR, the open questions were tested with pre-registered
   rules, the pipeline was frozen and implemented on the testbed with the PCF interface, and the end-to-end checks were run
   (§8–§12).

---

## 7. Results I — queues and schedulers in the simulator

All numbers in §7 are from the fluid simulator on the 200 standard scenarios unless stated; source
`results/csv/gaps_designs.csv`, `fixed_designs.csv`, full tables in `results/EXPLAINED.md` §3–6 and Appendix A.

### 7.1 One queue per class, one per flow, or K per class

Strict priority, no bucket, split buffer. Worst-flow SLA %:

| queues | feasible (161) | infeasible (39) |
|---|---|---|
| Q1 one FIFO per class | 95.8 [92.9, 98.3] | 45.0 [31.2, 58.8] |
| K2 | 95.2 | 40.4 |
| K3 | 95.5 | **36.1** (−9.0 pp vs Q1, CI excludes 0) |
| K4 | 95.2 | 40.1 |
| Q2 one FIFO per flow | 95.6 | 47.0 |

- **When the guarantees fit (feasible), the number of queues hardly matters.**
- **In gaming overload, sharing a few queues among more flows hurts the worst flow**, because round robin gives each
  *queue* an equal share, not each *flow*: with 7 gaming flows in 3 queues (3 + 2 + 2), each flow in the crowded queue
  gets 1/9 of the class and the others 1/6. Only K = 3 is significantly worse. This is the professor's "3 queues per
  class, round robin inside, strict priority outside" design: 95.5 % feasible, 36.1 % infeasible.
- **How flows are let in when there are more flows than queues**: flow i → queue i mod K, fixed for the flow's life (so
  its packets stay in order); flows in the same queue share it as a FIFO; no flow is ever refused.
- **Dispatch policy** (which flow goes to which queue): round robin by index vs "demand-balanced" (biggest flows first,
  each to the least-loaded queue): **no difference passes the rule** (`dispatch.csv`); the K < n penalty is structural.
- **Memory**: giving every per-flow queue the whole class buffer (`full`) raises the gaming delay tail a lot in overload
  (p95 8.7 → 44.6 ms) for little SLA gain.
- **Packet-level check** (`packet_validation_*.csv`): with realistic 60 fps gaming frame bursts (~43 packets per frame),
  splitting a small class buffer across per-flow queues loses worst-flow SLA (−11.6 to −26.1 pp); with perfectly periodic
  arrivals a shared FIFO "locks out" one flow and per-flow queues win (+5.7 pp). So packet timing matters; the testbed
  (§7.6) settles it for real packets.

### 7.2 Outer rules (how classes share the link)

One queue per class, no bucket. Cells: **worst-flow SLA % / best-effort % / starved seconds %**:

| outer rule | feasible | infeasible |
|---|---|---|
| SP strict priority | **95.8** / 57.3 / 3.6 | **45.0** / 10.7 / 77.1 |
| SPF strict priority + 10 % floor | 94.7 / 58.2 / 0.6 | 19.7 / 34.2 / 6.3 |
| WRR (weights from guaranteed rates) | 17.3 / 65.3 / 0.6 | 8.9 / 34.3 / 6.8 |
| FIFO | 16.6 / 70.3 / 0.0 | 6.5 / 64.9 / 0.0 |

- **The outer rule decides the guarantee.** Strict priority is best on worst-flow SLA; every rule that gives best-effort
  more costs the guarantee.
- **The floor** costs little when the guarantees fit but a lot in gaming overload (45.0 → 19.7 %): the 10 % for
  best-effort comes straight out of gaming.
- **WRR with weights computed from the guaranteed rates fails** because voice and gaming send more than their guarantee,
  so they are held below their demand.
- **Inner rule**: strict priority *by flow number* inside a class starves the last flows (infeasible, per-flow queues:
  worst flow 21.7 % vs 47.0 % with round robin) while the class *average* looks fine: the worst-flow metric exposes it.
- **Token bucket × scheduler**: under strict priority a two-colour bucket (rate = residual) never improves the guarantee and
  costs best-effort (57.3 → 40.0 % feasible). Under WRR or FIFO it is what rescues the guarantee (FIFO: 16.6 → 87.6 %),
  because it removes the best-effort flood before the queues. **Bucket and scheduler are substitutes** for protecting the
  guarantee; strict priority does it without throwing best-effort away.

### 7.3 WRR/WFQ with real weights

The weights were then set from **demand** (voice 1.5 × its demand share, best-effort weight w_BE, gaming the rest) and
w_BE was swept (`gaps_designs.csv`, EXPLAINED §6). One queue per class, feasible: w_BE 0.02 → 0.40 moves worst-flow SLA
95.4 → 75.0 % and best-effort 57.4 → 65.6 %; infeasible: worst-flow 39.3 → 7.4 %, best-effort 15.5 → 82.4 %. **At
w_BE = 0.10 WRR is exactly the operating point of strict priority + 10 % floor** (94.7 / 58.2 / 0.6 both), and at 0.02
close to plain strict priority. So weighted sharing reaches the *same* trade-off points as priority + floor, not better
ones; the bad WRR result of §7.2 came from the guarantee-based weight formula. (Old reports that called equal-weight round
robin "WFQ" carry a correction note.)

### 7.4 Legacy design: two-colour bucket keeping its red packets in a lowest-priority queue

Rate = half the residual per best-effort flow (median 6.65 Mbps in feasible scenarios). Keeping the red packets in a queue
served last instead of dropping them gives best-effort back most of the spare capacity (+38.5 pp feasible) and never
touches the guarantees (the queue is served last). But against **no bucket at all** it gains little when feasible and
loses in overload (8.2 % vs 10.7 %), and a 10 % floor does not stop starvation with it (79.8 % starved seconds), because
in overload nearly all best-effort ends up in the excess queue that the floor does not cover.

### 7.5 Adaptive controllers and RL (simulator)

**What the controllers choose from**: 32 pipelines (bucket off/on × 4 queue options × SP/SPF/WRR/FIFO), every 5 s.
**RL reward** used for training (`results/REWARD.md`): with S = share of voice/gaming flow-seconds meeting the SLA in the
last 5 s, B = best-effort delivered share, Z = share of starved seconds: `reward = B if S = 1, else −10 × (1 − S)`, then
`− 1 × Z`. The SLA acts as a **gate**: the agent can never buy best-effort with SLA. **Known blind spot**: whenever S < 1
the best-effort term disappears, which happens in 61 % of 5 s intervals in gaming overload, exactly where the trade-off
lives.

**Pre-registered head-to-head on 400 fresh scenarios** (seeds 60–99, `s6_h7_tests.csv`); "RL necessary" only if the rule
loses > 2 pp worst-flow SLA (CI excluding 0) or RL gains ≥ 5 % best-effort without losing SLA, on both seen and unseen:

| test | where | RL vs | worst-flow SLA, RL − rule | best-effort, RL − rule | RL necessary? |
|---|---|---|---|---|---|
| H7 | gaming overload | SLA-keyed rule | +0.25 to +0.54 pp | −1.4 to −2.7 pp | **no** |
| H8 | gaming overload | spec simple rule | +31 to +36 pp | −12.7 to −13.5 pp | yes |
| H9 | feasible | spec simple rule | +0.9 to +1.2 pp | −2.0 to −3.0 pp | **no** |

![Controllers on the SLA / best-effort plane (simulator, seeds 60–99; bars = 95 % CI; dashed = Pareto front).](figures/pareto2_controllers.png)

*Controllers on the SLA / best-effort plane (simulator, seeds 60–99; bars = 95 % CI; dashed = Pareto front).*

So: when the guarantees fit, the spec's simple rule is enough; in gaming overload the spec's rule is not (it switches the
floor on when best-effort starves, i.e. exactly when gaming cannot spare it), but the **SLA-keyed rule matches RL**. RL is
not necessary on the tested traffic. RL training was also unreliable (2 of 5 training seeds learned the useful behaviour).
Earlier confirmed results (seeds 20–59): RL delivers +7 to +8 pp more best-effort than the best fixed design in gaming
overload (H1) with fewer starved seconds (H2), but at a cost of in-profile gaming bytes (−1.2 to −1.6 pp) and more gaming
delay: a trade-off chosen by the reward, not a free gain. **This verdict is PROVISIONAL**: the real RL question is on the
PCF's action space and reward (§11).

---

## 8. Results II — the three-colour bucket and the excess queue

### 8.1 The question

The professor asked whether a three-colour bucket (with an excess queue) is needed or whether two colours suffice. An
earlier answer "two-colour is sufficient" was criticised because (1) it was stated with ambiguous rates ("× residual"
instead of CIR/PIR), (2) its 12–19 pp best-effort gain came from comparing a two-colour bucket at a *high* rate with one at
a *low* rate (i.e. from admitting more, which a two-colour bucket can do by itself), and (3) the mechanism was never
exercised: under strict priority best-effort is served last anyway, so a colour tag cannot matter. So the question was
redone properly.

**The arms compared** (per best-effort flow; "residual" = capacity left after mean voice + gaming demand, divided by the
number of best-effort flows; every result table states the resulting Mbps):

| arm | meaning |
|---|---|
| T0 | no bucket |
| T1 | two-colour at CIR |
| T2 | two-colour at PIR (same admitted volume as the three-colour arms) |
| T2-Q2 | T2 with one queue per flow |
| T3 | three-colour RFC 2698, excess stays in the flow's queue |
| T4 | three-colour + excess queue, one green queue per flow |
| T4-Q1 | three-colour + excess queue, one green queue per class |

The **key comparison** is **T4 − T2**: same admitted volume, with vs without the colour mechanism.

### 8.2 Simulator results (200 scenarios × seen/unseen, strict priority; `colour_rfc2698_tests.csv`)

- **T2 − T1 (admit more)**: +7 to +21.7 pp best-effort in every regime. This is where the earlier "12–19 pp" came from:
  admitted volume, not colour.
- **T4 − T2 (the colour mechanism at equal volume)**: **no best-effort gain anywhere**; losses of −1.6 to −4.6 pp in the
  light and near-capacity regimes (several pass the rule as losses). Reordering proxy of T4: ~40–50 % of a flow's packets.
- **Colour-contention scenario** (§4.6; 30 seeds; `colour_contention_tests.csv`): three-colour + excess queue vs
  two-colour at the same PIR (CIR 2.41 / PIR 4.82 Mbps at 80 % load, CIR 0.84 / PIR 1.68 Mbps at 92 %):
  - **no SLA loss anywhere**; with trace gaming, tight load and the floor, it even protects gaming (+6.6 to +8.7 pp
    worst-flow SLA), because the floor then covers only green packets;
  - but it **costs best-effort fairness** in 14 of the 16 cells (worst modest flow −1.9 to −19.7 pp, max-min attainment
    down to −26 pp; the two exceptions, +1.9 and +5.1 pp, are trace gaming with one queue per class at 80 % load) and,
    with the floor at 92 % load, 57–100 pp more starved seconds.

![Contention scenario, simulator: every admission × queue × outer-rule arm on the SLA / best-effort plane.](figures/pareto2_contention.png)

*Contention scenario, simulator: every admission × queue × outer-rule arm on the SLA / best-effort plane.*

### 8.3 Hardware results (`testbed_live_colour2698.csv`, 84 runs; `testbed_live_contention.csv`, 72 runs)

- The RFC 2698 marker works exactly on the UPF: a 10 Mbps flow at CIR 2 / PIR 5 Mbps delivered 5.02 Mbps, with 50 % red,
  green and excess in the right shares, every excess packet in the excess queue.
- **Reordering, exact count from sequence numbers** (`colour_hw_reordering.csv`): every excess-queue run reordered
  **16.9–50.0 %** of a best-effort flow's packets (extent ≥ 3); every other run ≤ 0.12 %. The limit fixed before the runs
  was **1 %** (D2).
- T4 − T2 on hardware (rep by rep, `colour_hw_tests.csv`): no difference in three of the four ablation scenarios and at
  both contention loads without the floor (e.g. +0.0 pp SLA, +0.1 pp best-effort at the tight load); with the floor,
  best-effort −1.7 to −1.8 pp on every rep. **One exception**: in *light load, bursty* the excess queue gives
  +1.7 pp worst-flow SLA and +0.9 to +1.3 pp best-effort on every rep (passes the hardware rule), but reorders 19–37 % of
  that flow's packets there. Test (1) below is judged on the simulator's 200 scenarios (≥ 2 pp rule), where it fails.

### 8.4 Freeze decision (rule fixed before the results, D4; `freeze_decision.json`)

The excess queue enters the frozen design only if it passes all three tests:

| test | result |
|---|---|
| (1) best-effort gain vs two-colour at the same admitted volume | **fail** |
| (2) contention scenario: no voice/gaming SLA loss and a gain in SLA or fairness | pass (with fairness losses elsewhere) |
| (3) reordering ≤ 1 % | **fail** (max 50.0 %, hardware) |
| **excess queue in the frozen design** | **no** |

The three-colour *marker* stays, but only as **measurement**: per flow it counts green / excess / red packets, i.e. how
far the flow runs above its guaranteed rate. Excess packets stay in the flow's own queue, so no reordering.

### 8.5 The best-effort floor, with and without the three-colour tag

The contention scenario ran both with and without the 10 % floor. Simulator: with bursty gaming the floor costs the
guarantee (worst-flow 92.6 → 78.1 % at 80 % load, 75.6 → 61.5 % at 92 %) while removing starvation. Hardware, constant
gaming: no SLA cost. Hardware, **trace (bursty) gaming** (`testbed_live_floortrace.csv`, 3 reps): floor on − off, rep by
rep: **worst-flow SLA −8.3, −18.3, −23.3 pp**; best-effort +6.5, +5.0, +5.6 pp; starved seconds −31.7, −25.0, −21.7 pp.
Same sign on every rep → the frozen design has **no fixed floor** (D11). If starvation protection is wanted, it belongs in
an SLA-keyed controller that switches the floor on only while the guarantees are already failing.

---

## 9. Results III — the testbed campaigns for queues and controllers

### 9.1 Fixed designs on hardware vs the model (`testbed_agreement.csv`, 6 designs × 4 scenarios × 3 reps)

Throughput trade-offs match the model within about 1 point. What the model gets wrong is sharing **inside one FIFO**: on
real hardware, flows sharing one tail-drop FIFO lose very different fractions. Gaming-heavy smooth: worst gaming flow
delivered **53.8 %** with one queue per class vs **89.4 %** with one queue per flow (model: 90.9 % for both). **On
hardware, per-flow queues are the better default** whenever gaming can overload the link.

### 9.2 Controllers in closed loop on hardware (`testbed_live_runs.csv`, 72 runs, 4 scenarios × 6 controllers × 3 reps)

| scenario | RL | SLA-keyed rule | spec simple rule | best fixed (Q2 + SP) |
|---|---|---|---|---|
| balanced, smooth | 100.0 / 20.4 | 100.0 / 20.4 | 77.2 / 26.2 | 100.0 / 20.4 |
| light load, bursty | 97.8 / 44.6 | 97.8 / 44.6 | 83.9 / 48.6 | 97.8 / 44.8 |
| gaming-heavy, smooth | 97.2 / 0.5 | 96.7 / 0.5 | 0.0 / 34.8 | 100.0 / 0.5 |
| gaming-heavy, bursty | 38.3 / 9.1 | 35.6 / 13.0 | 30.6 / 13.7 | 36.7 / 8.7 |

(cells: worst-flow SLA % / best-effort %, mean over 3 reps)

- The model predicts the hardware decisions and throughput closely.
- **RL and the SLA-keyed rule are identical in 3 of 4 scenarios**; in gaming-heavy bursty the rule gives 2–6 pp more
  best-effort, RL 0–5 pp more worst-flow SLA.
- **The spec's simple rule fails on hardware** even when feasible (−17 to −28 pp), because the pipeline it switches to
  (one queue per class + floor) is unfair on real packets.
- Residual loss outside the scheduler: about 0.1 % of packets are lost between PC2 and the UPF; for voice (≈24 packets/s)
  one lost packet is 4 % of a second, above its 2 % tolerance, so a few voice seconds per run fail regardless of design.

---

## 10. Results IV — the admission claims, re-derived on the shared scenarios

Dev A's four admission rules came from a separate grid (54 fixed cells, ρ 1.0–1.4, 1–8 seeds, no confidence intervals)
under **equal-weight round robin across the three classes (rr3)**. They were re-derived on the **same 400 scenarios** as
everything else, with paired CIs, under rr3 **and** under the frozen strict-priority design (`admission_tests.csv`). The
bucket's CIR was swept from ¼ to 1½ of the residual per best-effort flow; results are reported in Mbps.

| claim | verdict on the shared scenarios |
|---|---|
| (a) no admission when gaming is not under pressure | holds under strict priority; **not under rr3** (there a bucket raises worst-flow SLA 91.0 → 98.8 % at a large best-effort cost) |
| (b) shape instead of police when best-effort is bursty | **supported**: shaping gives +3.4 to +8.3 pp best-effort at the same CIR |
| (c) half the residual when gaming is bursty | **not reproduced as a number**: the best choice is the lowest CIR tested (0.62 Mbps median) — "lower is better", not "½" |
| (d) gaming-heavy with bursty gaming is not fixable by admission | **supported** under both schedulers (best 31.7 % under rr3) |

- **Under strict priority, admission never changes the voice/gaming SLA** (the oracle picks "no bucket" in every
  pressured stratum). It only moves best-effort between delivered, delayed and starved: exactly the trade-off the RL-PCF
  will make.
- **Mapping of Dev A's "unfixable" cells**: the 9 cells called unfixable (mix 1:4:1 with on/off gaming) are all
  **feasible by mean demand**: they fail because gaming's *bursts* collide in its queue, not because the mean demand
  exceeds the link. So they are a different set from the 39 infeasible scenarios; their counterpart in the shared set is
  the traffic model "gaming-heavy, bursty".

---

## 11. Results V — a prototype reward for the RL-PCF

**Why.** The professor's remark "RL ≈ simple rule — that depends on your reward". The chooser's gated reward has the
blind spot of §7.5. **Requirement 1 for the RL-PCF reward (recorded)**: the best-effort term must stay in the reward
whatever the SLA is doing; the SLA must be a **constraint**, not a gate.

**The prototype** (D5, D7): PPO acting on the PCF's knobs, per best-effort flow CIR/CBS/PIR/PBS (PIR 0.2–60 Mbps on a log
scale, CIR = PIR × 0.05–1, bursts 0.01–1 s of rate); reward `r = B − λ · max(0, 0.99 − S) − Z` with λ raised after every
training batch while the SLA is below 0.99 (cap 50); scheduler strict priority with a 10 % best-effort floor (under plain
strict priority admission cannot affect the SLA at all, §10). 10 training seeds, run in the background.

**Result** (`pcf_reward_convergence.csv`, `pcf_reward_eval.csv`):

- **0 of 10 seeds converge** by the pre-registered test (last 20 % of training: SLA pass ≥ 0.98 and reward change < 5 %).
  The SLA stays at 0.85–0.88 and λ keeps rising (19–22 at the end).
- Why: the training traffic contains gaming-overload scenarios in which **no admission setting can reach 0.99** (best-effort
  is already served last; blocking it creates no capacity for gaming). The constraint is unreachable, so λ grows forever.
- **Requirement 2 for the RL-PCF reward (recorded, D12)**: the SLA target must be **attainable per scenario**, e.g. set
  relative to the SLA reached with best-effort fully blocked, or learned per feasibility group.
- What the agents do anyway: when feasible they leave best-effort almost unpoliced (PIR ≈ 56–60 Mbps, close to "no
  bucket": 92.8 % SLA / 53.7 % best-effort vs 92.8 / 54.1 without a bucket); in overload each seed lands somewhere between
  "no bucket" (17.8 % / 30.8 %) and a strict two-colour bucket (47.1 % / 0.0 %).
- "RL not necessary" stays **provisional** whatever this shows: this is only a prototype of the PCF's reward.

---

## 12. Results VI — the frozen pipeline on the testbed, and end-to-end checks

### 12.1 The frozen design and the PCF interface

| stage | frozen choice | why |
|---|---|---|
| queues | one FIFO per flow, class buffer split across the class's flows (voice 128, gaming 128, best-effort 1500 packets) | on hardware a shared class FIFO leaves one gaming flow far behind (§9.1); K < n is worse (§7.1) |
| scheduler | strict priority voice > gaming > best-effort; round robin among a class's flows | best worst-flow SLA of every rule (§7.2); weights reach the same points at best (§7.3) |
| best-effort floor | **none** | costs guaranteed traffic under bursty gaming, on hardware on every rep (§8.5) |
| admission | RFC 2698 three-colour bucket per UE, **unpoliced by default** (CIR = PIR = 10 Gbit/s), rates set by the PCF | no bucket gives the most best-effort under strict priority, and admission never changes the SLA there (§10) |
| excess queue | **no**: excess packets are only counted and stay in the flow's queue | freeze rule D4 (§8.4) |

**The PCF interface** (`scripts/rl/set_final_pipeline.py`):

```python
from set_final_pipeline import FrozenPipeline
fp = FrozenPipeline.attach()                  # find the UE and UPF pods and the UE addresses
fp.apply(link_mbps=50.0)                      # build the frozen tc tree on N3 (application-level Mbps)
fp.set_rates("10.42.0.37", cir=2.0, cbs=12500, pir=6.0, pbs=37500)   # Mbps, bytes; changed in place
fp.counters()                                 # per UE: offered, green, excess, red packets
fp.clear_rates("10.42.0.37")                  # back to unpoliced
```

`set_rates` changes one UE's two policers **in place** (they are named tc actions; nothing else is rebuilt and no other
flow is touched) in 0.07–0.09 s. Mapping to 3GPP: CIR ↔ GFBR, PIR ↔ MFBR/MBR. The frozen tree is **live on UPF2 now**
(50 Mbps link, 30 UEs attached, none policed).

**Hardware validation of the frozen design** (`testbed_live_final.csv`, 5 reps per scenario):

| scenario | worst-flow SLA % | gaming SLA % | best-effort % | starved s % | gaming p95 ms |
|---|---|---|---|---|---|
| balanced, smooth | 100.0 [100, 100] | 100.0 | 20.4 | 0.0 | 3.2 |
| light load, bursty | 97.7 [95.0, 100] | 99.0 | 44.3 | 12.7 | 11.6 |
| gaming-heavy, smooth | 100.0 [100, 100] | 100.0 | 0.5 | 100.0 | 9.1 |
| gaming-heavy, bursty | 37.3 [35.0, 40.0] | 44.5 | 10.3 | 71.4 | 11.7 |

Gaming-heavy scenarios are infeasible: the guaranteed traffic alone exceeds the link, so best-effort gets almost nothing
and, in the bursty case, gaming itself cannot meet its SLA in most seconds. No design can fix that (§10 claim (d)).

### 12.2 End-to-end functional test through the PCF interface (`results/E2E_FROZEN.md`, `e2e_frozen.csv`)

**Question**: does admission → queueing → scheduling work *together* on hardware when the PCF changes a rate while traffic
runs? The tree is built only through `FrozenPipeline`, and rates are changed only through `set_rates` / `clear_rates`.

**Set-up**: contention scenario at 80 % load (2 voice, 4 gaming, 5 best-effort: one greedy 40 Mbps, four 3 Mbps on/off).
0–20 s unpoliced; at 20 s `set_rates(greedy UE, CIR 2 Mbps, CBS 25 kB, PIR 5 Mbps, PBS 62.5 kB)`; at 45 s `clear_rates`.
Counters snapshotted just before and after each action. 3 reps.

**Result: 41 of 42 checks pass.**

| stage | check | result (3 reps) |
|---|---|---|
| admission | policed flow delivers ≈ PIR | 4.59–4.62 Mbps (PIR 5) |
| admission | red share = (offered − PIR) ÷ offered | 87.5 % measured vs 87.5 % expected |
| admission | green ≈ CIR ÷ PIR of admitted packets | 40.0 % vs 40 % |
| admission | no colour on any other UE, none while unpoliced | 0 packets |
| admission | `clear_rates` restores the flow | 5.9 → 4.6 → 6.3 Mbps |
| queueing | per UE: offered = red + own-queue sent + own-queue dropped | exact (0.00 % error) |
| queueing | per UE: received at the UE = own-queue sent | within 0.12 % |
| queueing | one distinct FIFO per flow | 11 queues for 11 flows |
| scheduling | voice and gaming SLA ≥ 95 % in every phase | 100 % in every phase |
| scheduling | modest best-effort flows get ≥ 95 % of their demand | 100 % (round robin shields them from the greedy flow) |
| scheduling | work-conserving: link full while best-effort wants more | 60.34 of 60.30 Mbps |
| scheduling | gaming p95 delay < 50 ms in every phase | pass in 8 of 9 phase-reps; **fail once**: 56.5 ms |

The one failure is a single second (rep 2, t = 23 s, 1.3 s after `set_rates` finished) in which **every class, voice
included, was delayed by the same ~50–55 ms**. Under strict priority voice (0.12 Mbps, empty queue) cannot wait behind
anything, so this is a stall of the whole path (the software radio or the host), not the pipeline. The same signature
appears with no PCF action at all in 0.42 % of seconds of the frozen-design runs. The check is kept as failed.

(Version 1 of this test had three errors of our own: a snapshot taken before instead of after the action, comparing 65 s
of receiver counts with 67 s of sender traffic, and a fairness check that assumed the modest flows were squeezed before
policing. They are fixed; v1's outputs are kept in `results/csv/e2e_frozen_v1_superseded/`.)

### 12.3 End-to-end configuration grid on the testbed (`results/E2E_GRID.md`, `e2e_grid.csv`, D16, D18)

**Question (user)**: end-to-end results of the whole system for every combination, and which is best (e.g. "two-colour
bucket with strict priority").

**Grid** (25 configurations per scenario): admission {no bucket, two-colour, three-colour (excess stays in the flow's
queue), three-colour + excess queue} × queues {one FIFO per class, one FIFO per flow} × scheduling {strict priority, strict
priority + 10 % floor, WRR with guarantee-based weights}, plus "FIFO for everything, no bucket". Rates per best-effort flow:
CIR = residual ÷ number of best-effort flows, PIR = 2 × CIR, two-colour at PIR (light load: CIR 11.80 / PIR 23.60 Mbps;
moderate: 2.41 / 4.82; tight: 0.84 / 1.68). Four scenarios light → stress, 3 reps each: **198 new hardware runs** plus the
contention/floor cells reused (same harness, scenario and reps); 0 failed cells (two runs voided by UPF restarts and re-run).

**Best-configuration rule (pre-registered, D16)**: per scenario, keep the configurations within 2 pp of the best worst-flow
SLA whose best-effort reordering ≤ 1 %, then take the most best-effort; overall, the configuration with the smallest
worst-case SLA shortfall across the four scenarios (ties within 1 pp by mean best-effort; reordering > 1 % disqualifies).

**Best per scenario:**

| scenario | best worst-flow SLA % in the grid | best configuration | its best-effort % | configurations within 2 pp |
|---|---|---|---|---|
| light load, bursty | 97.8 | no bucket · FIFO per flow · strict priority | 44.9 | 5 |
| colour contention, moderate | 100.0 | no bucket · FIFO per class · strict priority | 26.6 | 16 |
| colour contention, tight | 100.0 | no bucket · FIFO per class · SP + 10 % BE floor | 11.6 | 11 |
| colour contention, tight, gaming trace | 70.0 | two-colour · FIFO per class · strict priority | 6.8 | 2 |

**Overall ranking** (worst-case shortfall = the configuration's largest gap to each scenario's best worst-flow SLA):

| rank | configuration | worst-case SLA shortfall pp | mean best-effort % | max BE reordering % | disqualified |
|---|---|---|---|---|---|
| 1 | three-colour · FIFO per class · strict priority | 0.6 | 20.1 | 0.00 |  |
| 2 | two-colour · FIFO per class · strict priority | 1.1 | 20.1 | 0.00 |  |
| 3 | two-colour · FIFO per flow · strict priority | 3.3 | 19.9 | 0.00 |  |
| 4 | no bucket · FIFO per flow · strict priority | 3.9 | 24.4 | 0.00 |  |
| 5 | three-colour · FIFO per flow · strict priority | 3.9 | 19.8 | 0.00 |  |
| 6 | no bucket · FIFO per class · strict priority | 7.8 | 24.6 | 0.12 |  |
| 7 | three-colour · FIFO per class · SP + 10 % BE floor | 18.3 | 22.8 | 0.00 |  |
| 8 | three-colour · FIFO per flow · SP + 10 % BE floor | 18.9 | 22.6 | 0.00 |  |
| 9 | two-colour · FIFO per flow · SP + 10 % BE floor | 19.4 | 22.6 | 0.00 |  |
| 10 | no bucket · FIFO per flow · SP + 10 % BE floor | 20.6 | 27.6 | 0.00 |  |
| 11 | two-colour · FIFO per class · SP + 10 % BE floor | 20.6 | 22.8 | 0.00 |  |
| 12 | no bucket · FIFO per class · SP + 10 % BE floor | 27.2 | 27.6 | 0.03 |  |
| 13 | three-colour · FIFO per flow · WRR (guarantee weights) | 99.4 | 26.8 | 0.00 |  |
| 14 | three-colour · FIFO per class · WRR (guarantee weights) | 99.4 | 26.8 | 0.00 |  |
| 15 | two-colour · FIFO per flow · WRR (guarantee weights) | 99.4 | 26.8 | 0.00 |  |
| 16 | FIFO for everything, no bucket | 100.0 | 59.3 | 0.00 |  |
| 17 | no bucket · FIFO per flow · WRR (guarantee weights) | 100.0 | 50.8 | 0.00 |  |
| 18 | no bucket · FIFO per class · WRR (guarantee weights) | 100.0 | 49.4 | 0.00 |  |
| 19 | two-colour · FIFO per class · WRR (guarantee weights) | 100.0 | 26.8 | 0.00 |  |
| 20 | three-colour + excess queue · FIFO per flow · strict priority | 3.9 | 21.9 | 47.18 | yes |
| 21 | three-colour + excess queue · FIFO per class · strict priority | 5.6 | 21.9 | 47.16 | yes |
| 22 | three-colour + excess queue · FIFO per flow · SP + 10 % BE floor | 11.7 | 23.6 | 46.58 | yes |
| 23 | three-colour + excess queue · FIFO per class · SP + 10 % BE floor | 18.9 | 23.5 | 46.50 | yes |
| 24 | three-colour + excess queue · FIFO per flow · WRR (guarantee weights) | 19.4 | 24.3 | 46.63 | yes |
| 25 | three-colour + excess queue · FIFO per class · WRR (guarantee weights) | 21.1 | 24.3 | 46.55 | yes |

**Answer.** By the pre-registered rule the overall best is **two-colour bucket · FIFO per class · strict priority** (shortfall
1.1 pp; the three-colour version, 0.6 pp, ties with it and loses the best-effort tie-break by < 0.1 pp). The frozen design
(no bucket · FIFO per flow · strict priority) ranks 4th: shortfall 3.9 pp, and the highest mean best-effort of all
strict-priority designs (24.4 % vs 20.1 %). **The freeze is not revised (D18)**: winner − frozen, rep by rep, the worst-flow
SLA difference is not consistent in any scenario (+6.7, +0.0, +1.7 pp in the bursty-gaming scenario, where single reps range
47–80 %), while best-effort is consistently lower in 3 of 4 scenarios (−1.1 to −16.7 pp) and starved seconds consistently
higher under bursty gaming (+13 to +18 pp). A bucket is the PCF's knob, not part of the fixed tree: it can buy a small,
unreliable SLA gain under bursty gaming overload at a large best-effort cost — a per-situation decision for the RL-PCF.

**What the grid shows, stage by stage:**

- **Scheduling dominates.** Strict priority is the only outer rule that protects the guarantees on its own. The 10 % floor
  costs 18–27 pp worst-flow SLA in the worst scenario. WRR (guarantee weights) and FIFO without a bucket fail the guarantee
  completely somewhere (β up to 1.0; gaming p95 delay 30–150 ms).
- **Admission and scheduling are substitutes.** WRR behind a bucket meets the SLA at moderate load (β ≈ 0, worst-flow
  97–100 %), because the bucket removes the best-effort flood before the scheduler; without the bucket the same WRR scores
  0 %. Under strict priority the bucket is not needed for that, and it costs best-effort.
- **Queueing**: per-flow vs per-class FIFOs differ by a few points here, in both directions, within the rep spread; the
  clearer per-flow advantage of §9.1 was in gaming-heavy overload with many gaming flows, which this grid does not include.
- **Excess queue**: every excess-queue configuration reorders 30–47 % of best-effort packets (limit 1 %) and is
  disqualified, again.

**Selected configurations per scenario** (full 25-row tables in `results/E2E_GRID.md`):

**light load, bursty** (β / worst-flow SLA % mean [min, max] / best-effort % / starved s % / gaming p95 ms / BE reordering %):

| configuration | β | worst-flow SLA % | best-effort % | starved s % | gaming p95 ms | reordering % |
|---|---|---|---|---|---|---|
| no bucket · FIFO per flow · strict priority **(frozen design)** | 0.008 | 97.8 [96.7, 100.0] | 44.9 | 13.3 | 11.3 | 0.00 |
| no bucket · FIFO per class · strict priority | 0.015 | 95.6 [93.3, 98.3] | 44.9 | 13.3 | 12.6 | 0.00 |
| two-colour · FIFO per class · strict priority | 0.014 | 96.7 [95.0, 98.3] | 40.6 | 14.4 | 12.5 | 0.00 |
| three-colour · FIFO per class · strict priority | 0.011 | 97.2 [96.7, 98.3] | 40.6 | 13.3 | 12.3 | 0.00 |
| two-colour · FIFO per flow · strict priority | 0.008 | 97.8 [96.7, 100.0] | 40.6 | 13.3 | 11.3 | 0.00 |
| no bucket · FIFO per flow · SP + 10 % BE floor | 0.074 | 86.7 [76.7, 91.7] | 49.6 | 0.0 | 13.9 | 0.00 |
| two-colour · FIFO per flow · WRR (guarantee weights) | 0.464 | 45.6 [36.7, 53.3] | 61.4 | 0.0 | 45.1 | 0.00 |
| no bucket · FIFO per flow · WRR (guarantee weights) | 0.667 | 17.8 [16.7, 20.0] | 83.8 | 0.0 | 62.6 | 0.00 |
| three-colour + excess queue · FIFO per flow · strict priority | 0.008 | 97.8 [96.7, 100.0] | 47.8 | 13.3 | 11.4 | 47.18 |
| FIFO for everything, no bucket | 0.692 | 27.8 [25.0, 31.7] | 72.6 | 0.0 | 152.2 | 0.00 |

**colour contention, moderate** (β / worst-flow SLA % mean [min, max] / best-effort % / starved s % / gaming p95 ms / BE reordering %):

| configuration | β | worst-flow SLA % | best-effort % | starved s % | gaming p95 ms | reordering % |
|---|---|---|---|---|---|---|
| no bucket · FIFO per flow · strict priority **(frozen design)** | 0.000 | 100.0 [100.0, 100.0] | 26.4 | 0.0 | 2.9 | 0.00 |
| no bucket · FIFO per class · strict priority | 0.002 | 99.4 [98.3, 100.0] | 26.6 | 0.0 | 2.7 | 0.00 |
| two-colour · FIFO per class · strict priority | 0.000 | 100.0 [100.0, 100.0] | 23.5 | 0.0 | 2.7 | 0.00 |
| three-colour · FIFO per class · strict priority | 0.000 | 100.0 [100.0, 100.0] | 23.5 | 0.0 | 2.7 | 0.00 |
| two-colour · FIFO per flow · strict priority | 0.000 | 100.0 [100.0, 100.0] | 22.8 | 0.0 | 2.8 | 0.00 |
| no bucket · FIFO per flow · SP + 10 % BE floor | 0.000 | 100.0 [100.0, 100.0] | 26.4 | 0.0 | 2.9 | 0.00 |
| two-colour · FIFO per flow · WRR (guarantee weights) | 0.011 | 98.9 [96.7, 100.0] | 23.3 | 0.6 | 13.4 | 0.00 |
| no bucket · FIFO per flow · WRR (guarantee weights) | 1.000 | 0.0 [0.0, 0.0] | 53.5 | 0.0 | 29.2 | 0.00 |
| three-colour + excess queue · FIFO per flow · strict priority | 0.000 | 100.0 [100.0, 100.0] | 23.5 | 0.0 | 2.8 | 39.26 |
| FIFO for everything, no bucket | 1.000 | 0.0 [0.0, 0.0] | 59.9 | 0.0 | 119.7 | 0.00 |

**colour contention, tight** (β / worst-flow SLA % mean [min, max] / best-effort % / starved s % / gaming p95 ms / BE reordering %):

| configuration | β | worst-flow SLA % | best-effort % | starved s % | gaming p95 ms | reordering % |
|---|---|---|---|---|---|---|
| no bucket · FIFO per flow · strict priority **(frozen design)** | 0.001 | 99.4 [98.3, 100.0] | 9.4 | 50.0 | 3.2 | 0.00 |
| no bucket · FIFO per class · strict priority | 0.031 | 96.1 [95.0, 96.7] | 9.5 | 96.1 | 2.7 | 0.12 |
| two-colour · FIFO per class · strict priority | 0.000 | 100.0 [100.0, 100.0] | 9.4 | 50.0 | 2.7 | 0.00 |
| three-colour · FIFO per class · strict priority | 0.000 | 100.0 [100.0, 100.0] | 9.4 | 50.0 | 2.8 | 0.00 |
| two-colour · FIFO per flow · strict priority | 0.000 | 100.0 [100.0, 100.0] | 9.3 | 50.0 | 3.1 | 0.00 |
| no bucket · FIFO per flow · SP + 10 % BE floor | 0.006 | 99.4 [98.3, 100.0] | 11.6 | 49.4 | 12.8 | 0.00 |
| two-colour · FIFO per flow · WRR (guarantee weights) | 0.331 | 0.6 [0.0, 1.7] | 11.2 | 50.0 | 15.5 | 0.00 |
| no bucket · FIFO per flow · WRR (guarantee weights) | 1.000 | 0.0 [0.0, 0.0] | 26.8 | 0.0 | 25.7 | 0.00 |
| three-colour + excess queue · FIFO per flow · strict priority | 0.000 | 100.0 [100.0, 100.0] | 9.5 | 50.0 | 3.1 | 43.46 |
| FIFO for everything, no bucket | 1.000 | 0.0 [0.0, 0.0] | 48.3 | 0.0 | 137.4 | 0.00 |

**colour contention, tight, gaming trace** (β / worst-flow SLA % mean [min, max] / best-effort % / starved s % / gaming p95 ms / BE reordering %):

| configuration | β | worst-flow SLA % | best-effort % | starved s % | gaming p95 ms | reordering % |
|---|---|---|---|---|---|---|
| no bucket · FIFO per flow · strict priority **(frozen design)** | 0.188 | 66.1 [46.7, 78.3] | 17.0 | 57.2 | 11.8 | 0.00 |
| no bucket · FIFO per class · strict priority | 0.177 | 62.2 [46.7, 71.7] | 17.2 | 56.1 | 12.1 | 0.11 |
| two-colour · FIFO per class · strict priority | 0.166 | 68.9 [53.3, 78.3] | 6.8 | 73.9 | 12.0 | 0.00 |
| three-colour · FIFO per class · strict priority | 0.175 | 70.0 [55.0, 78.3] | 6.8 | 73.9 | 12.0 | 0.00 |
| two-colour · FIFO per flow · strict priority | 0.181 | 66.7 [46.7, 78.3] | 6.7 | 73.9 | 11.8 | 0.00 |
| no bucket · FIFO per flow · SP + 10 % BE floor | 0.295 | 49.4 [38.3, 60.0] | 22.7 | 31.1 | 13.1 | 0.00 |
| two-colour · FIFO per flow · WRR (guarantee weights) | 0.444 | 49.4 [40.0, 56.7] | 11.2 | 50.0 | 16.3 | 0.00 |
| no bucket · FIFO per flow · WRR (guarantee weights) | 0.842 | 7.2 [0.0, 11.7] | 38.9 | 0.0 | 29.1 | 0.00 |
| three-colour + excess queue · FIFO per flow · strict priority | 0.182 | 66.1 [46.7, 78.3] | 7.1 | 73.3 | 11.8 | 31.30 |
| FIFO for everything, no bucket | 1.000 | 0.0 [0.0, 0.0] | 56.4 | 0.0 | 137.8 | 0.00 |

![End-to-end configuration grid on the testbed: mean and min–max over 3 reps per configuration.](figures/e2e_grid.png)

*End-to-end configuration grid on the testbed: mean and min–max over 3 reps per configuration.*

### 12.4 The SLA as one number: β (added 2026-09-30)

**Definition** (§5): β = bad guaranteed flow-seconds ÷ active guaranteed flow-seconds of the run, voice and gaming pooled;
**SLA met ⇔ β ≤ 0.05**. Computed from counts already stored with every current result (`scripts/rl/pl_beta.py`,
`results/csv/sla_beta.csv`, all tables in `results/SLA_BETA.md`); nothing was re-run. Best-effort has no β.

**Frozen design on the testbed** (5 reps; β mean [min, max], reps passing):

| scenario | design | β | reps with β ≤ 0.05 |
|---|---|---|---|
| balanced, smooth | frozen design | 0.000 [0.000, 0.000] | 5 / 5 |
| light load, bursty | frozen design | 0.007 [0.000, 0.017] | 5 / 5 |
| gaming-heavy, smooth | frozen design | 0.000 [0.000, 0.000] | 5 / 5 |
| gaming-heavy, bursty | frozen design | 0.462 [0.425, 0.511] | 0 / 5 |

**Controllers on the testbed** (3 reps):

| scenario | controller | β | reps with β ≤ 0.05 |
|---|---|---|---|
| balanced, smooth | RL, model-selected | 0.000 [0.000, 0.000] | 3 / 3 |
| balanced, smooth | SLA-keyed rule (th=0.5, fl=0.1) | 0.000 [0.000, 0.000] | 3 / 3 |
| balanced, smooth | spec simple rule (th=0.2, fl=0.1) | 0.059 [0.053, 0.067] | 0 / 3 |
| balanced, smooth | tuned simple rule (th=0.4, fl=0.05) | 0.007 [0.000, 0.017] | 3 / 3 |
| balanced, smooth | best fixed infeasible (ADM-0&#124;Q2/split&#124;O-SP) | 0.000 [0.000, 0.000] | 3 / 3 |
| balanced, smooth | no-starvation fixed (ADM-0&#124;Q1/scaled&#124;O-SPF) | 0.032 [0.014, 0.042] | 3 / 3 |
| light load, bursty | RL, model-selected | 0.008 [0.000, 0.017] | 3 / 3 |
| light load, bursty | spec simple rule (th=0.2, fl=0.1) | 0.062 [0.037, 0.108] | 2 / 3 |
| light load, bursty | tuned simple rule (th=0.4, fl=0.05) | 0.025 [0.017, 0.042] | 3 / 3 |
| light load, bursty | no-starvation fixed (ADM-0&#124;Q1/scaled&#124;O-SPF) | 0.058 [0.037, 0.096] | 2 / 3 |
| light load, bursty | SLA-keyed rule (th=0.5, fl=0.1) | 0.007 [0.000, 0.012] | 3 / 3 |
| light load, bursty | best fixed infeasible (ADM-0&#124;Q2/split&#124;O-SP) | 0.008 [0.000, 0.017] | 3 / 3 |
| gaming-heavy, smooth | RL, model-selected | 0.003 [0.002, 0.004] | 3 / 3 |
| gaming-heavy, smooth | spec simple rule (th=0.2, fl=0.1) | 0.858 [0.856, 0.858] | 0 / 3 |
| gaming-heavy, smooth | tuned simple rule (th=0.4, fl=0.05) | 0.856 [0.852, 0.860] | 0 / 3 |
| gaming-heavy, smooth | no-starvation fixed (ADM-0&#124;Q1/scaled&#124;O-SPF) | 0.875 [0.875, 0.875] | 0 / 3 |
| gaming-heavy, smooth | SLA-keyed rule (th=0.5, fl=0.1) | 0.019 [0.006, 0.031] | 3 / 3 |
| gaming-heavy, smooth | best fixed infeasible (ADM-0&#124;Q2/split&#124;O-SP) | 0.000 [0.000, 0.000] | 3 / 3 |
| gaming-heavy, bursty | RL, model-selected | 0.459 [0.431, 0.514] | 0 / 3 |
| gaming-heavy, bursty | SLA-keyed rule (th=0.5, fl=0.1) | 0.475 [0.453, 0.506] | 0 / 3 |
| gaming-heavy, bursty | spec simple rule (th=0.2, fl=0.1) | 0.494 [0.469, 0.533] | 0 / 3 |
| gaming-heavy, bursty | tuned simple rule (th=0.4, fl=0.05) | 0.492 [0.469, 0.531] | 0 / 3 |
| gaming-heavy, bursty | best fixed infeasible (ADM-0&#124;Q2/split&#124;O-SP) | 0.465 [0.425, 0.511] | 0 / 3 |
| gaming-heavy, bursty | no-starvation fixed (ADM-0&#124;Q1/scaled&#124;O-SPF) | 0.501 [0.469, 0.550] | 0 / 3 |

**Main designs in the simulator** (200 scenarios; β mean, share of scenarios passing):

| design | stratum | β mean | scenarios with β ≤ 0.05 |
|---|---|---|---|
| ADM-0&#124;Q1&#124;O-SP | feasible | 0.026 | 94 % |
| ADM-0&#124;Q1&#124;O-SP | infeasible | 0.436 | 31 % |
| ADM-0&#124;K3/split&#124;O-SP | feasible | 0.025 | 94 % |
| ADM-0&#124;K3/split&#124;O-SP | infeasible | 0.379 | 21 % |
| ADM-0&#124;Q2/split&#124;O-SP | feasible | 0.027 | 94 % |
| ADM-0&#124;Q2/split&#124;O-SP | infeasible | 0.407 | 33 % |
| ADM-0&#124;Q1&#124;O-SPF | feasible | 0.035 | 93 % |
| ADM-0&#124;Q1&#124;O-SPF | infeasible | 0.655 | 5 % |
| ADM-0&#124;Q1&#124;O-WRR | feasible | 0.719 | 5 % |
| ADM-0&#124;Q1&#124;O-WRR | infeasible | 0.851 | 0 % |
| ADM-0&#124;Q1&#124;O-FIFO | feasible | 0.801 | 1 % |
| ADM-0&#124;Q1&#124;O-FIFO | infeasible | 0.916 | 0 % |

**Controllers in the simulator** (unseen, seeds 60–99):

| controller | stratum | β mean | scenarios with β ≤ 0.05 |
|---|---|---|---|
| RL, model-selected | feasible | 0.029 | 93 % |
| RL, model-selected | infeasible | 0.418 | 40 % |
| SLA-keyed rule (th=0.5, fl=0.1) | feasible | 0.032 | 93 % |
| SLA-keyed rule (th=0.5, fl=0.1) | infeasible | 0.425 | 40 % |
| spec simple rule (th=0.2, fl=0.1) | feasible | 0.042 | 90 % |
| spec simple rule (th=0.2, fl=0.1) | infeasible | 0.711 | 4 % |
| tuned simple rule (th=0.4, fl=0.05) | feasible | 0.034 | 91 % |
| tuned simple rule (th=0.4, fl=0.05) | infeasible | 0.576 | 25 % |
| best fixed infeasible (ADM-0&#124;Q2/split&#124;O-SP) | feasible | 0.038 | 92 % |
| best fixed infeasible (ADM-0&#124;Q2/split&#124;O-SP) | infeasible | 0.427 | 38 % |
| no-starvation fixed (ADM-0&#124;Q1/scaled&#124;O-SPF) | feasible | 0.042 | 90 % |
| no-starvation fixed (ADM-0&#124;Q1/scaled&#124;O-SPF) | infeasible | 0.709 | 4 % |

*Reading.* β tells the same story as the worst-flow SLA: strict priority passes when the guarantees fit, rules that give
best-effort a share fail more often, RL and the SLA-keyed rule are indistinguishable, and in gaming overload no design
passes. Because β pools all guaranteed flows, it is milder than the worst-flow SLA when one flow is served much worse
than the others (e.g. one queue per class on hardware); the tables keep both.

---

## 13. Testbed problems found in this phase, and what was done

| problem | how it showed | what was done |
|---|---|---|
| **UPF out-of-memory restarts** | the UPF container's memory grows ~45 MB/min under load and is killed at its 8 GiB limit after ~3 h; tc is rebuilt with the pod, so the run looks valid except that every flow (voice included) loses 80–100 % from that second | two runs found and voided (moved to `results/raw/testbed_live_invalid_upf_restart/`), each re-run once; the harness now rejects runs where the UPF restart count changes or the tc sampler stops early (D15). Lasting fix needs the user (raise the limit or restart the UPF between campaigns) |
| **disk pressure** | other users' monitoring pods ("monarch") fill the disk to Kubernetes' eviction threshold (20.5 GB free); under the resulting "disk-pressure" state the data path breaks | the harness pauses below 21 GB free (D13); the monarch pods are evicted automatically and the pause ends; their data is not ours and was not deleted |
| **CPU contamination** | with a CPU load around 40, all gaming packets were delayed ~550 ms (the software radio slows down) | contaminated runs quarantined (`results/raw/testbed_live_contaminated_cpu/`); hardware runs only on an idle node (load ≤ 0.35 × cores, D10); other people's jobs on the shared PC pause the campaign, never killed |
| **capacity check** | the UE-side rate looked above the link because the emulated radio buffers and releases in bursts | the capacity check uses the tc root counter instead (D9) |
| **frame size** | tc counts the 598-byte N3 frame, not 512 bytes of payload (an earlier campaign used 590) | all live campaigns scale by 598/512 |
| **radio receive buffers** | UERANSIM dropped packets under load | `sudo sysctl -w net.core.rmem_default=8388608 net.core.rmem_max=16777216` on PC1 (must be re-run after a reboot) |
| **hardware tests among the unit tests** | four `test_*.py` files are live testbed experiments; running all tests rebuilt the UPF tree for a minute | stopped, nothing written, frozen tree restored; only the six offline test files are run as tests now |
| **excess queue under WRR** | the hardware builder refused "three-colour + excess queue · WRR" | builder extended (excess class with the smallest drr share); cells re-run |

---

## 14. Decisions taken (full text in `DECISIONS.md`)

| id | decision |
|---|---|
| D1 | Token buckets are always stated as CIR / CBS / PIR / PBS per flow (Mbps, bytes); the standard RFC 2698 marker is used; the old "chained" variant is kept only to reproduce old results bit for bit |
| D2 | Reordering limit fixed before measuring: ≤ 1 % of a best-effort flow's packets reordered with extent ≥ 3 |
| D3 | The colour-contention scenario (2 voice, 4 gaming, 5 best-effort incl. one greedy flow; 80 / 92 % load; constant / trace gaming; with and without the floor; 30 seeds) |
| D4 | The excess queue is frozen in only if it passes all three tests (best-effort gain, contention incl. SLA, reordering) |
| D5 | Reward prototype: one Lagrangian-constrained variant, ≥ 10 seeds, pre-registered convergence test |
| D6 | Git policy: code and summary CSVs committed; raw per-second data not committed |
| D7 | Reward prototype set-up (action ranges, scheduler, λ cap 50) |
| D8 | Best-effort fairness metric: max-min attainment |
| D9 | Capacity validity check on the tc root, not the UE side |
| D10 | Hardware runs only on an idle node |
| D11 | No fixed best-effort floor in the frozen design (simulator, confirmed on hardware) |
| D12 | Reward prototype: 0/10 converge; second RL-PCF reward requirement (attainable SLA target) |
| D13 | Disk guard 22 → 21 GB |
| D14 | Excess queue out on hardware (reordering 38–44 % in contention, 17–50 % in the ablation) |
| D15 | Runs voided by a UPF container death; two new validity checks |
| D16 | End-to-end configuration grid and the best-configuration rule (pre-registered before any result) |
| D18 | Grid outcome: the rule picks two-colour · FIFO per class · SP; its SLA gain is not consistent rep by rep and it costs best-effort, so the freeze stands |
| D17 | One SLA value per run, β, reported alongside the existing metrics (threshold 0.05); the pre-registered selection rules are unchanged |

---

## 15. Limits, open questions and the roadmap

- **Provisional**: "RL is not needed" holds for the *scheduler chooser* on the tested traffic. The RL-PCF question is on
  the PCF's action space (per-flow rates) and reward, and is open; §11 gives two requirements for that reward.
- **Out of scope by the professor's decision** (roadmap): a full jitter/reordering study across the whole pipeline (only
  the excess queue's reordering was measured); one global agent versus three per-stage agents (one agent for now).
- The fluid simulator cannot show packet effects inside a FIFO; the packet model and the testbed cover them partly.
- Testbed: one scenario per traffic model, 3 reps per cell (5 for the frozen design); differences are judged rep by rep,
  not with confidence intervals.
- The unseen set changes only the best-effort shape, so it tests best-effort generalisation, not SLA generalisation.
- One flow per device; per-flow rates fixed (voice 0.12, gaming 12, best-effort 20 Mbps).
- Starvation (< 10 % of demand) penalises per-flow round robin for capping a greedy flow; max-min attainment (D8) is the
  better fairness view.
- **Needs the user**: the UPF memory growth (§13); the disk filled by other users' pods; the sysctl after a reboot;
  whether an SLA-keyed floor controller should run on the UPF; reviewing the admission verdicts with Dev A; whether RL and
  rule-based controllers should be added as rows of the end-to-end grid; whether the PCF should ever police gaming/voice
  (their buckets exist in the frozen tree but have never been switched on in a measured run).

---

## Appendix A. Glossary (alphabetical)

| term | meaning |
|---|---|
| 5QI | standard number for a QoS class (delay/loss targets) |
| ADM-0 / ADM-2P | no token bucket / two-colour policing bucket |
| admission | first pipeline stage: how much of a flow is let in (token bucket) |
| AMF | 5G core function for registration and mobility |
| backlog | packets waiting in a queue |
| β | one SLA value per run: bad ÷ active voice/gaming flow-seconds; SLA met if β ≤ 0.05 |
| best-effort (BE) | traffic with no guarantee (web, video, downloads) |
| bootstrap CI | range containing the true mean with ~95 % probability, from resampling |
| bottleneck | the link that cannot carry all arriving traffic (here N3) |
| buffer | memory of a queue, in packets |
| CBS / PBS | Committed / Peak Burst Size: depths of the CIR / PIR buckets (bytes) |
| checkpoint | a saved trained RL agent |
| CIR / PIR | Committed / Peak Information Rate: the two rates of a three-colour bucket (Mbps); CIR ↔ GFBR, PIR ↔ MFBR |
| class | group of flows treated alike (voice, gaming, best-effort) |
| controller | program that changes a network setting every 5 s from what it observed |
| DRR | deficit round robin, the packet-level form of weighted round robin |
| downlink / uplink | towards the UE / towards the network |
| excess (packet) | three-colour: within PIR but above CIR; passed and marked |
| excess queue | separate queue, served last, for excess packets (rejected in the frozen design) |
| feasible / infeasible | the link can / cannot carry the mean guaranteed demand |
| FIFO | first in, first out queue |
| floor (SPF) | a guaranteed share (10 %) of the link for best-effort under strict priority |
| flow | one packet stream between one application and one UE |
| flow-second | one guaranteed flow in one second; the unit of the SLA test |
| fluid model | simulator treating traffic as continuous bit flows (10 ms steps) |
| GBR / non-GBR | QoS flow with / without a guaranteed bit rate |
| GFBR / MFBR (MBR) | guaranteed / maximum flow bit rate of a QoS flow |
| gNB | 5G base station |
| GTP-U | tunnelling protocol on N3 (adds headers; 512-B payload → 598-B frame) |
| green / red | within CIR (passes) / above PIR (dropped) |
| htb, prio, drr, pfifo, qdisc | Linux tc queueing elements (rate limiter, strict priority, deficit round robin, packet FIFO; a qdisc is any of them) |
| inner / outer rule | scheduling between the queues of one class / between classes |
| Kubernetes, pod | software running programs in containers; a pod is one such unit |
| Lagrangian reward, λ | reward = objective − λ × constraint violation, with λ adapted during training |
| max-min attainment | fairness among best-effort flows relative to a water-filling fair split |
| N3 | link between the UPF and the gNB; our bottleneck |
| NF | network function (a 5G core program) |
| NWDAF | 5G network analytics function |
| offered load, ρ | total rate sent; ρ = offered ÷ capacity |
| Open5GS / UERANSIM | open-source 5G core / gNB+UE emulator |
| oracle | best fixed design per scenario, chosen after the fact |
| p95 / p99 | 95th / 99th percentile |
| paired comparison | two designs on the same scenarios, compared scenario by scenario |
| Pareto front | designs not beaten on both goals by any other |
| PCC rule, QER | policy rule from the PCF / enforcement rule in the UPF |
| PCF | 5G Policy Control Function; the RL-PCF is the learning version planned |
| PDB | packet delay budget |
| police / shape | drop / delay packets that exceed a bucket |
| PPO | the RL training algorithm used |
| pp | percentage points (difference between two percentages) |
| pre-registration | fixing hypothesis and pass rule before running |
| Q1 / Q2 / K3 | one queue per class / one per flow / three per class |
| QFI, QoS flow | identifier / 5G unit of QoS treatment |
| queueing delay, one-way delay | time waiting in queues / sender-to-receiver time |
| RFC 2698 trTCM | standard two-rate three-colour marker (PIR checked first, then CIR) |
| reordering (extent ≥ 3) | packets overtaken by ≥ 3 later ones; triggers needless TCP resends |
| rep | one repetition of a testbed run |
| residual capacity | capacity − mean voice + gaming demand |
| RL, agent, observation, action, reward, policy | reinforcement learning and its parts (§2.8) |
| round robin | queues take turns; rr3 = round robin across the three classes |
| run, warm-up | one 65-s experiment; its first 5 s, not scored |
| scenario, traffic model, seed | one traffic situation / its generator / the draw that picks it |
| seen / unseen | best-effort shapes used / never used in RL training |
| set_rates | the PCF's call that sets one UE's CIR, CBS, PIR, PBS in place |
| SLA | the per-second promise to a guaranteed flow (rate, delay, loss) |
| SLA-keyed rule | turns the floor on only while guarantees are already failing |
| SMF | 5G function setting up sessions and UPF rules |
| SP | strict priority: voice, then gaming, then best-effort |
| starvation, starved second | best-effort getting < 10 % of its demand in a second |
| tail drop | discarding the arriving packet when the buffer is full |
| tc | Linux traffic control, used to build the pipeline on N3 |
| token bucket | rate + burst limiter |
| two-colour / three-colour | one rate (green/red) / two rates (green/excess/red) |
| UDP, TCP | transport protocols without / with retransmission |
| UE | user equipment (phone) |
| UPF | 5G user-plane router; hosts our queues and scheduler |
| work-conserving | the link never idles while packets wait |
| worst-flow SLA | lowest per-flow SLA % over the guaranteed flows of a run |
| WRR / WFQ | weighted round robin / weighted fair queueing |

## Appendix B. Where everything is (file map)

| what | file |
|---|---|
| decisions and pre-registrations | `DECISIONS.md`, `results/PREREGISTRATION.md` |
| status of every checklist item, what needs the user | `STATUS.md` |
| detailed tables of the whole study | `results/EXPLAINED.md` / `.pdf`, `results/SUMMARY.md` |
| hardware live campaigns, per run | `results/TESTBED_LIVE.md`, `results/csv/testbed_live_*.csv`, raw `results/raw/testbed_live/` |
| end-to-end functional test | `results/E2E_FROZEN.md`, `results/csv/e2e_frozen*.csv` |
| end-to-end configuration grid | `results/E2E_GRID.md`, `results/csv/e2e_grid.csv`, `results/figures/e2e_grid.png` |
| three-colour tests, freeze | `results/csv/colour_*`, `freeze_decision.json` |
| admission re-derivation | `results/csv/admission_tests.csv`, `admission_grid_mapping.csv` |
| reward prototype | `results/csv/pcf_reward_*.csv`, `results/REWARD.md` |
| Pareto figures | `results/figures/pareto2_*.png` |
| frozen pipeline and PCF interface | `scripts/rl/set_final_pipeline.py`, `scripts/rl/README.md` |
| save / restore the UPF tc state | `scripts/rl/restore_tc.py`, `results/testbed_state/` |
| simulator | `scripts/rl/pl_sim.py`, `scheduler.py`, `admission.py`, `traffic_model.py`, `pl_packet.py` |
| testbed harness | `scripts/rl/pl_testbed_live.py`, `pl_e2e_frozen.py`, `testbed_eval.py` |
| analysis and document generators | `pl_live_analysis.py`, `pl_verdicts.py`, `pl_e2e_grid.py`, `pl_pareto2.py`, `pl_explained.py`, `pl_summary.py`, `pl_slides.py`, `pl_status.py` |

## Appendix D. Anatomy of one real downlink packet (captured 2026-09-30 on the testbed)

Captured with `tcpdump` on the gNB's N3 interface (the link from the UPF), in a temporary debug container attached to
the gNB pod. PC2 sent a 512-byte probe with our measurement header to gaming UE 10.42.0.35 (tunnel `uesimtun1`), UE port
27800, after the UE's "hello" (the UEs sit behind the UPF's NAT, which is why PC2 saw the hello coming from
192.168.100.1). Frame length on N3: **598 bytes** = 14 + 20 + 8 + 12 + 4 + 20 + 8 + 512.

| bytes (frame offset) | layer | field | value in this packet | meaning |
|---|---|---|---|---|
| 0–5 | Ethernet (14 B) | destination MAC | 0a:58:0a:0a:03:e7 | gNB's N3 interface |
| 6–11 | | source MAC | 0a:58:0a:0a:03:02 | UPF's N3 interface |
| 12–13 | | EtherType | 0x0800 | IPv4 follows |
| 14 | outer IPv4 (20 B) | version / header length | 0x45 | IPv4, 20-byte header |
| 15 | | DSCP / ECN | 0x00 | **no QoS marking on the transport** (the QFI is not mapped to a DSCP here) |
| 16–17 | | total length | 0x0248 = 584 | everything after the Ethernet header |
| 18–21 | | ID, flags | 0x1173, DF | don't fragment |
| 22 | | TTL | 64 | |
| 23 | | protocol | 17 | UDP |
| 26–29 | | source address | 10.10.3.2 | UPF (N3 side) |
| 30–33 | | destination address | 10.10.3.231 | gNB (N3 side) |
| 34–35 | outer UDP (8 B) | source port | 2152 | GTP-U |
| 36–37 | | destination port | 2152 | GTP-U |
| 38–39 | | length | 564 | UDP header + 556 bytes |
| 42 | GTP-U header (12 B) | flags | 0x34 | version 1, protocol type GTP, **E = 1: an extension header follows**, no sequence number |
| 43 | | message type | 0xFF | G-PDU = carries a user packet |
| 44–45 | | length | 548 | bytes after the first 8 GTP bytes |
| 46–49 | | **TEID** | 0x00000002 | Tunnel Endpoint ID: which UE session this is, at the gNB (each UE has its own) |
| 50–52 | | sequence / N-PDU | 0x0000 / 0x00 | present but unused (they exist because E = 1) |
| 53 | | next extension type | 0x85 | PDU Session Container follows |
| 54 | PDU Session Container (4 B) | length | 1 (× 4 bytes) | |
| 55 | | PDU type | 0 | downlink PDU session information |
| 56 | | PPP / RQI / **QFI** | 0x01 → **QFI = 1** | QoS Flow Identifier (6 bits): which QoS flow of the session the packet belongs to |
| 57 | | next extension type | 0x00 | none |
| 58 | inner IPv4 (20 B) | version / header length | 0x45 | the user's own packet starts here |
| 60–61 | | total length | 540 | 20 + 8 + 512 |
| 66 | | TTL | 62 | 64 from PC2, minus two routing hops |
| 67 | | protocol | 17 | UDP |
| 70–73 | | source address | 192.168.100.2 | PC2 (the traffic server) |
| 74–77 | | **destination address** | 10.42.0.35 | the UE; **our tc pipeline classifies on this field** (`u32 match … at 60`: 60 bytes after the outer IP header) |
| 78–79 | inner UDP (8 B) | source port | 5990 | PC2's probe sender |
| 80–81 | | destination port | 27800 | the UE port (27000–27999 = the gaming rule) |
| 82–83 | | length | 520 | 8 + 512 |
| 86–89 | payload (512 B) | sender second | 0 | our measurement header: which second of the run the packet was sent in |
| 90–93 | | sequence number | 0 | per flow; gaps = exact losses, out-of-order = reordering |
| 94–101 | | send time | 0x18da2530ea68a624 = 1 790 784 693 854 578 212 ns | PC2's clock; receive time − send time = one-way delay |
| 102–597 | | padding | 496 zero bytes | brings the payload to 512 bytes |

**What happens to it.** PC2 → UPF (N6, NAT back to the UE address) → the UPF matches the packet to the UE's session and a
QoS flow (the downlink PDR), adds the GTP-U header with the session's TEID and the flow's QFI, and sends it on N3 → **our
tc pipeline on N3** (admission policers, per-flow queue, strict priority) → gNB, which removes the GTP-U header and uses
the QFI to pick the radio bearer → emulated radio (UERANSIM's own protocol between the gNB and UE pods, not a real radio
stack) → the UE's tunnel interface, which sees only the inner 540-byte IP packet (no GTP-U, no QFI).

**QFI per class, measured in the same capture session** (TEID = the UE's tunnel at the gNB):

| class | UE | UE port | TEID | QFI |
|---|---|---|---|---|
| voice | 10.42.0.34 | 17000 | 1 | 2 (dedicated voice flow) |
| best-effort | 10.42.0.38 | 7000 | 5 | 1 (default flow) |
| gaming | 10.42.0.36 | 27000 | 3 | 3 (dedicated gaming flow) |
| gaming | 10.42.0.41 | 27000 | 8 | 3 |
| gaming | 10.42.0.44 | 27500 | 10 | 3 |
| gaming | **10.42.0.35** | 27000 and 27800 | 2 | **1 — its dedicated gaming flow is missing** |

**Caveat found by this capture.** On UE 10.42.0.35 the gaming packets ride the default QoS flow (QFI 1): its dedicated
gaming flow is missing in the current session state (a known effect of restarting UEs without a clean gNB-then-UE
restart). Our results do not depend on the QFI: the tc pipeline classifies by the UE's inner destination address, and
no MBR/GFBR limit was ever binding (§13). But any future experiment that relies on the UPF's per-QoS-flow rules (QERs)
for gaming must first check the QFI of every gaming UE, as above, or do a clean restart.

## Appendix C. Slide outline (to be built from this document)

1. Title; the question in one sentence (§1).
2. Why it matters: the PCF sets per-flow rates, not the scheduler (§2.2, §3).
3. The three traffic classes and the SLA test (§2.3, §5).
4. The pipeline diagram (§3.1) and the design labels.
5. Tools: fluid model, packet model, testbed and live measurement (§4).
6. Queues: per class vs per flow vs K (§7.1) + hardware per-flow result (§9.1).
7. Outer rules and weights (§7.2, §7.3): strict priority wins; WRR = priority + floor at best.
8. Bucket × scheduler are substitutes (§7.2).
9. RL vs rules: pre-registered H7–H9; hardware closed loop (§7.5, §9.2); provisional.
10. The three-colour question, done properly: arms and the T4 − T2 comparison (§8.1–8.2).
11. Reordering on hardware and the freeze decision (§8.3–8.4).
12. The floor on hardware (§8.5).
13. Admission claims re-derived (§10).
14. Reward prototype: 0/10 converge and the two requirements (§11).
15. The frozen design and `set_rates` (§12.1) + hardware validation.
16. End-to-end functional test: 41/42 (§12.2).
17. End-to-end configuration grid and the best configuration (§12.3, final when complete).
18. The SLA as one number, β (§12.4).
19. Testbed problems and safeguards (§13).
20. Limits, roadmap, what we need (§15).
21. Backup: anatomy of one real packet and the QFI per class (Appendix D).
