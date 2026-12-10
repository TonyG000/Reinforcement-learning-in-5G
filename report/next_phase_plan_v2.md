<p class="title">RL-Based PCF Policy Control in 5G</p>
<p class="subtitle">Plan for the Next Experimental Phase</p>
<p class="meta"><em>Prepared in response to feedback on the implementation report of 25 Jun 2026</em></p>
<p class="meta">6 Aug 2026 — revision 2, 8 Sep 2026</p>
<p class="meta">Ali Elaswad &amp; Tony Gerges</p>

## 1. Experimental Methodology

### 1.1 Design principle

Every future run follows one rule: a single baseline configuration, and a set of sweeps in which exactly one factor is varied away from that baseline while everything else stays fixed. Each sweep is built to answer one question. Where a factor cannot be varied on its own for structural reasons, we say so explicitly and report the other quantities that move along with it, rather than presenting the sweep as cleaner than it actually is.

Two derived ratios describe every run and replace the old scenario labels:

- **Traffic intensity (ρ)** = aggregate transmission rate ÷ N3 capacity. ρ &lt; 1 means the link has headroom; ρ &gt; 1 means it is oversubscribed. This is the "how hard is the situation" axis.
- **GBR share** = sum of guaranteed rates ÷ N3 capacity. A GBR share above 1 means the guarantees cannot be met by any policy. This is the feasibility axis, and it moves independently of ρ: a link can be heavily oversubscribed by best-effort traffic while the guarantees stay perfectly feasible.

A verbal label, when one is useful in the text, is derived by rule from these two ratios (for example, "infeasible" if and only if GBR share &gt; 1), so a scenario name always matches the numbers behind it.

| Quantity | Definition | What it tells us |
|---|---|---|
| ρ (traffic intensity) | aggregate transmission rate ÷ N3 capacity | how congested the link is |
| GBR share | Σ guaranteed rates ÷ N3 capacity | whether the guarantees are servable at all, independent of ρ |
| Single-variable sweep | one factor varied, all others fixed | isolates the cause of any change in the outcome |

<p class="cap">Table 1: The two ratios that replace the old scenario labels, and the design rule behind every sweep.</p>

### 1.2 Baseline configuration

The baseline, denoted B, uses the same three traffic classes as the first study, with every parameter now grounded rather than chosen by convenience.

| Flow class | 5QI | Guaranteed rate | Transmission rate per UE | Provisioned rate limit (MBR) | Delay budget |
|---|---|---|---|---|---|
| Voice | 1 (GBR) | 64 kbps | ~0.1 Mbps | 128 kbps | 100 ms |
| Gaming | 3 (GBR) | 10 Mbps | 12 Mbps | 20 Mbps | 50 ms |
| Best-effort | 9 (non-GBR) | — | 20 Mbps | = peak transmission rate (20 Mbps in B) | — |

<p class="cap">Table 2: Baseline configuration B.</p>

**Are we transmitting at the guarantee, or above it?** For voice and gaming, the transmission rate in the table is deliberately set above the guaranteed rate, not equal to it. This mirrors how a real app behaves: it sends at whatever rate it actually needs, and the guarantee is the floor the network promises to protect if the link gets congested, not the rate the app normally sends at. So gaming is not "sending at 10 Mbps"; it is sending at 12 Mbps, and relying on the network to guarantee it at least 10 Mbps when the link is under pressure. Best-effort carries no guarantee at all, so its transmission rate is simply what the app wants to send.

**Voice.** The 64 kbps guarantee reflects standard toll-quality voice and is a conservative ceiling: typical voice calls run at lower rates than this, so 64 kbps leaves headroom rather than being a tight limit. The transmission rate of about 0.1 Mbps is the voice payload plus the usual packet header overhead. One correction to the previous report follows directly from checking the standard: the packet delay budget for voice is 100 ms, not the 150 ms used previously; the delay analysis below uses the corrected value. The gaming budget of 50 ms was already correct.

**Gaming.** The guaranteed rate is a per-flow parameter, so the 10 Mbps figure needs its own justification. The guidance is to set it to the lowest bitrate at which the service still works. Published requirements from commercial cloud-gaming platforms put that floor at roughly 10–15 Mbps, so 10 Mbps is a defensible survival floor for the protected gaming service. The transmission rate of 12 Mbps reflects a stream running somewhat above its floor when capacity allows, which is the normal relationship between a guaranteed rate and the rate an app actually sends at.

**Best-effort.** A transmission rate of 20 Mbps per UE corresponds roughly to one 4K adaptive video stream or a sustained bulk download: a realistic single heavy user rather than an arbitrary flood figure.

The baseline flow mix is 1 voice + 2 gaming + 2 non-GBR UEs, kept close to the mid-range scenarios of the first study so that old and new results stay comparable. The aggregate transmission rate is therefore about 64 Mbps, and the sum of the guarantees is about 20 Mbps. The N3 capacity is deliberately left out of the baseline: it is set per experiment from the target ρ or GBR share, because the ratios, not the raw megabit values, are what we are testing.

**The anchor capacity.** Several sweeps (B, C, E1, E2) vary something other than the capacity and therefore need a capacity to hold fixed. Since the baseline itself carries none, we define one anchor capacity C<sub>B</sub> for all of them: the capacity at which the baseline mix runs at ρ = 1.2, i.e. C<sub>B</sub> ≈ 53 Mbps (GBR share 0.38). The choice is deliberate: at ρ = 1.2 the link is congested enough for the three policies to behave differently, the guarantees are comfortably feasible, and every one of those sweeps then shares a point with Sweep A, so their results can be read against the intensity curve directly. The anchor is a single tunable parameter in the sweep generator, so it can be moved if the discussion in Section 5 leads elsewhere.

