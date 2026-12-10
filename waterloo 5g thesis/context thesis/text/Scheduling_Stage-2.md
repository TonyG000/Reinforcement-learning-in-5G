---
source: "[[Scheduling_Stage-2.pdf]]"
pages: 21
type: transcription
date: 2026-09-23
tags: [context-thesis, scheduling, meeting-deck]
---

# Scheduling_Stage-2 — "5G Focus Meeting: The Scheduling Stage: Token Bucket, Queues and Scheduler" (23 Sep 2026)

Original: ![[Scheduling_Stage-2.pdf]]

*The PDF has no text layer (slides exported as images); this is a transcription read from the slide images.*

## Page 1 — Title
5G Focus Meeting. The Scheduling Stage: Token Bucket, Queues and Scheduler. Ali Elaswad & Tony Gerges, 23rd of September.

## Page 2 — Last Meeting Questions
1. **Which scheduler** — FIFO, strict priority, weighted fair queueing or round robin? In the two-level design, which rule across the three groups, which within each group, and how many queues per class?
2. **Traffic as distributions** — describe traffic as a distribution, not fixed numbers, and conclude per kind of traffic: for this distribution, this pipeline works best.
3. **RL or hard-coded** — should an RL agent choose among these options? Its reward should favour meeting SLAs without throttling best-effort for no reason.

## Page 3 — Three-Stage Pipeline
Diagram: Voice (about 0.1 Mbps) and Gaming (about 12 Mbps) go straight to Stage 2; Best-effort (about 20 Mbps) passes Stage 1 "Token bucket + yellow tier" first. Stage 2: queues q1, q2 … qK (FIFO each) per class; Stage 3: an inner rule per class, then an outer rule across groups, then the N3 link (bottleneck).
Each class has a fixed total buffer (128 packets for voice and gaming, 1500 for best-effort), split evenly across its K queues. Every inner and outer rule is FIFO, strict priority or weighted round robin. Stage 1 was studied last round; this round studies stage 3.

## Page 4 — Two-Level Scheduler
Outer rule (between groups) over Voice / Gaming / Best-effort inner rules, each over q1–q3 (voice phones, gaming phones, best-effort phones). Shown with K = 3 queues per class, the professor's example (9 queues in all). Tested: K = 1, 2, 3, 4 or one queue per phone. Phones are spread over their class's queues in turn and share a queue as a FIFO.
- **Queue**: one line of packets. Inside one line there is nothing to choose, so priority or round robin cannot apply there.
- **Inner rule**: chooses between the queues of one group, for example between the gaming queues.
- **Outer rule**: chooses between the groups: voice, gaming and best-effort.

## Page 5 — Design Space
| Stage | Options tested | Count |
|---|---|---|
| Token bucket | Off, or the yellow tier found last round | 2 |
| Inner rule and queues per class | FIFO with one shared queue; round robin or strict priority between K = 2, 3, 4 or one queue per phone | 9 |
| Outer rule | FIFO; weighted round robin 1:1:1, 1:2:1, 1:4:1, 2:4:1 (voice:gaming:best-effort); strict priority voice first or gaming first, each with or without a 10 % best-effort floor | 9 |
| Complete pipelines | 2 × 9 × 9 | 162 |
- **WFQ kept for the testbed**: the simulator treats traffic as a continuous flow, where WFQ splits the link exactly like weighted round robin; the two differ only in packet order, so WFQ was tested on hardware.
- **11 automatic tests**, written from hand calculations (e.g. strict priority gives the lower class nothing when the higher class alone fills the link; rr3 reproduces the older validated simulator).

## Page 6 — Traffic Distributions
A traffic model is a recipe of four random ingredients → one draw = one traffic situation:
1. Number of phones: 5 to 9 for most models, 8 to 14 for voice-heavy, 6 to 10 for the two heavy-hitter models.
2. Class split: voice, gaming and best-effort shares drawn from a Dirichlet distribution around the model's typical mix.
3. Load ρ: offered traffic over link capacity: 1.1 to 1.4 for most models, 0.8 to 1.05 for light load.
4. Shape over time: constant, on/off bursts, heavy-tailed Pareto bursts, or real traces: Netflix, Amazon Prime, 5G downloads, cloud gaming every 10 ms.
10 models × 12 draws = 120 situations. Each model uses a fixed seed, so the same 120 situations come back every time the grid is run.

