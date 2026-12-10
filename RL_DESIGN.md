
# RL Design for 5G PCF as a Preemptive QoS Agent

## Context

Goal: train an RL agent that *is* the PCF (Policy Control Function) and acts on QoS policy *before* SLA degradation occurs in the Open5GS testbed at [open5gs-k8s-pcf/](open5gs-k8s-pcf/). Current behavior is reactive: NWDAF detects congestion → PCF reduces non-GBR MBR through a hard-coded ladder. We want to replace that ladder with a learned policy that uses richer state and (eventually) acts pre-breach.

Already in place (verified):
- Per-second timeseries with 37 columns covering voice/gaming/non-GBR QoS, NWDAF congestion level, action history → [collected_data_rl_v3/full_dataset_timeseries.csv](open5gs-k8s-pcf/collected_data_rl_v3/full_dataset_timeseries.csv)
- 48 logged transitions with pre/post 5-s windows and computed reward → [collected_data_rl_v3/full_dataset_transitions.csv](open5gs-k8s-pcf/collected_data_rl_v3/full_dataset_transitions.csv)
- Reward formula in [scripts/process_round.py:527-541](open5gs-k8s-pcf/scripts/process_round.py#L527-L541)
- 3GPP-grounded SLA thresholds and weights at [scripts/process_round.py:87-98](open5gs-k8s-pcf/scripts/process_round.py#L87-L98)
- Action delivery path: PCF → SMF → UPF QER updates, logged in `round_*_pcf_actions.log` and `round_*_upf_qer_updates.log`

This plan is a **design document**, not an implementation plan — at this stage we are agreeing on state / action / reward, and on which horizon framing to bring to the professor.

---

## 1. Action Space — what the PCF can touch (3GPP-grounded)

### 1a. Standards-conforming PCF actions (full menu)

Per 3GPP TS 23.503 / TS 29.512 / TS 29.514 (Npcf_SMPolicyControl, Npcf_PolicyAuthorization), a PCF can issue:

| # | Knob | Standard reference | Effect | Latency to take effect | RL suitability |
|---|------|--------------------|--------|------------------------|----------------|
| 1 | **GBR / MBR per QoS flow** (uplink & downlink) | TS 23.501 §5.7 | Caps bandwidth per QFI | Sub-second (QER push) | **Primary knob** — already wired |
| 2 | **Session-AMBR** | TS 23.501 §5.7.1 | Caps aggregate non-GBR per PDU session | Sub-second | Good — finer per-UE control |
| 3 | **5QI substitution** | TS 23.501 Tab 5.7.4-1 | Re-maps a flow to a different std QoS profile | Sub-second but disruptive | Risky — changes scheduler class |
| 4 | **ARP** (priority / pre-emption cap & vul) | TS 23.501 §5.7.2.2 | Tie-break in radio scheduler & admission | Sub-second | Useful at saturation |
| 5 | **PCC rule install / modify / remove** | TS 23.503 §6.1.3 | Bundles all of the above | Sub-second | Container, not a knob itself |
| 6 | **PDU session release / authorize** | TS 23.502 §4.3 | Drops or admits a session | Seconds | Episode-terminating |
| 7 | **URSP / route-selection** | TS 23.503 §6.6 | UE chooses different slice next time | Minutes | Too slow for closed loop |
| 8 | **Background Data Transfer policy** | TS 23.503 §6.1.2.4 | Defers bulk traffic | Minutes | Too slow |

### 1b. What the agent should actually control (recommendation)

Stage 1 (re-uses 100 % of existing data and instrumentation):
- **a₁ = non-GBR slice MBR (downlink)** — single scalar.

Stage 2 (after Stage 1 trains and validates):
- **a₂ = gaming-flow MBR (DL)**
- **a₃ = voice-flow MBR (DL)**
- (optionally) **a₄ = ARP priority of non-GBR** — discrete 1-15

We deliberately leave 5QI swap, session release, and URSP out of the action space because their effects are either (a) too disruptive for stable credit assignment, or (b) too slow for the 1-5 s control loop.

### 1c. Continuous vs discrete vs differential — **recommendation: continuous absolute, with a no-op tolerance band**

Reasoning matrix:

| Option | Pros | Cons | Verdict |
|--------|------|------|---------|
| **Discrete absolute** (current 9 levels: 0.40, 0.45, …, 1.00) | Matches all 48 logged transitions; works with DQN/Dueling-DQN; trivially interpretable | Coarse 0.05 grid hides any optimum that lies between levels; combinatorial explosion when expanding to per-QFI control (9³ = 729 in Stage 2); artificial cliffs distort value estimates | Use only as a *baseline* to beat |
| **Discrete differential** (Δ ∈ {-2,-1,0,+1,+2}) | Encourages smooth control; bias toward staying near current value | Path-dependent — same state can map to different absolute MBRs depending on history (breaks Markov assumption unless you put current MBR in state, which you'd do anyway); cumulative drift is hard to bound; sim-to-real transfer harder because action *meaning* depends on initial condition | Rejected |
| **Continuous absolute (Box[0.4, 1.0])** ✅ | 3GPP MBR is naturally continuous (bps); no artificial cliffs; PPO / SAC / TD3 handle it natively; scales to multi-knob with one extra dim each; existing discrete data still useful via behavior cloning warm-start (treat each logged action as a sample) | Slightly higher sample complexity than discrete-9; less directly interpretable in plots — solved by snapping to 0.05 grid only at logging time | **Recommended** |
| **Hybrid (discrete mode × continuous magnitude)** | Lets us encode "throttle / hold / recover" as separate heads | Needs custom action distribution; few off-the-shelf algos; over-engineered for a single-knob start | Rejected |

Refinement for the recommended option:
- Add a **no-op tolerance band**: if `|a_t − a_{t-1}| < 0.02` we treat the action as "hold" and skip the QER push. Cuts signaling churn and lets the agent learn smoothness without an explicit penalty.
- Snap the policy's continuous output to the nearest 0.01 *only at the PCF-egress boundary* (the SMF/UPF accept any bps value — this is a logging convenience, not a constraint).

Granularity therefore:
- **Internal action space:** continuous Box, normalized [0, 1] (mapped to MBR ∈ [6, 15] Mbps).
- **Egress granularity:** 0.01 (≈ 150 kbps) — 60× finer than the current ladder.
- **Decision cadence:** every 1 s (matches timeseries sampling). NWDAF cycle of 5 s gates *when reward is settled*, not when actions can be issued.

---

## 2. State (Observation) Space

### 2a. Critical constraint — what PCF can actually observe

In our pipeline, **PCF only sees what NWDAF feeds it through `Nnwdaf_EventsSubscription` notifications.** Per-flow RTT, jitter, MOS, throughput, and per-UE counters are *never delivered to the PCF* in the live system — they exist only in our offline measurement pipeline (iperf3 / RTT probes / UPF QER counters captured by [collect_data_qos.sh](open5gs-k8s-pcf/collect_data_qos.sh)) and are used to compute the reward at training time.

Verified from [round_1_pcf_congestion_events.log](open5gs-k8s-pcf/collected_data_rl_v3/round_1/round_1_pcf_congestion_events.log) and [round_1_pcf_nwdaf_notifications.log](open5gs-k8s-pcf/collected_data_rl_v3/round_1/round_1_pcf_nwdaf_notifications.log):

> `[PCF][Congestion] psi=1 prev_level=-1 prev_reduction=0.00 new_level=26 new_reduction=1.00 improvement_count=0 recovery_enabled=false`
> `[Notif_Latency] notification received 2026-04-16 16:50:46.558`

That is the *entire* observation surface today. The PCF receives a 0–100 congestion level on each NWDAF cycle (~5 s) and a latency-event tick — nothing else.

**Reward features ≠ observation features.** The 3GPP-grounded weighted satisfaction reward in §3 is computed from the offline measurement pipeline at training time and is the supervisory signal — it is *not* visible to the agent at inference time on a real PCF.

### 2b. Two scoping options for the agent's observation

#### Option 1 — Realistic ("PCF-only" state) — minimum-change, deployable today

Use only fields the live PCF already has access to (~6 dims per cycle):

| Field | Source | Range |
|-------|--------|-------|
| `congestion_level` | NWDAF notification | 0–100 |
| `prev_congestion_level` | PCF context | 0–100 |
| `improvement_count` | PCF context | int |
| `recovery_enabled` | PCF context | bool |
| `current_reduction_rate` | own action history | [0.4, 1.0] |
| `seconds_since_action` | wall clock | int |

Stacked over the last K = 5 NWDAF cycles → **30-dim observation**.

- **For:** Deployable on the live PCF unchanged; all features already logged; honest baseline against the current ladder controller.
- **Against:** Information-poor. The agent is essentially learning a smarter mapping `congestion_level → reduction_rate`. Hard to claim true "preemption" because the only forward-looking signal is `congestion_level` itself, which already trails the underlying QoS dynamics.

#### Option 2 — 3GPP-compliant extension ("NWDAF-rich" state) — recommended for the paper

Subscribe the PCF to additional NWDAF analytics defined in **TS 29.520 §6.x** (`Nnwdaf_AnalyticsInfo` / `Nnwdaf_AnalyticsSubscription`):

| Analytics ID | What it delivers | Why we want it |
|--------------|------------------|----------------|
| `QOS_SUSTAINABILITY` | Predicted QoS-flow performance over a future window (per QFI / per slice) | Literally a *predicted* SLA-breach probability — the standard mechanism for "predict before it happens" |
| `SERVICE_EXPERIENCE` | Predicted MOS / service-experience category per S-NSSAI / app | Per-flow forward-looking quality estimate |
| `NF_LOAD` | UPF / SMF load | Earliest indicator of saturation, before per-flow QoS visibly degrades |
| `NETWORK_PERFORMANCE` | Per-area throughput / load aggregates | Slice-level context for fairness decisions |

This keeps the architectural separation clean: **NWDAF predicts, PCF decides.** Both modules stay 3GPP-conformant; the novelty is the RL policy inside the PCF and the choice of which analytics it subscribes to.

Implementation cost: extend [NWDAF/nwdaf-engine-congestion/](open5gs-k8s-pcf/NWDAF/nwdaf-engine-congestion/) (or add a sibling engine) to publish `QOS_SUSTAINABILITY` events on the same SBI it already uses, and add a subscription on the PCF side. Both endpoints already exist in the Open5GS / NWDAF stack.

Realistic observation under Option 2 (~15–20 dims per cycle, then stacked):

NWDAF aggregate (4): `congestion_level`, `prev_congestion_level`, `improvement_count`, `recovery_enabled`
QOS_SUSTAINABILITY per QFI (3 × 2): predicted breach probability + predicted-time-to-breach for voice / gaming / non-GBR
SERVICE_EXPERIENCE per slice (1 × 2): predicted MOS class, confidence
NF_LOAD (2): UPF load %, SMF load %
Action history (3): `current_reduction_rate`, `previous_reduction_rate`, `seconds_since_action`

→ ~17 dims per cycle × K = 5 cycles = **~85-dim observation**, still small enough for an MLP.

#### Suggested framing

Same tiered approach as §4: train Option 1 first as the *honest baseline*, then Option 2 as the *headline*. The delta between the two quantifies the value of richer NWDAF analytics — itself a publishable contribution.

What we deliberately exclude from both options:
- Per-UE identifiers (would over-fit to specific subscribers)
- Wall-clock timestamps (use cycle index instead)
- Anything from the offline measurement pipeline (RTT, MOS, iperf throughput) — those are reward inputs only

---

## 3. Reward Function

Keep the existing weighted-SLA-satisfaction reward (your call, and it's well-grounded):

```
r_t = 0.45·voice_sat(t) + 0.35·gaming_sat(t) + 0.20·nongbr_sat(t)         ∈ [0, 1]
```

with `voice_sat`, `gaming_sat`, `nongbr_sat` exactly as defined at [scripts/process_round.py:132-154](open5gs-k8s-pcf/scripts/process_round.py#L132-L154). Thresholds (RTT 300/100 ms, jitter 50 ms, loss 1 %/5 %, non-GBR floor 1 Mbps) come from 3GPP TS 23.501 Table 5.7.4-1, so the reward is *defensible to a 3GPP-savvy reviewer*.

Two small additions — both off by default, switchable via flag for ablation:
- `--anticipation-bonus`: + 0.05 if an action precedes a predicted SLA breach by ≥ 3 s (needs the forecaster from §4 Option D).
- `--smoothness-penalty`: − 0.02 · |a_t − a_{t-1}| (caps QER-update churn).

Episode return: undiscounted sum across one round, since rounds are short (~60 s) and SLA satisfaction is naturally per-second comparable.

---

## 4. Prediction-Horizon Options to Discuss with the Professor

You asked for **multiple options with for/against** — here they are, ordered by escalating ambition.

### Option A — Reactive (single-step, 1 s)
- **For:** Simplest Markov MDP; matches per-second sample rate; trains fastest; clean baseline so any improvement from preemption is measurable.
- **Against:** Not really "preemptive" — the agent still acts on already-degraded state. Hard to claim novelty over a tuned threshold controller.

### Option B — NWDAF-aligned (5 s window, single decision per cycle)
- **For:** Matches the 5-s NWDAF congestion cycle and the pre/post window already used in [full_dataset_transitions.csv](open5gs-k8s-pcf/collected_data_rl_v3/full_dataset_transitions.csv); reward is the post-action 5-s mean; minimal changes to data pipeline; one decision per congestion event keeps action history sparse and readable.
- **Against:** A 5-s gap is long enough that trends *between* cycles get missed; the agent still sees degradation before deciding.

### Option C — Multi-step discounted (γ ≈ 0.95, ~20 s effective horizon) **— recommended starting point**
- **For:** Standard RL formulation; the Bellman backup naturally credits a low-and-early throttle for preventing a future drop; works with PPO/SAC/DQN out of the box; requires only that we extend rounds beyond 60 s (cheap).
- **Against:** Credit assignment is harder when traffic mix changes mid-episode; need to be careful that γ doesn't make the agent obsess over one bad UE at the end.

### Option D — Explicit forecaster + RL (model-based hybrid)
- **For:** Most defensible "predicts before it happens" story for a paper — train a small LSTM on the timeseries to predict per-flow SLA breach in the next 5/10/30 s, feed its output into the agent's state. The forecast is then *visible* and can be plotted in the demo. Cleanly separates the "prediction" research question from the "control" research question.
- **Against:** Two models to train and validate; the forecaster's errors compound into the policy; more code; harder to attribute wins between the two components.

### Option E — Risk-sensitive RL (CVaR objective)
- **For:** Optimizes the *worst* 5–10 % of seconds rather than the mean — directly aligned with SLA framing ("99 % of the time RTT < 100 ms"). Strong story for safety-critical telecom.
- **Against:** Off-the-shelf implementations are scarcer; harder to debug; smaller community than PPO/SAC.

### Suggested framing for the professor

Pitch as a tiered roadmap, not a binary choice:
1. Baseline = Option A (reactive PPO) → proves the RL plumbing works.
2. Headline result = Option C (discounted multi-step PPO) with the anticipation bonus enabled → "preemption emerges from the value function."
3. Stretch / paper hook = Option D (forecaster-augmented state) → "explicit prediction module makes preemption interpretable."

Options B and E are alternatives, not complements — Option B is a *fallback* if discounted training is unstable; Option E is a *re-framing* if the professor wants worst-case guarantees over mean satisfaction.

---

## 5. Concrete next steps (no code yet, awaiting alignment)

1. Agree with the professor on horizon (Options A → C → D, or pick a single one).
2. Confirm action-space recommendation (continuous Box, single knob in Stage 1).
3. Wrap [collect_data_qos.sh](open5gs-k8s-pcf/collect_data_qos.sh) + [run_scenario.sh](open5gs-k8s-pcf/run_scenario.sh) as a Gym/Gymnasium `env.step()` returning the 116-dim observation and the existing reward.
4. Behavior-clone the policy on the 48 logged transitions before any online training (warm start).
5. Train PPO on the live testbed; baseline against the current ladder controller and against a tuned PID.

## 6. Files to touch when implementation begins

- [scripts/process_round.py](open5gs-k8s-pcf/scripts/process_round.py) — extract reward + satisfaction helpers into an importable module (no behavior change).
- New: `scripts/rl_env.py` — Gymnasium wrapper around the testbed.
- New: `scripts/train_ppo.py` — training entrypoint.
- [run_scenario.sh](open5gs-k8s-pcf/run_scenario.sh) — accept `--policy-endpoint` so the PCF queries the trained agent instead of the ladder.

## 7. Verification

End-to-end check before declaring success:
- Re-run one logged round with the new wrapper offline → confirm reward matches the existing CSV column to 4 decimal places.
- Behavior-clone policy on logged transitions → confirm it reproduces the ladder within 0.05 reduction-rate MAE.
- Train PPO for N steps on testbed → compare per-round mean reward and 5th-percentile reward against the ladder baseline across 10 fresh rounds.