**The provisioned best-effort rate limit.** The lever every policy pulls is the best-effort flow's maximum bit rate (MBR) in its PCC rule, enforced per flow at the UPF: the heuristic and the RL agent set it to a fraction of the provisioned value. That provisioned value therefore decides whether a throttle can act at all, and the first study did not state it. Two constraints fix it. First, under the static policy the traffic must reach the N3 link unshaped, otherwise ρ would describe the sources but not the load at the bottleneck, so the provisioned MBR must be at least the flow's peak transmission rate. Second, the heuristic's smallest step (0.70 of the provisioned MBR) must be able to bind, so the MBR must not be far above the transmission rate; with the first study's 40 Mbps provisioning and 20 Mbps sources the ladder's hardest setting (28 Mbps) never binds and the heuristic is indistinguishable from static by construction. The rule adopted is therefore: the best-effort MBR is provisioned at the flow's peak transmission rate at that point (20 Mbps in the baseline, 40 Mbps for the single-flow point of Sweep B, the ON-period rate in Sweep E1), i.e. a subscription sized to what the application sends. Under this rule static is unshaped, the heuristic's steps map to 18, 16 and 14 Mbps on a baseline flow, and the RL agent's range extends down to its floor. The provisioned value is part of every run's manifest and is question 5 of Section 5.

**Repetitions.** Every data point is measured over at least five independent runs and reported as a mean with a 95% confidence interval. On the testbed a run is an independent repetition of the same configuration (there is no random seed; the variation comes from the system itself). In the simulator each run uses a distinct random seed for the offered-load schedule.

### 1.3 Assumptions

The following assumptions apply to Sweeps A–D. They are listed here explicitly so a reader can see what is being simplified before looking at the results, rather than discovering it later.

- **Continuous transmission.** Every source in Sweeps A–D is modeled as always-on: it never pauses or goes idle during a run. This repeats the simplification from the first study, kept deliberately for these four sweeps because they are built to isolate congestion and feasibility effects, not burstiness. Burstiness is tested on its own in Sweeps E1 and E2 (Section 1.9); the parts of that study that depend on the Section 3 scoring fix are identified there.
- **Voice and gaming send above their guaranteed floor.** Both transmit at a rate above their guaranteed rate, not exactly at it, mirroring how a real app sends at the rate it needs while the network promises only the floor. See Section 1.2 for the exact numbers.
- **Only best-effort traffic is throttled.** No policy — static, heuristic, or RL — ever reduces a GBR flow's rate; the single lever throttled in every sweep is best-effort. This holds until Phase 4 of Section 4, which is the first action space allowed to touch a guarantee, and does so by renegotiating it explicitly rather than by silently throttling.
- **The N3 link is the only modeled bottleneck.** No other point in the path (the RAN scheduler, radio conditions, and so on) is assumed to drop packets on its own; capacity limits are modeled entirely at N3. On the testbed this assumption has to be verified rather than assumed: the emulated radio (UERANSIM) has its own throughput ceiling, and a sweep point whose required capacity exceeds that ceiling would be limited by the radio emulation, not by N3. Section 1.5 states how this is handled.
- **The N3 bottleneck is a queue, not a pure drop point — on the testbed.** On the testbed the link is enforced by a classful queue discipline (tc HTB) on the UPF's N3 interface, with one class for the GBR flows and one for best-effort, whose buffers fill as congestion rises, so congestion appears first as queueing delay and then as loss once the buffer saturates. Queueing at this bottleneck is the dominant source of one-way delay in the testbed results; propagation and transmission costs are small and constant across policies. The simulator used for training does not contain a packet queue: it is a capacity-sharing model in which delay is a calibrated function of link utilisation. Simulated delay is therefore reported as modelled delay, and only testbed delay is reported as queueing delay (Section 2). The consequence for Phase 2 of Section 4 is stated there.

### 1.4 Sweep design at a glance

The table below is the core of this plan: for every sweep it states what is varied, over what range, what stays fixed, and the question the sweep is meant to answer. Subsections 1.5–1.9 give the reasoning behind each row; the table is the reference to come back to. Every point's ρ and GBR share are computed from the baseline rates by the sweep generator and listed in Appendix B, so a point is always described by its two ratios.

| Sweep | Varies | Range | Held constant | Hypothesis / question |
|---|---|---|---|---|
| A — Traffic intensity | N3 capacity (moves ρ) | ρ = 0.8, 0.9, 1.0, 1.1, 1.2, 1.3, 1.4 (capacity ≈ 80, 71, 64, 58, 53, 49, 46 Mbps; GBR share 0.25 → 0.44) | All transmission rates at baseline; GBR demand (~20 Mbps) stays below capacity at every point | How do static, heuristic, and RL degrade as congestion rises, with the guarantee always feasible? |
| B — Best-effort fragmentation | Number of best-effort UEs | 1, 2, 3, 4 UEs sharing a fixed aggregate rate of 40 Mbps (40, 20, 13.3, 10 Mbps each) | Voice, gaming at baseline; capacity C<sub>B</sub> (ρ = 1.20 and GBR share 0.38 at every point); total best-effort volume fixed | Does a single uniform throttle fail specifically when the same flood is split across more, smaller flows? (tests the former Scenario 6 failure) |
| C — Gaming demand | Number of gaming UEs | 1, 2, 3 (at C<sub>B</sub>: ρ = 0.98, 1.20, 1.42; GBR share 0.19, 0.38, 0.56) | Voice and best-effort transmission rates; capacity C<sub>B</sub> | Cannot be isolated — raises ρ and GBR share together; both are reported alongside the flow count. What happens to protection as guaranteed demand grows? |
| D — Feasibility boundary | GBR share | 0.5, 0.75, 1.0, 1.25 (capacity ≈ 40, 27, 20, 16 Mbps; ρ = 1.6, 2.4, 3.2, 4.0) | Flow mix pattern fixed; capacity moved to hit each target share | Where exactly does protection stop being achievable, and every policy's score saturate? |
| E1 — Best-effort burstiness | Best-effort duty cycle | 1.0, 0.75, 0.5, 0.25 (ON/OFF, average rate fixed at 20 Mbps per UE) | Voice and gaming continuous; average best-effort rate fixed; capacity C<sub>B</sub> (ρ = 1.20 on average) | Do policies cope with congestion that arrives in bursts rather than as constant load? Scores identical under old and revised margins; can run before the scoring fix. |
| E2 — Gaming burstiness | Gaming duty cycle | 1.0, 0.75, 0.5, 0.25 (ON/OFF, ON rate fixed at 12 Mbps; average ρ falls 1.20 → 1.03) | All other flows continuous at baseline; capacity C<sub>B</sub> | Direct test of the Section 3 revision. Each run scored twice (old vs revised margin) on the same traces; the difference measures the phantom-violation artifact. RL comparison gated behind the scoring fix. |