## Page 7 — Ten Traffic Models
| Model | Phones | Split V/G/BE % | Load ρ | Best-effort shape | Gaming shape |
|---|---|---|---|---|---|
| balanced, smooth | 5–9 | 20/40/40 | 1.1–1.4 | constant | constant |
| balanced, bursty | 5–9 | 20/40/40 | 1.1–1.4 | on/off, Pareto | on/off, trace |
| gaming-heavy, smooth | 5–9 | 12/75/12 | 1.1–1.4 | constant | constant |
| gaming-heavy, bursty | 5–9 | 12/75/12 | 1.1–1.4 | on/off, Netflix | trace, on/off |
| best-effort-heavy, streaming | 5–9 | 12/12/75 | 1.1–1.4 | Netflix, Amazon | constant, trace |
| best-effort-heavy, downloads | 5–9 | 12/12/75 | 1.1–1.4 | downloads, constant | constant |
| voice-heavy | 8–14 | 75/12/12 | 1.0–1.3 | on/off, constant | constant, on/off |
| gaming heavy hitter | 6–10 | 17/50/33 | 1.0–1.3 | on/off, constant | constant, trace; one phone 2–4× |
| best-effort heavy hitter | 6–10 | 17/33/50 | 1.1–1.4 | constant, downloads; one phone 3–6× | constant, on/off |
| light load, bursty | 5–9 | 20/40/40 | 0.8–1.05 | on/off, Pareto, Netflix | on/off, trace |

## Page 8 — Evaluation Method
162 pipelines × 120 traffic situations × 2 random seeds = 38,880 runs of 65 s each. Per situation: run all 162 pipelines → First: SLA — keep those within ε = 0.02 of the best worst-UE SLA score → Then: best-effort — pick the one delivering the most best-effort traffic → Oracle: the best pipeline for that situation.
Regret: how far a fixed pipeline falls short of the oracle. Starvation: the worst single second for best-effort, recorded alongside. The ranking rule was fixed before running, so it could not be tuned to the results.

## Page 9 — Fixes Along the Way
| Where | Problem | Fix and effect |
|---|---|---|
| Simulator | Class-average score hid a starved phone behind happy neighbours | Score the worst phone (worst-UE); a test proves it catches this |
| Simulator | No MBR cap, so a greedy phone's excess simply went through | 20 Mbps gaming cap; loss counted only within the cap |
| Simulator | Single FIFO modelled with separate buffers: 20 ms predicted, about 100 ms measured | One pooled buffer: 107 ms predicted, 102 ms measured |
| Testbed | Voice lost 9 % on an idle network: 120 kbps plus headers exceeded the 128 kbps MBR | Voice sent at 100 kbps: 0 % loss |
| Testbed | htb classes without a common parent could not borrow capacity; gaming got nothing | Parent class added; best-effort matches the simulator, 16.65 vs 16.59 Mbps |
| Testbed | All gaming phones replayed the same recording in sync, stacking their bursts | Each phone replays a different window of the recordings |
| Both | Different inputs: busy gameplay windows (12 Mbps) vs random windows (9.8 Mbps) | Simulator replays what the testbed sent: gap from about 2 Mbps to 0.31 Mbps |

