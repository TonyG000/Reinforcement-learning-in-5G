# 5G Downlink Pipeline: Next Steps Spec (Admission + Scheduling + End-to-End)

This document is the working spec for the next round of experiments on the 5G RL-PCF downlink pipeline. It is written to be handed to Claude Code as a task brief. It covers what the project is, which current results hold up, which must be rerun, and exactly what to build and measure next.

Two people own the work:
- **Aly (Dev A):** admission stage (token bucket / rate limiter, PPO admission agent)
- **Tony (Dev B):** queueing and scheduling stage
- **Both:** shared evaluation harness, then the end-to-end combination

---

## 0. Instructions for Claude Code

1. **Read the codebase before changing anything.** Locate the simulator, the admission code, the scheduling code, the RL training scripts, the traffic generators and any existing evaluation scripts. Do not assume file names or module structure from this document. Before starting, write a short map of what you found (file, what it does, which stage it belongs to).
2. **If something this spec refers to does not exist in the code, say so and stop on that item.** Do not invent a stand-in silently. Examples: the "hand-written rule" baseline, the "yellow tier" (legacy slide name for the plain token bucket), the "low-priority overflow" action, the reward formula. Find them and document what they actually do.
3. **Do not change existing defaults silently.** New behavior goes behind config flags. Old configs must still reproduce old results.
4. **Every experiment must be reproducible from a config file:** traffic model, load ρ, seeds, pipeline config, controller, metric thresholds. Save the config and git commit hash next to every results file.
5. **Never report an aggregate reward or combined score as a result.** Training rewards can be scalar. Reported results are always the separate metrics defined in Section 3.
6. **Use "flow", not "phone" or "UE",** in all new code, variable names, logs, tables and figure labels. One flow per device is the current assumption; state it where it matters.
7. **When a result depends on an assumption** (buffer sizes, how packets are dispatched to queues, which traffic is held out), write the assumption into the results output, not only the code.
8. Work through tasks in the order given in Section 9 unless told otherwise. Ask before starting anything marked "later".

---

## 1. Project context

### 1.1 The pipeline

Downlink traffic toward one base station passes through three stages before a single shared bottleneck link (the N3 link):

```
Traffic in -> [Stage 1: Admission] -> [Stage 2: Queueing] -> [Stage 3: Scheduler] -> N3 link (bottleneck)
```

- **Stage 1, admission:** a token bucket (rate limiter) decides how much traffic enters. Currently applied only to best-effort traffic.
- **Stage 2, queueing:** packets are placed into queues. Each individual queue is FIFO. No active queue management (AQM) yet; AQM is a later stage.
- **Stage 3, scheduler:** a two-level scheduler. The **inner rule** chooses between the queues of one class. The **outer rule** chooses between the classes (voice, gaming, best-effort).

### 1.2 Traffic classes

| Class | Guarantee | Typical rate in current slides |
|---|---|---|
| Voice | Guaranteed rate, 64 kbps | about 0.1 Mbps aggregate |
| Gaming | Guaranteed 10 Mbps, 50 ms delay budget | about 12 Mbps |
| Best-effort | No guarantee, gets leftover capacity | about 20 Mbps |

Confirm the exact SLA thresholds (rate, delay, loss per class) in the code and print them in every results file. The slides do not list the loss targets.

### 1.3 Simulator

- Models the pipeline in 10 ms steps.
- Rate limiter logic copied from the real 5G core's code.
- The admission RL agent (PPO) decides every 5 s, matching the 5G policy controller's real update rate.

### 1.4 Traffic

**Real traces:**
- Best-effort traces come from Raca et al., "Beyond throughput: The next generation a 5G dataset with channel and context metrics", MMSys '20. They include Netflix, Amazon Prime and downloads, 83 sessions in total.
- Cloud gaming captures come from PSNow and Stadia.

**Synthetic shapes:** constant, on/off bursts, heavy-tailed Pareto bursts.

**The ten traffic models (scheduling side):**

