# Evaluation Methodology — PCF-as-RL-Agent vs Heuristic vs Static

## 1. Testbed configuration

| Component | Value |
|---|---|
| Cluster | Alienware Aurora R16 (host), kubeadm k8s v1.28, single-node |
| Data-plane peer | Alienware Aurora R12 (PC2), direct ethernet `enp3s0 ↔ enp4s0`, `192.168.100.0/30` |
| Core | Open5GS (forked), 1 UPF (slice 2), 10 UERANSIM UEs |
| UPF image | `ghcr.io/alyelaswad/open5gs:pcf_policy_rl_v8` (fatemeh_log enabled; sends per-flow QoS reports to NWDAF-SBI every 1 s) |
| PCF image | `ghcr.io/alyelaswad/open5gs:pcf_policy_rl_v9` (RL_MODE=static/off/shadow/live + libcurl outbound FD-leak fix; v5 if testing fallback) |
| NWDAF | OAI NWDAF — `nwdaf-engine-congestion` (Python), `nwdaf-nbi-events` (Go), `nwdaf-sbi` (Go) with `MONGODB_COLLECTION_NAME_UPF=upf` env var added |
| Policy server | `ghcr.io/alyelaswad/rl-policy-server:v2` — numpy 2.x + sb3 ≥ 2.5, serves `ppo_realistic.zip` at `:8090/policy`, warm-loaded at boot |

## 2. Network stress (offered load vs link rate)

| Flow | QFI | 5QI | MBR cap (DL/UL) | Offered load (this run) | Stress factor |
|---|---:|---:|---:|---:|---:|
| voice | 2 | 1 (GBR) | 128 K / 128 K | 300 K / 300 K | 2.34× |
| gaming | 3 | 3 (GBR) | 20 M / 10 M | 40 M / 40 M | 2.0× DL, 4.0× UL |
| nongbr | 1 | 7 (non-GBR) | 15 M / 15 M | 80 M / 80 M | **5.33×** |

10 UEs × per-flow rates → aggregate offered load exceeds the data-plane capacity, forcing drops at UPF QER.

## 3. Round structure

| Phase | Seconds | Flows active | Purpose |
|---|---|---|---|
| pre_experiment | 0–9 | none | baseline / warmup |
| balanced | 10–24 | voice + gaming + nongbr at moderate rates | no slice stressed alone |
| gbr_heavy | 25–39 | voice + gaming at full GBR_BURST | stress the GBR slices |
| nongbr_heavy | 40–79 | nongbr at NONGBR_BURST | stress the non-GBR slice |

Round duration: **80 s**.

## 4. Telemetry pipeline parameters

| Parameter | Value |
|---|---|
| UPF push period | 1 s (per UPF subscription `repPeriod=1`) |
| NWDAF engine compute cycle | 5 s |
| NWDAF NBI → PCF notification period | 5 s |
| PCF → agent HTTP timeout | 2000 ms |
| PCF → agent connect timeout | 500 ms |
| Agent inference latency (measured) | ~5 ms |
| MASQUERADE rule (host) | `iptables -t nat -A POSTROUTING -s 10.244.0.0/16 -o enp3s0 -j MASQUERADE` |

## 5. Agent hyperparameters

| | |
|---|---|
| Algorithm | PPO (stable-baselines3 ≥ 2.5) |
| Total training timesteps | 200,000 |
| Environment | `scripts/rl/simulator.py` (1 s tick) |
| Observation space (realistic) | 5 scalars: `cong_level, prev_cong_level, current_mbr_norm, seconds_since_action, improvement_count` |
| Action space | Box ∈ [0,1] → non-GBR DL MBR ∈ [6, 15] Mbps; tolerance band ±0.02 = no-op |
| Reward | weighted SLA satisfaction `0.45·voice + 0.35·gaming + 0.20·nongbr` (worst-flow worst-metric min-min) |
| Horizon | discounted multi-step PPO, γ ≈ 0.95 |
| Checkpoint deployed | `ppo_realistic.zip` (5-feature obs — matches what a real PCF can see via NWDAF) |

## 6. Baselines

| Baseline | What it does | How to run |
|---|---|---|
| static | PCF takes no action ever (fixed MBR throughout the round) | `RL_MODE=static ./run_rl_round.sh <out> static 1` |
| heuristic (ladder) | Existing PCF policy — triggers when `congLevel > 40 ∧ confidence > 40`; 3-step reduction 0.90 → 0.80 → 0.70 | `RL_MODE=off ./run_rl_round.sh <out> off 1` |
| agent | PCF queries policy server every NWDAF notification (~5 s), applies returned MBR | `RL_MODE=live ./run_rl_round.sh <out> live 1` |

## 7. SLA thresholds (3GPP TS 23.501 Table 5.7.4-1)

| Flow | Threshold |
|---|---|
| voice (5QI=1, GBR) | RTT_p99 ≤ 100 ms, loss ≤ 1%, jitter ≤ 30 ms |
| gaming (5QI=3, GBR) | RTT_p99 ≤ 50 ms, loss ≤ 0.1%, jitter ≤ 20 ms |
| nongbr (5QI=7, non-GBR) | throughput ≥ 6 Mbps (= MBR_min), loss ≤ 1% |

## 8. Evaluation metric

Per-metric satisfaction (quadratic-violation, harsh below SLA):

```
lower-is-better (RTT, loss, jitter):
    s = 1                         if x <= threshold
    s = -((x/threshold) - 1)**2   if x >  threshold

higher-is-better (throughput):
    s = 1                         if x >= threshold
    s = -(1 - x/threshold)**2     if x <  threshold
```

Per-flow composite (weighted average of metric satisfactions):

| flow | RTT_p99 | loss | jitter | throughput |
|---|---:|---:|---:|---:|
| voice | 0.30 | 0.30 | 0.30 | 0.10 |
| gaming | 0.55 | 0.20 | 0.20 | 0.05 |
| nongbr | 0.10 | 0.10 | 0 | 0.80 |

Overall = `0.45·voice + 0.35·gaming + 0.20·nongbr`.

Headline triplet to report per (mode × phase × flow):
1. `pct_sla_met` — fraction of seconds SLA was met (∈ [0, 100])
2. `sat_mean` — average quadratic-violation score
3. `violation_severity_mean` — average depth of dips when violated

Reported via:
- `scripts/evaluate_sla.py <round_or_dataset_dir>` — single mode
- `scripts/compare_sla.py <static> <heuristic> <agent>` — three-way comparison

## 9. Per-phase per-flow per-mode results

*Filled in once rounds finish.*

(Template populated by `compare_sla.py` output: `headline.csv`, `per_phase.csv`, `wins.csv`.)
