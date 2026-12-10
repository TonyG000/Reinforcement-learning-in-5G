> **STALE-LABEL NOTE (2026-09-30).** Results in this report that use **equal weights** across classes ("rr3", "wfq1-1-1",
> "WRR 1:1:1") are **round robin, not weighted fair queueing** — with equal weights WFQ reduces to round robin, so they
> must not be cited as WFQ results. Weighted results with real weights (class guaranteed rate ÷ capacity, demand-based,
> and a best-effort weight sweep) are in `results/EXPLAINED.md` §5–6 (`results/csv/gaps_designs.csv`). The "yellow tier"
> / "low-priority overflow" named here is a **two-colour token bucket whose excess is kept in a lowest-priority queue**;
> the three-colour (RFC 2698, CIR/PIR) results are in `results/EXPLAINED.md` §11. Content below is unchanged.

# Admission stage: which token-bucket policy for which traffic

*Second edition, 22 Sep 2026. Backed by: a 96,678-run simulator grid on synthetic sources, a 56,592-run grid on real 5G best-effort traces and a 28,296-run grid on real cloud-gaming traces (two SLA objectives, 8 seeds per cell); 17 hand-derived tests; a PPO agent trained on the action space and evaluated on 108 held-out cells against a network-calculus point and an EyeQ-style feedback limiter; and five hardware campaigns on the testbed (policing on two stages, shaping, a closed loop, and a packets-vs-bytes flood). Code in `scripts/rl/`: `admission.py`, `admission_grid.py`, `admission_env.py`, `train_admission_agent.py`, `eval_admission_agent.py`, `admission_testbed.py`, `test_admission_police.py`, `test_pps_ceiling.py`, `testbed_controller.py`, `make_admission_report.py`; tests `test_admission.py`. Data in `sla_compare_rr3/admission_*`, `pps_ceiling`, `closed_loop`; traces in `traces/`. Figures 10–19 in `figures/rr3/`.*

## 0. The answers, in one paragraph each