| Model | Flows | Split V / G / BE % | Load ρ |
|---|---|---|---|
| balanced, smooth | 5-9 | 20 / 40 / 40 | 1.1-1.4 |
| balanced, bursty | 5-9 | 20 / 40 / 40 | 1.1-1.4 |
| gaming-heavy, smooth | 5-9 | 12 / 75 / 12 | 1.1-1.4 |
| gaming-heavy, bursty | 5-9 | 12 / 75 / 12 | 1.1-1.4 |
| best-effort-heavy, streaming | 5-9 | 12 / 12 / 75 | 1.1-1.4 |
| best-effort-heavy, downloads | 5-9 | 12 / 12 / 75 | 1.1-1.4 |
| voice-heavy | 8-14 | 75 / 12 / 12 | 1.0-1.3 |
| gaming heavy hitter | 6-10 | 17 / 50 / 33 | 1.0-1.3 |
| best-effort heavy hitter | 6-10 | 17 / 33 / 50 | 1.1-1.4 |
| light load, bursty | 5-9 | 20 / 40 / 40 | 0.8-1.05 |

Class shares are drawn from a Dirichlet distribution around each model's typical mix. Load ρ is offered traffic divided by link capacity.

**Admission side (current):** 189 scenarios, built from user mix × load (100 to 140% of link capacity) × burstiness per class. The results slide used 108 scenarios × 4 runs. This mismatch is unexplained (see Section 2).

### 1.5 Evaluation method currently used (oracle)

1. For each pipeline, take the SLA score of its worst voice or gaming flow (the lowest score across those flows). Find the highest such score among all pipelines. Keep every pipeline whose worst-flow score is at least that best value minus ε = 0.02. Example: if the best pipeline's worst flow scores 0.97, keep every pipeline whose worst flow scores 0.95 or more.
2. Among those, pick the one delivering the most best-effort traffic.
3. That pipeline is the **oracle** for that scenario. It is the best **fixed** setting, chosen after the fact, per scenario.

Keep this method. It is lexicographic (SLA first, then best-effort), which is what the professor wants. It just needs to be applied with the separate metrics from Section 3.

### 1.6 Glossary

| Term | Meaning |
|---|---|
| CIR | Committed information rate: the token rate of the main bucket |
| CBS | Committed burst size: the depth of the main bucket (the "burst depth" action) |
| PIR | Peak information rate: the token rate of the second bucket in a three-color marker |
| PBS | Peak burst size: the depth of the second bucket |
| Two-color bucket | Packets are green (within CIR) or red (exceed CIR) |
| Three-color bucket | Packets are green (within CIR), excess (above CIR, within PIR) or red (above PIR). Use the two-rate three-color marker (trTCM, RFC 2698) unless the code already implements another variant; document which. |
| Excess packet | A packet above CIR but within PIR: admitted, but marked as excess. Standard trTCM terminology and the professor call this "yellow"; this spec says "excess" to avoid confusion with the legacy term below. |
| Excess queue | In queue config Q3, the one shared queue per class that holds that class's excess packets. It is served only when the class's green queues are empty. |
| "Yellow bucket" / "yellow tier" (legacy) | Name used on the old scheduling slides for the plain token bucket, which only outputs green packets. Unrelated to excess packets. Do not use it in new code, figures or slides. |
| Police | Red packets are dropped |
| Shape | Red packets are held until tokens return, then sent as green. This adds delay. |
| Inner rule | Scheduling rule between the queues of one class |
| Outer rule | Scheduling rule between classes |
| Dispatch policy | How arriving packets are assigned to one of several queues in the same class. This is different from the inner rule, which decides how queues are emptied. |
| Residual capacity | Link capacity minus mean voice and gaming demand |
| Oracle | Best fixed pipeline per scenario, chosen after the fact (Section 1.5) |
| Regime | The load and burstiness condition, defined in Section 3.3 |

---

## 2. Verdict on current results

Quotes are from the professor in the last meeting.

### 2.1 Admission stage (Aly)

| Current result | Verdict | Reason | Action |
|---|---|---|---|
| Regime conclusions table (no cap when gaming is not pressured; rate = residual when gaming is pressured and BE is steady; delay instead of drop for bursty BE with burst ≤ 0.05 s; 0.5 × residual when gaming is bursty; gaming-heavy + bursty gaming not fixable at admission) | **Keep, minor fix** | Comes from a fixed-setting sweep, which is the most solid evidence available. The professor asked which regime results came from: "What regime is that?" | Tie every row to an explicit load ρ range and traffic model. Recompute with the new metrics (Section 3). |
| "Agent beats every baseline" slide (108 scenarios × 4 runs) | **Rerun** | Setup slide says 100 to 140% load, but in the meeting it was said the load was below 1. RL is below the oracle on synthetic traffic (56 vs 59), so the title overclaims. SLA 0.991 vs 0.986 vs 0.988 is within noise at 4 runs. 189 vs 108 scenarios is unexplained. | Rerun per Task A1. |
| Held-out traffic claim (heavy-tailed bursty and Amazon Prime never seen in training) | **Rerun / split** | Amazon Prime is held out but also appears inside the "real 5G traces" bar. | Report seen and unseen traffic separately (Task A1). |
| Action space: token rate, burst depth, police/shape, low-priority overflow on/off | **Simplify** | "this should not be experimented with right away. It's a complex thing. We can start with the simple things and expand the action space later." and "I think they're redundant, these last two bullets... I don't know what low-priority overflow is." | Task A2. |
| PIR not in the action space | **Later** | "you are missing here changing the PIR eventually, right?" | Task A4, after two-color is solid. |
| Hand-written rule baseline | **Define** | Not defined anywhere on the slides. | Task A1. |
| Only best-effort has a token bucket | **Discuss / optional** | "You put one token bucket there but you didn't put it for voice and gaming, so I was surprised." | Task A5. |

