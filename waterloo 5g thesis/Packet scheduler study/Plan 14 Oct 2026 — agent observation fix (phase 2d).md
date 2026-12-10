# Plan 14 Oct 2026: agent observation fix (phase 2d)

Related: [[Continuous live run — results 14 Oct 2026]] · [[Plan 14 Oct 2026 — simulator offset and live repetition 2]] · [[Packet scheduler — glossary]]

Written at about 13:45 on 14 Oct, before any phase-2d training or testbed run.

## What the user asked
"what i want in terms of results is the agent changing the configurations based on traffic like the same conclusion as last week, is this true? if not why? if there are issues with our code we need to fix them"

## What was found (live reps 1 and 2)
- **The agent does change configuration with the traffic, but it also changes inside periods where the traffic mix does not change.** It made 44 and 59 switches per hour, often 4–6 different configurations in one 5-minute period.
- **Cause: a mismatch between training and the live run (a code issue).**
  - In training, the agent observed the **exact nominal mix**: the rates the scenario was built with.
  - Live, it observes rates **measured over the last 30 s**, and the heavy-flow test uses the last 60 s.
  - Over 30 s, the video traces of "equal" gaming flows differ by up to ×5 (0.5–2.8 Mbit/s), although over the whole period each flow averages its nominal rate.
- **The consequences:**
  - the measured gaming load swings, for example 0.52–0.98 in a period whose true load is 0.80;
  - the heavy-flow flag fires when there is no heavy flow, for example in 15 of 30 decisions in period 11 of rep 2;
  - the agent then picks configurations meant for a heavy flow (a token bucket per flow), which drops packets of normal flows above their guaranteed rate: period 11 lost 7.25 pp.
- **Checked offline on the recorded counters** (`ps_agent/replay_estimator.py`):
  - replaying the live rule reproduces the run exactly (59 switches);
  - averaging since the last session change alone cuts this to 36 switches and removes the false heavy flag in period 11, but it remains in the first ~100 s of other periods.

## The fix (one factor: what the agent observes)
1. **Live estimator.** The observation uses the traffic since the last session change. The PCF knows when QoS flows are set up or released, so this uses no information the live system would not have. Environment variable `LIVE_OBS_MODE=session`; the old rule stays the default.
2. **Training on the same observation.**
   - For every training mix, 5 minutes of traffic are generated exactly as in the live run.
   - The observation is computed at every decision time (10, 20, …, 290 s) with the live estimator's own code (`ps_agent/obs_samples.py`).
   - The offline observations match the testbed's counter-based ones to about 0.001, with the same heavy flag in 116 of 116 decisions checked.
   - During training, each step shows the agent one of these observations for the drawn mix, at a random seed and decision time.
3. **Everything else unchanged:**
   - the score table (`phase2c/train_table.csv.gz`, simulator without the 0.65 ms correction, so only one factor changes);
   - the 528 configurations, the reward, the shield, PPO settings, 5 seeds × with and without the shield, the confirmation rule (2 equal picks in a row).

## How it is judged (decided before the results)
- **Simulator, live-style evaluation** (`ps_agent/phase2d_eval.py`):
  - test mixes × seeds 1–10, observations every 10 s as the live controller sees them;
  - mean regret against the best configuration per mix, gate-failure time, switches per period;
  - old agents (phase 2c) against new agents (phase 2d).
- **Offline replay on the recorded live counters** of reps 1 and 2: switches, and configurations per period.
- **Testbed:** a live hour on rep-1 and rep-2 traffic for the new agent with shield, seed 0 (seed fixed in advance, as before), with `LIVE_OBS_MODE=session`. These run after the stock-UPF baseline runs end (about 15:25).
- **Success means** fewer switches, no false heavy-flow reactions, and fewer gaming misses than the best single safe configuration on both repetitions, with 0 gate failures.

## Choices not asked for (flagged)
- The first pick of a period is applied at once in the simulator evaluation. Live, it needs 2 equal picks. This makes the simulator evaluation slightly optimistic.
- The training table without the 0.65 ms correction is kept, to change one factor at a time.
