# RL-as-PCF — simulator-based training stack

Train an RL agent to replace the PCF's reactive congestion heuristic. The agent
controls **non-GBR downlink MBR** (Stage 1) to protect the GBR flows' SLA while
keeping best-effort throughput high. Everything here runs **on a simulator** — no
cluster needed.

## ⚠️ Read this first — what this is and isn't

- The simulator (`simulator.py`) is a **mechanistic hypothesis**, not a fit to the
  testbed. It has an `enforcement` knob that makes the non-GBR-MBR action protect
  GBR flows. **In the real collected data that protection is ~absent** (throttling
  non-GBR did not improve voice/gaming — see the controllability analysis). So:
- **Sim results are NOT testbed results.** Before any claim "RL beats the heuristic",
  we must run the **controllability sweep** on the cluster (fix load, step non-GBR
  MBR 15→6 Mbps, measure GBR SLA at each level) to confirm the action actually
  controls the objective, then **calibrate** `SimConfig` to the measured behaviour.
- The point of the stack now: develop, debug, and de-risk the RL machinery so that
  the moment we have controllable data, training is one command.

## Bottleneck modes (NEXT_PHASE_TODO B12)

`SimConfig.bottleneck` selects how the shared DL bottleneck is modelled:

- `"legacy"` (**default**) — delay is a formula of aggregate utilisation, loss a
  memoryless deficit, calibrated 2026-06-25 **before** the testbed's tc HTB
  hierarchy existed. Every existing caller, trained checkpoint (`ppo_*.zip`),
  and reported number uses this path and is byte-for-byte unchanged by the work
  below (see `test_queue_model.py::test_legacy_unchanged`).
- `"htb"` — a fluid two-class queue (`htb_queue.py`) mirroring the testbed's n3
  HTB hierarchy (`testbed_eval.set_tc`): per-class backlog, served by
  rate/ceil/priority with borrowing, delay = backlog ÷ service rate, loss once
  the backlog exceeds the leaf buffer. This is the prerequisite plan rev-2
  §4.2 sets for Phase 2 ("scheduling control"). Validate with
  `python3 validate_queue.py` before training anything on it; see that file's
  docstring for the confounders (survivorship bias, pre-/post-N3 loss, an
  unconfirmed tc profile for the 30 Jun 2026 results).

## Files

| file | what it is |
|------|-----------|
| `sla.py`        | **metrics + reward** (single source of truth). Per-flow `m_delay/m_drop/m_thr`, the min-min reward `r = min_q min(...)`, SLA flags, 3GPP-grounded thresholds. |
| `simulator.py`  | capacity/priority simulator. `SimConfig` (params), `congestion_schedule` (offered load), `Simulator.step(action)`. |
| `env.py`        | Gymnasium env `SliceEnv`. Action = Box[0,1] → non-GBR MBR. `obs_mode="full"` (rich) or `"realistic"` (NWDAF-only, for the ablation). |
| `baselines.py`  | `StaticNoPCF`, `HeuristicLadder` (the reactive ladder to beat), `BestConstant`. |
| `evaluate.py`   | runs any controller / trained policy over N episodes, prints the comparison table. |
| `htb_queue.py`  | **NEXT_PHASE_TODO B12**: fluid two-class HTB queue model (backlog/rate/ceil/prio with borrowing, tail-drop past a leaf buffer), mirroring the testbed's `tc` hierarchy on n3. Used by `Simulator` when `SimConfig.bottleneck="htb"`. |
| `validate_queue.py` | Compares the queue model's modelled delay/throughput/loss against measured testbed results (`figures/fig_queue_validation.png` + `figures/queue_validation.json`), or runs a Sweep-A smoke check (`--sweep A`, no testbed data needed). |
| `test_queue_model.py` | Analytic tests for `htb_queue.py` (starved-class delay, conservation, borrowing order, buffer-cap loss, determinism) plus a bit-for-bit regression against `test_data/legacy_episode.json` proving `bottleneck="legacy"` is unchanged. |
| `train.py`      | PPO (stable-baselines3) trainer + head-to-head eval. |
| `requirements.txt` | deps. |

## Setup (dedicated venv — do not reuse another project's)

```bash
cd scripts/rl
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
```

> Note: during development the deps were installed into a colleague's venv that
> happened to be on PATH (`/home/g6/Mostafa/federated_unlearning/venv`). Use a
> dedicated venv as above so this project is self-contained.

## Run

No RL libs needed for these (numpy only):
```bash
python3 sla.py            # show the reward on an example
python3 simulator.py      # constant-action sweep: is there an interior optimum?
python3 evaluate.py       # static vs heuristic vs best-constant
```

Train + compare (needs the venv):
```bash
python3 train.py --timesteps 200000 --obs-mode full      --out ppo_full.zip
python3 train.py --timesteps 200000 --obs-mode realistic --out ppo_realistic.zip   # ablation
python3 evaluate.py --model ppo_full.zip                 # include the trained agent
```

## Metrics (agree on these)