### 2.2 Scheduling stage (Tony)

| Current result | Verdict | Reason | Action |
|---|---|---|---|
| Token bucket + one FIFO queue per class + strict priority across classes matches the oracle in 98% of 120 situations | **Probably holds, needs support** | Only shown as one aggregate. "So you didn't do the results per scenario... I think you should do that." | Recompute per traffic model with the new metrics (Task S5). |
| 3 queues per class, round robin (87%) | **Rerun** | Used round robin for both inner and outer rules, so it is confounded with the outer rule. "Did you check what three queues per class, round robin inner, strict priority outer gave?... I am surprised." | Task S3. |
| "Splitting into 2, 3, 4 or one queue per flow was never better" and the buffer explanation | **Rerun, state assumptions** | Depends on each queue getting a slice of the class buffer. "You make some assumptions here, but it wasn't said on the slides." | Task S3, test both buffer policies. |
| K = 2, 3, 4 queues and strict priority within a class | **Drop** | "You cannot possibly randomize or use every possible combination out there, because at the end it doesn't make sense either." and "That's random. Which flow goes in which queue? That's very random." | Task S1. |
| "Strict priority within a group is always a mistake" | **Drop the claim** | Within-class priority between same-color packets has no meaning, so it is not a finding. | Remove. |
| WFQ equal weights = round robin; strict priority remains the choice | **Rerun** | "It's not called weighted if you're using the same weight." Weights must come from CIRs and link capacity. | Task S4. |
| "Yellow bucket" | **Remove / redefine** | At the scheduling stage only green packets arrive. "you probably mean token bucket rather than yellow bucket." | Rename to "token bucket on/off" (Task S1). Not related to the excess packets of the three-color bucket. |
| Best fixed design when starvation is forbidden (71%) | **Recompute** | Fine in principle, but needs per-scenario results and the new metrics. | Task S5. |
| RL vs simple rule (scores 0.855 / 0.982 / 0.978 seen, 1.056 / 1.103 / 1.085 unseen) | **Rerun with new metrics** | "Satisfaction cannot exceed 100%, so I'm not sure what one-point-something means." and "you can have zero SLA satisfaction and 100 on best effort, and the result is 100". Unseen traffic scores higher than seen traffic, which suggests the unseen set may be easier. The claim "RL is not necessary" cannot stand yet: "I think that depends on your reward, right?" | Section 6 and Task S6. |
| Recommended pipeline slide ("RL is not necessary") | **Hold** | Depends on all the reruns above. | Revisit after Task S6. |

---

## 3. Shared groundwork (both devs, do first)

### 3.1 Task G1: shared config

Create one shared config module or file used by both stages and the end-to-end grid. It must define:
- the traffic models (Section 1.4), with their flow count ranges, Dirichlet mixes, load ranges and time shapes
- the train / held-out split of traffic families (Section 3.4)
- the regime labels (Section 3.3)
- SLA thresholds per class (rate, delay, loss), printed into every results file
- metric thresholds (starvation threshold, ε for the oracle)
- the seed list
- link capacity and buffer sizes

Both stages must import from it. No hard-coded copies.

### 3.2 Task G2: metrics module

Implement one metrics module used everywhere. For each run, compute:

