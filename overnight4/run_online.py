#!/usr/bin/env python3
"""Route 1 runner with two backends. SimBackend replays the frozen tables (overnight4/online4.py). TestbedBackend is a
documented stub for Tony's live run: it must install a setup on the UPF, read the UPF counters, and score the last 10-s
window under the core20 SLA; the hybrid agent (contextual Thompson sampling over the family F with bootstrapping to R*
and the safe fallback) is the same object in both cases.
Usage: python3 overnight4/run_online.py sim  --gap G1:1.0 --schedule 0 --seed 0
       python3 overnight4/run_online.py testbed --minutes 60      (stub: raises NotImplementedError until wired)"""
import argparse
import json
import os
import sys
import time

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, ROOT)
import overnight4.online4 as O4                                    # noqa: E402


class SimBackend:
    """replays the frozen test tables: one decision = one random B-seed outcome of the installed setup on the current mix"""

    def __init__(self, source, schedule, seed, gap):
        self.sess = O4.Session(source, schedule, seed, gap)

    def observe(self):
        return self.sess.obs()

    def install_and_score(self, arm, obs):
        return self.sess.step(arm, obs)

    def rstar(self):
        return self.sess.rstar()

    def done(self):
        return self.sess.t >= self.sess.H


class TestbedBackend:
    """STUB for the live UPF (never run tonight). Wire these three calls to the existing controller
    (scripts/rl/ps_agent/live_cont.py: settings_for / reinstall_script for install, window_rates + estimate for the
    counters, and the per-window late-or-lost + best-effort delivered accounting for the score).
      install(setup)        -> apply the configuration id on the UPF (psctl), return when active
      read_counters()       -> per-flow offered rates since the last session change -> the 8-number state
      score_window()        -> core20 SLA score of the last 10-s window: -gaming late-or-lost % - 20 x BE shortfall - 100 x [voice > 1 %]
    Decisions every 10 s; the agent, family F, R* and the fallback are unchanged from the simulator runs."""

    def __init__(self, family, rstar_fn):
        self.F, self.rstar_fn = family, rstar_fn
        self.prev = None

    def install(self, setup):
        raise NotImplementedError("wire to live_cont.settings_for + reinstall_script (see overnight4/live_run_checklist.md)")

    def read_counters(self):
        raise NotImplementedError("wire to live_cont.window_rates + estimate(sessions=True)")

    def score_window(self):
        raise NotImplementedError("wire to the live meter's per-window late-or-lost and best-effort delivered")

    def observe(self):
        return np.asarray(self.read_counters(), np.float32)

    def install_and_score(self, arm, obs):
        setup = self.F[arm]
        if setup != self.prev:
            self.install(setup); self.prev = setup
        time.sleep(10.0)
        return float(self.score_window()), False

    def rstar(self):
        return -1                                                  # R* arm from the current estimate: implement with rules4.feats

    def done(self):
        return False


def run(backend, seed, h=360, log_path=None):
    W = O4.world()
    ag = O4.Hybrid(len(W["F"]), np.random.default_rng(seed))
    hp = os.path.join(O4.ONL, "hybrid_tuned.json")
    if os.path.exists(hp):
        t = json.load(open(hp)); ag = O4.Hybrid(len(W["F"]), np.random.default_rng(seed), strength=t["strength"], margin=t["margin"])
    rewards = []
    for t in range(h):
        if backend.done():
            break
        o = backend.observe()
        a, pri = ag.pick(o, backend.rstar())
        r, done = backend.install_and_score(a, o)
        ag.update(o, a, r, pri)
        rewards.append(r)
        if log_path:
            with open(log_path, "a") as fh:
                fh.write(json.dumps(dict(t=t, arm=a, setup=W["F"][a], reward=r, obs=[float(x) for x in o])) + "\n")
    return rewards


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("backend", choices=["sim", "testbed"])
    ap.add_argument("--gap", default="G0"); ap.add_argument("--source", default="S1"); ap.add_argument("--schedule", type=int, default=0); ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--minutes", type=int, default=60)
    a = ap.parse_args()
    if a.backend == "sim":
        be = SimBackend(a.source, a.schedule, a.seed, a.gap)
        r = run(be, a.seed)
        print(f"sim: {len(r)} decisions, mean reward {np.mean(r):.2f}, cumulative regret {np.sum(be.sess.log['regret']):.1f}")
    else:
        W = O4.world()
        be = TestbedBackend(W["F"], None)
        run(be, a.seed, h=6 * a.minutes, log_path=os.path.join(O4.ONL, "live_run.jsonl"))