## Page 10 — Simulator Results
Share of the 120 traffic situations where a fixed design matches the oracle: yellow bucket, one queue per class, strict priority **98 %**; 3 queues per class, round robin between them (professor's example) **87 %**; best fixed design when starvation is forbidden **71 %**.
- Across groups: strict priority — when gaming bursts, priority lets it use the whole link at once; round robin makes it wait its turn, so bursts overflow.
- Within a group: one FIFO — one shared queue per class was never beaten. Strict priority within a group is always a mistake.
- 3 queues in total — the winning design needs one queue per class, voice first, then gaming, then best-effort.

## Page 11 — Results by Traffic Type
Share of the 12 draws per traffic type meeting the oracle's SLA (simulator, first grid of 54 pipelines):
| traffic type | FIFO | WRR/WRR | Yellow + WRR/WRR | PQ/FIFO | Yellow + PQ/FIFO |
|---|---|---|---|---|---|
| balanced, smooth | 8 % | 75 % | 100 % | 100 % | 100 % |
| balanced, bursty | 0 % | 67 % | 83 % | 100 % | 100 % |
| gaming-heavy, smooth | 0 % | 17 % | 100 % | 100 % | 100 % |
| gaming-heavy, bursty | 0 % | 0 % | 17 % | 83 % | 83 % |
| best-effort-heavy, streaming | 75 % | 100 % | 100 % | 100 % | 100 % |
| best-effort-heavy, downloads | 58 % | 100 % | 100 % | 100 % | 100 % |
| voice-heavy | 0 % | 83 % | 92 % | 100 % | 100 % |
| gaming heavy hitter | 8 % | 42 % | 83 % | 100 % | 100 % |
| best-effort heavy hitter | 42 % | 100 % | 100 % | 100 % | 100 % |
| light load, bursty | 17 % | 100 % | 100 % | 100 % | 100 % |
Priority across groups with one FIFO per class reaches 100 % in nine of ten types; gaming-heavy bursty is the hardest, at 83 %.

## Page 12 — Queues per Class
K = 1: one shared queue, the full class buffer — a gaming burst fits in the shared buffer. K = 3: the same buffer in three pieces — burst overflows (drops) in one while the others sit empty. (Illustration; each class's total buffer is fixed, 128 packets for gaming, split evenly across its K queues.) 98 % oracle match with one queue per class; 87 % with 3 queues per class, round robin. Splitting into 2, 3, 4 or one queue per phone was never better, and worse where gaming is under pressure.

## Page 13 — Starvation Trade-off
Strict priority can give best-effort nothing for whole seconds. 71 %: best oracle match of any fixed design once starvation is forbidden, against 98 % without that rule. No single fixed design works everywhere then, so the controller has to adapt to the traffic. Default: the fixed winner (yellow bucket, one queue per class, strict priority) → when best-effort's worst second drops below 20 % → priority with a 10 % floor (a small guaranteed share of the link for best-effort). The simple reacting rule: hand-written, not learned.

## Page 14 — Simulator vs Testbed
0.31 Mbps average gaming speed gap, down from about 2 Mbps before inputs were matched; 4 of 4 situations where the designs rank in the same order; 107 vs 102 ms single-FIFO delay, simulator vs testbed. Charts (balanced bursty situation): gaming Mbps per UE, gaming loss %, best-effort % for 8 designs; bars measured with Linux tc on the UPF's N3 interface, 3 runs × 40 s; diamonds: the simulator fed the same traffic.

## Page 15 — Weighted Fair Queueing
| Testbed comparison | Result |
|---|---|
| WFQ, equal weights, vs round robin | Identical behaviour |
| WFQ vs round robin, same weights | WFQ protected bursty gaming slightly less |
| WFQ vs FIFO inside the winning design | Identical behaviour |
Strict priority across groups remains the choice. Built with Linux qfq; compared on hardware only, in 4 situations. Same long-run shares, different packet order: round robin (DRR) sends a batch per turn (G G G B B B V G G); WFQ interleaves packet by packet (G B G V G B G B G). A fluid simulator sees only the shares, so it cannot tell the two apart.

## Page 16 — RL Controller
Loop: network simulator → observation (24 measured numbers) → RL agent (trained with PPO) → action (1 of 162 pipelines, 5 s). Reward per 5 s decision: worst-UE SLA score + 0.25 × best-effort share − starvation penalty. Compared against: fixed winner (never switches); lookup table (one design per traffic type, and told the type: an advantage it would not have in reality); reacting rule (priority with a 10 % floor once best-effort nears starvation). Several training runs, fresh traffic, two unseen traffic models, and a final testbed run.

## Page 17 — RL Results
Score per 5 s decision (traffic seen in training / new traffic types): fixed winner 0.855 / 1.056; lookup table 0.919 / 1.104; simple rule 0.982 / 1.103; RL agent 0.978 / 1.085.
- Switching helps: the simple rule and the agent both beat the fixed winner.
- Rule matches RL: also on unseen traffic, and it switches much less often.
- Adapt, no need to learn: nothing smarter than the simple rule was found.
*(Note added in the vault, 2026-09-30: this "score" is the RL reward, which can exceed 1; it was later dropped as a reported metric — see the full report §5.)*

## Page 18 — Recommended Pipeline
Yellow-tier token bucket → one FIFO queue per class → strict priority: voice, gaming, best-effort. If best-effort must never starve, add the simple reacting rule. RL is not necessary.
*(Superseded by the 2026-09-30 freeze: no excess/yellow queue, one FIFO per flow, no fixed floor — see results/FULL_REPORT.pdf in the repository, DECISIONS D14, D11.)*

## Page 19 — Open Questions
Sporadic 25–35 ms delay under strict priority with a full best-effort queue, on the testbed (unexplained); switching cost (each switch rebuilds the tc tree and drops queued packets; the simulator ignores it); rule not on hardware (its testbed run was interrupted by another experiment); uneven tuning (about ten rule variants tried on training traffic, against one agent design); fluid model limits (10 ms steps; underestimates loss under very sharp bursts by 1.2 to 1.5 times); small hardware tests (at most 9 phones, 4 situations, 3 runs each; one "safe" FIFO had a 0 % best-effort second).

## Page 20 — Next Steps
1. Reacting rule on the testbed (same two live situations as the agent, about 15 minutes once the testbed is free).
2. Cheap switching, counted cost (tc class change in place, switching cost in the simulator, a minimum time between switches).
3. Cause of the sporadic delay (per-second counters on UPF and emulators; strict priority built with htb instead of prio).
4. Safe RL (starvation as a hard constraint instead of a penalty).
5. Later stages (larger hardware tests, AQM, full buffer per queue, gym tool with P4 limits, data-center traces).

## Page 21 — Thank You!