| Metric | Definition | Notes |
|---|---|---|
| **SLA satisfaction (mean)** | % of voice and gaming flow-seconds that meet all their targets (rate, delay, loss) | Report voice and gaming separately and combined |
| **SLA satisfaction (worst flow)** | SLA satisfaction of the worst voice or gaming flow in the run | One starving gaming flow must not hide in an average |
| **Best-effort delivered** | Delivered best-effort bytes / offered best-effort bytes, in % | |
| **Starvation rate** | % of seconds where best-effort received less than `STARVATION_THRESHOLD` of its offered demand in that second | Default threshold 10%, configurable, same value for every controller |
| **Worst best-effort second** | Minimum per-second best-effort delivered share | Used by the simple rule; also report it |
| **Switches per run** | Number of pipeline or setting changes made by an adaptive controller | 0 for fixed designs |
| **Gaming delay p95 / p99** | Delay percentiles for gaming packets | Useful for bursty gaming cases |
| **Loss per class** | % of packets dropped per class | Separate admission drops from queue overflow drops |

Rules:
- Metrics are always reported separately. No combined score in any output table or figure.
- Keep the per-second time series for each run on disk so any metric can be recomputed later.
- Placeholders for later metrics: jitter and reordering. Add the columns but they can be empty for now.

### 3.3 Task G3: regime labels

Every result must carry a regime label. Use these labels unless the team decides otherwise:
- **light:** ρ 0.8 to 1.05
- **near-capacity:** ρ 1.0 to 1.3 (voice-heavy, gaming heavy hitter)
- **overload:** ρ 1.1 to 1.4
- plus a burstiness tag per class: smooth / on-off / Pareto / real trace

The admission results must say which regime they come from. The professor explicitly asked about "the under regime and then the stress regime".

### 3.4 Task G4: train / held-out split

- **Held-out (never seen in training):** heavy-tailed Pareto bursty traffic, Amazon Prime traces.
- **Training:** everything else.
- **Always report seen and unseen results separately.** Never mix held-out traces into a "real traces" aggregate.
- **Difficulty check:** compute simple difficulty stats for the seen and unseen sets: mean ρ, burstiness (peak-to-mean ratio, coefficient of variation per class), and the oracle's metrics. If the unseen set is easier (for example, the oracle does better on it), say so in the results. The current unseen scores being higher than seen scores must be explained.

### 3.5 Task G5: evaluation harness and statistics

- **Harness input and output:** one harness that takes (traffic model, seed, pipeline config, controller) and returns the metrics from G2.
- **Seeds:** at least 10 seeds per (traffic model, config). The old 4 runs is too few. Make the count configurable.
- **Paired comparisons:** use the same seeds for all controllers so comparisons are paired.
- **Uncertainty:** report the mean and 95% confidence intervals (bootstrap over seeds) for every metric.
- **Output format:** a long-format CSV with the columns traffic_model, regime, seen_or_unseen, seed, admission_config, queue_config, inner_rule, outer_rule, controller, and every metric, plus config hash and git commit.

### 3.6 Task G6: oracle with the new metrics

Reimplement the oracle selection (Section 1.5) on top of G2:
1. Among fixed pipelines, keep those whose worst-flow SLA satisfaction is within ε = 0.02 of the best.
2. Among those, pick the highest best-effort delivered.
3. Tie-break on the lowest starvation rate.

Report the oracle per scenario and per traffic model.

### 3.7 Task G7: standard figures and tables

Generate these automatically from the CSV:
1. **Per-traffic-model table:** rows are designs or controllers, columns are the G2 metrics with CIs.
2. **Pareto plot:** x = worst-flow SLA satisfaction, y = best-effort delivered, one point per design or controller, marker size or color = starvation rate. One plot per regime, plus seen vs unseen versions for controllers. "So we can see the Pareto front, right?"
3. **Oracle match rate per traffic model:** the share of scenarios where a fixed design equals the oracle. This replaces the single "98% of 120 situations" bar.

Figure labels must be self-explanatory: no internal shorthand, every term defined. "Do not assume that I am in your head... make the slides a bit more exhaustive."

---

## 4. Admission stage tasks (Aly)

### 4.1 Task A1: rerun the RL vs baselines comparison

1. **Resolve the scenario count.** Find out why the setup has 189 scenarios but the results used 108, and document which scenarios were used and their load ρ.
2. **Rerun on stated regimes.** At minimum, run one light regime and one overload regime, labeled per G3.
3. **Controllers to compare:**
   - **hand-written rule:** locate it in the code and document exactly what it does in the results output
   - **best single fixed setting:** the best across all scenarios
   - **oracle:** the best fixed setting per scenario (G6)
   - **PPO agent**
   - **no admission:** best-effort uncapped
4. **Seen vs unseen:** report seen and unseen traffic separately (G4).
5. **Metrics and statistics:** use the G2 metrics, G5 statistics and G7 figures.
6. **Claims:** only claim "beats" where the CI supports it. If RL matches the oracle within noise, say "matches".