<p class="cap">Table 3: All six sweeps in one place — what moves, what doesn't, and why.</p>

### 1.5 Sweep A — Traffic intensity

This sweep moves the N3 capacity while keeping all transmission rates at baseline, so the traffic generators and the demand-to-guarantee relationship stay identical at every point; only the amount of room in the network changes. The guaranteed demand (about 20 Mbps) stays below capacity throughout, so Sweep A isolates the intensity axis from the feasibility axis. The two lowest points, ρ = 0.8 and 0.9, are ordinary under-loaded operation, the realistic region that was missing from the first study, where every scenario was oversubscribed.

As a robustness check, a secondary variant holds the capacity fixed at C<sub>B</sub> and scales only the best-effort transmission rate to reach the same ρ values, to confirm that conclusions don't depend on which side of the ratio moved.

**Feasibility of the under-loaded points on the testbed.** ρ = 0.8 and 0.9 require an N3 capacity of about 80 and 71 Mbps with 64 Mbps offered. The emulated radio path has so far only been verified to carry about 60 Mbps without loss. Before Sweep A runs, the radio ceiling is measured directly (baseline mix at full rates, no N3 limit, at least three repetitions). A point is run on the testbed only if the measured ceiling exceeds its required capacity by a clear margin, so that N3 remains the only bottleneck as Section 1.3 assumes; any point that fails this test is run in the simulator only and is labelled as such in every figure. Either way the check and its result are reported, so the reader knows which points are hardware measurements.

Expected output: one curve per policy (static, heuristic, RL) for SLA score, gaming delay, loss, and link utilization, plotted against ρ. This replaces the seven incomparable scenarios with a single readable characterization of each policy's operating envelope.

### 1.6 Sweep B — Best-effort fragmentation

This sweep is motivated by the former Scenario 6, where the guarantee was feasible in principle but the agent could not clear enough room. The suspicion is that many small floods defeat a single uniform throttle in a way one large flood does not, and Sweep B tests that directly, at identical total load. Because the total best-effort volume and the capacity (C<sub>B</sub>) are both fixed, ρ and GBR share are the same at every point of this sweep, which makes it the only sweep besides A that is single-variable in the strict sense. It is also the sweep against which the Phase-1 action extension in Section 4 will be judged.

### 1.7 Sweep C — Gaming demand

Unlike Sweeps A and B, this factor cannot be varied in isolation: adding a gaming UE necessarily raises both ρ and the GBR share at the same time. We do not disguise this. Each point reports its resulting ρ and GBR share next to the flow count (at C<sub>B</sub>: ρ = 0.98, 1.20, 1.42 and GBR share 0.19, 0.38, 0.56 for 1, 2, 3 gaming UEs), and the analysis reads the sweep as "what happens as guaranteed demand grows," with the co-variation visible rather than hidden.

### 1.8 Sweep D — Feasibility boundary

The first study contained both feasible and infeasible scenarios, but the boundary between them was crossed by accident and had to be inferred after the fact. This sweep crosses it deliberately, in steps, so the point where protection stops being achievable, and every policy's score must saturate, is measured directly instead of reconstructed. Because the capacity is moved to hit each GBR share, ρ moves with it (1.6 → 4.0); the sweep is therefore read along the feasibility axis, with ρ reported at every point.

### 1.9 Sweeps E1 and E2 — Burstiness

The burstiness study splits into two parts, because bursty best-effort and bursty gaming test different things, and only the second tests the scoring revision of Section 3 directly.

**E1 — Bursty best-effort.** Best-effort sources become ON/OFF processes at fixed average rate: at duty cycle 0.5, a source sends at twice the baseline rate while on and nothing while off, so the average stays 20 Mbps per UE and only the temporal pattern changes. Voice and gaming remain continuous. Because the scored (GBR) flows never go idle in E1, this part does not exercise the phantom-violation fix. What it tests is whether each policy copes with congestion that arrives in bursts rather than as a constant load: within a single run the correct throttle oscillates between aggressive (during a burst) and near zero (during a gap), so a static policy tuned to the average is wrong at both ends at once, and the RL agent's claimed advantage, reacting to observed state, is exercised for the first time. Every other sweep presents constant load, under which a well-tuned static policy can match an adaptive one; E1 is where adaptivity can first earn its keep, and a null result here is itself informative. The fixed-average design keeps total offered load identical at every duty cycle, so any change in outcome is attributable to the temporal pattern alone, the single-variable rule of Section 1.1 applied to time instead of volume. The best-effort MBR is provisioned at the ON-period rate (Section 1.2), so the bursts reach the N3 queue unshaped under the static policy and E1 tests the queue, not the per-flow shaper.

