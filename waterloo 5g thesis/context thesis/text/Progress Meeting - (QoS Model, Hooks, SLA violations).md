---
source: "[[Progress Meeting - (QoS Model, Hooks, SLA violations).pdf]]"
pages: 19
type: extracted-text
tags: [context-thesis]
---

# Progress Meeting - (QoS Model, Hooks, SLA violations)

Original: ![[Progress Meeting - (QoS Model, Hooks, SLA violations).pdf]]


## Page 1

     Progress Presentation
Zero Touch 5G Focus Meeting
       Aly Elaswad & Tony Gerges
              5 March 2026

## Page 2

Tasks
1.   Study the QoS policy framework from the 3GPP standard

2.   Present an end-to-end example of how a policy is enforced

3.   Study and present other UPF enforcement hooks (e.g., marking, traffic shaping,

     scheduling algorithms)

4.   Investigate scenarios that cause SLA violations

5.   Start experimenting with the code and testbed

## Page 3

QoS policy framework

Used 3GPP:

●   23.501 (5G Architecture)
●   23.502(system aspects)
●   23.503 (Policy services)

## Page 4

QoS Policy Model
QoS Flow:
 ●   Finest granularity for QoS treatment

 ●   All traffic that is mapped to the same QoS Flow receives the
     same forwarding treatment

 ●   Flow is identified using QFI (number ranges 1 - 63), each QFI
     has its own characteristics in terms of latency, throughput, etc.

 ●   PDU Session must have one QoS Flow associated with a
     default QoS rule that remains established for the life of the
     session; this is typically a Non-GBR flow to ensure continuous
     connectivity.

## Page 5

QoS Policy Model
QoS Parameters:
 ●   5G QoS Identifier (5QI): A scalar value that acts as a reference to specific QoS
     characteristics (like delay and error rate). Standardized 5QIs map to predefined
     characteristics of latency, throughput, etc.
 ●   Allocation and Retention Priority (ARP): Contains information about priority level,
     pre-emption capability, and vulnerability, used to decide if a flow can be established or
     must be dropped during resource limitations.
 ●   Bit Rate Aggregates:
      ○ Session-AMBR: Limits the aggregate bit rate for all Non-GBR flows in a PDU
          Session.
      ○ UE-AMBR: Limits the aggregate bit rate for all Non-GBR flows of a single UE.
 ●   Performance Characteristics: These include the Packet Delay Budget (PDB), Packet
     Error Rate (PER), Averaging Window (for GBR)

## Page 6

QoS Policy Model
Policy Framework

 ●   PCF: provides PCC (Policy and Charging Control) rules to the SMF.
 ●   Session Management Function (SMF): Translates PCC rules into QoS Profiles (for the
     RAN), QoS Rules (for the UE), and PDRs (for the UPF).
 ●   User Plane Function (UPF): Enforces the policies by performing packet marking (QFI),
     counting for charging, and bandwidth policing.

## Page 7

The PCC Rule

A PCC rule is a set of information enabling detection and control of an SDF:
 ●   SDF Template: Contains packet filters (IP 5-tuple) or an Application Identifier to identify
     traffic.
 ●   Authorized QoS: Specifies the authorized 5QI and ARP for the detected traffic.
 ●   Gating Control: Defines if the flow's gate is open (packets pass) or closed (packets
     discarded).[SMF->UPF]
 ●   Charging Control: Includes the Charging Key and measurement method for rating

## Page 8

Policy Enforcement Functions

Policies are enforced at different levels of the network:
 ●   UPF Enforcement: Performs gating, redirection, and bandwidth policing (MBR) for service
     data flows.
 ●   RAN Enforcement: Handles radio resource scheduling and enforces bit rate limitations
     for GBR flows.
 ●   UE Enforcement: Uses QoS Rules provided by the SMF to classify and mark uplink traffic
     with the correct QFI

## Page 9

 QoS Policy Model
Policy Framework - Block Diagram

       Policy Initiation                                    Policy Decision

                                   Session Initiation

       Rule Distribution                                User Plane Enforcement

## Page 10

