---
source: "[[Thesis Presentation.pptx-3.pdf]]"
pages: 27
type: extracted-text+transcription
note: indoor-localization slides (original 20-41, 45-59) removed
tags: [context-thesis]
---

# Thesis Presentation.pptx-3

Original: ![[Thesis Presentation.pptx-3.pdf]]


## Page 1 (original slide 1)

Thesis 1 - Progress Meeting

         Advanced Mobile Computing Systems:
 5G Autonomous Network Control

               Ali Elaswad – Tony Gerges
                           The American University in Cairo, Egypt

                   Under Supervision of: Dr. Moustafa Youssef (AUC)
                             Dr. Noura Limam (UWaterloo)
                            Dr. Raouf Boutaba (UWaterloo)

## Page 2 (original slide 2)

Agenda - Presentation Structure

       Enhancing 5G at its core
                                                               
 01        Zero-Touch QoS Assurance via Safe and
           Cross-Layer Policy Control using
           Reinforcement Learning (RL)
       ●    Motivation
       ●    Problem & Objective
       ●    Requirements & Design
       ●    Prototype
       ●    Empowerment Outcome
       ●    Timeline

## Page 3 (original slide 3)

Motivation - Different QoS Requirements

    Competing Demands                                Technical Metrics
  Different devices have different needs     Latency, throughput, reliability, and
         in the same 5G network            connection density deﬁne the QoS that
                                                   each service requires

## Page 4 (original slide 4)

Background - 5G Architecture

   ● Policy Control Function (PCF) is single centralized entity for
     policy decisions in the 5G Core.
   ● Responsible for Service Level Agreements (SLA) satisfaction by
     handling resource allocation and access control

## Page 5 (original slide 5)

Background - PCF Rules

                                    PCF Rules

                                                    Policy and Charging
       Session Rules
                                                    Control(PCC) Rules

   ●   Apply to the entire Packet
       Data Unit (PDU) session                  ●     Associated with specific
   ●   Session Management                             service data flows
       Function(SMF)/User                             (SDFs)
       Plane Function(UPF)                      ●     Map traffic to
       session-level                                  policies/QoS
   ●   Aggregate session-level
       parameters (e.g. session                       policy/charging for
       level Aggregate Maximum                        individual flows
       Bit Rate(AMBR))

## Page 6 (original slide 6)

 Background - PCF Rules

Example of a PCF Rule

    Flow Filter:            permit out ip from 10.0.0.1 to any
    5G Qos Identifier (5QI): 8 (eMBB, non-GBR class)
    Guranteed Bit           100 Mbps UL / 200 Mbps DL ← guaranteed floor
    Rate(GBR):
    Maximum Bit             200 Mbps UL / 400 Mbps DL ← hard ceiling
    Rate(MBR):
    Allocation and          Priority 6, non-preemptable
    Retention Priority(ARP)

## Page 7 (original slide 7)

Problem - The QoS Challenge

      Rule-based PCF
                                     Next-Gen Networks
    Predeﬁned policies fail when
     trafﬁc or service demands     Moving towards Zero-touch
              ﬂuctuate.            Closed Loop Management:
                                   1. Continuously monitor QoS
                                   2. Predict degradations
                                   3. Enforce corrective policies
                                      without human intervention

## Page 8 (original slide 8)

Proposed Solution - Zero-Touch QoS Control

● PCF as an intelligent Layer

    Dynamically adjust rate limiting, traffic shaping, and prioritization in the
    user plane.

● Reinforcement Learning:

    Adaptive policy decisions to prevent SLA violations before
    they happen.

## Page 9 (original slide 9)

Closed Loop - Reinforcement Learning

                                                    ●   Action Space
                                       RL Agent     ●   Reward Function

    Network Data
      Analytics                 PCF
  Function(NWDAF)
     Database

                                                  SMF

                                                    UPF

## Page 10 (original slide 10)