**E2 — Bursty gaming (the direct test of the Section 3 revision).** One gaming source becomes an ON/OFF process at a fixed ON rate of 12 Mbps, with the same duty-cycle ladder; average demand therefore falls with the duty cycle rather than being held constant. This models an application that starts and stops, a match ends, the player sits in a menu, rather than one that compresses its traffic into bursts, and it is exactly the idle case of Table 5. Every E2 run is scored twice on the same traces: once with the old margin (delivered ÷ target) and once with the revised margin (delivered ÷ min(transmission rate, target)). The prediction is specific: the old score degrades roughly in proportion to (1 − duty cycle) even when the network delivers everything the source asked for, and the revised score does not. The gap between the two scorings on identical traces is a direct measurement of the phantom-violation artifact, so E2 both validates the revision and quantifies the error the old formulation would have introduced.

**Schedule.** Three consequences follow. E1 can run at any time: its scores are identical under either margin. The demonstration half of E2 can also run at any time on the static and heuristic policies, because it needs no learning: log per-flow transmission rates, run the traffic, and score the identical traces with both margins after the fact. Only E2's RL comparison waits for the Section 3 fix, and for a reason stated there: under the old formulation the training reward penalizes the agent for gaming's idle periods, which no action can affect, and with delivered throughput as the only observation the agent cannot distinguish a source that went quiet from a source the network starved. Running the RL agent on E2 before the fix would change the traffic and the correctness of the reward at the same time, and the result could not be attributed to either.

## 2. Evaluation Metrics

Per flow, reported identically for voice, gaming, and best-effort: delivered throughput, packet loss, one-way delay (plotted against the delay budget of the corresponding flow, 100 ms for voice and 50 ms for gaming), and, for the two GBR flows, the SLA satisfaction score. Delay statistics are computed over delivered packets only and therefore carry survivorship bias: a policy that drops most of a flow can show artificially low delay, because the surviving packets face little competition in the queue. In the first study's Scenario 1, the static policy's 6 ms against the heuristic's 73 ms reflected heavy dropping rather than better service, while the RL agent's 24 ms reflected a queue being actively managed. Delay is therefore always read next to loss and delivered throughput, never alone.

Aggregate: total delivered rate on the N3 link, link utilization (delivered rate ÷ capacity, added as a headline metric), and the attribution of packet drops across the three points where they can occur: the UPF per-flow rate enforcement, the shared N3 bottleneck, and the RAN.

**Policies compared.** Three policies are run at every point, and each is defined once here so that every figure refers to the same controller. *Static*: the PCF never acts; the best-effort rate limit stays at its provisioned value. *Heuristic*: the reactive ladder in the PCF, as evaluated in the first study: on each NWDAF congestion notification (every ~5 s) it sets the best-effort reduction to 0.90 when both the congestion level and the confidence exceed 40, to 0.80 when both exceed 60, to 0.70 when both exceed 80, and to 1.0 otherwise, with no memory between notifications. (The PCF also contains a second, ratcheting mitigation table used in its stand-alone mode; it is not the controller compared here, and we say so to avoid two things being called "the heuristic".) The simulator's heuristic reproduces this mapping exactly. The simulator has no confidence signal, so its heuristic takes confidence as saturated (100): that is the ladder's most responsive form, so any RL advantage measured in the simulator is measured against the heuristic at its strongest. On the testbed the heuristic sees the real NWDAF confidence, which in earlier logs was often low even under high congestion; every run's manifest therefore records the congestion and confidence values the PCF received, so the testbed heuristic's behaviour can be explained from its inputs rather than assumed. *RL*: the scalar agent of Section 4, retrained as described there.

**Simulator and testbed.** Every sweep is run first in the simulator (all points, all repetitions, minutes per grid) and then on the testbed on the identical grid, which is the headline measurement. Every figure states which of the two it shows, and each sweep includes one figure of the simulator-to-testbed gap, so that the reader can judge how far the training environment is from the hardware. Only testbed delay is a queueing delay (Section 1.3); simulator delay is the calibrated model.

**Run records.** Every run writes a manifest with its mix, per-flow transmission rates, capacity, ρ, GBR share, repetition index, the software image versions in use, whether the N3 limit was verified to be enforcing during the run, and the plan section that motivates the point. The intention is that any number in a figure can be traced back to a run and to the reason that run exists.

| Term | Meaning | Where it's used |
|---|---|---|
| Transmission rate | The rate a single source sends at | Per-flow figures throughout |
| Aggregate transmission rate | Sum of transmission rates across all active sources | Sweep design, feasibility ratios |
| Throughput | The rate actually measured at the receiver | Used everywhere in results |

<p class="cap">Table 4: Terminology kept consistent throughout, replacing the interchangeable use of these terms in the first report.</p>

## 3. SLA Semantics Under Bursty Traffic

### 3.1 The problem

Both the training reward and the evaluation score compare delivered throughput against the guaranteed target. That comparison is only meaningful if the source is actually trying to send at least the target rate. When a source idles, a paused stream, a gap between bursts, measured throughput falls below the guarantee with no fault on the network's part, and the current formulation charges a violation anyway. Every experiment run so far used continuous flows (Section 1.3), so this flaw has been invisible; it becomes decisive the moment traffic looks realistic.

### 3.2 Grounding in the standard

The standard anticipates exactly this. Guaranteed and maximum flow rates are defined as rates measured over an averaging window (2000 ms by default for guaranteed flows), not instantaneously, and the guarantee is understood as conditional on the flow actually sending traffic: the averaging window exists partly to stop a node from nominally "meeting" a guarantee through one short burst followed by silence. The standard therefore already tells us two things: evaluate over a window, and evaluate against demand, not against a fixed target.

### 3.3 Proposed revision

Replace the throughput margin delivered ÷ target with delivered ÷ min(transmission rate, target), computed over the averaging window.