### 4.2 Task A2: simplify the action space

- **Actions:** CIR (token rate), CBS (burst depth), and police vs shape.
- **Remove the low-priority overflow toggle** from the default action space. First document what it currently does in the code. If it is the same as shaping, delete it. If it is different, keep it behind a flag, off by default, and write down the difference.
- **Retrain PPO** on the simplified action space and rerun A1 with it.

### 4.3 Task A3: re-derive the regime conclusions table

Recompute the conclusions table with the G2 metrics, per regime and per traffic model. For each row, record:
- the regime and traffic models it applies to
- the recommended setting
- the evidence, with CIs:
  - **"any cap only loses best-effort"** → show the best-effort difference
  - **"burst size and drop vs delay don't matter"** → show the spread
  - **"+20 to 35 points"** → show a paired difference with CI
  - **"worst SLA 0.69 at 0.5× vs 0.04 at 1.25×"** → show the curve over the multiplier

Keep the "not fixable at admission" row (gaming-heavy + bursty gaming) and list its exact scenarios. These are handed to the end-to-end grid (Task E3).

### 4.4 Task A4: three-color bucket (after A1 to A3)

1. **Implement a three-color marker** with CIR, CBS, PIR and PBS (trTCM unless the code base already uses another variant; document which).
2. **Packet colors:**
   - **green:** passes normally
   - **excess:** passes but is marked as excess, so the scheduling stage can queue it separately (Task S2, Q3)
   - **red:** dropped (police) or held (shape)
3. **Put it behind a flag.** Two-color stays the default. "we can take it slowly and assume that for now we have only a two-color token bucket".
4. **Mark the colors on packets** in a field the scheduler can read.
5. **Extending the action space to PIR/PBS** is a separate experiment, after the fixed three-color bucket is evaluated.

### 4.5 Task A5: token buckets on voice and gaming (optional, confirm first)

The professor was surprised that only best-effort goes through a bucket. Add an optional bucket for voice and gaming at their guaranteed rates, off by default. Before running experiments with it, confirm with the team whether this is wanted now or later.

### 4.6 Task A6: admission menu for the end-to-end grid

Export a small, fixed set of admission configs for the end-to-end grid:

| ID | Config |
|---|---|
| ADM-0 | No bucket (best-effort uncapped) |
| ADM-2P | Two-color bucket, police |
| ADM-2S | Two-color bucket, shape |
| ADM-3 | Three-color bucket (excess packets passed and marked) |

**CIR per regime:** for each config, use the rule from the A3 table: uncapped when gaming is not pressured, 1.0 × residual when gaming is pressured and best-effort is steady, 0.5 × residual when gaming is bursty. Also allow a small sweep over the multiplier {0.5, 0.75, 1.0} as a secondary run.

### 4.7 Task A7: two-color vs three-color ablation (joint with Tony)

**Depends on:** A4 (three-color bucket) and S2 Q3 (green per-flow queues + shared excess queue).

**Why a separate ablation is needed.** The E2 grid compares ADM-2P/2S with ADM-3, but that comparison is not clean on its own:
- **Excess packets only matter downstream.** A three-color bucket only changes anything if excess packets are treated differently. If excess packets share a queue with green, three-color is just a two-color bucket with a looser rate.
- **Three-color admits more traffic.** Its second rate (PIR) sits on top of CIR, so a raw comparison mixes "excess tier" with "let more traffic in".

**Arms:**

| Arm | Admission | Queueing of admitted packets |
|---|---|---|
| T1 | Two-color bucket at CIR | Q1 (one queue per class) |
| T2 | Two-color bucket at PIR (same total admitted rate as three-color) | Q1 |
| T3 | Three-color bucket (CIR + PIR), excess packets sent to the same queue as green | Q1 |
| T4 | Three-color bucket (CIR + PIR), excess packets sent to a separate excess queue | Q3 (strict priority green over excess) |

**How to read the arms:**
- **T1 vs T2:** the effect of admitting more traffic.
- **T2 vs T4:** whether separating excess packets helps at the same admitted volume. This is the key comparison.
- **T3 vs T4:** whether any gain comes from the separate excess queue rather than the marking itself.

**Controls:**
- Same CIR, PIR, burst sizes (CBS, PBS), outer rule (O-SP), traffic models and seeds across all four arms. Only the admission and queueing columns above may change.
- Prioritize bursty models (balanced bursty, gaming-heavy bursty, best-effort-heavy downloads, light load bursty, and the Pareto held-out traffic). Smooth traffic rarely exceeds CIR, so excess packets barely appear there. Still run the smooth models, to confirm there is no cost.
- Report seen and unseen traffic separately (G4).

