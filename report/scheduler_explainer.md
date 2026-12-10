> **STALE-LABEL NOTE (2026-09-30).** Results in this report that use **equal weights** across classes ("rr3", "wfq1-1-1",
> "WRR 1:1:1") are **round robin, not weighted fair queueing** — with equal weights WFQ reduces to round robin, so they
> must not be cited as WFQ results. Weighted results with real weights (class guaranteed rate ÷ capacity, demand-based,
> and a best-effort weight sweep) are in `results/EXPLAINED.md` §5–6 (`results/csv/gaps_designs.csv`). The "yellow tier"
> / "low-priority overflow" named here is a **two-colour token bucket whose excess is kept in a lowest-priority queue**;
> the three-colour (RFC 2698, CIR/PIR) results are in `results/EXPLAINED.md` §11. Content below is unchanged.

# The scheduling stage, explained from the ground up

*5G RL-as-PCF project · scheduling stage · 23 September 2026 (updated with weighted fair queueing, the number of queues per class, and the reacting-rule comparison)*

What we built this round, why each step was taken, what we found, what went wrong on the way, and what to do next. Every technical term is defined in the [Glossary](#12-glossary) at the end.

**Contents**

- [The short version](#the-short-version)
- [1. What the project is](#1-what-the-project-is)
- [2. The three-stage pipeline](#2-the-three-stage-pipeline)
- [3. Where we were before this round](#3-where-we-were-before-this-round)
- [4. This round's question](#4-this-rounds-question)
- [5. How we answered it, step by step](#5-how-we-answered-it-step-by-step)
- [6. Mistakes caught and fixed along the way](#6-mistakes-caught-and-fixed-along-the-way)
- [7. Findings: the simulator](#7-findings-the-simulator)
- [8. Findings: the real testbed](#8-findings-the-real-testbed)
- [9. Findings: reinforcement learning](#9-findings-reinforcement-learning)
- [10. What we don't know yet](#10-what-we-dont-know-yet)
- [11. Next steps](#11-next-steps)
- [12. Glossary](#12-glossary)
- [13. Where everything is](#13-where-everything-is)
- [Appendix A. How the traffic models are defined](#appendix-a-how-the-traffic-models-are-defined)
- [Appendix B. How the 38,880 runs add up](#appendix-b-how-the-38880-runs-add-up)

---

## The short version

Our 5G network has to keep two kinds of users happy at the same time: **voice and cloud-gaming users**, who have strict guarantees (a minimum speed, a maximum delay, a maximum loss), and **ordinary internet users** ("best-effort"), who have no guarantee but should still get service. When the link is overloaded, something has to decide whose packets go first. That "something" has three parts: a **token bucket** that limits what enters, **queues** where packets wait, and a **scheduler** that picks which queue sends next.

The professor asked us to study the scheduler, especially a two-level design: one rule *across* the three user groups and another rule *within* each group. We tested every combination of the classic rules (**FIFO**, **strict priority**, **round robin**) on ten different kinds of traffic, first in a simulator and then on the real testbed. We then added a fourth rule, **weighted fair queueing (WFQ)**, on the real testbed, where it can actually be told apart from round robin. We also trained a reinforcement-learning agent to choose the scheduler automatically.

> **What we found**
>
> 1. **One fixed design works for almost every kind of traffic:** limit best-effort with the "yellow tier" token bucket → one FIFO queue per group → strict priority across groups (voice first, then gaming, then best-effort). It meets the guarantees as well as the best possible choice in all 120 traffic situations.
> 2. **Across groups, strict priority is best. Within a group, one shared FIFO queue per class is best:** splitting a class into 2, 3 or 4 queues (the professor's structure) or one queue per phone was never better and was worse where gaming is under pressure, because splitting the buffer makes bursts overflow. Strict priority *within* a group is always a mistake. So the winning design needs only **3 queues in total**.
> 3. **The catch: strict priority can *starve* best-effort users** (give them nothing for whole seconds). If we forbid that, no single fixed design works any more, and the controller has to adapt to the traffic. A reinforcement-learning agent does this well, but **a simple hand-written rule does it just as well**: when best-effort nears starvation, switch to priority with a small guaranteed floor for best-effort. So adapting is needed; learning is not.
> 4. **The simulator predicts the real testbed well** (gaming speed within 0.31 Mbps on average, and the same ranking of designs in every case we tested).
> 5. **Weighted fair queueing does not change the answer.** With equal weights it behaves exactly like round robin; with the same weights it protected bursty gaming slightly *less* than round robin did; and inside the winning design it behaves exactly like FIFO. Strict priority across groups remains the choice.

---

## 1. What the project is

We run a small but real **5G core network** (Open5GS software) on a lab PC, with emulated phones and an emulated base station (UERANSIM). A second PC plays "the internet": it sends traffic down to the phones. On the downlink path, every packet for a phone passes through the **UPF**, the 5G component that forwards user data, and leaves the UPF on its **N3 interface** towards the base station. We put a deliberate bottleneck there (a speed limit on N3) so that congestion happens and the network has to make choices.

The phones belong to three **traffic classes**:

- **Voice**: tiny (about 0.1 Mbps) but needs very low delay and almost no loss.
- **Gaming** (cloud gaming, like Stadia or GeForce NOW): about 12 Mbps, guaranteed at least 10 Mbps (**GBR**), delay under 50 ms, loss under 10 %.
- **Best-effort**: everything else (video streaming, downloads), about 20 Mbps each, no guarantee.

The overall project idea is **"RL as the PCF"**: the **PCF** is the 5G component that decides policies (for example, how fast a user may send). We want a **reinforcement-learning** agent to make those decisions, so that guaranteed users meet their **SLA** while best-effort users are not needlessly throttled.

> **Why a simulator as well as the testbed**
>
> An RL agent needs hundreds of thousands of trials to learn; one trial on the testbed takes about a minute. So we train and explore in a fast **simulator** of the same network, and use the real testbed to check that the simulator tells the truth. Every result in this document says which of the two it comes from.

---

## 2. The three-stage pipeline

After the last meeting, the professor framed what happens to a packet as three stages, each with its own design choices:

```
 Downlink packets        Stage 1              Stage 2                    Stage 3
 for each phone          token bucket         queues (FIFO each)         scheduler
                                                                                          
 voice phones  ─────────────────────────────► [q1]…[qK] ─► inner rule ─┐
                                                                         │
 gaming phones ─────────────────────────────► [q1]…[qK] ─► inner rule ─┼─► outer rule ─► link
                                                                         │
 best-effort   ──► token bucket + yellow ───► [q1]…[qK] ─► inner rule ─┘
 phones            tier (limits how much
                   best-effort enters)

 K = queues per class: 1, 2, 3, 4, or one queue per phone. Phones are spread over
 their class's K queues in turn (phone 1 -> q1, phone 2 -> q2, ...); phones in the
 same queue share it as a FIFO. The professor's example is K = 3 (9 queues in all).
 Each "inner rule" and the "outer rule" is one of:
 FIFO · strict priority (PQ) · weighted round robin (WRR)
```

1. **Token bucket (admission).** Decides how much of each best-effort user's traffic is let in at all. We studied this stage in the previous round (section 3).
2. **Queues.** Where admitted packets wait their turn. Each queue is a plain **FIFO**. A class's total buffer is fixed (the testbed's: 128 packets for voice and gaming, 1500 for best-effort) and is split evenly across that class's queues. How many queues each class has is itself a setting, as the professor asked (see the box below and section 7.5). The professor mentioned that a queue could also reorder packets or drop them early (**AQM**); we agreed to leave that for a later round.
3. **Scheduler.** Each time the link can send a packet, the scheduler picks which queue it comes from. This round is about this stage.

> **The distinction that caused confusion**
>
> **How many queues?** The professor's example has 3 queues per class, 9 in all. The number of queues per class, **K**, is a setting we vary: 1, 2, 3, 4, or one queue per phone. With K queues, the phones of a class are spread over them in turn, and phones in the same queue share it. With K = 1 every phone of a class is in one shared FIFO, so the whole system has only 3 queues. With "one per phone" each phone has its own queue. The number of queues is therefore *not* the number of phones, except in that last case.
>
> *Correction:* an earlier version of this document drew 3 queues per class but described a setup with one queue per phone. The queue count is now an explicit setting, and all results below say which K they use.

> "The queue" and "the scheduler" are different things. A queue is a single line of packets; inside one line there is nothing to choose between, so priority or round robin cannot apply there. PQ and round robin are *scheduling* rules: they choose *between* lines. In the two-level design they are used twice: the **inner** rule chooses between the queues of one group (for example, between three gaming phones), and the **outer** rule chooses between the groups (voice vs gaming vs best-effort).

---

## 3. Where we were before this round

- **rr3.** The testbed's scheduler until now was "rr3": three queues (voice, gaming, best-effort) with **round robin** across them and round robin across phones inside each. In the new vocabulary, rr3 is outer = round robin, inner = round robin, no admission. It is our "today" baseline.
- **The admission study (token bucket).** We tested 163 token-bucket settings on hundreds of traffic mixes. The winner was the **yellow tier**: best-effort traffic up to a modest rate goes in normally ("green"); anything above goes into an extra, lowest-priority queue ("yellow") that is sent only when nobody else is waiting. This protects voice and gaming while still using spare capacity for best-effort. We built it on the real testbed with standard Linux tools and it worked.
- **A modified UPF.** We also rebuilt the UPF software itself with a runtime admission-control feature (it reads a settings file while running). It is deployed on the testbed.

---

## 4. This round's question

The professor's meeting notes, turned into questions:

1. Which scheduler should we use: FIFO, strict priority, weighted fair queueing, round robin? And in the two-level (9-queue) design, which rule across groups and which within?
2. Traffic should be described as a **distribution**, not as fixed numbers: "for this kind of traffic, this pipeline works best". We need a conclusion per kind of traffic.
3. Should the RL agent choose among these options, or should the choice be hard-coded? The reward should reward meeting SLAs but also not throttle best-effort for no reason.

Before starting, we agreed the scope together: test every outer × inner combination with its settings; keep the token bucket at two settings (off, and the yellow tier found last round); keep queues as plain FIFOs; ten traffic kinds with 12 random samples each; check the best designs on the real testbed; and do a full RL study at the end.

---

## 5. How we answered it, step by step

### 5.1 Build every scheduler in the simulator

**What:** we wrote the two-level scheduler into the simulator. Each level can be:

- **FIFO**: no separation; whoever sends more gets more.
- **PQ (strict priority)**: a fixed order; a lower group is served only when every higher group has nothing waiting. Two orders tested (voice > gaming > best-effort, and gaming > voice > best-effort), each with and without a **10 % floor** reserved for best-effort.
- **WRR (weighted round robin)**: take turns, with weights; four weight settings tested (1:1:1, 1:2:1, 1:4:1, 2:4:1 for voice:gaming:best-effort).

With the inner rule applied to **K queues per class** (K = 2, 3, 4, or one per phone; FIFO within a group means K = 1), that gives **81 schedulers**, times 2 token-bucket settings = **162 complete pipelines**. (A first run used only K = 1 and one queue per phone, 54 pipelines; its conclusions are unchanged and it is the version the testbed and the first RL agents used.)

**Weighted fair queueing (WFQ)** is not in this list on purpose. The simulator treats traffic as a continuous flow, and in that view WFQ splits the link in exactly the same shares as weighted round robin; the two only differ in the order of individual packets. So a WFQ entry would score identically to the round-robin entries. We tested WFQ where the difference can show: on the real testbed (section 8.1).

**Why:** we cannot test on hardware everything we want to compare, and we need to compare all options on the same traffic to be fair.

**Check:** 11 automatic tests, written from hand calculations (for example: strict priority must give the lower class exactly nothing when the higher class alone fills the link; the rr3 design must give exactly the same numbers as the older, already-validated simulator code).

### 5.2 Describe traffic as distributions

**What:** a *traffic model* is a recipe that draws random traffic situations. Each draw picks: how many phones (5–14), how they split between voice, gaming and best-effort (drawn from a **Dirichlet** distribution, so the ratio itself is random around a typical value), how overloaded the link is (**ρ**), and what the traffic looks like over time (steady, on/off bursts, heavy-tailed bursts, or **real recorded traces**: Netflix, Amazon Prime, downloads from a real 5G network, and real cloud-gaming sessions recorded every 10 ms).

We defined ten models: balanced smooth, balanced bursty, gaming-heavy smooth, gaming-heavy bursty, best-effort-heavy streaming, best-effort-heavy downloads, voice-heavy, light load, and two with a **heavy hitter** (one phone sending 2–6 times more than the others). Each model gets 12 random draws, so **120 traffic situations**.

**Why:** the professor asked for conclusions "for this distribution, this pipeline", and a conclusion drawn from one fixed number (say, exactly 2 gaming phones) might not hold for 3. Sampling 12 situations per model shows whether a conclusion is robust.

### 5.3 Run everything against everything (the grid)

**What:** every pipeline on every traffic situation, twice with different random seeds, 65 simulated seconds each: **38,880 simulation runs** = 162 pipelines × 120 traffic situations × 2 seeds (the full count is worked out in [Appendix B](#appendix-b-how-the-38880-runs-add-up); the first run with 54 pipelines had 12,960). For each situation we find the **oracle**: the pipeline that did best in that particular situation. Then we ask how close each *fixed* pipeline comes to the oracle across all situations. The gap is called **regret**.

**How "best" is judged** (fixed before running, so we could not tune it to the results):

1. First, the SLA: the **worst-UE SLA score**, from 0 (the SLA badly missed) to 1 (fully met). Any pipeline within 0.02 of the best score counts as meeting it as well as possible (**ε**).
2. Among those, the one that delivers the most best-effort traffic wins.
3. We also record **starvation**: the worst single second for best-effort users.

> **Why this order**
>
> The guarantees for voice and gaming are contractual; best-effort is the thing we should not waste. Putting the SLA first and best-effort second matches the project goal "meet SLAs without always throttling best-effort".

### 5.4 Rebuild the winners on the real testbed

**What:** Linux has a traffic-control tool, **tc**, with building blocks that match our rules: `prio` (strict priority), `drr` (**deficit round robin**), `htb` (rate limits with priorities, used for the priority-with-floor design) and `pfifo` (a FIFO queue). We wrote code that builds any of our 54 pipelines as a tc tree on the UPF's N3 interface, including the yellow tier.

Then we picked four traffic situations from the grid and replayed them on the testbed: the same number of phones, the same load, and the same traffic shapes (a small program on the second PC sends each phone its own recorded trace or on/off pattern). Each of four pipelines ran 3 times for 40 seconds. Next to each measurement we put the simulator's prediction for *exactly the same input*.

**Why:** a conclusion from a simulator only counts if the simulator agrees with reality. Hardware also finds things a model cannot know about (section 6 lists several).

### 5.5 Train and test a reinforcement-learning agent

**What:** an **RL agent** that, every 5 seconds, looks at what the network is doing and picks one of the 162 pipelines, compared with fixed designs, a lookup table and a simple hand-written reacting rule. Details in section 9.

**Why:** to answer "RL or hard-code?" with evidence instead of opinion, and because you asked for thorough RL testing after the other tasks. We tested it the same way we would test any claim: several independent training runs, fresh traffic it never trained on, two whole traffic models it never saw, simpler rules to beat, and a final run on the real testbed.

---

## 6. Mistakes caught and fixed along the way

Several first results were wrong for reasons that had nothing to do with scheduling. Each was found by checking whether a number made physical sense, fixed at the root, and the affected runs repeated. They are listed because each one would have changed the conclusion.

### In the simulator's scoring

- **The class-average score hid starved phones.** The first score looked at each class as a whole (average speed per gaming phone). If an inner rule gave one gaming phone everything and another nothing, the average looked fine. That made the inner rule invisible by construction. *Fix:* score the **worst** phone instead (worst-UE score). A test now proves the new score catches this case.
- **Phones could send beyond their contract.** In reality each guaranteed phone is capped by the UPF at its **MBR** (20 Mbps for gaming). The simulator had no cap, so a greedy phone's excess simply went through. *Fix:* added that cap, and only count loss on traffic within the cap as an SLA violation.
- **"FIFO across everything" was modelled wrongly.** A single FIFO on hardware is one shared line with one shared buffer. The simulator kept separate buffers per class, so it predicted 20 ms delay where hardware measured about 100 ms. *Fix:* one pooled buffer; the prediction became 107 ms vs 102 ms measured.

### On the testbed

- **Voice was losing 9 % on an idle network.** The voice MBR (128 kbps) counts packet headers, and our 120 kbps voice stream plus headers exceeded it, so the UPF itself dropped voice packets. Runs now use 100 kbps voice (0 % loss). Earlier results were only scored on gaming, so they stand.
- **A rate-limit tree could not share capacity.** In `htb`, classes that do not hang under a common parent cannot borrow unused capacity, so gaming was pinned at a tiny guaranteed rate and got nothing. *Fix:* added the parent class; the result then matched the simulator (best-effort 16.65 vs 16.59 Mbps).
- **All gaming phones replayed the same recording, in sync.** Their bursts stacked up (five phones bursting together) and overloaded the link. The simulator gives each phone its own session. *Fix:* each phone replays a different window of the recordings.
- **The simulator and testbed were fed different inputs.** The testbed replayed busy gameplay windows (average 12 Mbps) while the simulator drew random windows including menus and loading screens (average 9.8 Mbps), and the on/off patterns had different timing. *Fix:* the simulator now replays exactly what the testbed sent. Agreement went from roughly 2 Mbps off to 0.31 Mbps.
- **The measurement script silently aborted** whenever a class had no iperf flow (a shell safety setting), and a **rate of zero** is invalid for tc's policer in cells where gaming alone fills the link. Both fixed.
- **A false alarm about the UPF's socket.** A counter called `SndbufErrors` suggested the UPF was dropping packets before the scheduler. We found it counts exactly the scheduler's own drops (Linux reports a queue drop back to the sender that way), so it was not a separate problem. We had already enlarged the UPF's send buffer; that change is harmless and stays.

---

## 7. Findings: the simulator

**Question: which design should the network use?**

We ran all 162 designs on all 120 traffic situations. For each situation we noted which design did best: the **oracle**, the answer you would pick if you knew the traffic in advance. Then we asked how often a *fixed* design, used everywhere without knowing the traffic, is as good as the oracle.

![Figure 1: which design works for which traffic](../figures/rr3/fig23_sched_heat_light.png)

*Figure 1 (simulator). Rows: the 10 traffic types. Columns: design families. Each cell: the share of that type's 12 situations where the family is as good as the oracle (darker = more often), and the best-effort delivered (small number).*

**One design is always as good as the oracle.** Yellow token bucket → one queue per class → strict priority (voice first, then gaming, then best-effort). It matched the oracle in **all 120 situations (100 %)**, giving up 3.7 points of best-effort on average.

**Across groups, strict priority is best.** Share of situations where the best design of each kind matches the oracle:

| Rule across groups | Matches the oracle |
|---|---:|
| **Strict priority** | **100 %** |
| Round robin | 98 % |
| FIFO | 94 % |

When gaming sends a burst, priority lets it use the whole link immediately; round robin makes it wait its turn.

**Within a group, one shared queue is best.**

| Queues per class | Matches the oracle |
|---|---:|
| **1 (shared)** | **100 %** |
| 2 | 89 % |
| 3 (the professor's example) | 86 % |
| 4 | 86 % |
| one per phone | 92 % |

A class has a fixed buffer. Three queues split it into three small pieces, so a burst overflows its piece while the other pieces sit empty. The professor's exact design (priority across, round robin within, 3 queues per class) matches the oracle in 86 % of situations; today's rr3 in 50 %.

**The catch: starvation.** With strict priority, best-effort sometimes gets *nothing* for whole seconds. If that is forbidden (best-effort must get at least 5 % every second), no fixed design works everywhere: the best one matches the oracle in only 76 % of situations.

---

## 8. Findings: the real testbed

**Question: does the real network agree with the simulator?**

We built the top designs on the real UPF with Linux's `tc` tool, replayed traffic situations on the testbed, and compared the measurements with the simulator's prediction for exactly the same traffic. (These testbed situations came from the first version of the traffic types; they are still valid as individual situations.)

![Figure 2: testbed measurements against simulator predictions](../figures/rr3/fig27_sched_hw_light.png)

*Figure 2 (testbed). Bars: measured on the real network (average of 3 runs). Diamonds: the simulator's prediction for the same traffic.*

- **The simulator is accurate:** gaming speed within 0.3 Mbps on average over 16 cases, and the designs rank in the same order in every situation.
- **WFQ** (weighted fair queueing, which the professor asked about) behaves like round robin and does not beat strict priority. With equal weights it gives the same result as round robin; with unequal weights it protected bursty gaming slightly less.
- **One unexplained effect:** sometimes strict priority adds about 30 ms of delay to every class on the testbed, voice included. The yellow token bucket makes it go away. The cause is not yet known.

---

## 9. Findings: reinforcement learning

**Question: since starvation means no single design is always right, should a controller switch designs as the traffic changes, and does that controller need to be learned?**

We trained an RL agent: every 5 seconds it looks at the network and picks one of the 162 designs (5 independent training runs). We compared it with:

- the **fixed winner** from section 7 (never switches);
- a **lookup table**: "for this traffic type, use this design", which is even told the traffic type;
- a **simple hand-written rule**: "use the winner; if best-effort starts to starve, switch to priority with a small reserved share for best-effort";
- **today's rr3**.

The agent was trained on 8 traffic types; 2 were kept back to test it on traffic it never saw.

![Figure 3: the RL agent against the other controllers](../figures/rr3/fig28_sched_agent_light.png)

*Figure 3 (simulator). Average score per 5-second decision (higher is better): meeting the guarantees, plus a bonus for best-effort delivered, minus a penalty whenever best-effort starves.*

| Controller | Training traffic | Unseen traffic | Switches per run |
|---|---:|---:|---:|
| **Simple rule** | **0.988** | **1.168** | 0–0.3 |
| RL agent (average of 5) | 0.981 | 1.159 | about 5 |
| Lookup table | 0.953 | 1.153 | 0 |
| Fixed winner | 0.850 | 1.168 | 0 |
| rr3 today | 0.847 | 0.763 | 0 |

- **Switching designs helps** when starvation is forbidden: on the training traffic, both the agent and the simple rule beat every fixed design and the lookup table.
- **The simple rule is as good as the RL agent**, also on traffic the agent never saw, and it switches far less.
- **So adapting is needed, learning is not.** The RL work still has value: it shows nothing smarter than the simple rule was found.

> **Recommendation:** yellow token bucket → one queue per class → strict priority across groups. If best-effort must never starve, add the simple switching rule. RL is not necessary.

---

## 10. What we don't know yet

Limits, stated honestly:

- **The sporadic 25–35 ms delay** under strict priority with a full best-effort queue (section 8) is unexplained.
- **Switching has a cost the simulator ignores.** The agent switched pipelines 5–6 times per testbed run, and every switch rebuilds the tc tree, which throws away queued packets. (The reacting rule switches about once.)
- **The reacting rule is only tested in simulation.** Its testbed run was interrupted by another experiment using the testbed at the same time.
- **The reacting rule was tuned more than the agent:** about ten variants were tried (all selected on training traffic only), against one agent design.
- **The simulator is a "fluid" model** in 10 ms steps. It cannot tell weighted round robin from weighted fair queueing (they differ only packet by packet), so WFQ was only compared on hardware, in 4 situations; and it underestimates loss under very sharp bursts by 1.2–1.5 times.
- **Why WFQ protected bursty gaming less than round robin** (section 8.1) is our best explanation, not a measured fact.
- **Hardware tests are small:** at most 9 phones per situation (the emulator gives us 24–30 working phones, split across classes and port ranges), 4 situations, 3 runs each.
- **One simulator "safe" pipeline was not safe on hardware:** the single FIFO had a second with 0 % best-effort on the testbed, which the simulator had not predicted.
- **Out of scope this round:** what happens inside a queue (AQM, reordering), queue sizes as a choice, and more than three classes.

### What the professor's minutes asked for, and what this round did

| From the minutes | Status in this round |
|---|---|
| Token bucket → queue → scheduler as three stages, each with its own policy | Done (this document) |
| Token bucket with CIR / PIR | Not here: a colleague works on the token bucket and admission stage. We used the existing yellow-tier bucket as one fixed setting |
| Queue could be an active queue (AQM); reorder packets in the queue | Not done: queues are FIFO this round (later stage) |
| By default the queue is FIFO | Done |
| Third stage: priority scheduling (starvation risk), WFQ | Done: priority, round robin, FIFO and WFQ; starvation measured |
| 3 queues per category, number of queues as a parameter; PQ across groups, round robin within | Done: K = 1, 2, 3, 4 or one per phone (section 7.5); PQ across + round robin within tested at every K |
| Traffic as a distribution (number of UEs, gaming/voice/best-effort mix), "for this distribution this pipeline" | Done per named traffic type (sections 5.2 and 7.1). Not yet re-sliced by UE count and mix ratio directly (later stage) |
| What to choose based on the SLA | Not done: one SLA setting (later stage) |
| A bounded set of schedulers as the RL search space; baselines | Done: 162 pipelines; fixed, lookup, reacting-rule and hindsight baselines; RL retrained on the full menu |
| Safe RL | Not done: starvation is penalised, not forbidden (later stage) |
| Hardware limits (e.g. 8 queues per P4 port); a gym tool; a data-center use case | Not done (later stages); the winner needs only 3 queues |

---

## 11. Next steps

In the order I would do them, with the reason for each.

1. **Present the conclusion table and the RL verdict to the professor.** They answer the three questions from the meeting (section 4). Materials: slides 26–29 of the deck, this document, `report/scheduler_conclusions.md`.
2. **Run the reacting rule on the testbed** in the same two live situations as the agent (about 15 minutes, once the testbed is free). *Why:* it is now the recommended controller, and it has only been tested in simulation.
3. **Make switching cheap and count its cost.** Change tc settings in place (`tc class change`) instead of rebuilding the tree, add the switching cost to the simulator, and retrain the agent with a minimum time between switches. *Why:* it is the biggest gap between how the agent is trained and how it runs.
4. **Find the cause of the sporadic delay.** Measure where the extra time is spent (UPF, base-station emulator, phone emulator) with per-second counters, and test strict priority built with `htb` instead of `prio`. *Why:* it is the one hardware result we cannot explain.
5. **Treat starvation as a hard rule, not a penalty** (**safe RL**, which the professor mentioned). *Why:* a penalty only discourages starvation; a constraint guarantees it, which is a stronger claim.
6. **Scale the hardware tests:** more phones per situation and more situations, including the heavy-hitter cases, so each hardware conclusion rests on more than four situations.
7. **Inside-the-queue policies:** add AQM (for example CoDel) to best-effort queues and let queue sizes be a choice. *Why:* the professor listed the queue itself as a design stage; this round kept it fixed.
8. **The "gym" framing and hardware limits:** package the simulator, the traffic models and the 54-pipeline menu as a tool others can use, and add real device limits (for example, P4/Tofino switches allow at most 8 queues per port) to restrict the menu. *Why:* that is the professor's framing of the paper.
9. **Buffer per queue:** re-run the queue-count comparison with each queue getting its own full buffer instead of a share of the class's, to see whether more queues help when memory grows with them. *Why:* our "fewer queues is better" result assumes a fixed buffer per class.
10. **A second use case:** data-center traffic traces (for example, Google's), as the professor suggested, to show the method is not specific to 5G. More cloud-gaming recordings are also available (the UNSW dataset, 531 sessions); downloading them was started but not finished.

---

## 12. Glossary

### The 5G network

- **5G core network (5GC)** — The software "brain" of a mobile network, behind the radio base stations. We use Open5GS, an open-source implementation, running on Kubernetes on the lab PC.
- **UE (User Equipment)** — A phone or device. Ours are emulated by UERANSIM; up to 30 run on the testbed.
- **gNB** — The 5G base station (the radio tower). Also emulated by UERANSIM.
- **UPF (User Plane Function)** — The 5G component that forwards users' actual data packets between the internet and the base station. Every downlink packet passes through it, so it is where we queue and schedule.
- **PCF (Policy Control Function)** — The 5G component that decides per-user policies, such as speed limits. The project's big idea is an RL agent acting as the PCF.
- **N3 interface** — The connection from the UPF to the base station. We put the deliberate bottleneck (a speed limit) and all the scheduling here. Packets on N3 are wrapped in GTP-U headers, which is why a 512-byte payload becomes 590 bytes on the wire.
- **Traffic class** — A group of users with the same kind of service: voice, gaming or best-effort. In 5G terms each is a separate QoS flow with its own identifier (QFI).
- **GBR (Guaranteed Bit Rate)** — A minimum speed the network promises a flow. Voice (64 kbps) and gaming (10 Mbps) have one; best-effort does not.
- **MBR (Maximum Bit Rate)** — A speed cap per flow, enforced by the UPF. Gaming 20 Mbps, voice 128 kbps. Traffic above the MBR is not owed to the user.
- **Best-effort** — Traffic without any guarantee (streaming, downloads). It gets whatever is left. The goal is to not starve it needlessly.
- **SLA (Service Level Agreement)** — The promise to a guaranteed user, in three numbers: at least the GBR speed, delay below a budget (gaming 50 ms, voice 100 ms; called the PDB, packet delay budget), and loss below a tolerance (gaming 10 %, voice 2 %).
- **ρ (rho, load)** — Average traffic offered divided by link capacity. ρ = 1.3 means 30 % more traffic arrives than the link can carry, so something must wait or be dropped.
- **Residual capacity** — The link capacity left over after the guaranteed classes' average demand. The token bucket's rate is set as a fraction of it (for example 0.5 × residual).

### The three stages

- **Token bucket** — A rate limiter. Imagine a bucket that fills with tokens at a fixed rate and holds at most a set number (its depth). Each byte sent spends a token; if there are no tokens, the byte is either dropped (*policing*) or held back until tokens arrive (*shaping*). The depth decides how large a burst can pass at once.
- **Yellow tier (three-colour token bucket)** — Our winning admission design from last round. Best-effort traffic within the bucket is "green" and joins its normal queue. Traffic above the bucket is "yellow" and goes to an extra queue that is served only when every other queue is empty. So spare capacity is still used, but yellow traffic can never delay anyone else.
- **Queue** — A waiting line of packets in front of the link. It has a maximum size (buffer); when full, new packets are dropped (tail drop). A long queue means long delay.
- **FIFO (First In, First Out)** — The simplest queue and the simplest scheduler: packets leave in the order they arrived, with no distinction between users. As a scheduler across users, whoever sends more gets more.
- **AQM (Active Queue Management)** — A queue that drops or marks packets *early*, before it is full, to keep delay low (for example CoDel). Not used this round.
- **Scheduler** — The rule that decides, each time the link can send, which queue's packet goes next.
- **PQ (Priority Queueing, strict priority)** — Always serve the highest-priority non-empty queue first. Perfect protection for the top class, but lower classes can get nothing (starvation).
- **RR / WRR (Round Robin / Weighted Round Robin)** — Take turns between queues. With weights, a queue with weight 2 gets twice as many turns as one with weight 1. An empty queue's turn goes to the others, so no capacity is wasted.
- **DRR (Deficit Round Robin)** — The practical way to do weighted round robin with packets of different sizes: each queue gets a byte allowance ("quantum") per round and may send while its next packet fits; leftover allowance carries over. It is fair in bytes, not packets. Linux provides it as the `drr` building block; rr3 is built from it. (An earlier message wrote "DDR" by mistake; there is only DRR.)
- **WFQ (Weighted Fair Queueing)** — A more precise way to share by weight, computing when each packet "should" finish and sending packets in that order. In the long run it gives the same shares as DRR; it differs in packet-level timing (it interleaves groups packet by packet instead of letting each group send a batch per turn). Linux provides it as the `qfq` building block (Quick Fair Queueing), which we used on the testbed.
- **Floor** — A small guaranteed share (we used 10 % of the link) reserved for best-effort under strict priority, so it cannot starve completely.
- **Starvation** — A class getting (almost) nothing for a period because higher classes use everything. We measure it as the worst single second of best-effort: the delivered share in that second.
- **Two-level (hierarchical) scheduler** — The outer rule chooses between groups, and the inner rule chooses between the queues within the chosen group. "Priority / FIFO" means outer = priority, inner = FIFO.

### Tools on the testbed

- **tc (Linux traffic control)** — The standard Linux tool for building queues and schedulers on a network interface out of building blocks called qdiscs: `prio` (strict priority), `drr` (deficit round robin), `htb` (rate limits with priorities and borrowing), `pfifo` (a FIFO with a size limit), plus filters that classify packets and `police` actions for token buckets.
- **iperf3 and the traffic generator** — iperf3 sends steady test traffic and reports speed and loss. For bursty or recorded traffic we use our own small Python sender on the second PC and receiver on each phone.
- **Traces** — Recordings of real traffic, replayed as a rate over time: Netflix, Amazon and download sessions from a public 5G dataset (UCC, per second), and cloud-gaming sessions (PSNow, Stadia, every 10 ms).
- **RTT (round-trip time)** — Time for a probe packet to go to a server and back. We send 50 probes a second per class to measure delay.

### The experiment

- **Fluid simulator** — Our simulator treats traffic as a continuous flow and advances in 10 ms steps, instead of tracking every packet. It is fast enough for thousands of runs but misses effects smaller than 10 ms.
- **Distribution / traffic model** — A recipe that draws random traffic situations (number of phones, class ratio, load, traffic shape) instead of one fixed example. A "draw" is one situation drawn from it.
- **Dirichlet distribution** — A way to draw random proportions that add up to 1, such as "20 % voice, 50 % gaming, 30 % best-effort", centred on a typical mix but varying from draw to draw.
- **Heavy hitter** — One phone that sends 2–6 times more than the others in its class. Used to test whether round robin within a group protects the others.
- **Seed** — The starting value of a random-number generator. Repeating with different seeds shows whether a result depends on luck.
- **Oracle** — The best choice for one particular situation, found by trying all options on it. Unrealistic as a controller (you cannot try everything live), but the right yardstick.
- **Regret** — How far a choice falls short of the oracle. Zero regret means as good as the best possible choice.
- **ε (epsilon = 0.02)** — The tolerance for "as good as the best": SLA scores within 0.02 of the best count as equal, so tiny numerical differences don't decide the winner.
- **Worst-UE SLA score** — For each guaranteed phone and each second, a score from 0 to 1 for how well its speed, delay and loss meet the SLA (1 = fully met). We take the worst phone, then average over seconds. Scoring the worst phone, rather than the class average, means one starved phone cannot hide behind happy neighbours.
- **Grid** — Running every pipeline on every traffic situation (here 54 × 120 × 2 seeds).
- **Held out** — Data kept away from training and used only for testing, to check that what was learned carries over to new situations.
- **Closed loop** — The controller acts on the live system and sees the effect of its own actions, as opposed to being evaluated on recorded data.
- **Sim-to-real** — Whether something learned or concluded in the simulator still holds on the real system.

### Reinforcement learning

- **RL (reinforcement learning)** — A way of learning decisions by trial and error: an agent tries actions, receives rewards, and gradually learns which actions lead to high reward in which situations.
- **Agent** — The learner and decision-maker. Here, a small neural network that maps what it observes to a pipeline choice.
- **Observation** — What the agent sees before deciding: here 24 measurable numbers about the traffic and the network state.
- **Action** — What the agent decides: here, which of the 162 pipelines to use for the next 5 seconds.
- **Reward** — The number the agent tries to maximise. Here: SLA score + 0.25 × best-effort share − a starvation penalty, per 5-second decision.
- **Episode** — One training run from start to end: one traffic situation, 12 decisions of 5 seconds each (1 minute).
- **PPO (Proximal Policy Optimization)** — A widely used RL training algorithm. It improves the agent in small, stable steps.
- **Lookup table** — A non-learned controller: a fixed table "if traffic model X, use pipeline Y". Ours is given the traffic model, which is an unfair advantage it would not have in reality.
- **Reacting rule (feedback rule)** — A non-learned controller that changes the pipeline in response to what it measures, following a fixed hand-written rule (here: switch to priority with a floor once best-effort's worst second drops below 20 %).
- **Safe RL** — RL where some rules must never be broken (a constraint), rather than just being discouraged by a penalty.

---

## 13. Where everything is

All paths are inside `/home/g6/Aly/open5gs-k8s-pcf/`.

| What | Where |
|---|---|
| Short technical write-up of this round | `report/scheduler_conclusions.md` |
| This explainer (web version) | `report/scheduler_explainer.html` |
| Slides (26–29 are this round) | `report/rr3_focus_meeting.pptx` |
| Figures | `figures/rr3/fig23` … `fig28_sched_*.png` |
| Scheduler catalogue (simulator) | `scripts/rl/scheduler.py` |
| Traffic models | `scripts/rl/traffic_model.py` |
| The grid and its analysis | `scripts/rl/scheduler_grid.py` → `sla_compare_rr3/scheduler_grid/` |
| Building the trees on the testbed | `scripts/rl/testbed_eval.py` (`set_tc(queue="hier")`); WFQ entries in `scheduler.py` (`hardware_catalogue()`) |
| Hardware runs | `scripts/rl/test_scheduler_hw.py` → `sla_compare_rr3/scheduler_hw/` |
| RL environment, training, evaluation, reacting rule | `scripts/rl/scheduler_env.py`, `train_scheduler_agent.py`, `eval_scheduler_agent.py`, `eval_feedback.py` → `sla_compare_rr3/scheduler_agent/` (queue-count version: `eval_queues.json`) |
| Trained agents | `scripts/rl/sched_agents/*.zip` (54-pipeline menu), `scripts/rl/sched_agents_queues/*.zip` (162-pipeline menu) |
| Queue-count grid | `SCHED_CATALOGUE=queues python3 scripts/rl/scheduler_grid.py` → `sla_compare_rr3/scheduler_grid_queues/` |
| Closed loop on the testbed | `scripts/rl/testbed_sched_controller.py` → `sla_compare_rr3/scheduler_closed_loop/` |
| Automatic tests | `scripts/rl/test_scheduler.py` (11), `test_admission.py` (17) |

---

## Appendix A. How the traffic models are defined

Each traffic model is a recipe with four ingredients. For every draw, the simulator picks a random value for each ingredient within that model's ranges (code: `scripts/rl/traffic_model.py`).

**1. Number of phones.** A random whole number in the model's range: 5–9 for most models, 8–14 for voice-heavy, 6–10 for the two heavy-hitter models.

**2. How the phones split across voice / gaming / best-effort.** Drawn from a **Dirichlet** distribution, which produces three random shares that add up to 1. The model's three numbers set the typical split: each share is on average its number divided by the total. The shares are turned into phone counts (rounded down, the leftover phone goes to the largest share, and every class gets at least one phone).

| Split setting | Typical split (voice / gaming / best-effort) | Used by |
|---|---|---|
| (10, 20, 20) | 20 % / 40 % / 40 % | balanced, light load |
| (10, 60, 10) | 12 % / 75 % / 12 % | gaming-heavy |
| (10, 10, 60) | 12 % / 12 % / 75 % | best-effort-heavy |
| (60, 10, 10) | 75 % / 12 % / 12 % | voice-heavy |
| (10, 30, 20) and (10, 20, 30) | 17 / 50 / 33 % and 17 / 33 / 50 % | gaming and best-effort heavy hitter |

*Why the numbers are multiplied by 10.* The larger the three numbers, the closer each draw stays to the typical split. A first version used (1, 2, 2) etc. and spread the draws so widely that a "balanced" draw could come out as 1 voice, 6 gaming, 2 best-effort phones, which is really gaming-heavy. Multiplying by 10 keeps every draw close to its model's name. All results in this document use the tightened version. The testbed situations in section 8 were taken from the first version and are still valid as individual situations.

**3. How overloaded the link is (ρ).** A random value in the model's range: 1.1–1.4 for most models (10–40 % more traffic than the link can carry), 1.0–1.3 for voice-heavy and the gaming heavy hitter, 0.8–1.05 for light load (at or under capacity on average). The link speed is set to the average offered traffic divided by ρ.

**4. What the traffic looks like over time.** For each class, one shape is picked from the model's list, and every phone of that class uses it in that draw. Each phone's *average* rate is fixed: voice 0.12 Mbps, gaming 12 Mbps, best-effort 20 Mbps.

- **Constant:** a steady rate. The "smooth" models use only this.
- **On/off:** bursts with silences in between; the share of time "on" is random (30–70 %), and so is the cycle length (1–4 s for best-effort, 0.5–2 s for gaming). Best-effort sends faster while on to keep its average; gaming sends at 12 Mbps while on.
- **Pareto:** on/off with heavy-tailed on-periods (occasional very long bursts), typical of real internet traffic.
- **Real traces:** recorded sessions, replayed and rescaled to the class's average rate. Best-effort: Netflix, Amazon Prime and downloads from a public 5G dataset (one value per second). Gaming: real cloud-gaming sessions (PSNow, Stadia), one value every 10 ms.

**Heavy hitters.** In the gaming heavy-hitter model, one gaming phone sends 2–4 × the normal gaming rate; in the best-effort heavy-hitter model, one best-effort phone sends 3–6 × the normal best-effort rate.

| Model | Phones | Split setting | Load ρ | Best-effort shapes | Gaming shapes |
|---|---|---|---|---|---|
| balanced, smooth | 5–9 | (10,20,20) | 1.1–1.4 | constant | constant |
| balanced, bursty | 5–9 | (10,20,20) | 1.1–1.4 | on/off, Pareto | on/off, trace |
| gaming-heavy, smooth | 5–9 | (10,60,10) | 1.1–1.4 | constant | constant |
| gaming-heavy, bursty | 5–9 | (10,60,10) | 1.1–1.4 | on/off, Netflix | trace, on/off |
| best-effort-heavy, streaming | 5–9 | (10,10,60) | 1.1–1.4 | Netflix, Amazon | constant, trace |
| best-effort-heavy, downloads | 5–9 | (10,10,60) | 1.1–1.4 | downloads, constant | constant |
| voice-heavy | 8–14 | (60,10,10) | 1.0–1.3 | on/off, constant | constant, on/off |
| gaming heavy hitter | 6–10 | (10,30,20) | 1.0–1.3 | on/off, constant | constant, trace (one phone 2–4×) |
| best-effort heavy hitter | 6–10 | (10,20,30) | 1.1–1.4 | constant, downloads (one phone 3–6×) | constant, on/off |
| light load, bursty | 5–9 | (10,20,20) | 0.8–1.05 | on/off, Pareto, Netflix | on/off, trace |

Each model is sampled 12 times with a fixed random seed per model, so the same 120 situations come back every time the grid is run.

## Appendix B. How the 38,880 runs add up

The grid runs every pipeline on every traffic situation, twice. The count is a product of five factors:

**1. Outer rule (across groups): 9 settings.**

| Rule | Settings | Count |
|---|---|---:|
| FIFO | one shared queue across groups | 1 |
| Weighted round robin | weights voice:gaming:best-effort = 1:1:1, 1:2:1, 1:4:1, 2:4:1 | 4 |
| Strict priority | order voice > gaming > best-effort or gaming > voice > best-effort, each with or without a 10 % floor for best-effort | 2 × 2 = 4 |
| **Total** | | **9** |

**2. Inner rule and queues per class (within a group): 9 settings.**

| Rule | Queues per class | Count |
|---|---|---:|
| FIFO | 1 (all phones of the class share one queue) | 1 |
| Round robin between the class's queues | 2, 3, 4, or one per phone | 4 |
| Strict priority between the class's queues | 2, 3, 4, or one per phone | 4 |
| **Total** | | **9** |

**3. Schedulers:** 9 outer × 9 inner = **81**.

**4. Pipelines:** 81 schedulers × 2 token-bucket settings (off, or the yellow tier) = **162**.

**5. Traffic situations:** 10 traffic models × 12 random draws each = **120**.

**6. Seeds:** every run is done twice with different random seeds (the draw fixes the phones, mix, load and traffic shapes; the seed changes the random details inside them, such as where each burst falls) = **2**.

**Total:** 162 pipelines × 120 traffic situations × 2 seeds = **38,880 simulation runs**, each simulating 65 seconds of traffic (the first 5 seconds are a warm-up and not scored). On the lab PC this takes about 10–20 minutes, depending on what else is running.

The first version of the grid, before the queue count was a setting, had 27 schedulers (9 outer × 3 inner: FIFO, round robin with one queue per phone, priority with one queue per phone) × 2 = 54 pipelines × 120 × 2 = 12,960 runs.