**Which policy for which traffic.** The best-effort admission the agent should pick depends on two observable things: whether the guaranteed class is under pressure (gaming's round-robin share at or below its demand) and whether best-effort is bursty. Gaming not under pressure: no admission; the scheduler alone protects the SLA and any bucket only costs best-effort. Gaming pressured, constant best-effort: one number, the rate, at the residual capacity (0.9 × on hardware); depth, colours and shaping are irrelevant. Gaming pressured, bursty best-effort: **shape** the excess with a **shallow** bucket; on hardware that is the best point measured (best-effort 33% at 1.5% gaming loss, against 21% / 1.7% for policing and 32% / 9.6% for no admission). Gaming itself bursty: half the residual. Gaming bursty at a gaming-heavy mix: unfixable by best-effort admission, hand off to the queue and scheduler stages. Colours are not worth an action against gaming that bursts on the second scale, **but with real cloud-gaming traces, whose bursts are frame-level (10 ms), the yellow tier gated on the protected class's queue becomes the winning mechanism** in 20 of 27 cells, and a single fixed policy with that gate matches the per-cell oracle. The same best-effort rules come out of the real-trace grid.

**Is adaptation worth learning.** Adapting the policy to the traffic is worth 17–25 points of best-effort goodput over the best fixed policy at equal SLA, and the network-calculus point is dominated on both axes. A PPO agent trained on the two-knob action space (rate, police/shape, plus depth) reaches the oracle's SLA on 93–98% of held-out cells and recovers 56% (synthetic) / 71% (real traces) of that gap, generalising to source families it never saw. **But a hand-set feedback rate limiter with shaping does as well or better** (46% vs 43% best-effort on synthetic cells, 50% vs 51% on traces, at the same SLA). The value at this stage is in the mechanism, shaping plus feedback from the protected class, not in learning.

**Packets, not bytes.** The user plane's real ceiling is a packet rate (~50 k packets/s for the UPF loop and the emulated gNB), and 3GPP's MBR is a bit rate. On the hardware a 60 Mbps best-effort flood of 128-byte packets takes gaming to zero throughput with multi-second RTTs in 6 of 7 reps; a bytes bucket at the flood's own rate changes nothing (0 of 4 reps recover); a packet-rate bucket restores full gaming throughput in 5 of 6. Admission must budget packets as well as bytes.

## 1. What was built

**Pipeline (fluid, 10 ms steps):** per flow, source → token bucket(s) → the validated three-queue round-robin (`rr3`, weights 1:1:1, buffers 128/128/1500 packets) → link. The bucket mirrors the UPF's `lib/pfcp/token_bucket.c`; only best-effort flows are policed (voice and gaming buckets never bind at the rates studied). A stateful version (`admission_env.Pipeline`) keeps buckets, shaper and queue alive across decisions so a controller can act every 5 s, the PCF's cadence; it reproduces the batch pipeline to 1e-6.

**Sources:** constant; on/off (duty 0.5, period 2 s); Pareto-ON (α 1.5, self-similar); and **real traces**: 83 per-second downlink sessions from a production 5G network (UCC 5G dataset, Raca et al. 2020: Netflix, Amazon Prime, file download, static and driving), each flow replaying one session from a random offset, scaled to the cell's mean under a 100 Mbps per-UE cap. Netflix sessions are active 24% of seconds with 100 Mbps buffer-fill bursts (CoV 1.45), Amazon 61%, downloads 88%.

**Admission configurations (131 per cell):** rate 0.5–1.25 × residual; depth 0.01–1.2 s; 2-colour or a yellow tier gated on best-effort's own queue, gaming's queue (< 50%) or gaming's queue (< 10%); police or shape (1 s FIFO); plus no admission, the calculus point (rate = residual, depth = the flow's queue buffer) and its safe variant (rate capped at the scheduler's guaranteed share).

**Traffic cells:** mixes 1:4:1 / 1:2:2 / 1:1:4 × ρ 1.0 / 1.2 / 1.4 × best-effort source × gaming constant or on/off: 54 synthetic cells, 54 trace cells. 8 seeds per bursty cell, 65 s each.

**Objective, fixed before any run** (plan §3 scoring): GBR score = mean over seconds of min(voice, gaming) of min(delay, loss, throughput margins), RTT basis; best-effort cost = goodput ÷ offered. Rule: within 0.02 of the cell's best GBR score, highest best-effort; ties to the simplest configuration. Robustness: the synthetic grid repeated at a 1% loss tolerance.

## 2. The grids

| Policy (mean over cells) | Synthetic: GBR / worst seed / BE% | Real traces: GBR / worst seed / BE% |
|---|---|---|
| No admission (today) | 0.68 / 0.58 / 68 | 0.79 / 0.64 / 57 |
| Network calculus (Silo point) | 0.89 / 0.79 / 43 | 0.92 / 0.81 / 34 |
| Calculus, rate capped at guaranteed share | 0.92 / 0.83 / 26 | 0.93 / 0.84 / 24 |
| Best single fixed configuration | 0.96 / 0.83 / 28 | 0.95 / 0.83 / 26 |
| **Oracle, best per cell** | **0.97 / 0.85 / 51** | **0.97 / 0.85 / 43** |

Best fixed matches the oracle's SLA within 0.005 (synthetic) / 0.015 (traces) but forfeits 22 / 17 points of best-effort goodput (max 47 / 44). Calculus is 0.075 / 0.049 below in GBR and 8 / 10 points below in best-effort. Strict objective (1% loss tolerance): the only rule that moves is the rate for constant best-effort, 1.25 × → 1.0 × residual; the unfixable set grows from 8 to 13 cells.

**Knob sensitivity** (GBR range when one knob is varied from the oracle, mean / max): gate 0.34 / 1.00, rate 0.15 / 0.83, depth 0.03 / 0.39, excess 0.03 / 0.58 (synthetic); on traces gate 0.22, rate 0.10, depth 0.02, excess 0.004. The gate is the most dangerous knob, the rate the most useful.

## 3. The rules, by regime

Read from the oracle's near-optimal *set* per cell; a knob is "free" when every value of it stays near-optimal.

- **R1. Gaming not under pressure: no admission.** All 1:1:4 cells; 1:2:2 at ρ ≤ 1.2 with constant sources. 114 of 131 configurations tie. On traces: Netflix and downloads at 1:1:4 need nothing either.
- **R2. Gaming pressured, constant best-effort: rate = residual; everything else free.** 1.0 × under the strict objective, 1.25 × under the 10% loss tolerance, ≈ 0.9 × on hardware (the testbed's residual is 3–5% below the model's). The calculus point is near-optimal here and only here.
- **R3. Gaming pressured, bursty best-effort: shape the excess; keep the bucket shallow.** Shaping is required in 28 of 54 synthetic cells and 30 of 54 trace cells (Netflix 10 of 18, Amazon 15 of 18, downloads 5 of 18). It recovers 20–35 points of best-effort goodput over policing at the same rate by using the OFF periods, and beats even no admission by 5–9 points by removing the queue's tail drops; its price is ~0.6 s of best-effort delay (bounded by the 1 s FIFO). The simulator finds depth free once excess is shaped; **the hardware corrects this**: HTB grants each new burst its full burst credit, so a 1.2 s bucket bursts into the N3 queue even when shaping (gaming loss 7.6% vs 1.5% at 0.05 s, §5). The rule for hardware is shape at ≤ 0.05 s.
- **R4. Gaming itself bursty (balanced mix): rate 0.5 × residual.** The average residual overstates what best-effort may take when the protected class fluctuates; half of it is the burst headroom.
- **R5. Gaming bursty at the gaming-heavy mix: unfixable.** 8 of 54 synthetic and 9 of 54 trace cells (best GBR 0.69–0.90, worst seed 0). Gaming's own bursts collide in its 128-packet class buffer; the fix is a deeper gaming buffer or a higher gaming weight, not a tighter best-effort bucket. An agent confined to best-effort admission should recognise the regime and stop tightening; in the evaluation, the feedback controller and the agent both keep GBR higher there (0.95–0.96) than the static oracle (0.92) by throttling harder.
- **R6. Capacity below the guaranteed demand (1:4:1, ρ 1.4):** best-effort shut, SLA still missed by the shortfall.
- **Colours, two answers.** The yellow tier gated on best-effort's own queue is near-optimal in 0 of 27 pressured synthetic cells and 0 of 27 pressured trace cells: it opens exactly when gaming is in trouble. A gate on the *protected* class's queue helps occasionally against on/off gaming (14 of 27) and reacts too late for its 1 s bursts. **With real cloud-gaming traces (§8) the verdict flips:** their bursts are frame-level (10 ms, CoV 0.55–0.66) and a gate on gaming's queue that admits best-effort excess between frames and shuts during them is the oracle's choice in 20 of 27 cells (16 of 18 where gaming is pressured), with a gate sensitivity of 0.30 GBR / 39 points best-effort. The gate is a per-packet feedback controller; it wins when the protected class's burst timescale is close to the queue's drain time. It is a simulator result: no kernel or UPF mechanism couples the best-effort bucket to the gaming queue today (the UPF patch, §9, adds the gate input; the tc stage cannot).

## 4. The agent (trained in the simulator, evaluated on held-out cells)

**Setup.** Action: rate fraction ∈ [0.25, 1.5], police/shape, depth ∈ [0.01, 1.2] s (gate fixed at 2-colour). Observation (15): gaming delivered/demanded, loss, RTT/PDB, burstiness; best-effort offered/residual, delivered/offered, burstiness, admission-drop and queue-drop shares; class backlogs; gaming demand vs guarantee; the current action. Reward per 5 s decision: J = GBR score + 0.25 × best-effort fraction. PPO (SB3), 16 parallel environments, 400 k decisions in 15 min, 33,440 episodes; training cells drawn from a continuous distribution (1 voice, 1–4 gaming, 1–4 best-effort UEs; ρ 0.9–1.5; on/off duty and period, Pareto α randomised) over constant, on/off, Netflix-trace and download-trace best-effort. **Pareto-ON and Amazon-trace best-effort were never seen.** Evaluation: every grid cell, 4 seeds, the same decision loop for every policy, first window unscored.

| Policy | Synthetic 54 cells: GBR / BE% | Real traces 54: GBR / BE% | Held out: Pareto-ON 18 | Held out: Amazon 18 |
|---|---|---|---|---|
| No admission | 0.66 / 69 | 0.78 / 66 | 0.69 / 65 | 0.75 / 61 |
| Calculus (Silo point) | 0.91 / 43 | 0.94 / 43 | 0.93 / 37 | 0.95 / 39 |
| Best fixed | 0.98 / 29 | 0.97 / 36 | 0.98 / 30 | 0.98 / 32 |
| Feedback limiter, policing | 0.99 / 36 | 0.99 / 39 | 0.99 / 31 | 0.99 / 34 |
| **Feedback limiter + shaping** | **0.99 / 46** | **0.99 / 50** | **0.99 / 45** | **0.99 / 48** |
| **PPO agent** | **0.99 / 43** | **0.99 / 51** | **0.99 / 41** | **0.99 / 46** |
| Oracle (static, per cell) | 0.98 / 52 | 0.99 / 55 | 0.99 / 50 | 0.99 / 52 |

- The agent keeps GBR within 0.02 of the oracle in 98% (synthetic) / 93% (traces) of cells and recovers 56% / 71% of the best-effort gap between the best fixed policy and the oracle; on the two never-seen families it recovers 11–14 points over best fixed. The action space has learnable structure and the agent learns it.
- **The feedback limiter with shaping is as good or better.** It is EyeQ / ElasticSwitch-style: every 5 s, cut the best-effort rate by 30% if gaming shows loss above 0.5% or a queue above 20% of its buffer, else raise it by 5% of the residual; shaped excess; hand-set once, never tuned. Where the agent loses to it (up to 18 points, e.g. balanced on/off at ρ 1.0) the agent is over-conservative on the rate; where it wins (up to 13 points, balanced trace cells at ρ 1.2) it is more aggressive. Net: learning buys little over a well-designed feedback rule at this stage. The contribution is the mechanism.

## 5. Hardware: policing and shaping on the real UPF

Two admission stages need no UPF rebuild: (a) `tc ... action police` on the N3 root, matched on the best-effort UE's inner IP; (b) an HTB / police tree on the UPF's `ogstun` device, which is the egress through which every downlink packet reaches the UPF process, so it runs before the QER and the N3 queue and can **shape** (HTB class with a FIFO) as well as police, with a packet-rate policer available too (`admission_testbed.py`). Balanced mix at ρ 1.4, 3 reps × 40 s, rate 0.95 × residual, on/off best-effort as an in-phase client-initiated Python UDP stream (the UEs sit behind the UPF's NAT). The harness's RTT probe was rewritten as fixed-rate and sequence-matched (the old stop-and-wait probe stalled 0.5 s per lost probe and under-sampled congested seconds).

| Case | Gaming Mbps per UE, meas / model | Gaming loss %, meas / model | Best-effort %, meas / model |
|---|---|---|---|
| constant, none | 9.77 / 10.15 | 18.6 / 15.4 | 50 / 51 |
| constant, police 1.2 s (N3) | 11.63 / 12.00 | 3.1 / 0.0 | 39 / 39 |
| on/off, none | 10.85 / 10.93 | 9.6 / 8.9 | 32 / 33 |
| on/off, police 0.05 s (N3) | 11.86 / 11.97 | 1.2 / 0.2 | 20 / 21 |
| on/off, police 1.2 s (N3) | 11.00 / 11.08 | 8.3 / 7.6 | 28 / 29 |
| on/off, police 0.05 s (ogstun) | 11.79 / 11.97 | 1.7 / 0.2 | 21 / 21 |
| **on/off, shape 0.05 s (ogstun)** | **11.82 / 12.00** | **1.5 / 0.0** | **33 / 39** |
| on/off, shape 1.2 s (ogstun) | 11.09 / 12.00 | 7.6 / 0.0 | 37 / 39 |

- Throughput within 0.35 Mbps and best-effort within 1 point in the policed cases; the depth effect under policing (deep bucket: gaming loss 8.3% vs model 7.6; shallow: 1.2 vs 0.2) is reproduced on both stages.
- **Shaping is confirmed on hardware:** at the same rate and depth, shaping lifts best-effort from 21% to 33% with gaming protected (1.5% loss). The model over-predicts the gain (39%) and, at a deep bucket, misses the burst HTB lets through (§3 R3): sampled at 100 ms, the HTB class emitted 28–43 Mbps for ~0.4 s at every burst start at 1.2 s depth and nothing of the kind at 0.05 s. The fluid shaper drains its FIFO at exactly the rate and never idles, so its bucket never refills; HTB's does. Rule for hardware: shape shallow.
- RTT under on/off traffic now 10–12 ms measured vs 15–17 ms model (was 4–5 ms with the old probe); the remaining gap is the survivorship of any probe (dropped probes are the ones that would have waited longest).

## 6. Hardware: closed-loop control

`testbed_controller.py` closes the loop on the real UPF: every 5 s it reads the N3 per-flow counters (gaming delivered, dropped, class backlog) and the `ogstun` stage counters (best-effort offered, admitted, dropped), builds the simulator's observation from them (burstiness from 1 s bins rather than 100 ms), asks a policy, and re-programs the `ogstun` stage live (`tc class change` keeps queued packets). Policies: no admission, best fixed (0.5 × residual, shape), feedback + shape, the PPO agent (shaping clipped to a 0.05 s bucket per §5). Cells: balanced ρ 1.4 with on/off best-effort, and with two real Netflix sessions replayed by the generator at a 20 Mbps mean.

| Best-effort | Policy | Gaming Mbps per UE | Gaming loss % | Gaming RTT ms | Best-effort delivered % |
|---|---|---|---|---|---|
| on/off, in phase | no admission | 10.80 | 10.0 | 13.0 | 32 |
| | best fixed (0.5 × residual, shape) | 11.92 | 0.7 | 2.3 | 19 |
| | **feedback + shape** | 11.88 | 1.0 | 5.3 | **27** |
| | PPO agent | 11.83 | 1.4 | 3.2 | 11 |
| two Netflix sessions | no admission | 11.05 | 7.9 | 9.4 | 23 |
| | best fixed | 11.94 | 0.5 | 2.2 | 9 |
| | feedback + shape | 11.94 | 0.5 | 2.5 | 11 |
| | **PPO agent** | 11.73 | 2.3 | 3.9 | **17** |

Two reps each, near-identical. Every controller restores gaming's throughput (11.8–11.9 of 12 Mbps) and cuts its loss from 8–10% to 0.5–2.3%. On on/off traffic the feedback rule keeps 27% of best-effort, ramping its rate from 5.8 to 7.9 Mbps as gaming stays clean, while the agent over-tightens (policing at 2–4 Mbps, 11%). On the Netflix sessions the agent keeps 17% at 2.3% gaming loss where the feedback rule holds 11% at 0.5%. Each wins one cell, as in the simulator evaluation (§4).

**A sim-to-real observation worth reporting.** The agent's over-tightening on on/off traffic has a specific cause: on the hardware, fully protected gaming still shows 1–2% residual loss (the testbed's systematic excess over the model, seen in every validation), and the simulator never produced loss for protected gaming, so the agent reads that floor as pressure and keeps cutting. The feedback rule's 0.5% threshold sits below the floor too, but its additive increase recovers whenever a window happens to be clean. The fix is either a loss floor in the simulator (domain randomisation over the residual loss, which the sim-to-real plan already lists) or an observation that subtracts the floor. This is exactly the kind of gap the held-out simulator evaluation cannot show and the hardware loop does.

## 7. Hardware: packets, not bytes

`test_pps_ceiling.py`: N3 shaper opened to 2000 Mbit, 1 voice + 2 gaming (512 B) + 4 best-effort UEs at the same best-effort bit rate (4 × 15 Mbps) and three packet sizes, then a bytes bucket at that rate, then a packet bucket (4 × 6 k packets/s). A flood leaves the emulated gNB draining for tens of seconds and wedges iperf3 servers, so reps are counted only when the offered packets reached the UPF (16 valid reps across five runs; the gNB is settle-checked before each rep in the later runs).

| Case | Best-effort packets/s | Gaming throughput per UE | Gaming RTT | Valid reps |
|---|---|---|---|---|
| 1400 B | 5 k | 12.0 Mbps | 2 ms | 4 |
| 512 B | 15 k | 12.0 | 3 ms | 4 |
| **128 B, no admission** | **59 k** | **0.0 in 6 of 7 (12.0 once)** | **3.6–13 s** | 7 |
| 128 B + bytes bucket at the offered rate | 59 k offered, 51 k admitted | **0.0 in 4 of 4** | 2.2–9.2 s | 4 |
| **128 B + packet bucket** | 59 k offered, 24 k admitted | **12.0 in 5 of 6** | 4–850 ms (5.8 s in the one failure) | 6 |

At 59 k packets/s the UPF loop still forwarded (48 k/s, zero TUN drops, 7 cores) and the emulated gNB was what collapsed (multi-second queues); at 117 k/s in the iperf variant the UPF's TUN dropped 250 k packets as well. Either way the bottleneck is per packet, the bytes bucket is blind to it, and a packet-unit bucket in the admission stage is the fix. The 3GPP QoS model has no such parameter; MBR/GBR are bit rates.

## 8. Real traces: do the rules change?

No. On the 54 trace cells the oracle reaches GBR 0.97 / best-effort 43% against 0.95 / 26% for the best fixed policy and 0.92 / 34% for calculus; shaping is required wherever best-effort is bursty (Amazon 15 of 18 cells, Netflix 10 of 18, downloads 5 of 18, the last being near-constant); the self-gated yellow tier is never near-optimal under pressure; the same 9 gaming-heavy-plus-bursty-gaming cells are unfixable. One difference: with real traces the calculus point is closer to the oracle (−0.05 GBR, −10 points) than with synthetic sources, because trace bursts are shorter than the 1 s on/off bursts and its deep bucket hurts less.

**Real gaming traces change the gaming side.** Two cloud-gaming sessions from the Zenodo packet traces of Di Domenico et al. (PSNow, 830 s, 7.9 Mbps mean; Stadia, 787 s, 41.6 Mbps mean, 10 ms peaks of 212 Mbps; the GeForce Now sample is 11 s and was dropped) were reduced to 10 ms downlink rate series and replayed for gaming at a 12 Mbps mean under a 60 Mbps cap (CoV 0.55–0.66, active 84–91%). On the 27-cell grid (three mixes × three loads × constant / on-off / Netflix best-effort): the oracle reaches GBR 0.93 / best-effort 48%, no admission 0.70 / 65%, calculus 0.87 / 34%. Three things differ from on/off gaming. (1) Gaming's own frame bursts put it under pressure at the balanced mix at every load (GBR 0.98, not 1.00) and make the gaming-heavy mix unfixable at every load (best 0.65–0.89). (2) The protected-class gate is required almost everywhere gaming is pressured (above). (3) Because the gate is itself adaptive, a single fixed configuration (0.5 × residual, protected gate at 10%, shaping) matches the oracle to 0.001 GBR and 0.7 points of best-effort across all 27 cells: **against frame-level gaming, per-packet feedback removes the need to adapt the configuration at all.**

## 9. The UPF patch (written, build-blocked)

`open5gs-pcf-adm/` carries a runtime admission-control patch for the UPF process itself (`src/upf/adm_ctl.{c,h}`, hooks in `gtp-path.c`, `init.c`, `lib/pfcp/context.{c,h}`, `meson.build`): a per-UE control file (`adm.conf`) sets mode (QER as provisioned / police / shape), rate and depth on the DL MBR bucket, a shaper FIFO drained by a 2 ms timer through the normal send path, a packet-unit bucket, and the yellow-tier gate, whose `congestion` input was hard-wired to `false` in the shipped UPF (the three-colour path was always open). `scripts/rl/build_deploy_v17.sh` builds, imports and rolls it with a rollback. **It is not built:** the image build needs ~36 GB free on the node and there are 23 GB above the kubelet's eviction line; every regenerable cache on the node has been cleared, the remaining space is other people's data and root-owned system caches (commands listed in the session log). The `ogstun` kernel-path stage provides the same functions on the real UPF today, which is what §§5–7 use; the patch matters for a deployment where the PCF must drive the UPF's own QER.

## 10. Limits, stated plainly

- The gaming class is synthetic on the testbed (iperf3 at 512 B) and in the agent's training; the real cloud-gaming traces (two sessions) were run through the grid (§8) but not through the agent or the hardware. The gate result rests on two sessions from two services; more traces would firm it up.
- The emulated gNB (UERANSIM) is the packet-rate bottleneck at ~30–50 k packets/s; a real gNB would move the numbers of §7, not the conclusion.
- The fluid shaper over-predicts shaping's gain by 6 points and misses HTB's burst credit at deep buckets (§5). The model's other predictions are within 0.35 Mbps and 1–2 points.
- The feedback controller's parameters were set once by hand; a tuned one would look even better against the agent. The agent was trained once (400 k decisions) with one reward weighting; a differently shaped reward could close the gap. Neither changes the conclusion that the mechanism carries the value.
- Two PCs, one link, up to 30 emulated UEs.

## 11. What is new here, for the paper

1. Admission on the N3 link reduces to two decisions, the rate and whether to shape, conditioned on two observables; depth is not worth an action, and the yellow tier is worth one only as a per-packet gate on the protected class's queue, which matters exactly when the protected class bursts on the queue's timescale (real cloud-gaming traces) and not otherwise (grids on synthetic sources, real 5G best-effort traces and real gaming traces, two SLA objectives, hardware).
2. Shaping, not policing, is what makes best-effort admission work under bursty traffic, and it must be shallow on real hardware (a measured correction to the fluid model).
3. A learned agent recovers most of the adaptation value and generalises to unseen traffic families, but a two-line feedback rule with shaping matches it; the honest claim is about the mechanism.
4. The user plane's ceiling is packets per second, bit-rate admission cannot see it, and a packet-unit bucket is the missing 3GPP parameter (hardware).
5. A three-stage view (admission, queue, scheduler) with a measured hand-off: the regime where best-effort admission cannot meet the SLA is exactly where the other two stages must act.
