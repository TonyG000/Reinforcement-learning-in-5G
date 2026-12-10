# Codebase map (spec Section 0, item 1)

Repository: `/home/g6/Aly/open5gs-k8s-pcf`. All simulator and experiment code is in `scripts/rl/`. Terminology: "flow" = one traffic source; the current assumption is one flow per device (the older code says "UE"/"phone").

## Simulator core (shared by both stages)

| File | What it does | Stage |
|---|---|---|
| `scripts/rl/rr_queue.py` | `RrConfig` (link rate, class buffers: voice 128 / gaming 128 / best-effort 1500 packets of 576 B, 1.5 ms propagation floor), `weighted_waterfill` (fluid weighted max-min). | queueing / scheduling |
| `scripts/rl/admission.py` | The fluid pipeline at 10 ms steps: sources (`SourceSpec`, `Source`: constant, on/off, Pareto, real traces), `TokenBucket`, `Admission` (police / shape / gate), `FluidRR` (round robin queue), `Cell` (one scenario), `run_cell` (one run → per-second rows + summary), `ue_sources`, `gbr_mbr_buckets` (per-flow MBR policing of voice/gaming, as the UPF QER does), `apply_loss_floor`. | admission + scheduling |
| `scripts/rl/scheduler.py` | `SchedConfig` (outer rule, inner rule, weights, priority order, best-effort floor, queues per class), `allocate` (fifo / pq / wrr / wfq fluid allocation), `HierSched` (two-level scheduler with the `FluidRR` interface), `catalogue()` (27), `queue_catalogue()` (81), `hardware_catalogue()` (WFQ). | scheduling |
| `scripts/rl/traffic_model.py` | `TrafficModel` and the 10 named `MODELS` (flow count range, Dirichlet mix × concentration 10, load ρ range, source families, heavy hitter). | traffic |
| `scripts/rl/sla.py` | `DEFAULT_PROFILES` — SLA thresholds per class: voice PDB 100 ms, loss 2 %, GBR 0.064 Mbps; gaming PDB 50 ms, loss 10 %, GBR 10 Mbps. Continuous margins `m_delay`, `m_drop`, `m_thr` in [0, 1]. | metrics |
| `scripts/rl/admission_env.py` | `Pipeline` (live simulator kept across 5 s decisions; `set_admission`, `set_sched`, `advance`), `AdmissionEnv` (gym), `FixedPolicy`, `FeedbackPolicy` (EyeQ-style AIMD rate limiter = the admission side's "hand-written rule"), `AgentPolicy`, `run_policy`. | admission |
| `scripts/rl/simulator.py`, `env.py`, `htb_queue.py`, `validate_queue.py` | Older one-second simulator and HTB queue model (pre-2026-09 work); not used by the admission/scheduling grids. | legacy |

## Admission stage (Dev A)

| File | What it does |
|---|---|
| `admission_grid.py` | Oracle grid over token-bucket settings: 54 cells (3 mixes × 3 loads × 3 best-effort sources × 2 gaming sources) × 163 configs × 8 seeds; outputs `sla_compare_rr3/admission_grid*/grid_analysis.json`. |
| `train_admission_agent.py`, `eval_admission_agent.py` | PPO admission agent; evaluation on 108 cells (= 54 synthetic + 54 trace cells) × 4 seeds against no admission, calculus, best fixed, feedback, oracle. |
| `admission_testbed.py`, `test_admission_police.py`, `testbed_controller.py` | Hardware versions of the admission stage (tc police/shape on n3 and ogstun, in-UPF adm.conf), closed loop. |

## Scheduling stage (Dev B, this work)

| File | What it does |
|---|---|
| `scheduler_grid.py` | Oracle grid over pipelines (admission {none, "yellow"} × scheduler catalogue) on 10 traffic models × 12 draws × 2 seeds; `SCHED_CATALOGUE=queues` selects the 162-pipeline version. |
| `scheduler_env.py` | `SchedulerEnv` (gym: pick a pipeline every 5 s), `FeedbackPipeline` + `FEEDBACK_VARIANTS` (the scheduling side's "simple rule"), `run_controller`. |
| `train_scheduler_agent.py`, `eval_scheduler_agent.py`, `eval_feedback.py` | PPO pipeline chooser, its evaluation against fixed / lookup / best-fixed-per-episode / simple rule. |
| `testbed_eval.py` (`set_tc(queue="hier")`), `test_scheduler_hw.py`, `testbed_sched_controller.py` | Hardware versions (tc prio/drr/htb/qfq on n3), closed loop. |
| `make_scheduler_report.py` | Figures 23–28. |

## Items the spec refers to, and what they actually are in the code (spec Section 0, item 2)

| Spec term | What the code actually does |
|---|---|
| "Yellow tier" / "yellow bucket" | **Not a plain token bucket.** `AdmissionConfig(gate="lowprio")`: a token bucket at CIR (0.5 × residual in the scheduling grid, CBS 0.01 s); traffic *within* the bucket enters the best-effort queue; traffic *above* it is **not dropped** but sent to an extra, lowest-priority queue per flow (1 s buffer), served only when every other queue is empty. It is therefore the same mechanism as the admission agent's "low-priority overflow" toggle, and it is closer to a three-colour marker with PIR = ∞ than to a two-colour bucket. The spec's statement that it is a plain green-only token bucket does not match the code. New work reports it as "token bucket with low-priority overflow" and uses a plain two-colour bucket for "token bucket on". |
| "Low-priority overflow on/off" (admission action) | The `gate` dimension of `admission_env.action_to_admission` (none vs lowprio), as above. It differs from shaping: shaping holds excess in a per-flow FIFO and releases it at the token rate; overflow admits excess immediately into a lowest-priority queue. |
| "Hand-written rule" baseline | Admission side: `admission_env.FeedbackPolicy` (multiplicative decrease of the best-effort rate when gaming shows loss or backlog, additive increase otherwise). Scheduling side: `scheduler_env.FeedbackPipeline` (start with the fixed winner; switch for good to strict priority with a 10 % best-effort floor once best-effort's worst second falls below a threshold). |
| Reward formula (old scheduling agent) | `scheduler_env.reward`: worst-flow SLA margin + 0.25 × best-effort share − penalty when a second drops below 5 % best-effort. Not bounded to [0, 1]; this is why reported "scores" exceeded 1. Replaced by the gated reward of spec §6.3 in this round. |
| 189 admission scenarios | Not found in this code. The admission evaluation code uses 108 cells (54 synthetic + 54 trace). The 189 figure is from the admission-stage slides (Dev A); to be resolved by Dev A (Task A1). |
| SLA "rate / delay / loss" targets | `sla.DEFAULT_PROFILES` (see above). The old scoring used continuous margins; this round uses binary pass/fail per flow-second (spec G2). |
| Buffer policy of the old K-queue results | Split class buffer (each of K queues gets 1/K of the class buffer); `HierSched.__init__` (`self.buf[k] = self.cls_buf[c] / K`). |
| Dispatch policy of the old K-queue results | Round robin by flow index (flow i → queue i mod K); packets of one flow always go to the same queue. |
