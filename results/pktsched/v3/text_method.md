## 2. How the study was run

### 2.1 Words used in this report

- **Link.** The connection from the 5G core's user-plane node to the base station. Our scheduler decides the order in which packets leave on it. Its rate is 20 Mbit/s, except in the voice-heavy tests, where it is 6 Mbit/s.
- **Class.** Each packet belongs to one of three classes: voice, gaming or best-effort. Best-effort means ordinary data with no promise.
- **Flow.** The stream of packets to one phone. A voice flow is one call. A gaming flow is one cloud-gaming video stream.
- **Guaranteed rate.** The rate the network promises a voice or gaming flow: 0.128 Mbit/s per voice call and 2.2 Mbit/s per gaming flow. Best-effort flows have none.
- **Delay budget.** The longest a packet may wait and still be useful: 100 ms for voice, 50 ms for gaming and 300 ms for best-effort. These are the values of the 3GPP standard (TS 23.501, Table 5.7.4-1).
- **Late.** A packet that arrived after its delay budget. **Lost.** A packet that never arrived, or arrived more than 5 s after it was sent. **Missed.** Late or lost.
- **Delivered rate.** The application data that arrived, in Mbit/s, over the 30 measured seconds.
- **Configuration.** One full setting of the scheduler. It has five stages, and every configuration in this report is named by all five:
  1. **Outer rule.** It decides which class sends next.
     - *Strict priority*: voice first, then gaming, then best-effort.
     - *Weighted fair queueing* (WFQ): each class gets a fixed share of the link when several classes have packets waiting.
     - *Earliest deadline first across classes*: the class whose next packet has the earliest deadline sends first.
  2. **Queues.** Each class has 1 queue, 4 queues, or 1 queue per flow. With more than one queue, a **dispatch rule** picks the queue for an arriving packet, and an **inner rule** picks which queue of the class sends next.
     - Dispatch rules: round robin, join the shortest queue counted in packets, join the shortest queue counted in bytes. Each rule is applied to every packet ("per packet") or once per flow ("per flow").
     - Inner rules: round robin, largest queue first, oldest head of line (the queue whose first packet has waited longest).
  3. **Order inside a queue.**
     - *Arrival order.*
     - *Earliest deadline first*, with deadline = the time the packet was sent + its delay budget.
     - *Virtual clock*: each flow's packets are spaced at the flow's guaranteed rate, and the queue is sorted by that spacing.
  4. **Drop policy.**
     - *Drop when the buffer is full.*
     - *Drop packets already past their deadline* (checked when the packet reaches the front of the queue).
     - *Random early detection* (RED): drop arriving packets with a probability that grows with the average queue length.
     - *Controlled delay* (CoDel, RFC 8289): drop when packets have waited more than 5 ms for longer than 100 ms.
  5. **Token bucket.** A meter that drops packets above a set rate. It is placed per flow, per class, or once for the whole link, or there is none. A packet passes if the bucket holds enough tokens. Tokens refill at the set rate up to the bucket's depth.
- **Baseline.** The simplest configuration: strict priority; 1 queue per class, no dispatch rule, no inner rule; arrival order; drop when the buffer is full; no token bucket.

### 2.2 Traffic and test points

- Every run lasts 35 s. The first 5 s are a start-up phase; the next 30 s are measured. Voice calls send 50 packets per second. Gaming flows replay a recorded cloud-gaming video trace at 60 frames per second. Best-effort flows send at random times.
- **Gaming load sweep.** 4 voice calls; 8 gaming flows offering together 0.7, 0.8, 0.9 or 1.1 × the link rate; 6 best-effort flows. Best-effort brings the total offered traffic to 1.1 × the link, so best-effort always has packets waiting. Each gaming flow sends 0.68, 0.80, 0.91 and 1.25 × its guaranteed rate at these four loads. The 1.1 point is the overload reference.
- **Misbehaving flow.** The same, but one gaming flow sends 2 × (or 4 ×, the overload reference) its guaranteed rate and the other 7 send 0.8 × theirs. In these tests "gaming" means the 7 normal flows; the misbehaving flow is reported apart.
- **Reps.** A rep is one fixed traffic pattern from a fixed random seed. Every configuration is run on the same reps, so two configurations are always compared on identical traffic ("paired").

### 2.3 How configurations are ranked (fixed before any run)

At each test point:

1. A configuration **fails** if voice misses more than 1 % of its packets (the 3GPP loss target for voice). It also fails if best-effort, while it has packets waiting, gets less than 5 % of the link (starvation).
2. Passing configurations are ranked by the **score** = voice miss % + gaming miss %. Lower is better.
3. Best-effort is judged by its delivered rate. It is shown in every table.
4. Two configurations **differ** only if two things hold. First, the 95 % interval of their mean paired difference must exclude zero. Second, the difference must be at least 0.5 percentage points. The **95 % interval** is the mean difference over the reps ± t × standard deviation / √(number of reps). Each table gives the number of reps behind every row.

### 2.4 Simulator first, then testbed

- A simulator applies the same rules to the same traffic. All 110 combinations of queue setup, dispatch rule, inner rule and outer rule were simulated with 10 reps at 10 test points.
- Configurations that the simulator could not tell apart were grouped. Only one member of each group went to the testbed. Five more configurations were sent to the testbed to check whether the simulator's groups hold there too.
- On the testbed every configuration got 2 reps (a few got 3). The plan's 5 reps were dropped on request.
- For queue setup and outer rule, the testbed is the evidence. For token bucket, order and drop policy, and traffic mixes, the simulator (10 reps) is the main evidence, and short testbed checks (2 reps) confirm it. Each table names its source.
