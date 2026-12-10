---
source: "[[MS1_Presentation (1).pptx.pdf]]"
pages: 11
type: extracted-text
tags: [context-thesis]
---

# MS1_Presentation (1).pptx

Original: ![[MS1_Presentation (1).pptx.pdf]]


## Page 1

       Milestone 1:
Zero Touch 5G Focus Meeting
        Aly Elaswad & Tony Gerges
                April 2026

## Page 2

Agenda

•   Milestone 1 Requirements
•   The Current Setup
•   Monarch: What It Provides and What It Doesn't
•   What We Added
    • Measurement Layer
    • Traffic Generation
    • Degradation Dataset
•   Next Steps & Milestone 2 Requirements

## Page 3

Milestone 1 Requirements
Phase 1 (Months 1–3): Telemetry Pipeline and Dataset

•   Study PCF role, QoS policy model, and UPF enforcement hooks.
•   Deploy baseline monitoring of throughput/latency/loss.
•   Define QoS degradation scenarios.

Deliverable: QoS telemetry pipeline + baseline degradation dataset.

## Page 4

The Current Setup
What was already there
                                                UERANSIM
                                                                                 Open5GS Core
                                                (UEs + gNB)

•   Open5GS 5G Core (custom PCF fork) +
    UERANSIM
•   Monarch: Prometheus, Thanos, Grafana
•   Ad-hoc ping and iperf3 scripts
                                                                                Monarch

The Gap

•   Scripts were one-shot
                                                                  Not collected:
•   No continuous KPI collection (throughput,                 Latency | Packet Loss
    latency, loss)
•   No labels, no degradation scenarios

## Page 5

Monarch: What It Provides and What It Doesn't
What Monarch gives us                             What Monarch doesn't give us

•   Prometheus: metric collection & storage
                                                  •   No latency measurement
•   Thanos: long-term time series storage
                                                  •   No packet loss measurement
•   Grafana: visualization
                                                  •   No traffic generation
•   Adaptive sampling
                                                  •   No degradation labeling
•   AMF / SMF / UPF signaling counters (e.g, UE
    number)
•   Throughput

## Page 6

What We Added: Measurement Layer

         Latency                  Packet Loss              Throughput
 ●   Ping from inside each   ●   Same ping test       ●   Reads byte counters on
     UE pod through to       ●   Continuous, per-UE       UPF ogstun interface
     8.8.8.8                                              every 5s
 ●   Measures full 5G path                            ●   Computes bits/sec
     RTT every 10s                                        from delta
 ●   Reports min / avg /                              ●   Captures all UE traffic
     max / jitter                                         combined

## Page 7

What We Added: Traffic Generation
8 Traffic Scenarios                         6 Stress Profiles

•    Web browsing: bursty, short sessions   •    mixed: one user streaming, one gaming +
•    HD video: 8 Mbps sustained downlink         browsing
•    4K video: 25 Mbps sustained downlink   •    video_stress: both UEs HD streaming
•    Gaming uplink: 300 Kbps UDP, small     •    gaming_tournament: low-bandwidth,
     packets                                     latency-sensitive
•    Gaming downlink: 1.5 Mbps              •    throughput_sat: saturate UPF downlink
                                                 capacity
•    VoIP: 128 Kbps UDP both directions
                                            •    peak_hour: everything running
•    Bulk download: uncapped TCP
                                                 simultaneously
•    Background sync: periodic bursts
                                            •    4k_stress: 50 Mbps combined downlink

## Page 8

What We Added: Degradation Dataset
How it works                                                            Dataset Stats

                                                                                    15k       labeled rows

•      tc netem injects controlled problems on the UPF                              22h       Time span
       interface: delay, jitter, packet loss, bandwidth cap
•      A degradation controller cycles through all 13 scenario                        33      feature columns
       types and logs exact start/end timestamps
•      Under 120-UE realistic traffic load
                                                                                   65%        Normal

                                                                                   35%        Degraded

                                                                                    120       UEs under load
    This will be used for training: labeled examples of what normal and degraded network behavior looks like.

## Page 9

Dataset Labels
                 13 Scenario              Injection
                 latency_mild             delay 30ms
                 latency_moderate         delay 80ms
                 latency_severe           delay 200ms
                 jitter_mild              delay 20ms 15ms distribution normal
                 jitter_severe            delay 40ms 35ms distribution normal
                 loss_mild                loss 1%
                 loss_moderate            loss 5%
                 loss_severe              loss 15%
                 burst_loss               loss gemodel 5% 10% 80% 50%
                 bandwidth_cap_moderate   delay 5ms rate 10mbit
                 bandwidth_cap_severe     delay 5ms rate 3mbit
                 combined_mild            delay 50ms 10ms loss 2%
                 combined_severe          delay 150ms 30ms loss 8%

## Page 10

Questions

● Are we overlapping with Fatemeh’s work?
● Should we create a new repo to push our work or merge with
  Fatemeh’s repo
● How should we use the dataset for the RL model?
● Changing the meeting time

## Page 11

Next Steps & Milestone 2 Requirements
