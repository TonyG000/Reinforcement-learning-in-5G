# Plan 14 Oct 2026: continuous live run

Written before the runs, as the report rules ask.

## Why continuous, not one run per period

The user asked on 14 Oct what the papers do. The two closest published evaluations of a learned scheduler both use one long run. The traffic changes during the run, and the agent keeps deciding at a fixed interval:

- **AuTO** (Chen et al., SIGCOMM 2018) runs on a real testbed. "We change the flow size distribution and network load every hour … The experiment runs for 8 hours." Results are plotted against time.
- **Fawaz et al.** (NetSys / ECEASST 2021) has a DQN that sets WFQ weights. "At every set time interval" it receives per-class throughput and delay, while the traffic rate varies sinusoidally.
- **Comsa et al.** (IEEE TNSM 2018) switch scheduling rules decision by decision, from the scheduler's current state.

The per-period design that was planned on 13 Oct is weaker on two counts. It gives the agent the traffic description instead of letting it measure the traffic. It also never measures what a switch costs when packets are queued. It stays as a fallback only.

## What one run is

- **One traffic stream** of 12 periods of 5 minutes each, about 1 hour. The mixes are the 12 test mixes of phase 2b, which the agent never saw in training. The mix changes at each period boundary, and calls and gaming flows start and stop. Nothing is restarted.
- **Flows.** The 24 working UE tunnels carry 18 voice or gaming slots and 6 best-effort flows. A slot can change class between periods; this stands for a QoS flow being released and a new one set up.
- **Traffic.**
  - Voice is 50 packets per second.
  - Gaming replays the real cloud-gaming traces. These vary over minutes, so the gaming load measured at any moment differs from the period's nominal value. In the offline check, the mean error was 3–16 % per period. This is real traffic behaviour and is kept.
  - Best-effort is Poisson.
  - Total offered load is 1.1 of the link, as in training.
- **Same packets for every policy.** The same traffic (seed 1) is replayed for each policy, so the policies are compared on identical packets.

## The controller on the UPF

- It reads the scheduler's own counters every 0.5 s.
- Every 10 s it builds the agent's 8-number observation:
  - **Flow counts** come from the session table, meaning the QoS flows the SMF has set up. The UPF knows these.
  - **Offered rates** are measured over the last 30 s.
  - **The heavy-flow test** uses the last 60 s.
  - **The "largest gaming flow" input** is the mean gaming rate unless one flow is clearly heavy, more than 1.8 times the median of the others. Training mixes without a heavy flow had equal flows.
- **Agent policy:** the trained agent proposes a configuration and the T5 shield checks it. **Fixed policy:** always its own configuration.
- **When a switch happens.** A change of configuration is applied only after the same choice comes up in 2 consecutive decisions.
- **At a session change,** the running configuration's rate-dependent settings are re-applied at once, for every policy, as the SMF would do when it sets up a QoS flow. These are the guaranteed-rate buckets, the weights and the queues per flow.
- **How a switch is applied.**
  - A switch to a different configuration re-installs the scheduler: delete, reset, configure, add.
  - The packets queued at that moment are lost. They are counted as the switching cost.
  - An in-place change is used only where it is safe: weights, buckets, limits, or more queues.
  - Fewer queues in place would strand packets, so that case always re-installs.

## The three runs, about 1 hour each, 3 hours in total

1. **The trained agent with the shield,** shielded agent seed 0, chosen in advance (not picked after seeing results).
2. **The best single safe configuration in hindsight,** from the simulator's exhaustive evaluation on the test mixes.
3. **The baseline:** strict priority, 1 queue per class, arrival order, drop when full, no bucket.

## What is reported

- **Per period and per 10-second window:**
  - voice and gaming miss %, meaning lost or later than the delay budget;
  - best-effort delivered rate, and its median share of the link while it has packets waiting;
  - the gate, and the score.
- **Per period, with and without the first 60 s after a boundary.** Without it, only settled behaviour is counted.
- **For the agent:**
  - the configurations it ran in each period;
  - the number of switches;
  - the packets lost at switches.
- **Validity:**
  - sender lateness, and hidden socket drops (socket errors minus the scheduler's own drops: must be 0);
  - the meter finished;
  - the clock baseline drift over the run.

## Smoke tests done (14 Oct, 3 periods of 60 s)

- **First smoke test: two faults found.**
  - Six calls that were idle in the first period never arrived later. The UDP NAT mapping expires after 30 s without traffic. Fix: the UE sends a keep-alive every 5 s.
  - Voice was policed at the old call count for 20 s after the calls rose from 4 to 12. Fix: the session table gives the counts, and settings are re-applied at once at every session change.
- **Second smoke test,** with a test policy alternating between two configurations:
  - voice miss was 0.18 %, 0.08 % and 0.01 % per period, switches included;
  - hidden socket drops 0, and the meter finished;
  - clock baseline drift 0.76 ms;
  - settings were applied 0.24 s after a session change;
  - 5 switches lost 200–900 queued packets each.

Code: `scripts/rl/ps_agent/live_cont.py`. Results: `results/pktsched/live_cont/`.
