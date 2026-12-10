---
source: "[[5G Meeting 7_5.pdf]]"
pages: 12
type: extracted-text
tags: [context-thesis]
---

# 5G Meeting 7_5

Original: ![[5G Meeting 7_5.pdf]]


## Page 1

          5G Focus Meeting
Monitoring Completion & RL Agent Start
             Ali Elaswad & Tony Gerges
                    7th of May

## Page 2

Tasks - Monitoring & RL Agent

1) Wrap up Monitoring   2)   Study RL                  3)   Deﬁne the RL model
  We had to collect:    ●    Action Space               ●   Given the monitoring
   ●   UPF Data         ●    State Space                    pipeline, deﬁne:
   ●   UE Data          ●    Reward Functions                ○   Action Space
   ●   NWDAF Data             ○   Discrete                   ○   State Space
                              ○   Continuous                 ○   Reward Function
                              ○   Differentiable             ○   Potential
                              ○   Non-differentiable             Overheads

## Page 3

Monitoring - NWDAF Data

## Page 4

Monitoring - NWDAF Data

  QFI         Subscriber Data

## Page 5

Monitoring - UPF Data

## Page 6

Monitoring - UE (E2E) Data

## Page 7

Closed Loop - Reinforcement Learning
                                                    ●   Action Space
                                       RL Agent     ●   Reward Function

   NWDAF                        PCF
   Database

                                                  SMF

                                                    UPF

## Page 8

RL - Action Space

                    Features

                    MBR Downlink

                     MBR Uplink

                    GBR Downlink

                     GBR Uplink

                       ARP

                        5QI

## Page 9

RL - State Space

         Features            Calculation              Features
       RTT delay ratio       Packet Delay             5QI identity
                          Packet Delay Budget
                                                      ARP priority
        DL delay ratio      DL Packet Delay
                         DL Packet Delay Budget    Scheduling priority

        UL delay ratio      UL Packet Delay       Packet delay budget
                         UL Packet Delay Budget
                                                   Packet error rate
      UL/DL Throughput             …
                                                      Current MBR
       DL drop counter             …
                                                      Current GBR
       UL drop counter             …

         Congestion       {high, low, unsigned}

## Page 10

RL - Reward Function - Continuous Margin

Why Continuous? GBR and MBR are specified in bps

 ●   Delay margin: how far below the PDB you are, normalized to [-1, 1]
 ●   Drop margin: how far below the PER you are, normalized to [-1, 1]
 ●   Throughput margin: how far above the floor rate you are, normalized to [-1, 1]

                       r = 0.5 × delay + 0.3 × drop + 0.2 × throughput
 ●   Weights to be validated (hyper parameter)

## Page 11

Questions

• In action space, should we change 5QI and ARP or will they cause
 scheduling problems?
• Should we start with a simpler model by just changing MBR/GBR?

## Page 12

Thank you!
