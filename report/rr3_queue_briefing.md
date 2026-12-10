> **STALE-LABEL NOTE (2026-09-30).** Results in this report that use **equal weights** across classes ("rr3", "wfq1-1-1",
> "WRR 1:1:1") are **round robin, not weighted fair queueing** — with equal weights WFQ reduces to round robin, so they
> must not be cited as WFQ results. Weighted results with real weights (class guaranteed rate ÷ capacity, demand-based,
> and a best-effort weight sweep) are in `results/EXPLAINED.md` §5–6 (`results/csv/gaps_designs.csv`). The "yellow tier"
> / "low-priority overflow" named here is a **two-colour token bucket whose excess is kept in a lowest-priority queue**;
> the three-colour (RFC 2698, CIR/PIR) results are in `results/EXPLAINED.md` §11. Content below is unchanged.

# Three-queue round-robin scheduler on the N3 link — project briefing

*Self-contained context for discussing this work in a fresh chat. Written 16 Sep 2026. Status: implemented and tested in the simulator (43 tests); all five testbed campaign experiments and the live re-weighting test done and valid.*

---

## 1. Project context

- **Goal of the wider project:** an RL agent acting as the **PCF** (Policy Control Function) of a 5G core. It watches congestion and per-flow telemetry, then throttles the **best-effort** traffic's rate ceiling (its MBR) so the **guaranteed** flows (voice and gaming) keep their SLA.
- **Traffic classes** (baseline mix: 1 voice UE, 2 gaming UEs, 2 best-effort UEs):

  | Class | 5QI | Guaranteed rate (GBR) | Sends per UE | Delay budget (PDB) |
  |---|---|---|---|---|
  | Voice | 1 | 64 kbps | 0.12 Mbps | 100 ms |
  | Gaming | 3 | 10 Mbps | 12 Mbps | 50 ms |
  | Best-effort | 9 | none | 20 Mbps | none |

- **Two environments:**
  - **Testbed**: a real Open5GS 5G core on a single-node Kubernetes cluster (PC1), emulated phones and radio (UERANSIM, 30 UE tunnels), iperf3 traffic servers on PC2. Real packets.
  - **Simulator**: a Python model of the same network, one step per second, used to **train** the agent (a training run of ~200,000 decisions takes ~11.6 days on the testbed at one PCF decision per 5 s, versus ~2.6 minutes in the simulator).
- **The bottleneck** is the UPF's **N3** interface (UPF → gNB, downlink), rate-limited with Linux traffic control (`tc`). The queue on that link decides who gets delayed or dropped when the link is oversubscribed.
- **Traffic intensity ρ** = total offered load ÷ link capacity. ρ > 1 means oversubscribed.

## 2. The problem this work solves

**Before (design `strict2`, still available):** two queues under strict priority.
- Voice and gaming shared one queue (guaranteed 4 Mbit, 128-packet buffer, priority 1).
- Best-effort had its own queue (guaranteed 1 Mbit, 1500-packet buffer, **priority 0 = borrows spare capacity first**, deliberately, so an unthrottled best-effort flood crushes gaming and the RL throttle has something to fix).
- Consequences: voice inherited gaming's delay; gaming was starved under any best-effort flood; the queue offered no fairness or tunable lever.

**Also:** the simulator originally had **no queue at all** (delay was a formula of utilisation, the same for every class). The plan (item B12, prerequisite for "Phase 2 — scheduling control") required a validated queue model so an agent could learn to set per-class queue weights.

**Requested change (this work):**
1. A **separate queue for voice and for gaming** → three queues (voice, gaming, best-effort), in **both** simulator and testbed.
2. **Round robin across flow types**: the link is served to the three classes in turns, a share per class set by a **weight** (the future Phase-2 RL action).
3. **Round robin within a buffer**: inside each class, each flow gets its own line and the lines are served in turns, so a heavy flow cannot crowd out a light one.

**Round robin vs fair sharing:** round robin is the *mechanism* (serve each queue in turn, a quantum of bytes at a time); **max-min fair sharing** is the *result* it produces in steady state — a queue needing less than its share gets exactly what it needs and the leftover is re-shared among the rest. With weights, shares are proportional to the weights.

## 3. The new queue design (`rr3`)

