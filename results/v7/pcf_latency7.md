# PCF-to-UPF policy propagation delay on the testbed (4 Nov 2026)

Two legs, each from the core's own millisecond log timestamps (all pods and the sending host share one clock; host-side send time includes the HTTP/2 client's process start, a few ms).

| leg | what is timed | samples | median | p95 | max |
|---|---|---|---|---|---|
| A: N5 request -> PCF -> SMF | application-function POST (host) to the SMF's QoS-flow binding log line | 30 | 6.4 ms | 8.2 ms | 14.8 ms |
| B: SMF -> UPF -> SMF (N4) | PFCP Session Modification request sent to response received (UPF installs the rules before answering) | 60 | 1.0 ms | 2.0 ms | 3.0 ms |

Limits: the stock PCF cannot add a fifth QoS flow to these sessions (the SMF logs `QosFlow Overflow[4]` after the binding), so leg A ends at the SMF's binding and leg B is taken from the modifications the SMF performed when the sessions' dedicated flows were set up; the two legs are therefore measured on different triggers and added, not measured as one chain. The effect in traffic (the UPF applying a new rate) was not measured. The RL-UPF install, for comparison, is the harness's own re-install: 0.12 to 0.13 s per change in the decision logs, plus the queue flush.