- **Reward (training objective):** `r = min_q min(m_q^delay, m_q^drop, m_q^thr)` — worst
  flow, worst metric. Harsh/worst-case by design. Defined in `sla.py`.
- **Primary report metric:** SLA-satisfaction rate = % of **GBR flows** (voice, gaming)
  meeting their SLA. Non-GBR is best-effort — no SLA; its throughput is reported
  separately (`mean_nongbr_mbps`).
- **Secondary:** `p10_reward` (worst-case), per-flow OK rates, and the non-GBR
  throughput sacrificed (degradation magnitude).
- **Baselines:** static/no-PCF vs heuristic ladder vs RL.

### Reward-design tension (decide with the team)
Because the reward is min-min and non-GBR has a throughput **target**
(`SimConfig.nongbr_target_mbps`), the agent must *balance* protecting GBR against
keeping non-GBR high — a coarse ladder can't. If you set the non-GBR target to a
trivial floor, the agent will just throttle hard (≈ the heuristic) and RL shows
little value. Keep the target meaningful so the trade-off is real.

## Observation modes (the leakage question)
- `full` — agent sees per-flow throughput/loss/delay + congestion + current MBR.
  Rich, but a real PCF can't see most of this → **headline result + caveat**.
- `realistic` — agent sees only NWDAF congestion + its own action history (what a
  live PCF actually gets). Per-flow metrics stay **reward-only**. → **honest ablation.**
The delta between the two quantifies the value of richer NWDAF analytics.

## When the cluster is back — the gate before trusting any result
1. Run the **controllability sweep** (fix load, step non-GBR MBR, measure GBR SLA).
2. If GBR SLA improves as non-GBR MBR drops → the lever is real. **Calibrate**
   `SimConfig` (capacity, enforcement, base delays) from the sweep + per-QFI data.
3. If it's flat → fix GBR enforcement in the UPF scheduler first; the action has no
   effect otherwise and neither heuristic nor RL can win.

## Frozen downlink pipeline and the PCF interface (2026-09-30)

The scheduling-stage study ends in one frozen design on UPF2's N3 link (evidence: `results/EXPLAINED.md` §14,
`results/STATUS.md`, decisions in `DECISIONS.md`):

| stage | frozen choice |
|---|---|
| queues | one FIFO per flow; each class's buffer (voice 128, gaming 128, best-effort 1500 packets) split across its flows |
| scheduler | strict priority voice > gaming > best-effort; round robin across a class's flows |
| best-effort floor | none (a fixed floor costs guaranteed traffic under bursty gaming) |
| admission | per UE an RFC 2698 trTCM (CIR, CBS, PIR, PBS), colour-blind; excess packets are only marked/counted and stay in the flow's own queue; **unpoliced until the PCF sets rates** |

**Apply / restore**

```bash
python3 scripts/rl/set_final_pipeline.py apply 60        # app-layer link capacity in Mbps -> frozen tree on n3
python3 scripts/rl/set_final_pipeline.py show            # per-UE counters (offered / green / excess / red) + police actions
python3 scripts/rl/restore_tc.py check                   # clean | tree
python3 scripts/rl/restore_tc.py clean                   # remove everything on n3 (known state)
python3 scripts/rl/restore_tc.py frozen                  # re-apply the frozen tree from results/testbed_state/frozen_pipeline.json
```

**The PCF's knob** — per UE, in place, no tree rebuild (named `tc` police actions referenced by the UE's filters):

```python
from set_final_pipeline import FrozenPipeline
fp = FrozenPipeline.attach()                 # finds the UPF and UE pods; or FrozenPipeline.attach(ips={"voice": [...], "gaming": [...], "be": [...]})
fp.apply(link_mbps=60.0)
fp.set_rates("10.42.0.37", cir=2.0, cbs=12500, pir=6.0, pbs=37500)   # CIR/PIR in Mbps (512-byte payload rate), CBS/PBS in bytes
fp.counters()["10.42.0.37"]                 # {'offered_pkts', 'red_pkts', 'excess_pkts', 'green_pkts', ...} cumulative
fp.clear_rates("10.42.0.37")                # unpoliced again
```

3GPP mapping: **CIR ↔ GFBR**, **PIR ↔ MFBR/MBR** of the UE's QoS flow; CBS/PBS are the burst allowances. Rates are
payload rates; the policers are scaled by the measured 598/512 N3 frame factor. PIR must be ≥ CIR (RFC 2698).
Red = above PIR (dropped); excess = above CIR, within PIR (passed, counted); green = within CIR.

**Measuring a run** (raw per-second, per-flow data): `python3 scripts/rl/pl_testbed_live.py final --reps 5` runs the
frozen design on the four standard scenarios and writes `results/raw/testbed_live/<run>/persecond_flows.csv`
(packets sent / received / lost by sequence number, one-way delay percentiles, red/excess, SLA ok, reordering).
Hardware runs only start on an idle node (load ≤ 0.35 × cores, disk ≥ 22 GB, no disk-pressure taint).