**Metrics:** all G2 metrics, plus:
- **share of best-effort packets marked excess**, to confirm the tier is actually used
- **excess packet drop rate and excess packet delay (p95)**
- **red packet share**

**Output:** a per-traffic-model table (rows T1 to T4), a Pareto plot per regime with the four arms, and paired differences with 95% CIs for T2 vs T4 and T3 vs T4.

**Decision rule:**
- **If T4 does not beat T2** on bursty models by more than the CI (more best-effort or less starvation at the same worst-flow SLA), conclude that two-color is sufficient. Then drop ADM-3 and Q3 from the E2 grid, which shrinks it from 36 to 24 composites.
- **If T4 wins**, keep three-color in the grid and record the regimes where it helps.

---

## 5. Scheduling stage tasks (Tony)

### 5.1 Task S1: clean up definitions and naming

- **Rename "yellow bucket"** to "token bucket on/off" everywhere. The old name is unrelated to the excess packets of the three-color bucket (A4) and must not be reused.
- **Rename "phone"** to "flow" in code, configs, logs and figures.
- **Write down the dispatch policy explicitly** for every multi-queue config (how an arriving packet picks a queue). Current K-queue configs use round robin dispatch; record that.
- **Write down the buffer policy explicitly:**
  - **split class buffer:** the class buffer is divided equally among its queues
  - **full buffer per queue:** each queue gets the full class buffer size
  Record which one each existing result used.

### 5.2 Task S2: meaningful queue configurations only

Replace the old inner-rule / K space with these options:

| ID | Queues | Dispatch | Inner rule | Needs |
|---|---|---|---|---|
| Q1 | One queue per class | n/a | none (single queue) | Two-color |
| Q2 | One queue per flow, per class | by flow ID | round robin across flow queues | Two-color |
| Q3 | One queue per flow for green packets + one shared excess queue, per class | by flow ID (green), by color (excess) | round robin across green queues, strict priority green over excess | Three-color (A4) |

Professor: "One meaningful number is one queue per class. The second meaningful number is, within the class, one queue per flow. And the next is as many queues as there are flows, plus one queue used for the yellow packets" and "the inner rule could be round robin across the green queues, and priority between the green and the yellow queue." (His "yellow packets" and "yellow queue" are the excess packets and excess queue in this spec.)

**Drop:**
- K = 2, 3, 4 queues as general options
- strict priority within a class between same-color queues

**Keep one K-queue case (K = 3, round robin dispatch) only for the rerun in S3.** "If you have K queues in one particular class, the packets go in round-robin fashion."

### 5.3 Task S3: rerun the confounded queue comparison

1. **Rerun the K = 3 case** with inner round robin and outer strict priority (V > G > BE), and compare it against Q1 with outer strict priority. This isolates the effect of the number of queues.
2. **Also compare Q2 against Q1** with outer strict priority.
3. **Run every multi-queue case under both buffer policies** (split class buffer, full buffer per queue).
4. **Report per traffic model**, with the G2 metrics and CIs.
5. **Update the buffer explanation.** Only keep "one queue per class wins because of the shared buffer" if it holds under split buffers and weakens under full buffers.

### 5.4 Task S4: outer rules, with real WFQ

Use these outer rules:

| ID | Outer rule |
|---|---|
| O-SP | Strict priority, voice > gaming > best-effort |
| O-SP-G | Strict priority, gaming > voice > best-effort (keep only if it was ever competitive; otherwise drop) |
| O-SPF | Strict priority V > G > BE with a 10% best-effort floor |
| O-WRR | Weighted round robin, weights derived as below |
| O-WFQ | Weighted fair queueing, weights derived as below |
| O-FIFO | FIFO across classes, baseline only |

**Weight derivation for WRR and WFQ.** Weights come from the link capacity C and the guaranteed rates, not from fixed ratios:
- w_voice = CIR_voice / C
- w_gaming = CIR_gaming / C
- w_BE = (C − CIR_voice − CIR_gaming) / C
- **Normalize** to the smallest integer ratio if the implementation needs integers.
- **Worked example:** a class meant to get half the link and two classes meant to get a quarter each gives 2 : 1 : 1.

Professor: "if you know the capacity of your link, and you know the CIRs you are giving to the different services, then you set the weights so that those shares are met."

