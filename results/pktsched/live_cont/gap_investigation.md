# Why the fixed WFQ run misses more on the testbed than the simulator predicted (14 Oct 2026)

**Question.** Live run 2 used one fixed configuration throughout: WFQ with delay-budget weights; 1 queue per flow, oldest head of line; arrival order; drop packets already past their deadline; no token bucket. In the overload periods, its gaming misses on the testbed were 2–5.5 pp higher than the simulator prediction that was frozen before the run. The baseline (strict priority, 1 queue per class, drop when full) matched within 0.18 pp.

Throughout this note, "**drops**" means packets thrown away inside the scheduler, either because the buffer was full or because the packet was already late. "**Late deliveries**" means packets that arrived at the phone, but after the 50 ms budget. "**Pieces**" are the 30-second simulator runs used for the frozen prediction.

Numbers: `results/pktsched/live_cont/gap_investigation/` (`summary.json`, `tb_delay_*.json`, `sim_*_pieces.json`, `sim_1pf_late_whole.json`, `tb_*.json`). Scripts: `gap_investigation/scripts/`. These scripts only report; no scheduler, simulator or analysis logic was changed. Nothing was run on the testbed; everything was read from the recorded run files.

## Answer
The gap is almost entirely **late deliveries in a narrow band from 50 to 52 ms**. Drops agree closely.

The deadline rule lets a packet leave the queue at up to exactly 50 ms of waiting. The simulator measures delay up to the moment a packet *starts* transmission. The testbed measures it at the phone, after transmission and the rest of the path. So on the testbed, every packet that left the queue just under 50 ms arrives a little over 50 ms.

Adding a constant **0.6–0.7 ms** to the simulator's delays reproduces the testbed's late percentage in every overload period (table). Transmitting a 1386-byte packet at 20 Mbit/s takes 0.55 ms; the remainder is path jitter.

With drop-when-full, the gaming queue's buffer keeps delays below about 48 ms. Almost no packets sit right at the edge, so the baseline does not show this effect.

| period (mix) | simulator drops % | testbed lost % | testbed late % | simulator: % of packets within 0.5 / 1.0 ms below 50 ms | extra delay that reproduces the testbed, ms |
|---|---|---|---|---|---|
| 3 (4 calls / 8 gaming, 0.8) | 3.01 | 3.02 | 0.92 | 0.66 / 1.65 | 0.63 |
| 4 (4/8, 0.95) | 14.84 | 15.14 | 2.84 | 2.05 / 4.98 | 0.63 |
| 5 (4/8, 1.05) | 21.00 | 21.19 | 1.99 | 1.54 / 3.56 | 0.61 |
| 9 (12/6, 0.8) | 13.63 | 13.69 | 5.43 | 3.80 / 8.64 | 0.67 |
| 10 (10/8, 0.85, one flow at 4×) | 1.32 | **4.04** | 2.17 | 1.53 / 4.90 | 0.60 |
| 12 (4/8, 0.9) | 9.62 | 9.63 | 3.28 | 2.08 / 5.44 | 0.68 |

- **Testbed late deliveries:** 100 % of them fall between 50 and 52 ms; none are later (`tb_delay_1pf.json`, histogram).
- **Baseline for comparison:** late deliveries are 0.00–0.15 % in the same periods. The simulator has 0.00–0.04 % of packets within 0.5 ms of the budget (`tb_delay_1pc.json`, `sim_1pc_tail_pieces.json`).

## Hypotheses
- **(a) The deadline rule drops more on the testbed. REFUTED.**
  - The gaming-class counters agree with the simulator over the same pieces. Example, period 4: buffer-full drops 13.22 % on the testbed vs 13.15 % in the simulator; late drops 1.92 % vs 1.69 %. Period 9: 8.40 % vs 8.47 %, and 5.30 % vs 5.16 %. Sources: `tb_live_fixed_1pf.json` (counter deltas from `monitor.txt.gz`, with re-install resets handled) and `sim_1pf_late_pieces.json`.
  - Per-period loss on the well-behaved gaming flows matches within 0.3 pp (table), except period 10 (below).
- **(b) Warm-up artefact from the 30-second pieces. REFUTED.**
  - One continuous simulation per period (295 s, with a 5-s warm-up) gives drops within 0.3 pp of the pieces. For example: period 4, 15.05 vs 14.84; period 9, 13.73 vs 13.63. The share of packets near the deadline is also unchanged (`sim_1pf_late_whole.json`).
- **(c) The deadline is measured from a different moment on the real scheduler than in the simulator. REFUTED as stated, but the real cause is next to it.**
  - The real scheduler sets deadline = enqueue time + delay budget and drops at dequeue if now > deadline (`bpfsched/pktsched.bpf.c` lines 351 and 687). This is identical to the simulator (`pktsched/sim.py` `_deadline`, `edf_drop`).
  - The difference is in how delay is *scored*:
    - the simulator scores dequeue − arrival, which stops before transmission;
    - the testbed scores one-way delay at the phone minus a baseline. The baseline is the minimum one-way delay per 10 s over all flows, usually a small voice packet. So the testbed score also includes the gaming packet's own transmission time (about 0.5 ms more than a voice packet's) plus path jitter.
  - **Supported:** a single offset of 0.60–0.68 ms explains all six periods.
- **Period 10, heavy flow, extra loss. Not explained (untested cause).**
  - The extra 2.7 pp of loss on the testbed comes from one well-behaved flow, fid 4: 28.4 % dropped on the testbed vs 9.3 % in the simulator. The other six well-behaved flows lose 0 in both. The heavy flow (fid 1) loses 25.2 % on the testbed vs 27.6 % in the simulator (`scripts/p10flow.py` output).
  - In the simulator, every flow has its own queue in every piece (`scripts/p10q.py`). So fid 4's loss there comes from the shared class buffer limit, which applies across the class when frames exceed a single queue's limit.
  - On the testbed, the queue count was raised in place from 6 to 8 at the start of this period. That change keeps the old flow-to-queue assignments and per-queue flow counts. This is a candidate cause but was not tested, because the testbed's queue map was not recorded.
- **Agent run, period 9 (6.8 pp gap). Mostly the same effect, partly unexplained.**
  - Drops: 14.68 % on the testbed vs 14.48 % simulated, including about 0.4 % lost at switches.
  - Late deliveries: 8.52 % on the testbed vs 1.93 % in the simulator. Adding the 0.5 ms offset in the simulator gives 5.53 %.
  - The remaining about 3 pp are late deliveries above 52 ms (2.3 % of packets, `tb_delay_agent.json`). A deadline-dropping queue cannot produce those. They come from the stretches running the drop-when-full configuration, from re-install transients, or from the simulator assigning one configuration to each 30-s piece although the agent switched 5 times in this period. Not separated further.

## What this means
- **The simulator predicts losses on the testbed well**, including under drop-late.
- **It scores delay about 0.6 ms more leniently than the testbed's end-to-end measurement.** That matters only for configurations that pile packets up just under the budget, which is exactly what drop-late does.
- **This is a measurement-definition difference, not a scheduler mismatch.** It biases the comparison in favour of drop-late configurations in the simulator, and therefore in the agent's training table. The baseline (drop-when-full) is unaffected.
- **Options, not applied (no tuning after the fact):**
  - score the simulator's delay at the end of transmission (dequeue + L/C) plus a path allowance;
  - or set the drop-late deadline to the budget minus about 1 ms.
- **The same pattern appears in the 13 Oct coverage campaign.** Drop-late WFQ rows show the testbed up to 3.6 pp above the simulator, while drop-when-full rows match within 0.2 pp (`testbed2/coverage_summary.json`).
