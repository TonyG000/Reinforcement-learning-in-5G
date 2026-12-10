---
tags: [packet-scheduler, plan, testbed, phase2, t5, cost]
date: 2026-10-13
---

# Plan 13 Oct 2026 — testbed confirmation, agent phase 2, T5 shield, processing cost

Related: [[Agent over the pipeline — phase 1 results]] · [[Theory T1–T4 — results]] · [[Plan to NOMS — 11 Oct 2026]]
Written before any run, as the user's rules ask. The user set this work as a goal on 13 Oct ("finish testbed and phase 2 and
t5 and processing cost measurement"), which I took as approval to run on the testbed without a separate go-ahead.

## 1. Testbed confirmation of the agent's picks (33 runs, ~1.5 h)
- Points: gaming 0.9 and 1.1 of the link (the two traffic models where the configuration matters). Test seeds 1–3.
- Configurations, one per role, every one named in full in the report: baseline; v3 sweep winner at that point; agent
  plateau (two training seeds: the WFQ and the strict-priority variant at 0.9, two at 1.1); exhaustive optimum (EDF
  niche); at 1.1 also the one agent pick that failed the voice gate in the simulator.
- Expected (from the simulator): agent plateau = sweep winner within 0.5 pp; EDF niche 3.1 pp (0.9) / 1.6 pp (1.1) better
  if it transfers; the failed pick fails the voice gate on some seeds.
- Runner: the v3 runner unchanged (`ps_study3.tb_run`), same validity checks, same ranking rule.

## 2. Processing cost per configuration (34 runs, ~1.5 h)
- Gaming 0.7 of the link (not overloaded), seeds 1–2. Baseline, then each stage changed alone (14 variants), plus the v3
  recommended configuration and the agent plateau.
- Measure: the kernel's own counters for the qdisc's two BPF programs (enqueue, dequeue): run count and total run time
  over each run (`kernel.bpf_stats_enabled=1`, new read-only `psctl progstats`, logged in SPEC §11). Cost per call and per
  packet. The counters add a few ns per call to every configuration alike.

## 3. Agent phase 2, changing mix (simulator)
- Contextual PPO that observes the traffic descriptor; trained on 48 random mixes at a constant total load of 1.1 of a
  20 Mbit/s link (calls 4–32, gaming flows 2–8, gaming load 0.2–1.0 of the link, sometimes one flow at 2× / 4× its
  guarantee), seeds 11–40; 3 training seeds × {no shield, T5 shield}; 300 updates × 40 runs.
- Test: a 12-epoch shifting trajectory not in the pool, seeds 1–10. Compared with the baseline, the v3 one-setting-for-all,
  and the per-epoch best of a candidate set (validated against an exhaustive search on two epochs).
- Limitation stated up front: each epoch is simulated separately; the transient of switching configuration is not modelled.

## 4. T5 shield
- Derived from T1; guarantees the two gate conditions (voice within its budget with no policing loss; best-effort ≥ 5 % in
  every 0.5 s window). Validated on all exhaustive phase-1 runs and on 480 sampled phase-2 runs before training.

## Blocked on the user (13 Oct, 16:00)
The machine rebooted on 12 Oct: the cluster's API address 10.40.63.192, the socket-buffer sysctls and the BPF stats switch
are gone. **Another Wi-Fi device now answers on 10.40.63.192**, so the alias must go on `lo`, not on `wlp4s0` (that would be
an IP conflict). Needs, in the user's own terminal:
`sudo sysctl -w net.ipv4.conf.all.arp_ignore=1 net.ipv4.conf.wlp4s0.arp_ignore=1 net.ipv4.conf.all.arp_announce=2`,
`sudo ip addr add 10.40.63.192/32 dev lo`,
`sudo sysctl -w net.core.wmem_max=16777216 net.core.wmem_default=8388608 net.core.rmem_max=16777216 net.core.rmem_default=8388608`,
`sudo sysctl -w kernel.bpf_stats_enabled=1`.
Then I restart the UPF / SMF2 / gNB→UE sessions and check that 18 of 30 UEs have both QoS flows.