- **Drop the equal-weight WFQ result.** Equal weights are round robin and must not be reported as WFQ.
- **Optional:** one sensitivity run with weights scaled toward gaming (for example 1.5 × the gaming weight), clearly labeled as a variant.

### 5.5 Task S5: full scheduling sweep with the new harness

1. **Sweep the grid:** {token bucket off, two-color on} × {Q1, Q2} × {O-SP, O-SPF, O-WRR, O-WFQ, O-FIFO} over all ten traffic models, using G5 seeds. Q3 is added once A4 lands.
2. **Output:**
   - per-traffic-model tables (G7.1)
   - Pareto plots per regime (G7.2)
   - oracle match rate per traffic model (G7.3)
3. **Update the conclusions.** Restate "strict priority across classes, one FIFO per class" only if it still holds per model, and list the models where it does not.
4. **Recompute the no-starvation design.** Recompute "best fixed design when starvation is forbidden", with starvation defined by the G2 threshold, and show its SLA cost per model.

### 5.6 Task S6: rerun RL vs simple rule

Follow Section 6 exactly.

---

## 6. Protocol: comparing adaptive controllers (RL vs simple rule)

This replaces the old "score per 5 s decision" comparison.

### 6.1 Controllers

| Controller | Description |
|---|---|
| Fixed winner | Current best fixed scheduling pipeline (from S5) |
| No-starvation fixed | Best fixed design with the best-effort floor |
| Simple rule | Default = fixed winner. If best-effort's worst second over the observation window drops below 20% of its demand, switch to strict priority with a 10% best-effort floor. |
| RL agent | Acts every 5 s, chooses among the pipeline options |
| Oracle | Best fixed pipeline per scenario (G6), as an upper reference for fixed designs |

### 6.2 Fairness requirements

- **Simple rule tuning:** document how the 20% threshold and the 10% floor were chosen. Tune them on training traffic only. If they were tuned on the full set, retune on training traffic and rerun.
- **Same inputs for every controller:** all controllers get the same traffic models, the same seeds and the same held-out split.
- **RL training:** RL is trained on training traffic only. Report its training reward curve in backup, not as a result.

### 6.3 Reward (training only)

The reward can stay scalar for training, but the SLA must act as a gate so the agent cannot trade SLA for best-effort:
- **Default form:** reward = best-effort delivered share when all voice and gaming flows meet their SLA in that interval; otherwise a large negative penalty proportional to the SLA shortfall.
- **Starvation penalty:** add a penalty proportional to seconds below the starvation threshold.
- **Document the formula:** write the exact formula and coefficients into a README and a backup slide. The professor will ask how it is computed.
- **Later:** replace the penalty with a hard constraint (safe RL, constrained PPO). This is a later task, not now.

### 6.4 What to report

Report one table for seen traffic and one for unseen traffic, one row per controller:

| Controller | SLA mean % | SLA worst flow % | Best-effort % | Starvation % | Switches / run |
|---|---|---|---|---|---|

Also report:
- the Pareto plot (worst-flow SLA vs best-effort, marker = starvation), seen and unseen
- the same table per traffic model, in backup
- the difficulty check from G4, explaining any case where unseen traffic looks easier than seen traffic

**No score column anywhere.**

### 6.5 Decision rule

1. **SLA first:** keep controllers whose worst-flow SLA is within ε = 0.02 of the best.
2. **Then best-effort:** compare best-effort delivered.
3. **Then starvation:** compare the starvation rate.
4. **When RL is worth keeping:** only if it moves the Pareto front outward on **unseen** traffic (more best-effort or less starvation at the same SLA) by more than the CI. Otherwise the conclusion is "the simple rule is sufficient on the tested traffic", not "RL is not necessary" in general.

The same protocol applies to the admission-stage RL comparison (A1).

---

## 7. End-to-end composite (both, after Sections 4 and 5)

The professor's main request: "I think the combination is important to have." and "It would be nice at the end of the day, of course, to aggregate the whole thing together and have one pipeline."

### 7.1 Task E1: integrate both stages

1. **Connect the stages in one simulator path:** traffic → admission (A6 menu) → queueing (S2) → outer rule (S4) → N3 link.
2. **Carry packet colors** from admission to the queueing stage.
3. **Run a sanity check.** With admission off, the end-to-end results must match the scheduling-only results for the same config and seed. With the best scheduling config fixed, they must match the admission-only results.

### 7.2 Task E2: composite grid