### On the testbed (Linux tc on the UPF's `n3`)

```
htb 1: root, class 1:1 rate = ceil = link            # shapes the whole link
  drr 2:                                              # round robin ACROSS classes
    class 2:1 voice    quantum = 1514 bytes × weight
    class 2:2 gaming   quantum = 1514 bytes × weight
    class 2:3 be       quantum = 1514 bytes × weight
      drr 21: / 22: / 23:                             # round robin WITHIN each class
        class 2X:k  one per UE (quantum 1514)  ->  pfifo limit = class limit / flows in class
        class 23:ff  "other" best-effort sub-queue for stray traffic (DRR drops unclassified packets)
classification: u32 match on the inner (UE) destination IP at GTP-U offset 60
```

- Defaults: equal weights; total buffers voice 128, gaming 128, best-effort 1500 packets, split evenly per flow.
- Variant **`rr3fifo`**: same three queues and round robin across them, but **one shared pfifo per class** — used as a control to isolate what per-flow round robin adds.
- **Live re-weighting** (`set_rr_weights`): `tc class change dev n3 parent 2: classid 2:N drr quantum Q` edits a class's quantum in place (no rebuild, queued packets kept); the function reads the quanta back and raises if not applied.
- Built by `testbed_eval.set_tc(queue="rr3")`, which **raises** if any tc command fails or a class is missing (a half-built DRR tree silently drops traffic).

### In the simulator (`rr_queue.py`, fluid model)

Per 10 ms sub-step, units Mbps / Mbit / ms:
```
want_q   = arrival_q + backlog_q / dt
share_c  = weighted_waterfill(link, sum of want in class c, class weights)    # across classes
share_q  = weighted_waterfill(share_c, want of class c's flows, equal)          # within class
backlog_q += (arrival_q - share_q) * dt ; tail-drop above the flow's buffer
delay_q  = 1.5 ms + 1000 * backlog_q / share_q   (averaged over delivered traffic)
```
- Arrivals are **post-MBR demand**; the queue works in wire bytes, so app-layer rates are divided by the GTP-U encapsulation factor 512/576.
- Selected with `SimConfig(bottleneck="rr3")`; the simulator default is unchanged (`"legacy"`), so earlier results and trained agents are unaffected. `Simulator.set_queue_weights()` re-weights mid-episode.

## 4. Implementation map