| Case | Transmission rate | Delivered | Old margin | New margin |
|---|---|---|---|---|
| Source active (sends above target) | 12 Mbps (target 10) | 9 Mbps | 9/10 = 0.9 | 9/min(12,10) = 0.9 — identical; nothing changes for any experiment run so far |
| Source idle | 0.5 Mbps | 0.5 Mbps (all of it) | 0.5/10 = 0.05 — a severe phantom violation | 0.5/min(0.5,10) = 1.0 — the network delivered everything that was asked of it |

<p class="cap">Table 5: The revised margin leaves active-flow scoring unchanged and removes phantom violations during idle periods.</p>

**Implementation.** The margin is computed over a 2000 ms window sliding over the one-second measurement intervals of every flow: within each window, mean delivered rate divided by the smaller of the mean transmission rate and the target. The transmission rate of a flow is observed where the PCF's data actually comes from, at the UPF, as the flow's downlink ingress rate before per-flow rate enforcement; the UPF's per-flow QoS report gains this field alongside the delivered rate it already carries. In the simulator the transmission rate is the offered load of the source. With the transmission rate unknown, the formula reduces to the old margin, so every earlier result is reproduced exactly.

The revision has one consequence for the agent design beyond scoring: the observation space must include per-flow transmission rate, or at minimum an activity indicator, because delivered throughput alone cannot distinguish a flow the network throttled from a flow that simply went quiet. This is a change to the agent, not only to the post-processing: the agent's observation gains the per-flow ingress rate described above.

### 3.4 State of the literature

**Sciancalepore, Costa-Pérez &amp; Banchs, "RL-NSB: Reinforcement Learning-Based 5G Network Slice Broker," IEEE/ACM Transactions on Networking 27(4), 2019.** (admission control — Phase 3)

*What it does.* The paper studies a slice broker: the entity that decides which network-slice requests to accept when tenants ask for guaranteed resources on shared infrastructure. Its central observation is that slices rarely use everything they nominally request, so admitting on nominal figures wastes capacity, while admitting blindly beyond capacity breaks SLAs. RL-NSB learns per-slice traffic and mobility forecasts and uses reinforcement learning to admit requests based on the traffic each slice is actually expected to offer, so that the infrastructure is filled as far as possible without violating the SLAs of the slices already admitted.

*Why we cite it.* First, it is the peer-reviewed proof that admission control works as a reinforcement-learning action: an agent can learn to accept, and implicitly defer, guaranteed-service requests against a capacity constraint. This is the direct evidence base for Phase 3 of Section 4, which targets exactly the situation of the former Scenario 7: demand several times over capacity, where no amount of shaping can create room and the only remaining lever is not letting all the flows in. Second, its admit-against-forecast principle, decide on what the source will actually send, not on the nominal figure, is the same principle our Section 3.3 revision applies to scoring. The analogy has limits we respect: RL-NSB operates at slice granularity and at request time; it says nothing about scoring an already-admitted flow that goes idle.

**Bega, Gramaglia, Fiore, Banchs &amp; Costa-Pérez, "DeepCog," IEEE INFOCOM 2019 (DOI 10.1109/INFOCOM.2019.8737488); journal extension in IEEE JSAC 38(2), 2020, pp. 361–376.** (violation is measured upon what the slice actually offered that interval, min(sent, target))

*What it does.* DeepCog forecasts the capacity each network slice will need. The contribution is not the forecasting architecture but the loss function it is trained with: instead of minimizing prediction error, the network minimizes the operator's actual cost, which is asymmetric, allocating too much wastes resources, allocating too little causes SLA violations, and, decisively for us, a violation is counted against the demand the slice actually offered in that interval, not against a fixed nominal figure. Trained and evaluated on real mobile-traffic datasets, it cuts operating cost by half or more relative to allocating from state-of-the-art traffic predictors.

*Why we cite it.* This is the closest published precedent for the Section 3.3 revision, and the strongest paper in this list for our purposes. Our proposed margin, delivered ÷ min(transmission rate, target), says: the network can only be judged against what the source actually asked of it. DeepCog's cost function says exactly that at slice granularity — an interval with low offered demand cannot generate a violation charge merely because delivery fell below the nominal capacity figure. A top-venue paper already builds its entire contribution on the demand-conditioned principle we need; what it does not do is apply that principle to per-flow QoS scoring of a control policy, or to the case where a single guaranteed source goes fully idle. That remaining step is the gap our revision fills.

**Polese, Bonati, D'Oro, Basagni &amp; Melodia, "ColO-RAN: Developing Machine Learning-Based xApps for Open RAN Closed-Loop Control on Programmable Experimental Platforms," IEEE Transactions on Mobile Computing 22(10), 2023, pp. 5787–5800.** (scheduling policy — Phase 2)

*What it does.* ColO-RAN is an experimental O-RAN framework built on a large-scale wireless emulator, used to develop, train and deploy deep-RL xApps that control a running softwarized RAN in closed loop. Among the xApps demonstrated are controllers that set slice resource allocation and select the scheduling policy applied within each slice. Because it runs on emulated-but-real infrastructure rather than an abstract simulator, the paper also documents the practical failure modes of closed-loop DRL control — training-data drift, control timescales, deployment pitfalls.

*Why we cite it.* It is the peer-reviewed demonstration that scheduler behavior is a workable RL action: an agent choosing how traffic classes are served, not only how much traffic is admitted or shaped. That is the evidence base for Phase 2 of Section 4, where our agent moves from throttling best-effort to setting per-class weights on the N3 queue discipline. The analogy transfers at the level of the action concept, and we state where it stops: ColO-RAN's scheduling control lives in the RAN (MAC-level resource blocks), while our Phase 2 lever sits on the N3 transport bottleneck.

## 4. Expanding the Action Space

