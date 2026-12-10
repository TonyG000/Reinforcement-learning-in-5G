# Decisions made without the user (2026-09-30 →)

Each entry: what was decided, why, and when (before or after seeing the result it affects). Entries marked
**PRE-REGISTERED** were written and committed before any result they govern existed.

## D1 — Token-bucket conventions (PRE-REGISTERED)
- Every bucket is stated per flow as **CIR (Mbps), CBS (bytes), PIR (Mbps), PBS (bytes)**. Rates are app-layer
  payload rates (512-byte payloads); the tc policers on N3 scale them by the measured 598/512 frame factor.
- **Three-colour = RFC 2698 trTCM, colour-blind**: every packet first meets the PIR bucket (PIR, PBS) — does not fit →
  **red**, dropped; it fits → it meets the CIR bucket (CIR, CBS) — fits → **green**, else **excess** (passed, marked).
  PIR is the TOTAL peak rate (PIR ≥ CIR); at most PIR per flow is admitted. The earlier chained variant (second
  bucket charged only by CIR-excess, admitted ≤ CIR + PIR) is kept as `trtcm="chained"` so every old number reproduces
  bit for bit; new results use `rfc2698`.
- **Two-colour** = one bucket (CIR, CBS), red above it. A "two-colour bucket at the three-colour bucket's PIR" means
  CIR₂ = PIR₃, CBS₂ = PBS₃: same admitted volume, no marking.
- Sweeps may be *generated* from the residual (link − mean voice − mean gaming demand) per best-effort flow, but every
  table reports the resulting CIR/PIR in Mbps (median and range over the scenarios of the row).

## D2 — Reordering threshold X (PRE-REGISTERED, before any reordering measurement)
- **Metric**: per flow, the share of its received packets whose sequence number is lower than one already received
  (RFC 4737 "reordered"), and the share with **reordering extent ≥ 3** (displaced by 3 or more packets).
- **X = 1 %**: the excess-queue design is **rejected** if any best-effort flow, in any tested scenario/rep, has more than
  1 % of its received packets reordered with extent ≥ 3.
- **Why extent ≥ 3**: a standard TCP sender (dupthresh 3, RFC 5681) treats 3 duplicate ACKs as loss, so a packet
  displaced by ≥ 3 triggers a spurious fast retransmit and halves the congestion window; smaller displacements are
  absorbed (and RACK-TLP tolerates more). **Why 1 %**: at a 1 % spurious-loss rate a Reno/CUBIC flow's throughput is
  already cut to a fraction of the link (Mathis et al.: throughput ∝ 1/√p — p = 1 % caps a 20 ms-RTT, 1460-byte-MSS
  flow at ≈ 7 Mbit/s, below the best-effort rates of every scenario here), i.e. reordering would cost more than the
  excess queue can give. Real-time UDP (voice/gaming) never enters the excess queue (they are not token-bucketed).