| Admission | Valid queue configs | Outer rules | Combos |
|---|---|---|---|
| ADM-0 | Q1, Q2 | O-SP, O-SPF, O-WRR, O-WFQ | 8 |
| ADM-2P | Q1, Q2 | same 4 | 8 |
| ADM-2S | Q1, Q2 | same 4 | 8 |
| ADM-3 | Q1, Q2, Q3 | same 4 | 12 |
| **Total** | | | **36 fixed composites** |

- **Grid size depends on A7:** if the A7 ablation shows two-color is sufficient, drop the ADM-3 row and Q3, leaving 24 composites.
- **Run conditions:** all ten traffic models, G5 seeds, seen and unseen reported separately.
- **Admission CIR:** set by the A6 regime rule. Run the multiplier sweep {0.5, 0.75, 1.0} only on the top 5 composites per regime.

### 7.3 Task E3: questions the grid must answer

1. **Best composite:** the best composite per regime and per traffic model (oracle over composites), and how often a single composite matches it.
2. **Interaction between stages:** does the best admission config change depending on the scheduler? Show a table of admission configs ranked under each outer rule and queue config. Flag every regime where the ranking flips.
3. **Handed-off scenarios:** are the "not fixable at admission" scenarios (gaming-heavy with bursty gaming, from A3) fixed by any queueing or scheduling choice? List them explicitly with before/after metrics.
4. **Does Q3 add value?** Does the three-color path (ADM-3 + Q3) beat two-color paths anywhere, and at what cost?
5. **Is adaptivity still needed?** Is there a regime where no fixed composite is good (a case for adaptivity), and does the simple rule from Section 6 handle it?

### 7.4 Task E4: adaptive control on the composite (after E3)

1. **Start with one controller** over the whole pipeline: the simple rule first, then one RL agent, using the Section 6 protocol.
2. **Do not start multi-agent work yet.** "eventually compare one agent with visibility over everything versus three with local visibility... Okay, let's stick to one for now."

---

## 8. Later (do not start without confirmation)

- **Safe RL:** starvation as a hard constraint instead of a penalty.
- **Multi-agent setups:** one RL agent per stage vs one global agent.
- **PIR / PBS as learned actions:** after the fixed three-color bucket is evaluated.
- **AQM in the queues:** stage two of the queueing work.
- **Real flows and new metrics:** evaluate on real flows with jitter and reordering. "look at other parameters like jitter and reordering and things like that."
- **Larger hardware tests** and a gym-style environment wrapper.

---

## 9. Order of work and deliverables

### Before the next meeting

- [ ] Codebase map (Section 0, item 1)
- [ ] G1 to G7: shared config, metrics, regimes, split, harness, oracle, figures
- [ ] A1, A2: admission RL rerun on stated regimes, simplified action space, seen vs unseen split
- [ ] A3: regime table with CIs
- [ ] S1 to S4: naming fixes, meaningful queue configs, confounded comparison rerun, real WFQ
- [ ] S5: per-traffic-model scheduling sweep
- [ ] S6: RL vs simple rule with the Section 6 protocol
- [ ] Reward formula written up for backup slides
- [ ] Slides: every term defined on the slide, no aggregate scores, per-model tables in backup

### Meeting after

- [ ] A4: three-color bucket
- [ ] S2 Q3: green per-flow queues + shared excess queue
- [ ] A6: admission menu exported
- [ ] E1: integration and sanity checks
- [ ] A7: two-color vs three-color ablation (decides whether ADM-3 and Q3 stay in the E2 grid)

### Then

- [ ] E2, E3: composite grid and interaction analysis
- [ ] E4: one adaptive controller over the composite

---

## 10. Open questions to confirm with the team

1. **Loss targets:** the exact SLA loss targets per class (not on the slides).
2. **Voice rate:** is the voice guarantee 64 kbps per flow (slide 1) with about 0.1 Mbps aggregate (slide 7)? Confirm the per-flow vs aggregate definitions.
3. **Scenario count:** why the admission setup lists 189 scenarios but the results used 108.
4. **Hand-written rule:** what the hand-written rule baseline actually does.
5. **Overflow toggle:** what "low-priority overflow on/off" does in the code, and whether it differs from shaping.
6. **Buffer policy:** whether the old K-queue results used split or full buffers.
7. **Voice and gaming buckets:** whether token buckets on voice and gaming (A5) are wanted now.
8. **Starvation threshold:** the starvation threshold to standardize on (default 10% of demand per second).
9. **Simple rule tuning:** how the simple rule's 20% threshold and 10% floor were chosen.