| File | Role |
|---|---|
| `scripts/rl/rr_queue.py` | New fluid three-queue round-robin model (`RrQueue`, `RrConfig`, `weighted_waterfill`, `set_weights`) |
| `scripts/rl/htb_queue.py` | The two-queue strict-priority model (`strict2`), unchanged |
| `scripts/rl/simulator.py` | `bottleneck` switch: `legacy` / `htb` / `rr3`; `set_queue_weights` |
| `scripts/rl/testbed_eval.py` | Testbed harness: `set_tc` (strict2 / rr3 / rr3fifo), `set_rr_weights`, per-class and per-flow tc counters, hidden-drop counter, per-UE rate lists (`--nbw 4M,20M`), `--queue`, `--rr-weights`, `--rr-limits` |
| `scripts/rl/test_rr_queue.py` | 27 analytic tests for the round-robin model |
| `scripts/rl/test_queue_model.py` | 10 tests for the strict-priority model (incl. legacy simulator bit-for-bit unchanged) |
| `scripts/rl/run_rr3_campaign.sh` | Testbed campaign E1–E5 (optionally a named subset) |
| `scripts/rl/test_rr3_live_weights.py` | Testbed test: re-weight while traffic flows |
| `scripts/rl/validate_queue.py` | Model vs testbed comparison (reads each run's queue design) |
| `scripts/rl/make_rr3_report.py`, `build_rr3_report_html.py` | Figures (light/dark) and the report page |
| `sla_compare_rr3/<experiment>/testbed_results.json` | Raw testbed results + per-run manifests |

## 5. Tests

### Simulator — 43 automated tests, all pass

**Round-robin model (27):**
- *Fair-sharing arithmetic (4):* equal split when all saturated; a light queue gets exactly its need and the rest is re-shared; weights give proportional shares; never exceeds the link and uses all of it under overload.
- *Round robin across classes (7):* no contention → no loss/delay; equal thirds when saturated; weights 1:2:1 → 10/20/10 Mbps; at the congested point voice fully served and gaming/best-effort split the rest (22.83 Mbps each); same load loses >80% of gaming under strict priority but 15.4% under round robin; saturated delay = buffer ÷ service (128 pkts at 22.83 Mbps = 25.8 ms); voice no longer inherits gaming's delay.
- *Round robin within a class (3):* flows of 5 and 40 Mbps on 30 → round robin 5 / 25, shared queue 3.3 / 26.7; only the heavy flow overflows or waits; n identical flows ≡ one aggregate flow.
- *Live weights and bursts (6):* re-weighting takes effect on the next step with no warm-up; re-weighting keeps queued traffic (conservation holds across the change); zero weight rejected on a live change; a 15 Mbps burst into 10 Mbps fills the buffer and drains at the hand-calculated rates; burst delay peaks at buffer ÷ service (59 ms); the simulator's live weight change works and is refused without round robin.
- *Physical sanity (5):* per-flow conservation; link never exceeded; look-ahead leaves state untouched; deterministic; zero weight rejected.
- *Simulator integration (2):* rr3 mode runs through the unchanged API and delivers all of gaming's demand; the default is still legacy.

**Strict-priority model (10)** and **SLA scoring (6)**: unchanged and passing.

### Testbed campaign — static policy throughout (best-effort never throttled), so the queue design is the only variable

All runs: `tc_verified = true`, **hidden socket drops = 0 in every repetition**, best-effort MBR provisioned at 25 Mbps for 20 Mbps offered. Delay is compared on the **round-trip (RTT)** basis because the queue is downlink-only (see §7).

**E1 — round robin across classes, ρ 1.0 / 1.2 / 1.4, 5 reps each** (gaming per UE; model in brackets)

| ρ | Gaming throughput | Gaming loss | Gaming delay (RTT) | Best-effort throughput |
|---|---|---|---|---|
| 1.0 | 12.00 Mbps [12.00] | 0.0% [0.0] | 2.1 ms [1.5] | 15.43 [16.44] |
| 1.2 | 11.40 [11.84] | 5.0% [1.3] | 23.1 ms [23.6] | 11.49 [11.84] |
| 1.4 | 9.77 [10.15] | 18.6% [15.4] | 26.9 ms [27.3] | 9.87 [10.15] |

**E5 — strict priority at the same load, re-measured under identical conditions (socket fix in place), 5 reps each** (gaming per UE; model in brackets)

| ρ | Gaming throughput | Gaming loss | Gaming delay (RTT) | Best-effort throughput |
|---|---|---|---|---|
| 1.0 | 7.40 Mbps [8.4] | 38.3% [29] | 35.4 ms [33] | 20.00 [20.0] |
| 1.2 | 2.86 [3.7] | 76.2% [69] | 88.7 ms [71] | 20.00 [20.0] |
| 1.4 | 1.74 [1.7] | 85.5% [85] | 146.7 ms [149] | 17.95 [18.5] |

Same numbers as the 15 Sep measurement before the socket fix (7.41 / 2.86 / 1.73), so the strict-priority baseline reproduces; gaming's 128-packet queue was always under the socket limit.

**E2 — weights steer the link** (ρ 1.4, gaming weight 2, 3 reps): gaming 12.00 Mbps, 0% loss [model 12.00, 0%]; best-effort 7.65 Mbps, 62% loss [8.30, 58.5%]; best-effort delay 380 ms [372].

**E3 vs E4 — round robin within a class** (30 Mbit link; best-effort flows sending 4 and 20 Mbps; 3 reps each)

| | Light flow (4 Mbps) | Heavy flow (20 Mbps) | Light-flow delay (RTT) |
|---|---|---|---|
| **rr3**, per-flow round robin | **4.00 Mbps, 0% loss in all 3 reps** [4.00, 0%] | 8.86 Mbps, 56% [9.27, 54%] | 2.3 ms [1.5] |
| **rr3fifo**, one shared queue | 2.13 / 0.48 / 3.57 Mbps, loss **47 / 88 / 11%** [2.21, 45%] | 10.83 / 12.48 / 9.39, 46 / 38 / 53% [11.06, 45%] | 446 ms [464] |

Gaming identical under both (6.39 Mbps, 46.7% loss; model 6.64, 44.7%; delay 40.5 ms vs 41.0) — as expected, since sharing across classes is the same.

**Live re-weighting test** (`test_rr3_live_weights.py`, 30 Mbit link, baseline mix, static policy): weights 1:1:1 → 1:3:1 changed with `tc class change` at t = 23 s of a 40 s run, traffic never stopped. **All 7 checks pass**, every phase within 4% of the model:

| | Gaming per UE | Best-effort per UE |
|---|---|---|
| Before (1:1:1) | 6.38 Mbps [model 6.64] | 6.38 [6.64] |
| After (1:3:1) | 9.58 [9.95] | 3.19 [3.32] |

Gaming rose on the very next second, no flow stalled (lowest gaming second around the change 6.38 Mbps), and the kernel read back the new quanta (voice 1514 / gaming 4542 / be 1514 bytes). This is the Phase-2 RL action working on the real queue.

**Model-vs-testbed summary over all experiments and classes** (RMS error): throughput 0.0 / 0.5 / 0.5 Mbps (voice / gaming / best-effort); loss 2.3 / 4.2 / 6.1 percentage points; delay 6.1 / 5.9 / 8.7 ms.

## 6. Problems found and fixed along the way

1. **UPF socket send-buffer bottleneck (the big one).** The UPF sends all GTP-U traffic through one UDP socket with a 208 KB send buffer (`net.core.wmem_default`). Packets waiting in *any* tc queue count against it, so once ~150 packets are queued in total, `sendto()` fails and the UPF drops the packet **before** tc classification. Per-flow isolation was impossible, and tc queue limits above that were fictional. Evidence: 104,538 packets never reached the queue vs 109,517 kernel `SndbufErrors` in the same 20 s window. **Fix:** `sudo sysctl -w net.core.wmem_max=16777216 net.core.wmem_default=8388608` on the host (verified host-global, not per network namespace), then restart the UPF (and SMF, NWDAF subscribers, clean gNB-then-UE bounce). After: 0 hidden drops; the light best-effort flow went from 41% loss to 0%. **Caveat:** reverts on reboot. Note the kernel also counts a *queue* drop as `SndbufErrors`, so hidden drops = `SndbufErrors − tc drops`; every run now records this and warns above 1%.
   - This also explains an earlier puzzle: under strict priority, best-effort's losses appeared "outside the queue" — they were at this socket, not the radio.
2. **Best-effort MBR with zero headroom.** Provisioning the ceiling exactly at the sending rate (20 for 20, as the plan literally says) made the UPF's rate limiter drop ~97% of best-effort before the queue, so there was no contention and gaming looked perfectly protected — an artifact. Fix: 25 Mbps ceiling for 20 Mbps offered.
3. **Harness read dead pods.** Pod lookup had no Running-phase filter; with months of crashed pods in the namespace it picked dead ones, so tc was never applied and counters read zero (`util = 0.00`, physically impossible) with no error. Fixed.
4. **Drop counts were double-counted** (every level of the tc tree counts a drop). Fixed to use the root qdisc only.
5. **Validation unit errors** (mine, not the model's): aggregate offered rates vs per-UE ceilings; missing GTP-U encapsulation; aggregate vs per-UE means. After fixing, strict-priority model RMSE for gaming throughput went 16.7 → 0.7 Mbps.
6. **Delay basis.** The harness reports one-way delay as RTT ÷ 2, but queueing happens only on the downlink, so a round trip crosses the queue once. Comparing against RTT took gaming delay error from 58 ms to ~10 ms.

## 7. Known gaps and open questions

- **Simulator training traffic ≠ testbed traffic.** Validation used the testbed's exact rates, but agent training uses a synthetic 80 s ramp (best-effort rising 6→36 Mbps, ±5% noise) or random fractions of peak, over old UE mixes; the testbed sends constant-rate UDP per UE. No testbed sweep point currently exists in simulator training. Planned fix: generate simulator schedules from the same sweep definitions, train over the plan's continuous ρ × GBR-share range with randomized noise and bursts, optionally replay measured UPF ingress rates.
- **Systematic 3–5% extra loss on the testbed** (emulated radio, overhead) not in the model; candidate single calibration parameter.
- **FIFO lock-out**: with one shared tail-drop queue, constant-rate flows get phase-locked and loss is a lottery (11–88% for the same flow); the fluid model predicts the average only. Per-flow round robin removes this.
- **Timing**: simulator steps 1 s; the real PCF acts on NWDAF notifications every ~5 s. NWDAF confidence often stays below the heuristic's threshold on the testbed.
- **Not yet tested on the testbed:** on/off bursty traffic (generator not built, sweeps E1/E2); two gaming flows at different rates; heuristic or RL policy in the loop with rr3; more than 5 UEs.
- **iperf3 reading quirk (fixed in the live test, campaign unaffected):** per-interval `bits_per_second` is already the *received* rate and `packets` counts what was *sent*, so a (1 − loss) factor must be applied only to the end-of-run sum (sender's rate), never per interval.
- **Operational:** the socket fix is not persistent across reboot. PC1's periodic disk drain (found 17 Sep) is the Monarch monitoring stack's Prometheus (`monarch/prometheus-nssdc-prometheus-0`): TSDB in an emptyDir, 5-day retention, no size cap → ~2.3 GB/h until the node hits DiskPressure (5% free = 20.5 GB, which also triggers image GC that could delete the only copies of the UPF/PCF images), gets evicted, and regrows. Fixed 17 Sep 13:12 UTC with `kubectl patch prometheus -n monarch nssdc-prometheus --type merge -p '{"spec":{"retentionSize":"2GB","retention":"6h"}}'` (free disk 23.5 → 28.7 GB). Also cleaned: 2,308 Failed pod objects left by DiskPressure rejections; the UPF's 1.3 GB file log (`logger.file` in `upf-configmap.yaml`, should be removed at the next UPF restart).

## 7b. Planned stress campaign across the whole testbed (not yet run)

Today's ρ sweep shrinks the tc rate on the UPF's N3 link, so only the UPF queue is stressed; the gNB, SMF, PCF and NWDAF see the same 64 Mbps at every point. Plan:
- **Prerequisite (B5):** measure the gNB ceiling — UDP downlink with tc removed, grow UEs until aggregate goodput plateaus, record gNB CPU and socket receive-buffer errors; keep the N3 rate below that ceiling so the UPF queue stays the bottleneck. Report it as a testbed characterisation figure.
- **Axis 1, load intensity by offered load at fixed capacity** (Sweep A2): ρ = 0.7 (do-no-harm control), 0.85, 1.0 (knee), 1.1, 1.2 (operating region), 1.4 (severe, GBR still feasible). Harsher belongs to Sweep D.
- **Axis 2, system scale:** ρ 1.2, class proportions fixed, 5 / 10 / 20 / 30 UEs — per-packet cost is what limits the UERANSIM gNB; also more PDR/QERs, more NWDAF flows, wider action space.
- **Axis 3, burstiness:** Sweeps E1/E2 on/off plus one Pareto-ON self-similar point. **Optional axis 4:** bounce a few UEs every 30 s at ρ 1.2 (control-plane churn).
- **Protocol:** static on strict2 (legacy) + static / heuristic ladder / RL on rr3; 5 × 60 s reps, first 10 s trimmed, mean and 95% CI; health gates: tc verified, util ≈ 1, zero hidden drops, BE delivers its offered rate below ρ 1.
- **Metrics:** per class throughput, GBR satisfaction ratio (fraction of 1 s windows ≥ GBR), PDB violation ratio, p95/p99 delay, loss; BE goodput + Jain's index; gNB/UPF CPU, hidden drops, PCF decision latency/count.
- **Budget:** ρ sweep 120 runs ≈ 3 h; UE scale 80 runs ≈ 2 h; burstiness + churn ≈ 1 h; gNB ceiling ≈ 20 min.
- **Before any run:** no disk-pressure taint; wmem sysctl re-applied + UPF restart; BE MBR above peak offered; clean gNB-then-UE bounce.
- **Code (added 17 Sep):** `scripts/rl/measure_gnb_ceiling.py` (B5: shaper opened to 2000 Mbit, 5/10/20/30 all-best-effort UEs at 22 Mbps each, records delivered goodput, UPF tc counters, gNB/UE/UPF cgroup CPU and UDP `RcvbufErrors`/`SndbufErrors`; writes `sla_compare_rr3/gnb_ceiling/gnb_ceiling.json`, figure 7 in the report); sweep **S** in `sweeps.py` (N = 5/10/20/30 UEs in the 1:2:2 proportion, capacity fixed at the anchor 53.4 Mbit, per-UE rates × 5/N so ρ stays 1.2; note gbr_share rises with N because the 10 Mbps GBR is per flow, so GBR flows are judged against min(tx, GBR)); `scripts/rl/run_scale_campaign.sh` (static arm, rr3 then strict2, 5 reps, `TC=` override to stay under the ceiling).
- **System ceiling, measured 17 Sep (`measure_gnb_ceiling.py`, 2 × 30 s per point):** delivered 110 / 212 / 223 / 220 Mbps for 5 / 10 / 20 / 30 UEs against 110 / 220 / 440 / 660 offered. The plateau is **the UPF's forwarding loop, ≈ 57 k packets/s (≈ 220 Mbps at 512-byte packets)**, not the gNB: at 20 UEs 2.14 M packets reached the UPF's N6 interface, 1.21 M left on N3 and 0.93 M were dropped at the UPF's TUN device (`ogstun` TX dropped; the UPF process cannot read faster); N3 shaper drops 0, gNB/UE socket errors ≈ 0, host NIC and PC2 drops 0. CPU at the plateau: UPF 6.2 cores, gNB 1.3, UE 1.6. The limit is per packet, so the 53.4 Mbit anchor (13 kpps) is under a quarter of it and the N3 queue remains the bottleneck for every sweep.
- **System-scale sweep S, measured 17 Sep (`run_scale_campaign.sh`, static policy, 5 reps × 60 s per point, all valid):** ρ 1.2 on 53.4 Mbit, 1:2:2 mix at 5 / 10 / 20 / 30 UEs, per-UE rates × 5/N. **rr3:** gaming 11.40 / 5.70 / 2.85 / 1.90 Mbps per UE = exactly 1/N of the same 57 Mbps total, loss 5.0% at every N, best-effort 11.49 / 5.74 / 2.87 / 1.91, Jain's index 1.00 across the class's UEs at every N; the model tracks within 4%. **strict2:** gaming 2.86 / 1.43 / 0.72 / 0.48 (24% of demand) at 76% loss, best-effort 100% of its demand. The queue's outcome is session-count invariant up to 12 flows per class. Note: at constant ρ and packet size this axis grows sessions (tunnels, PDR/QERs, sub-queues), not packets/s (13 k/s throughout); per-packet stress is the ceiling test.
- **Traffic servers on PC2** (`~/pc2_servers.sh`, iperf3 `-s`, TCP control ports): best-effort 6000–6029, gaming 27000–27029, voice 16385–16394 (widened from 11/11/10 on 17 Sep). A class with more UEs than ports silently loses flows (clients time out), so the harness's `flows_reported` must equal the UE count.

## 7c. Admission stage (token buckets): what policy for what traffic (22 Sep)

Full write-up: `report/admission_conclusions.md` (figures 10–13). In one paragraph: admission is unnecessary when gaming is not under pressure (rr3 alone protects it); with constant best-effort and gaming pressured, the only knob is the rate at the residual (1.0× strict, 1.25× under a 10% loss tolerance; ≈0.9× on hardware); with bursty best-effort the excess must be **shaped**, not policed (recovers 20–35 pp best-effort goodput; ~0.6 s added best-effort delay), after which depth is irrelevant; when gaming itself is bursty, rate 0.5× residual; when gaming is bursty at a gaming-heavy mix, no best-effort admission reaches the SLA (8/54 cells; 13/54 strict) and the queue/scheduler stages must act. Colors (yellow tier) are not worth an action. Adapting the policy to the traffic is worth 22–25 pp best-effort goodput over the best fixed policy at equal SLA; the network-calculus point is dominated on both axes. Hardware check with a `tc` policer in front of rr3: throughput within 0.35 Mbps, best-effort within 1 pp, loss within 1.5 pp in 4/5 cases, depth effect reproduced. Action space for the agent: {rate fraction, police/shape}; depth only if shaping is unavailable; state = gaming pressure, best-effort burstiness, gaming burstiness.

## 7d. Admission stage, second edition (22 Sep): traces, agent, hardware shaping, packets vs bytes

Full write-up `report/admission_conclusions.md` (figures 10–18). Added on top of §7c: (1) **real traces** (83 production-5G sessions, Netflix/Amazon/download) give the same rules; (2) a **PPO agent** on {rate, police/shape, depth} keeps the oracle's SLA in 93–98% of held-out cells and recovers 56–71% of the best-effort gap, generalising to unseen families, **but an EyeQ-style feedback limiter with shaping matches or beats it** (46 vs 43%, 50 vs 51% best-effort at equal SLA): the mechanism, not learning, carries the value; (3) an admission stage on the real UPF without a rebuild: an HTB/police tree on the UPF pod's `ogstun` egress (`scripts/rl/admission_testbed.py`) that polices, **shapes** and packet-rate-polices; shaping on hardware lifts best-effort 21→33% with gaming protected, and a deep bucket bursts even when shaping (HTB burst credit) so shape shallow; (4) **packets, not bytes**: a 60 Mbps flood of 128-B packets zeroes gaming (6/7 reps), a bytes bucket at that rate does nothing (0/4), a packet bucket restores it (5/6); (5) a **closed loop** on hardware (`testbed_controller.py`) driving the stage every 5 s from N3 + ogstun counters; (6) the harness's RTT probe is now fixed-rate and sequence-matched; (7) a UPF-process patch (`/home/g6/Aly/open5gs-pcf-adm`, `build_deploy_v17.sh`: adm.conf runtime rate/depth/shape/packet-bucket/gate) is written but **build-blocked by disk** (needs ≥36 GB free; node has ~23; root-level cleanup commands were given to the user).

## 8. Sim-to-real (domain adaptation) position

The simulator cannot be guaranteed identical to the testbed. The approach is to **bound and measure** the gap: calibrate from testbed measurements; validate on held-out conditions with thresholds set in advance; gate every testbed run on physical sanity (link enforced, zero hidden drops, packet accounting reconciles); train with domain randomization over the uncertain parameters (extra loss, link rate, notification period, telemetry delay, burstiness); use only observations available on both sides (UPF per-flow telemetry); deploy the trained agent on the testbed and report predicted vs achieved reward; if the gap is too large, recalibrate or fine-tune briefly on testbed data (hours, not weeks). The testbed stays essential for calibration, validation and the final headline evaluation.

## 9. Reproduce

```bash
# simulator tests
python3 scripts/rl/test_rr_queue.py
python3 scripts/rl/test_queue_model.py
python3 scripts/rl/test_sla_margin.py

# testbed prerequisites: best-effort MBR 25M (scripts/rl/provision_be_mbr.sh set 25),
# host socket buffer (sysctl above) + UPF restart, clean gNB-then-UE bounce, PC2 servers up

# testbed campaign (about 70 min), or a subset by name
bash scripts/rl/run_rr3_campaign.sh
bash scripts/rl/run_rr3_campaign.sh within_rr3fifo across_strict2

# live re-weighting test
python3 scripts/rl/test_rr3_live_weights.py

# figures, model comparison, report page
python3 scripts/rl/make_rr3_report.py
python3 scripts/rl/build_rr3_report_html.py
```

## 10. Glossary

- **PCF**: Policy Control Function, sets per-flow QoS rules. **NWDAF**: analytics function that reports congestion to the PCF.
- **UPF**: User Plane Function, forwards user traffic; **N3**: its interface toward the radio (gNB).
- **GBR / MBR**: guaranteed / maximum bit rate of a flow. **QER**: the UPF's per-flow rate enforcer (applies the MBR).
- **5QI**: standardized QoS class. **PDB**: packet delay budget.
- **tc**: Linux traffic control. **HTB**: hierarchical token bucket (rate shaping + priority borrowing). **DRR**: deficit round robin (weighted turns, quantum = bytes per turn). **pfifo**: first-in-first-out packet queue with a length limit (tail drop).
- **ρ (rho)**: offered load ÷ link capacity. **Static policy**: best-effort never throttled.
- **GTP-U**: the tunnel protocol carrying user packets on N3 (adds headers: 512-byte payload → 576 bytes on the wire).