- The simulator (fluid) cannot count packets; it reports an **upper-bound proxy** (share of a flow's delivered traffic
  that was excess and waited longer than the same flow's green traffic in that second). The verdict uses the hardware
  count (exact, sequence numbers); if hardware is blocked, the proxy is used and the verdict is marked provisional.

## D3 — Colour-contention scenario (PRE-REGISTERED)
- Purpose: a case where the colour tag CAN matter. Under strict priority voice/gaming sit above all best-effort, so a
  three-colour bucket can change their SLA only through a best-effort **floor** (the floor must protect green only);
  it can change best-effort **fairness** by serving every flow's green before any flow's excess.
- Flows: 2 voice (0.12 Mbps), 4 gaming (12 Mbps, constant; and a trace variant), 5 best-effort: **1 greedy** (40 Mbps
  constant) + **4 modest** (3 Mbps, on/off 50 % duty, 2 s period, random phase).
- Link: app-layer capacity such that voice + gaming mean demand is 80 % ("moderate") and 92 % ("tight") of it; the
  best-effort demand then overloads the link (offered load ρ ≈ 1.5–1.7).
- Buckets per best-effort flow: CIR = fair share of the residual (residual / 5), CBS = 0.05 s at CIR; PIR = 2 × CIR,
  PBS = 0.05 s at PIR (reported in Mbps / bytes). Arms: no bucket; two-colour at CIR = PIR; three-colour with excess
  in the green queue (T3); three-colour with the excess queue (T4). Queues: one per class (Q1) and one per flow (Q2).
  Outer rule: strict priority, and strict priority + 10 % best-effort floor (floor applies to the green best-effort
  class only; the excess queue is below everything).
- Metrics: worst-flow SLA, voice SLA, gaming SLA, best-effort delivered (aggregate), **worst best-effort flow's delivered
  share** (min over BE flows of delivered/offered), Jain fairness of BE per-flow delivered shares, starved seconds.
- 30 seeds (phases, trace windows) per load level; paired CIs; effect-size rule of the user (≥ 2 pp, CI excl. 0).

## D4 — Excess queue freeze rule (PRE-REGISTERED, from the user)
The excess queue enters the frozen design only if ALL hold: (1) a best-effort gain (aggregate or worst-flow) passing the
effect-size rule vs two-colour at the same admitted volume; (2) in the contention scenario, no voice/gaming SLA loss
(worst-flow SLA not lower by ≥ 2 pp with CI excl. 0) and a gain passing the rule in SLA or best-effort fairness;
(3) reordering ≤ X (D2). Unclear → left out (simpler design).

## D5 — Reward prototype (PRE-REGISTERED; the user fixed the variant)
- One variant: **Lagrangian-constrained PPO** on the admission action space (per best-effort flow CIR/CBS and PIR/PBS,
  i.e. the RL-PCF agent's knobs), scheduler frozen. Per 5 s interval: r = B − λ·(target − S)₊ − Z_pen·Z, where B =
  best-effort delivered share, S = voice/gaming flow-second SLA pass fraction, target = 0.99; λ ≥ 0 updated by dual
  ascent after every rollout (λ ← max(0, λ + η(target − mean S))), η = 0.5; Z = starved-second fraction, Z_pen = 1.
  Unlike the gated reward, the best-effort term never vanishes when S < 1 (the blind spot of `REWARD.md`).
- ≥ 10 seeds. **Converged** = over the last 20 % of training, (i) the mean SLA pass fraction on training traffic is
  within 0.01 of the target or above, AND (ii) the episode return's rolling mean changed by < 5 % between the last two
  10 % windows. Reported: how many seeds converge.

## D6 — Version control
- Work on branch `pipeline-freeze-2026-09`; one commit per section. `results/raw/` and `results/series/` (244 MB of
  per-second data) stay on disk, not in git; every CSV derived from them is committed.

## D7 — Reward prototype set-up (amends D5, PRE-REGISTERED, before any training result)
- **Scheduler for training: one queue per flow + strict priority + 10 % best-effort floor.** Under plain strict priority
  best-effort admission cannot change voice/gaming SLA at all (best-effort is served last), so the SLA constraint would
  never bind and the optimum is trivially "no bucket"; the floor is the case where admitted best-effort competes with
  gaming, i.e. where a PCF admission policy has something to trade. (If the frozen design ends up without the floor,
  that is itself the finding that the admission knob only affects best-effort there.)
- **Action** (same bucket on every best-effort flow, RFC 2698, excess in the flow's own green queue — no excess queue,
  the simpler design until D4 decides): PIR ∈ [0.2, 60] Mbps (log scale), CIR = PIR × [0.05, 1], CBS and PBS ∈ [0.01, 1] s
  at their rates (reported in bytes).
- **Multiplier cap λ_max = 50**: when the SLA target is unattainable (overloaded scenarios) an uncapped dual variable
  diverges; the cap keeps training stable and still makes one SLA flow-second worth far more than all best-effort.
- Training: seeds 0–9, 150 000 decisions each, 2 parallel environments, training traffic only (`split="seen"`, scenario
  seeds ≥ 1000). Evaluation: seeds 60–99 × all 10 models × seen/unseen, against fixed baselines on the same scheduler
  (no bucket; two-colour at PIR = residual per flow; three-colour off).

## D8 — Best-effort fairness metric (decided while building D3, before any contention RESULT was recorded)
- A first smoke run showed that "worst best-effort flow's delivered share" (min over flows of delivered/offered) is
  always the greedy flow and therefore *rewards not capping it* — the opposite of fairness. Reported in addition (all
  three are in the CSV): **worst modest flow's delivered share** (min over the non-greedy flows) and **max-min
  attainment** (water-fill the best-effort bytes actually delivered over the flows' offered rates; attainment =
  delivered / max-min fair share; min over flows). The fairness verdict in D4 uses max-min attainment; the other two
  are shown next to it. Chosen because max-min fairness is the standard notion for "one greedy flow must not crowd out
  modest ones" and does not depend on which flow is greedy.

## D9 — Hardware validity: the tc root, not the UE side, is the capacity check (2026-09-30, during the A campaign)
- The UE-tunnel wall-clock delivery rate exceeded the link by up to 34 % in single seconds while the N3 tc root never
  exceeded its rate (the tc root counter is sampled every second). UERANSIM's userspace gNB/UE buffer and release
  bursts, so the UE side is not the enforcement point. Validity uses the tc root (> 1.03 × tc rate in ≥ 2 s → invalid),
  sequence-number completeness, radio drops and clock offset; UE-side rates are kept as data. Runs rejected by the old
  UE-side check are re-run under the same protocol (resume), not rescued from their raw files.

## D10 — Hardware runs only on an idle node (2026-09-30, during the A campaign)
- With the 10 RL training seeds and the simulator sweeps running (load average ~40 on 32 cores), hardware runs showed
  ~550 ms of one-way delay on EVERY gaming flow under strict priority with no loss — impossible for N3 (gaming's
  128-packet queue drains in ~13 ms). UERANSIM's userspace gNB/UE run on the same node and buffer every flow when the
  host is CPU-starved; renicing the simulations to 19 was not enough. Those runs (and the one earlier contention smoke
  run, which was taken under the same load) are quarantined in `results/raw/testbed_live_contaminated_cpu/` (kept,
  labelled, not used). Rule from now on: the harness waits until the 1-minute load average is ≤ 0.35 × cores (and disk
  ≥ 22 GB, no taint) before every run; simulations and training are scheduled so they do not overlap hardware runs.
  The user's "run B in the background" is honoured for the simulation-only sections; hardware waits for B to finish.

## D11 — No fixed best-effort floor in the frozen design (2026-09-30; simulator, confirmed on hardware)
- Tested with and without the 10 % floor (O-SPF vs O-SP). Simulator, contention scenario (`colour_contention.csv`, one
  queue per flow): with bursty (trace) gaming the floor costs the guarantee — worst-flow SLA 92.6 → 78.1 % at 80 % load
  and 75.6 → 61.5 % at 92 % load with no bucket — while it removes starvation (22 → 0 % and 48 → 0 % of seconds). With
  constant gaming it never binds (100 % either way). Shared scenario set (`gaps_designs.csv`): the floor costs
  1.1 pp worst-flow SLA when feasible and 25 pp in gaming overload.
- **Decision: the frozen tree has no fixed floor** (strict priority only). Starvation protection, if wanted, belongs to
  an SLA-keyed controller that turns the floor on only while the voice/gaming SLA is already failing (the rule that
  matched RL, EXPLAINED §7) — that is a UPF-local controller, listed in STATUS.md as a choice for the user. The hardware
  contention campaign runs both variants; if it contradicts this (the floor costs no SLA on hardware in any tested
  scenario), this entry is revised and says so.
- **Hardware check (2026-09-30, `testbed_live_floortrace.csv`, tight load, trace gaming, per-flow queues, 3 reps):
  confirmed, not revised.** Floor on − off, rep by rep: worst-flow SLA −8.4, −18.3, −23.3 pp; gaming SLA −10.0, −15.4,
  −23.3 pp; best-effort +6.5, +5.0, +5.6 pp; starved seconds −31.7, −25.0, −21.7 pp — same sign on every rep and ≥ 0.5 pp
  (D-rule). With constant gaming the floor costs nothing (D14), so the cost is specific to bursty guaranteed traffic,
  exactly the simulator's finding. The frozen tree keeps no fixed floor.

## D12 — Reward prototype outcome and the second RL-PCF reward requirement (2026-09-30, after training)
- Pre-registered convergence test (D5): **0 of 10 seeds converge**. Over the last 20 % of training the mean SLA pass
  fraction is 0.85–0.88 (target 0.99) and λ is still rising (≈ 19–22 at the end, cap 50): the constraint is violated on
  average because the training traffic contains gaming-overload scenarios in which no admission setting can reach 0.99
  (under strict priority best-effort is already served last, so blocking it cannot create capacity for gaming).
- Not re-scored after the fact: the pre-registered criterion stands and the result is reported as 0/10. Recorded as a
  **second requirement for the RL-PCF reward**: the SLA constraint target must be attainable per scenario — e.g. set
  relative to the SLA reached with best-effort fully blocked (the admission-controllable part), or learned per
  feasibility stratum — otherwise the dual variable diverges and the agent learns nothing about the part it controls.
  (First requirement, from REWARD.md: the best-effort term must stay in the reward when S < 1; the prototype satisfies
  it.) The held-out evaluation (seeds 60–99) is still run and reported, to show what the non-converged policies do.

## D13 — Disk guard lowered from 22 to 21 GB (2026-09-30, during the hardware campaigns)
- Free disk settled at ~21.8 GB: below the harness guard (22 GB) but above kubelet's eviction threshold (20.53 GB), so
  neither the guard nor kubelet's eviction of monarch's pods (which frees ~6 GB) ever fired and the campaign waited
  indefinitely. Nothing of ours of a useful size can be deleted (docker store empty, scratch 0.6 GB in use; the user's
  and other projects' data are off-limits). Guard lowered to 21.0 GB; a taint arriving mid-run breaks the data path and is
  caught by the per-run validity checks (incomplete senders / dead flows), and such runs are retried.

## D14 — Section A outcome on hardware: excess queue OUT (2026-09-30, after the contention campaign)
- Exact reordering (sequence numbers, 72 contention runs, idle node): every excess-queue arm reordered **38–44 %** of a
  best-effort flow's packets with extent ≥ 3, in every rep and scenario; every other arm ≤ 0.12 %. Threshold X = 1 % (D2)
  → test 3 fails by a factor of ~40. The 84-run RFC 2698 ablation on hardware (`colour2698`) agrees: every excess-queue run
  16.9–50.0 %, every other run ≤ 0.0005 % (`colour_hw_reordering.csv`). The excess queue is left out of the frozen design (D4). Three-colour marking stays
  as per-flow green/excess/red counters (no queue change, no reordering).
- Hardware T4 − T2 (same PIR): no gain in any metric; with the floor, best-effort −1.7 to −1.8 pp on every rep.
- Floor on hardware with constant gaming (tight): no SLA cost, best-effort +2.1–2.3 pp, starvation −95 pp (one queue
  per class) — consistent with the simulator's constant-gaming case. The floor's SLA cost appears only with bursty gaming
  (simulator); a 6-run hardware check with trace gaming (`floortrace`) is queued to test D11 on hardware.

## D15 — Runs voided by a UPF container death; two new validity checks (2026-09-30, after the final campaign)
- The frozen-design outlier (gaming-heavy smooth rep 1: worst-flow 71.7 vs 100 in the other reps) is a UPF OOM-kill
  (8 Gi limit, container killed at 04:26:18Z = t 48 s of that run; RSS grows ~45 MB/min under load, ~3 h to the limit).
  Every flow including voice lost 89–100 % from that second, and the UPF-side tc sampler stopped. tc comes back with the
  pod, so the earlier checks passed. A scan of all 361 raw runs found one more with the same signature (contention,
  moderate, rfc-shared|Q1|O-SP rep 2: sampler stopped at t 4 s, voice 100 % loss, best-effort delay 16–28 s).
- Rule (applied retroactively and in the harness from now): a run is invalid if the UPF restart count changes during it,
  or the tc sampler's last sample is before t = RUN_S − 1. Both runs are moved to
  `results/raw/testbed_live_invalid_upf_restart/` (kept, with the reason; rows in `testbed_live_invalid_upf_restart.csv`)
  and each is re-run once (retry rule). Two other runs with 1–2 isolated all-flow loss seconds and full sampler
  coverage are kept (no evidence of a UPF event; their siblings agree within 2 pp).
- Not fixed: the UPF memory growth itself (roadmap / needs-you: raise the limit or restart the UPF between campaigns).

## D16 — End-to-end configuration grid on hardware and the "best configuration" rule (PRE-REGISTERED 2026-09-30, before any e2e result)
- Asked by the user: end-to-end results of the whole system (admission → queueing → scheduling) per configuration, and
  which configuration is best. Every configuration is one tc tree on UPF2's N3 link, measured with the sequenced engine.
- **Grid** (25 configurations per scenario): admission × queues × outer rule =
  {no bucket; two-colour (CIR = PIR); three-colour RFC 2698, excess stays in the flow's queue; three-colour RFC 2698 +
  excess queue} × {Q1 one FIFO per class; Q2 one FIFO per flow} × {strict priority (SP); SP + 10 % best-effort floor
  (SPF); weighted round robin across classes with guarantee-based weights (WRR, drr)}, plus FIFO for everything (no
  bucket, one queue) as the no-scheduling baseline. Rates per best-effort flow (Mbps, reported as such): CIR = residual /
  n_BE, PIR = 2 × CIR, two-colour at PIR — for the contention scenarios this is exactly D3, so the D3 hardware runs
  (`testbed_live_contention.csv`, `testbed_live_floortrace.csv`) are reused for the cells they cover (same harness, same
  scenario, same reps).
- **Scenarios** (4, light → stress): light load, bursty (light regime); colour contention moderate (voice+gaming 80 %,
  constant); colour contention tight (92 %, constant); colour contention tight with trace (bursty) gaming. 3 reps each.
  SPF is not run at the moderate load (the 10 % floor never binds there, D3 note) — reported as equal to SP.
- **Best configuration rule.** Per scenario: the candidates are the configurations whose mean worst-flow SLA is within
  2 pp of the best mean in that scenario AND whose best-effort flows reorder ≤ 1 % (D2, hardware count); among them the
  one with the highest mean best-effort delivered is the scenario's best. **Overall best**: the configuration with the
  smallest worst-case shortfall in worst-flow SLA against each scenario's best mean (max over scenarios); ties within
  1 pp broken by mean best-effort delivered over the scenarios; reordering > 1 % in any scenario disqualifies. Both
  objectives are also shown separately (per-scenario tables and Pareto planes); starvation and gaming p95 delay are
  reported alongside, not used in the rule.
- If the overall best differs from the frozen design (no bucket | Q2 | SP), the rep-by-rep paired difference is
  reported with the hardware effect rule (same sign every rep, ≥ 0.5 pp); only a difference that passes it on the SLA
  or best-effort without costing the other is a reason to revise the freeze. Admission rates in the frozen design are the
  PCF's to set (default unpoliced); a bucket winning here means the PCF should set such rates, not that the tree changes.

## D17 — One SLA value per run, β (2026-09-30, user request)
- β = bad guaranteed flow-seconds ÷ active guaranteed flow-seconds of the run (voice and gaming pooled; a flow-second is
  bad if it fails the unchanged per-second SLA test; warm-up and silent seconds excluded), after the slice-SLA score of
  the related work (their eq. 1). SLA met ⇔ β ≤ 0.05 (one threshold, = our 95 % convention). Best-effort has no β.
- Computed from the counts already stored with every current result (`pl_beta.py`); nothing re-run. Result files that
  kept only per-class percentages are left out, not approximated.
- Reported alongside the existing metrics. The pre-registered selection rules (oracle, D4, D16) keep the worst-flow SLA
  they were registered with; switching them to β would be a separate, recorded amendment.

## D18 — Outcome of the end-to-end configuration grid (D16) (2026-09-30, after the campaign)
- Campaign complete: 198 new hardware runs + the reused D3 cells, 25 configurations × 4 scenarios × 3 reps, 0 failed
  cells (two runs voided by UPF OOM restarts and re-run; the 24 "three-colour + excess queue · WRR" runs needed a builder
  extension and ran in a second pass). Source `results/csv/e2e_grid.csv`, `e2e_overall.csv`, report `results/E2E_GRID.md`.
- **Rule outcome (as pre-registered): overall best = two-colour bucket · FIFO per class · strict priority**
  (worst-case worst-flow SLA shortfall 1.1 pp; three-colour · FIFO per class · SP has 0.6 pp and the same mean best-effort
  to 0.1 pp, the tie-break by best-effort picks two-colour). The frozen design (no bucket · FIFO per flow · SP) ranks 4th
  (3.9 pp shortfall, all of it from the bursty-gaming scenario) with the highest mean best-effort of the SP designs
  (24.4 % vs 20.1 %).
- **The follow-up clause of D16 applies and the freeze is NOT revised**: winner − frozen, rep by rep, worst-flow SLA is not
  consistent in any scenario (+6.7, +0.0, +1.7 pp in the bursty-gaming one; within ±3.3 elsewhere), while best-effort is
  consistently lower in 3 of 4 scenarios (−1.1 to −16.7 pp) and starved seconds consistently higher (+13 to +18 pp) in the
  bursty-gaming scenario. The winner's lead is inside the rep-to-rep spread of that scenario (single reps 47–80 %).
- What the grid confirms: strict priority is the only outer rule that protects the guarantees without help; WRR does so
  only behind a bucket (moderate load); the 10 % floor costs 18–27 pp in the worst case; FIFO and WRR without a bucket fail
  the guarantee completely somewhere; every excess-queue configuration reorders 30–47 % of best-effort packets and is
  disqualified. A bucket is the PCF's knob (D16): it can trade best-effort for a small, unreliable SLA gain under bursty
  gaming overload; this is what the RL-PCF would decide per situation.