The agent currently emits one scalar: a uniform throttle on all best-effort traffic. The origin of the extensions below should be stated honestly before they are proposed: they came from our own failure analysis, the feasible-but-unprotectable case of the former Scenario 6 and the total collapse of the former Scenario 7, together with the future-work discussion in the first report, not from a literature survey. The verification pass in Section 3.4 grounds them after the fact, to the extent the venue rule allows: admission control is established in peer-reviewed RL work (RL-NSB); scheduling control as an RL action is demonstrated by ColO-RAN; per-flow throttling needs no precedent, being the smallest possible extension of the current agent; and guarantee renegotiation has no precedent above the venue bar and is claimed as our own proposal.

**The scalar agent that every phase is compared against.** The agent evaluated in the first study was trained on the seven old scenarios, under the old margin, and on a load distribution that left the middle of Sweep A (ρ between 1.0 and 1.33) uncovered. It is therefore retrained before Sweeps A–D, with the Section 3 margin as its reward and the per-flow transmission rate in its observation, on a continuous distribution of ρ (0.7 to 1.6) and GBR share (0.2 to 1.3) that covers the whole A–D grid. One step precedes the retraining: the simulator's capacity-sharing model was last calibrated to the testbed before the N3 queue hierarchy of Section 1.3 was introduced, and with that calibration it predicts that the gaming guarantee survives untouched at every point of Sweep A, whereas the testbed's best-effort-first queue is expected to break it once ρ exceeds 1. The simulator is therefore re-calibrated against a short controllability measurement at three Sweep A points (ρ = 1.0, 1.2, 1.4) on the current testbed before any agent is trained on it, and that calibration is reported with the simulator-to-testbed gap figures of Section 2. This retrained scalar agent is "the RL policy" of Section 2 and the reference every phase below is judged against, so that a phase's gain is attributable to its action space and not to a better-trained baseline.

### 4.1 Phase 1 — Per-flow throttling

The action becomes a vector of reduction factors, one per best-effort flow, in place of today's single scalar applied to every best-effort flow equally. GBR flows remain untouchable (Section 1.3). The capability this buys is exactly the one Sweep B tests: the agent can throttle a 40 Mbps flood hard while leaving a small flow alone, where the scalar agent had to punish both identically. It is judged on one criterion: recovering the gaming guarantee in the feasible many-flood configurations where the scalar agent could not.

Because the number of best-effort flows differs between points (Sweep B alone spans one to four), the action vector cannot have a fixed length. We use one shared per-flow policy: the same network is applied to each best-effort flow, seeing that flow's own state together with the aggregate link state, and emits that flow's reduction factor. The action dimension is then fixed regardless of the flow count, and the policy generalises across counts by construction. The alternative, a fixed maximum-length vector with masking, was rejected as brittle.

### 4.2 Phase 2 — Scheduling control

The agent sets per-class weights on the N3 queue discipline: when packets from different classes contend, the weights decide how the link is shared. This adds a second lever with different side effects from the first. Throttling reduces what best-effort is allowed to send before it reaches the bottleneck, it removes load, at the cost of wasted capacity when over-applied, while weights reduce nobody's traffic and instead reorder service at the bottleneck, protecting the guaranteed flows' treatment directly and pushing the cost onto best-effort.

**Implementation note.** On the testbed the N3 bottleneck is already a classful queue discipline (tc HTB, Section 1.3) with one class per traffic type, so exposing its per-class parameters — rates, ceilings, priorities — to the agent requires no new data-plane machinery there. Today that hierarchy is deliberately configured so that best-effort keeps priority when borrowing capacity, which is why it still floods and the throttle remains the throughput lever; Phase 2 is precisely the phase that lets the agent change that, which is what makes it a new lever and not a tuning of the old one. The simulator, however, has no queue (Section 1.3), and since every agent is trained in the simulator, a per-class-weight action cannot be learned there as it stands. Phase 2 therefore has a prerequisite: a queue model in the simulator — one backlog per class, served by rate, ceiling and priority with borrowing, queueing delay equal to backlog over service rate, loss once the backlog exceeds the class buffer — validated against the testbed's measured delays before any Phase 2 training. That validation is reported as its own figure. The delay side effects are real on the testbed: queueing at the HTB bottleneck is the dominant delay component, so reweighting the queue moves delay directly, where throttling moves it only indirectly, by draining the queue.

### 4.3 Phase 3 — Admission control

The agent admits, defers, or blocks flows. This is the only lever that can help in the former Scenario 7, where demand exceeded capacity several times over and no amount of shaping could create room: when the guarantees themselves are infeasible, the real decision is which promises to make, not how to keep them all. It is the phase best supported by the verified literature (RL-NSB, Section 3.4) and the largest research step: the action space becomes mixed discrete/continuous, and credit assignment lengthens, because the consequence of admitting a flow unfolds over the flow's whole lifetime.

### 4.4 Phase 4 — Guarantee renegotiation and class reassignment

**(a) Guarantee renegotiation.** The agent lowers, or later restores, the guaranteed rate of an existing flow. In 3GPP terms this is squarely a PCF operation: the PCF updates the authorized GFBR in the flow's PCC rule, the SMF applies the change to the existing QoS flow through a PDU Session Modification procedure, and the flow keeps its QFI, only the level of the promise changes. The target case is the infeasible region of Sweep D, where the GBR share exceeds 1 and no allocation can honor every guarantee. Renegotiation lets the agent trade a small, explicit concession (say, gaming drops to an 8 Mbps floor) against uncontrolled failure of the original guarantee.

**(b) Class reassignment.** The agent moves a flow to a different 5QI. Because the QFI identifies the QoS flow and the QoS profile bound to it, changing the class means rebinding the traffic to a different QoS flow: a new QFI, with the updated profile signaled to the gNB over N2 and on to the UE. This is heavier than (a). It changes the delay budget, priority, and scheduling treatment the flow receives end to end, not just one number in a rule.