Proposed Solution - Block Diagram

● All changes were implemented on the open source Open 5GS stack which enables a
  realistic 5G testbed for closed-loop QoS control

## Page 11 (original slide 11)

Step 1: Monitoring

  Traffic Generation
    through iperf3

         UPF Data

                       Database Storage   RL Agent (PCF)
          UE Data

          NWDAF

## Page 12 (original slide 12)

Example Plots

  ● Packet Delay Budget (PDB)
    ○ VoIP -> 100ms              ● Since QFI=3 has the lowest PDB, we can
    ○ IMS Signaling -> 100ms       see that the ratio of delay to packet
    ○ Realtime Gaming -> 50 ms     delay budget(PDB) is highest and so on.
    ○ Streaming -> 300ms
                                 ● VoIP and streaming stay low, showing
  Critical: PDB is violated in     consistent slack in their budgets
  Realtime Gaming!!

## Page 13 (original slide 13)

 Step 2: Non Learning Heuristic

   Congestion Level
                                     PCF               Output
   Confidence                 Mitigate Range
                                                    ● New MBR
                              Example:
                              {0.90,0.80,0.70,..}
                                                    ● New AMBR
                              x (MBR or AMBR)

 NWDAF
Database

## Page 14 (original slide 14)

Step 3: Proposed RL Action Space
RL agent has 6 controllable features

             MBR Downlink              MBR Uplink

             GBR Downlink              GBR Uplink

                  ARP                     5QI

## Page 15 (original slide 15)

Proposed RL State Space
15 Features: 4 groups:delay,throughput,QoS identity, congestion

         Delay                 Throughput and Drop                 QoS Parameters
                                     Counter                         5QI identity
   Round trip time(RTT)
          delay                    UL Throughput
                                                                     ARP priority
   Downlink (DL) delay
                                   DL Throughput                  Scheduling priority

    Uplink (UL) delay                                       Packet Delay Budget(PDB)
                                  UL drop counter
                                                             Packet Error Rate(PER)
                                  DL drop counter                 Current MBR/GBR

     Congestion Level
     High/Low/Unknown

## Page 16 (original slide 16)

Proposed RL Reward

   Delay
    DelayMargin
         Margin              Reward Function:
  How far below the PDB
   How far below the PDB         WEIGHTED REWARD
  you are
   you are
                                    r = W1·d + W2·p + W3·t
                                 d = delay margin
                                 p = drop margin
   Delay
    DropMargin
         Margin                  t = throughput margin
  How far below the PDB
   How far below the PER
  you are
   you are

                              Why Continous:

    Delay Margin                  ● GBR & MBR defined in bps
  Throughput Margin               ● All margins normalized to [−1, 1]
  How far below
              _ the PDB
   How far above the floor
  you are
   rate you are

## Page 17 (original slide 17)

Timeline & Empowerment Outcome

  Telemetry phase                                   RL-based Policy Agent                           End-to-End Testbed Validation

  Deliver initial QoS telemetry                     Formulate                                       Deploy full zero-touch framework in
  pipeline & create baseline                        state/action/reward and                         NWDAF-enabled 5G testbed and
  degradation dataset.                              train RL agent for proactive                    evaluate under stress scenarios.
                                                    QoS mitigation.
                        April                                           September                                         November

March                                             May                                          October
                           Non-Learning Pipeline                            Safe & Constrained RL                             Submitting to a Venue
                                                                            Integration
                           By April, we want to deliver                                                                       Finalize writing the
                           a working closed-loop QoS                        Add hard QoS bounds,                              manuscript and look at
                           control prototype                                shielding for URLLC ﬂows,                         potential venues for
                           (non-learning).                                  and risk-sensitive rewards.                       submission

Empowerment Outcome: Research
An initial draft will be submitted on Thursday

## Page 18 (original slide 18)

  Table of Abbreviations

              Abbreviation                               Full Term / Meaning