QoS Policy Model
More Depth - Binding Function
Binding is the process of associating service traffic with the correct QoS Flow. It consists of three distinct
steps:
 1. Session Binding: The PCF associates an Application Function (AF) session request to a specific PDU
       Session.
 2. PCC Rule Authorization: The PCF selects the authorized 5G QoS parameters (5QI, ARP, etc.) for a
       service data flow (SDF).
 3. QoS Flow Binding: The SMF evaluates whether an existing QoS Flow has identical parameters to the
       PCC rule; if not, it establishes a new QoS Flow.
        a. For example, PCC rules with a TSC (Time Sensitive Communication) Assistance Container
             must be bound to a unique, new QoS Flow.

## Page 11

  UPF Enforcement Hooks - Packet Marking
    ●     Algorithms: Single Rate Three Color Marker (srTCM)

                                          Size: EBS (Excess Burst Size)
                                                                          Forwarded with High
                                                                                priority
                                                                              set DSCP = AF41
Packets arriving:

                                                                          Forwarded with Low
                                                                                priority
                                                                              set DSCP = AF42
                                 C                  E
                                                                           UPF drops packet

                Size: Committed Burst Size (CBS)

## Page 12

UPF Enforcement Hooks - Scheduling
Proportional Fair (PF)

 ●   Score = (Current Achievable Data Rate) / (Average Past Throughput)

 ●   The UE (User Equipment) with the highest score is scheduled

 ●   Balances throughput and fairness

 ●   Schedules users when their channel condition is relatively

     good to improve overall efficiency.

## Page 13

UPF Enforcement Hooks - Scheduling

Weighted Fair Queuing (WFQ)

 ●   Weight derived from 5QI and QFI

 ●   GBR flows get higher weights to guarantee

     their bitrate

 ●   Used more at UPF level for queue

     management

## Page 14

UPF Enforcement Hooks - Scheduling

Strict Priority (SP)

 ●   Higher priority queues are always served before lower ones.

      ○   Queue 1 (VoNR, 5QI=1)       → served first, always

      ○   Queue 2 (Video, 5QI=4)      → served only when Queue 1 empty

      ○   Queue 3 (Data, 5QI=9)      → served only when Queue 2 empty

 ●   Risk of starvation: low priority traffic never gets served under heavy load

 ●   Used for GBR voice flows that can't tolerate delay

## Page 15

UPF Enforcement Hooks - Traffic Shaping

●   Token Bucket - Covered

●   Hierarchical Token Bucket

     ○   Controls bandwidth by organizing traffic into hierarchical classes.

     ○   Each class has a guaranteed minimum rate and a maximum

         allowed rate, controlled using token buckets.

     ○   Unused bandwidth from parent or sibling classes can be

         borrowed

## Page 16

SLA Violations
When do they occur?
 ●   When agreed-upon network behavior or performance metrics are not met, or when unauthorized requests are made

Examples:
1.   Out of Bounds problem:
     Case when the 5G service is only authorized within a specific building.
 ●   A factory uses a Local Area Data Network (LADN) for its automated robots.
 ●   The Violation: If a robot is moved to a warehouse outside the authorized tracking areas, the network identifies that it
     is out of the LADN service area.
 ●   The Result: The network will either immediately release the data session or deactivate the user plane connection,
     stopping all traffic to that device.

## Page 17

SLA Violations
2- Sensor Violation (Service Gap Control)
To prevent network signaling overload, certain low-cost IoT devices have a Service Gap policy.
  ● A smart water meter is contracted to only send data once every 4 hours to save network resources.
  ● The Violation: If the meter malfunctions and tries to connect every few minutes, its Service Gap timer will still
      be running in the network.
  ● The Result: The AMF will detect the violation and reject the connection request, telling the device to stop
      trying until the gap time expires

## Page 18

SLA Violations
3- Roaming
When you travel, your home network and the foreign network must agree on what performance level you are allowed
to have.
  ●   You have a 1Gbps plan at home, but your home network (HPLMN) and the foreign network (VPLMN) have a
      roaming agreement that only allows 100Mbps speeds for visitors.
  ●   The Violation: When you turn on your phone abroad, your home network tries to request a 1Gbps flow for you.
  ●   The Result: The foreign network's manager (V-SMF) checks this against the roaming SLA and refuses to accept
      the high-speed flow, instead forcing the session to a lower, compliant speed

## Page 19

Code
●   Deployed the k8s repo
●   Simulated an example for communication between SMF and PCF
●   Understood the structure and the hierarchy of NFs code-wise