Two consequences follow, and both belong in the RL formulation rather than only in the prose.

**Signaling cost.** Every Phase-4 action triggers control-plane procedures: a PCC rule update, a session modification, N2 signaling. The action must therefore carry a cost in the reward, or a rate limit in the environment, so the agent cannot flap guarantees at every decision step. Phases 1–3 have no per-action cost of this kind; Phase 4 is the first phase in which the action itself is expensive.

**Scoring interaction.** If the agent can lower the target it is evaluated against, a naive score rewards it for weakening its own exam: renegotiate every guarantee to zero and every guarantee is "met." Evaluation therefore stays anchored to the originally contracted guarantee. A renegotiated flow is scored against its original GFBR, so the concession shows up as the shortfall it is, and any benefit of renegotiation must appear elsewhere, avoided losses on other flows, stability under infeasibility, never as a free improvement in the SLA score. Concretely, the Section 3 margin for such a flow is delivered ÷ min(transmission rate, original target), never the renegotiated target.

Why this is in scope at all: the PCF is precisely the network function that authorizes QoS through PCC rules, so both actions stay inside the function this project models; nothing here reaches into the RAN scheduler or the UPF beyond what earlier phases already assume. Why it is last: it has no verified precedent in the literature that clears the Section 3.4 venue bar, it is the only phase whose action changes the meaning of the metric it is judged by, and its value can only be assessed once Phases 1–3 establish what shaping, prioritization, and admission each achieve on their own.

| Phase | Action space | Targets | Evidence base |
|---|---|---|---|
| 1 — Per-flow throttling | Vector of reduction factors, one per best-effort flow (one shared per-flow policy) | Sweep B: uneven throttling across many small floods; smallest possible extension | Direct extension of the current agent; no literature precedent required |
| 2 — Scheduling control | Per-class weights on the N3 queue discipline | Protection by prioritization as well as by starving best-effort; two levers with different side effects | ColO-RAN (Section 3.4): scheduling policy as an RL action, and the learned-policy-above-packet-scheduler split. On the testbed the N3 bottleneck is already a classful queue discipline (tc HTB): the work there is exposing per-class parameters to the agent. Prerequisite: a validated queue model in the simulator |
| 3 — Admission control | Admit, defer, or block flows | Former Scenario 7, where demand exceeded capacity several times over and no amount of shaping could create room | RL-NSB (Section 3.4): admission as a learnable action against forecast demand. Largest research step — mixed discrete/continuous actions, longer credit assignment |
| 4 — Guarantee renegotiation &amp; class reassignment | (a) Lower or restore a flow's GFBR via PCC-rule update and PDU Session Modification (same QoS flow, same QFI); (b) rebind a flow to a different 5QI, i.e. a different QoS flow with a new QFI, signaled over N2 to the gNB and UE | Sweep D's infeasible region, where no allocation can honor every guarantee | Our own proposal; no precedent above the Section 3.4 venue bar. Per-action signaling cost and scoring anchored to the original guarantee are part of the design. Lowest priority until Phases 1–3 are characterized |

<p class="cap">Table 6: Planned action-space extensions, in priority order.</p>

Success criterion for Phase 1: recovering the gaming guarantee in the feasible many-flood configurations where the scalar agent could not. Each phase is evaluated on the same Sweeps A–D grid as the scalar agent, so its individual contribution is isolated. The single-variable logic of Section 1 applies to actions exactly as it applies to load.

## 5. Points for Discussion

We would value your view on five choices before the runs begin.

| # | Question |
|---|---|
| 1 | Is the baseline flow mix (1 voice, 2 gaming, 2 best-effort) the right anchor? |
| 2 | Should the primary intensity sweep move the capacity or the aggregate transmission rate? (Our proposal: capacity as primary, transmission rate as the robustness variant, Section 1.5.) |
| 3 | Is ρ = 1.2 (C<sub>B</sub> ≈ 53 Mbps) the right anchor capacity for the sweeps that hold capacity fixed (Section 1.2)? |
| 4 | If the measured radio ceiling rules out the under-loaded points (ρ &lt; 1) on the testbed, are simulator-only results acceptable for those points, clearly labelled (Section 1.5)? |
| 5 | Is provisioning the best-effort MBR at the flow's peak transmission rate (Section 1.2) the right convention, given that it is what makes the heuristic's throttle able to bind at all? |

<p class="cap">Table 7: Open questions for discussion.</p>

## Appendix A — Changes in revision 2 (8 Sep 2026)

This revision corrects the 6 Aug document against the implementation. The changes are listed so the reader can see what moved and why.