5G                           Fifth Generation
5QI                          5G QoS Identifier
AF                           Application Function
AMBR                         Aggregate Maximum Bit Rate
AMF                          Access and Mobility Management Function
ARP                          Allocation and Retention Priority
DL                           Downlink
eMBB                         enhanced Mobile Broadband
eMTC                         enhanced Machine-Type Communication
GBR                          Guaranteed Bit Rate
gNB                          next generation NodeB
MBR                          Maximum Bit Rate
NWDAF                        Network Data Analytics Function
PCC                          Policy and Charging Control
PCF                          Policy Control Function

## Page 19 (original slide 19)

  Table of Abbreviations
                       Abbreviation                                                    Full Term / Meaning

PDB                                                     Packet Delay Budget

PDU                                                     Packet Data Unit

PER                                                     Packet Error Rate

QFI                                                     QoS Flow Identifier

QoS                                                     Quality of Service

RAN                                                     Radio Access Network

RL                                                      Reinforcement Learning

RTT                                                     Round Trip Time

SLA                                                     Service Level Agreement

SMF                                                     Session Management Function

UE                                                      User Equipment

UL                                                      Uplink

UPF                                                     User Plane Function

URLLC                                                   Ultra-Reliable Low-Latency Communication

UWB                                                     Ultra-Wideband

VoIP                                                    Voice over Internet Protocol

  AI usage disclaimer: LLMs (e.g. Claude and Google Gemini) were used for image generation and data
  formatting purposes.

## Page 20 (original slide 42)

AI usage disclaimer: LLMs (e.g. Claude and Google Gemini) were used for image generation and data formatting purposes.

## Page 21 (original slide 43)

*(image-only slide; transcribed)* **Thank You** — Thesis SP-2026, AUC × University of Waterloo.

## Page 22 (original slide 44)

*(image-only slide; transcribed)* **Appendix** — Thesis SP-2026.

## Page 23 (original slide 60)

Simple Model

## Page 24 (original slide 61)

                                       QoS Policy Model
QoS Flow:
 • Finest granularity for QoS treatment

 •   All traffic that is mapped to the same QoS Flow receives the same
     forwarding treatment

 •   Flow is identified using QFI (number ranges 1 - 63), each QFI has its
     own characteristics in terms of latency, throughput, etc.

 •   PDU Session must have one QoS Flow associated with a default QoS
     rule that remains established for the life of the session; this is
     typically a Non-GBR flow to ensure continuous connectivity.

## Page 25 (original slide 62)

                                       QoS Policy Model
QoS Parameters:
 • 5G QoS Identifier (5QI): A scalar value that acts as a reference to specific QoS characteristics
    (like delay and error rate). Standardized 5QIs map to predefined characteristics of latency,
    throughput, etc.
 •   Allocation and Retention Priority (ARP): Contains information about priority level,
     pre-emption capability, and vulnerability, used to decide if a flow can be established or must be
     dropped during resource limitations.
 •   Bit Rate Aggregates:
       –   Session-AMBR: Limits the aggregate bit rate for all Non-GBR flows in a PDU Session.
       –   UE-AMBR: Limits the aggregate bit rate for all Non-GBR flows of a single UE.
 •   Performance Characteristics: These include the Packet Delay Budget (PDB), Packet Error Rate
     (PER), Averaging Window (for GBR)

## Page 26 (original slide 63)

                                      QoS Policy Model
Policy Framework
 •   PCF: provides PCC (Policy and Charging Control) rules to the SMF.
  •   Session Management Function (SMF): Translates PCC rules into QoS Profiles (for the RAN),
      QoS Rules (for the UE), and PDRs (for the UPF).
  •   User Plane Function (UPF): Enforces the policies by performing packet marking (QFI), counting
      for charging, and bandwidth policing.

## Page 27 (original slide 64)

 Thesis
SP-2026

          Thank You
