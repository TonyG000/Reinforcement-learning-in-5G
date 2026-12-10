> **STALE-LABEL NOTE (2026-09-30).** Results in this report that use **equal weights** across classes ("rr3", "wfq1-1-1",
> "WRR 1:1:1") are **round robin, not weighted fair queueing** — with equal weights WFQ reduces to round robin, so they
> must not be cited as WFQ results. Weighted results with real weights (class guaranteed rate ÷ capacity, demand-based,
> and a best-effort weight sweep) are in `results/EXPLAINED.md` §5–6 (`results/csv/gaps_designs.csv`). The "yellow tier"
> / "low-priority overflow" named here is a **two-colour token bucket whose excess is kept in a lowest-priority queue**;
> the three-colour (RFC 2698, CIR/PIR) results are in `results/EXPLAINED.md` §11. Content below is unchanged.

# The scheduling stage: which scheduler for which traffic distribution

*Status 2026-09-23. Simulator grid (12 960 runs), hardware twin (16 cases × 3 reps), RL study (10 agents, fresh and held-out traffic).*

The pipeline, as the professor laid it out: **token bucket → queues → scheduler**. The bucket stage was settled earlier
(`admission_conclusions.md`: the yellow tier at lowest priority). This study fixes the queues (every UE queue a
FIFO, the testbed's depths: voice 128, gaming 128, best-effort 1500 packets) and sweeps the **scheduler**, which is
hierarchical: an **outer** policy across the class groups (voice / gaming / best-effort) and an **inner** policy
across the UEs of one group — the "9 queues, one policy across groups, another within" design.

## 0. The answers

1. **One fixed pipeline covers almost every distribution: yellow-tier bucket + strict priority across groups
   (voice > gaming > best-effort) + one FIFO within each group.** It meets the per-draw oracle's SLA in 118 of 120
   traffic draws (98 %), 4.3 points of best-effort below the oracle.
2. **The per-distribution best differs in how much best-effort it keeps, not in SLA:** where gaming or voice is
   under pressure, PQ across groups; where best-effort dominates or the load is light, one pooled FIFO (with the
   yellow bucket) keeps the most best-effort (74–86 %) at no SLA cost; smooth balanced traffic ties PQ with WRR.
3. **Across groups: PQ ≫ WRR ≫ FIFO. Within a group: FIFO ≥ RR ≫ PQ.** A shared FIFO inside a class is at least as
   good as round robin because one pooled buffer absorbs a single UE's burst that overflows RR's per-UE slice;
   strict priority between UEs of the same class is never right.
4. **The catch is starvation.** Strict priority zeroes best-effort in some seconds. Requiring that best-effort never
   drops below 5 % in any second, no single pipeline works (the best reaches the oracle in 71 % of draws) and the
   best safe choice depends on the distribution — this is where adapting the choice pays (Section 5).
5. **On the real UPF, stock tc builds every tree** (prio / drr / htb) with the yellow tier, and the model fed the
   testbed's exact inputs predicts gaming throughput within 0.31 Mbps on average over 16 cases, with the same
   pipeline ranking in every cell.

## 1. Setup

| | |
|---|---|
| Scheduler catalogue (27) | outer ∈ {FIFO, WRR (weights 1:1:1, 1:2:1, 1:4:1, 2:4:1), PQ (order v>g>b or g>v>b, ± 10 % best-effort floor)} × inner ∈ {FIFO, WRR, PQ} (`scheduler.py`) |
| Admission (2) | none; yellow tier (0.5 × residual, 0.01 s bucket, excess to a lowest-priority 1 s FIFO) |
| Traffic model (10 × 12 draws) | a named distribution draws the UE count, the class ratio (Dirichlet), the load ρ and the source families (constant, on/off, Pareto, real Netflix/Amazon/download sessions, real cloud-gaming pcaps at 10 ms); two families add a heavy-hitter UE sending 2–6× its class rate (`traffic_model.py`) |
| Policing | every GBR UE policed at its QER MBR (gaming 20 Mbps, voice 128 kbps, 1.2 s) as the UPF does |
| SLA score | **worst GBR UE**, per second: min(delay, loss on MBR-conforming traffic, throughput) margins; the class average hides a starved UE and was the first version's flaw |
| Runs | 120 cells × 54 pipelines × 2 seeds × 65 s = 12 960 runs (`scheduler_grid.py`, `grid_analysis.json`) |

## 2. Per distribution (fig. 23, 24)

| Traffic distribution | Best fixed pipeline | draws at oracle SLA | BE delivered | rr3 today (SLA score) |
|---|---|---|---|---|
| balanced, smooth | yellow + WRR/FIFO | 100 % | 35 % | 0.41 |
| balanced, bursty | yellow + PQ/FIFO | 100 % | 54 % | 0.67 |
| gaming-heavy, smooth | yellow + WRR/FIFO | 100 % | 9 % | 0.00 |
| gaming-heavy, bursty | PQ/FIFO | 83 % | 25 % | 0.25 |
| best-effort-heavy, streaming | yellow + FIFO | 100 % | 74 % | 1.00 |
| best-effort-heavy, downloads | yellow + FIFO | 100 % | 74 % | 1.00 |
| voice-heavy | yellow + PQ/FIFO | 100 % | 49 % | 0.85 |
| gaming heavy hitter | PQ/FIFO | 100 % | 77 % | 0.64 |
| best-effort heavy hitter | yellow + FIFO | 100 % | 68 % | 1.00 |
| light load, bursty | yellow + FIFO | 100 % | 86 % | 0.92 |

Today's rr3 (WRR/WRR, no admission) fails the gaming SLA wherever gaming is under pressure. Gaming-heavy bursty
traffic is the one regime no scheduler fully fixes (83 %): gaming alone exceeds the link.

## 3. What each knob costs (fig. 25) and the starvation trade-off (fig. 26)

Mean worst-UE SLA regret against the per-cell oracle, averaged over the other knobs: outer FIFO 0.33, WRR 0.12,
PQ 0.06; inner FIFO 0.10, WRR 0.10, PQ 0.15; no admission 0.19, yellow tier 0.04. The best setting inside each
group still reaches the oracle in: outer PQ 98 %, WRR 93 %, FIFO 91 %; inner FIFO 100 %, WRR 91 %, PQ 81 %.

With the no-starvation constraint the per-distribution best becomes PQ + 10 % floor (balanced, gaming-heavy
smooth, gaming heavy hitter), stays yellow + FIFO (best-effort-heavy, light load), and nothing works for
gaming-heavy bursty traffic (0 %): protecting gaming and never starving best-effort are incompatible there.

## 4. On the real UPF (fig. 27)

Four cells (balanced-bursty, gaming-heavy-bursty, best-effort-heavy-streaming, light-load-bursty) × their oracle
pipeline, the global winner, rr3 and a single FIFO; 3 reps × 40 s; per-UE trace windows and in-phase on/off from the
Python generator; the model replays the same schedules (`test_scheduler_hw.py`, `scheduler_hw.json`).

- Gaming throughput within 0.31 Mbps on average; best-effort mostly within 5–10 points; the pipeline ranking by
  gaming loss agrees in every cell. The model under-predicts gaming loss by 1.2–1.5× under frame-level bursts (the
  same packet-scale effect seen at the admission stage).
- **Strict priority over a deep, starved best-effort FIFO adds a sporadic 25–35 ms to every class on the testbed**
  (voice included; reps of the same case gave 37.5, 30.5 and 7.0 ms). With the yellow tier (shallow green
  best-effort queue) it disappears (7.3–7.8 ms, model 8.5). Not the GTP-U socket (no queued memory), not ogstun, not
  UPF CPU; mechanism open. Practical rule: pair PQ with admission-controlled best-effort — which the winner does.

Hardware findings that change how the testbed must be run:
- The voice QER's 128 kbps MBR counts headers and clips a 120 kbps iperf stream by 9 % on an idle link; voice runs
  at 100 kbps (0 % loss). Earlier campaigns scored only gaming, so their results stand.
- A nested HTB needs a common parent class, or every class is pinned at its guaranteed rate (no borrowing).
- UDP `SndbufErrors` equal the tc drops exactly (a qdisc drop returns ENOBUFS to the sender): they are not by
  themselves a socket problem. The UPF now also forces a 64 MB GTP-U send buffer (`SO_SNDBUFFORCE`, v17 overlay).
- Replaying one trace window on every UE stacks their bursts; each UE needs its own window.

## 5. Should an RL agent choose the scheduler? (fig. 28)

PPO over the 54 pipelines, one pick every 5 s (`scheduler_env.py`, 300 k decisions per agent, 30 min). Trained on 8
distributions, tested on fresh draws of all 10 (2 held out: voice-heavy, gaming heavy hitter), 2 seeds per draw,
every controller in the same decision loop (`eval_scheduler_agent.py`). Ten agents: 5 seeds with the starvation
penalty ("main"), 3 without ("nopen"), 2 with a randomised 0–3 % residual loss floor ("lf").

**Objective with the starvation penalty** (reward = worst-UE SLA + 0.25 × BE − penalty when a second drops below 5 % BE):

| Controller | train distr. | held-out distr. | starvation violations |
|---|---|---|---|
| best fixed pipeline per episode (all 54 tried; an oracle) | 1.008 | 1.110 | 3–4 % |
| **agent, 5 seeds (mean [min, max])** | **0.982 [0.973, 0.995]** | **1.089 [1.048, 1.104]** | 0–1 % |
| agent with loss-floor randomisation, 2 seeds | 0.975 | 1.100 | 0–2 % |
| lookup per distribution, starvation-safe (told the distribution) | 0.919 | 1.104 | 0 % |
| global winner, yellow + PQ/FIFO | 0.855 | 1.056 | 12–29 % |
| rr3 today | 0.790 | 0.948 | 0 % |

**Unconstrained objective:** the agent trained without the penalty reaches 1.059 (train) / 1.110 (held-out) against
the fixed winner's 1.066 / 1.141 and the lookup's 1.070 / 1.143: no gain, as the grid predicted.

**Verdict.** When meeting the GBR SLA is the only goal, hard-code the pipeline (yellow + PQ across + FIFO within):
learning adds nothing. When best-effort must never starve, no fixed pipeline or lookup is safe and good at once; the
learned chooser beats every non-learned rule on the training distributions (+0.06 reward over a lookup that is told
the distribution, 0–1 % violations) and ties that privileged lookup on distributions it never saw, from observable
features alone (class shares, load, loss, delay, backlog). It pays for no-starvation with SLA: its worst-UE score is
0.83 where the starving winner reaches 0.94. The loss-floor randomisation neither helps nor hurts in simulation; its
purpose is the testbed's residual radio loss.

**Closed loop on the real UPF** (`testbed_sched_controller.py`, `sla_compare_rr3/scheduler_closed_loop/`): every 5 s the
controller reads the N3 tc counters, builds the same observation and rebuilds the tc tree when its choice changes;
2 cells × 2 reps × 65 s.

| Cell | agent (main_s3) | lookup, starvation-safe (told the distribution) | fixed winner |
|---|---|---|---|
| light load, bursty | **1.173 / 1.188**: SLA 1.00, BE 69–75 %, worst second ≥ 25 % | 0.178 / 0.195: SLA 1.00, a second at 0 % BE | 0.168 / 0.188: same |
| balanced, bursty | **0.086 / 0.086**: BE 34–35 %, worst second 18 % | 0.073 / 0.075: BE 29–30 %, 18 % | −0.988 / −0.655: BE 5–6 %, starves |

The agent is the only controller that never starves best-effort on hardware; the balanced cell is infeasible for
every controller (gaming alone exceeds the link). Caveats: the lookup's pooled FIFO, rated safe in simulation, hit
a 0 % best-effort second on hardware; the agent switched pipelines 5–6 times per run, and every switch rebuilds the
tree (queued packets are lost), which the simulator does not charge for.

## 6. Limits

- Fluid model at 10 ms: WRR and WFQ are the same thing here; packet-scale differences only show on hardware.
- Outer FIFO with an inner WRR/PQ has no stock-tc equivalent; on hardware "FIFO" is one pooled pfifo.
- Queue depths fixed at the testbed's; inside-a-queue policies (AQM, reordering) out of scope this round.
- 24–30 working UE tunnels limit hardware cells to ≤ 9 UEs.