1. **Section 1.3 and 4.2, the queue.** The 6 Aug text stated that the simulator's N3 bottleneck is a tc HTB queue. It is not: the HTB hierarchy exists on the testbed UPF; the simulator models delay as a function of utilisation and has no packet queue. Both sections now say so, and Phase 2 gains an explicit prerequisite, a validated queue model in the simulator.
2. **Section 1.2, the anchor capacity.** Sweeps B, C, E1 and E2 held the capacity "at baseline" while the baseline defined no capacity. An anchor C<sub>B</sub> (ρ = 1.2, about 53 Mbps) is now defined and used by all four, and appears as question 3 of Section 5.
3. **Table 3 and Appendix B, the ratios.** Every sweep point now lists its ρ and GBR share, as the design principle of Section 1.1 requires.
4. **Section 1.5, the radio ceiling.** The under-loaded points of Sweep A need more N3 capacity than the emulated radio has been verified to carry. A measurement gate is added and the outcome (testbed or simulator-only) is reported per point; question 4 of Section 5.
5. **Section 1.2, repetitions.** "Different seeds" now distinguishes testbed repetitions from simulator seeds.
6. **Section 2, policies.** The heuristic is defined once, as the ladder evaluated in the first study; the PCF's second (ratcheting) table is named so it is not confused with it; the simulator's heuristic reproduces the same mapping with confidence taken as saturated, and the testbed manifests record the real congestion and confidence inputs (earlier logs show confidence was often low under high congestion, so this is not assumed).
7. **Section 2, simulator versus testbed.** Every figure is labelled by origin; a simulator-to-testbed gap figure is added per sweep; run manifests are introduced.
8. **Section 3.3, implementation.** The averaging window, the source of the transmission-rate observation (UPF ingress rate before per-flow enforcement) and the backward compatibility of the margin are stated.
9. **Section 4, the scalar agent.** The agent is retrained under the new margin on a ρ × GBR-share distribution that covers the A–D grid; the previous agent's training distribution left ρ between 1.0 and 1.33 uncovered. The simulator is re-calibrated to the current testbed first: its existing calibration predates the N3 queue hierarchy and predicts no loss of the gaming guarantee anywhere in Sweep A.
10. **Section 4.1.** The variable-flow-count design (one shared per-flow policy) is stated.
11. **Section 4.4.** The introductory sentence has been removed; the section now opens directly with the two actions.
12. **Section 5.** The text promised four questions and listed two; questions 3 and 4 are added.
13. **Section 3.4.** The literature review, previously a separate supporting document, is included in the plan so that the references to "Section 3.4" resolve within one document. Open item: Section 4 cites "Dai et al." alongside ColO-RAN for scheduling control, but no such reference appears in 3.4; the citation has been removed from the text of Section 4 in this revision and should be restored with its full reference if the team intends to keep it.
14. **Section 1.2 and Table 2, the provisioned MBR.** The best-effort rate limit that every policy scales was never stated. It is now a rule (provisioned at the flow's peak transmission rate), with the reason: with the earlier 40 Mbps provisioning and 20 Mbps sources the heuristic's hardest step could not bind, making heuristic and static identical by construction. Question 5 of Section 5.
15. **Code alignment.** The evaluation and training code have been aligned to Table 2 (voice delay budget 100 ms, voice guarantee 64 kbps) and to the Section 3.3 margin; the sweep generator that produces Appendix B is the same code that configures both the simulator and the testbed.

## Appendix B — Sweep points with their ratios

Computed from Table 2 by the sweep generator (aggregate transmission 64.1 Mbps, sum of guarantees 20.06 Mbps, C<sub>B</sub> = 53.4 Mbps). "Feasible" means GBR share ≤ 1.

| Point | Mix v/g/be | Transmission per UE v/g/be (Mbps) | Aggregate (Mbps) | Capacity (Mbps) | ρ | GBR share | Feasible |
|---|---|---|---|---|---|---|---|
| A ρ=0.8 | 1/2/2 | 0.12/12/20 | 64.1 | 80.2 | 0.80 | 0.25 | yes |
| A ρ=0.9 | 1/2/2 | 0.12/12/20 | 64.1 | 71.2 | 0.90 | 0.28 | yes |
| A ρ=1.0 | 1/2/2 | 0.12/12/20 | 64.1 | 64.1 | 1.00 | 0.31 | yes |
| A ρ=1.1 | 1/2/2 | 0.12/12/20 | 64.1 | 58.3 | 1.10 | 0.34 | yes |
| A ρ=1.2 | 1/2/2 | 0.12/12/20 | 64.1 | 53.4 | 1.20 | 0.38 | yes |
| A ρ=1.3 | 1/2/2 | 0.12/12/20 | 64.1 | 49.3 | 1.30 | 0.41 | yes |
| A ρ=1.4 | 1/2/2 | 0.12/12/20 | 64.1 | 45.8 | 1.40 | 0.44 | yes |
| B 1 BE | 1/2/1 | 0.12/12/40 | 64.1 | 53.4 | 1.20 | 0.38 | yes |
| B 2 BE | 1/2/2 | 0.12/12/20 | 64.1 | 53.4 | 1.20 | 0.38 | yes |
| B 3 BE | 1/2/3 | 0.12/12/13.3 | 64.1 | 53.4 | 1.20 | 0.38 | yes |
| B 4 BE | 1/2/4 | 0.12/12/10 | 64.1 | 53.4 | 1.20 | 0.38 | yes |
| C 1 gaming | 1/1/2 | 0.12/12/20 | 52.1 | 53.4 | 0.98 | 0.19 | yes |
| C 2 gaming | 1/2/2 | 0.12/12/20 | 64.1 | 53.4 | 1.20 | 0.38 | yes |
| C 3 gaming | 1/3/2 | 0.12/12/20 | 76.1 | 53.4 | 1.42 | 0.56 | yes |
| D share 0.5 | 1/2/2 | 0.12/12/20 | 64.1 | 40.1 | 1.60 | 0.50 | yes |
| D share 0.75 | 1/2/2 | 0.12/12/20 | 64.1 | 26.8 | 2.40 | 0.75 | yes |
| D share 1.0 | 1/2/2 | 0.12/12/20 | 64.1 | 20.1 | 3.20 | 1.00 | boundary |
| D share 1.25 | 1/2/2 | 0.12/12/20 | 64.1 | 16.1 | 3.99 | 1.25 | no |
| E1 duty 1.0 … 0.25 | 1/2/2 | 0.12/12/20 (average) | 64.1 | 53.4 | 1.20 | 0.38 | yes |
| E2 duty 1.0 / 0.75 / 0.5 / 0.25 | 1/2/2 | 0.12/12/20 (one gaming source ON/OFF) | 64.1 / 61.1 / 58.1 / 55.1 | 53.4 | 1.20 / 1.14 / 1.09 / 1.03 | 0.38 | yes |

<p class="cap">Table B1: Every sweep point described by the two ratios of Section 1.1.</p>
