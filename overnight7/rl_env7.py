#!/usr/bin/env python3
"""Gymnasium environment for deep RL on the UPF scheduler (4 Nov 2026). A real MDP with non-stationary traffic:

Episode = a story of SEGMENTS segments of SEG_S seconds each. Per episode: random class shares (Dirichlet), random flow
counts of the eight classes (at most 24 flows), a heavy gaming flow in about a third of episodes; the guaranteed rates are
fixed for the episode (the rates at intensity 1.0). Per segment: a random intensity (0.5 to 1.5). The simulator runs the
whole episode as one continuous run: queue contents, the installed configuration and the flush at every configuration
change carry over between the 10-s decisions. No reward table exists for such states (they include queue contents and
history), so nothing can be labelled; the agent learns only from the reward of what it installs.

Observation (48 numbers): the 19 traffic features of the policy state (from the last window's measured rates), the installed
configuration as 21 one-hot setup features, queued bytes per class (8, in 1e5-byte units).
Action: MultiDiscrete([8, 4, 4, 2, 3]) = queue layout, inner rule, outer rule, drop rule, bucket placement (528 valid
combinations; for the one-queue-per-class layout the inner rule is ignored). PCF mode: MultiDiscrete([4, 2]) = outer rule,
flow buckets or none, with the PCF-reachable layout (one queue per class, drop when full).
Reward: 1 - P / 315 for the window after the action (P = SLA penalties plus 0.2 x the summed late-or-lost %)."""
import os
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, ROOT)
import gymnasium as gym                                            # noqa: E402
from gymnasium import spaces                                       # noqa: E402
import overnight7.fqi_env as E                                     # noqa: E402
import overnight7.multi as M                                       # noqa: E402
import overnight7.train7 as T7                                     # noqa: E402

SEG_S = 120.0
SEGMENTS = 4                                                      # 8-minute stories (4 Nov 16:05: 12-minute ones cost 1.2 GB per environment)
STEPS_PER_SEG = int(SEG_S / E.DECIDE_S)
ELASTIC = ("gaming", "cvideo", "bvideo", "tcp", "igame")
LAYOUTS, INNERS, OUTERS, DROPS, TBS = T7.LAYOUTS, T7.INNERS, T7.OUTERS, T7.DROPS, T7.TBS


def cid_of(a):
    """MultiDiscrete action -> configuration id"""
    lay, inn, out, drop, tb = (int(x) for x in a)
    layout = LAYOUTS[lay]
    inner = "-" if layout == "1pc" else INNERS[max(1, inn)]
    o = OUTERS[out]
    outer, _, wfq = o.partition("-")
    return M.S.cid(layout, inner, outer, wfq or None, "FIFO", DROPS[drop], TBS[tb])


def cid_of_pcf(a):
    out, tb = (int(x) for x in a)
    o = OUTERS[out]
    outer, _, wfq = o.partition("-")
    b = os.environ.get("PCF_BASE", "1pc|-|SP|FIFO|tail|none").split("|")   # 27 Nov 2026: base queues / inner rule / drop rule (see dqn7.PCF_BASE)
    return M.S.cid(b[0], b[1], outer, wfq or None, "FIFO", b[4], ("none", "flow")[tb])


def sample_story(rng, segments=SEGMENTS, hard=False):
    """hard=True (4 Nov): the regime where the controller matters: intensity 1.0 to 1.4 every segment, a heavy gaming
    flow in 70 % of stories, shares drawn towards gaming and the two video classes"""
    while True:
        sh = rng.dirichlet([3.0, 3.0, 3.0, 1.0, 1.0] if hard else [2.0, 2.0, 2.0, 1.0, 1.0])
        shares = {k: float(v) for k, v in zip(ELASTIC, sh)}
        counts = dict(ptt=int(rng.integers(0, 3)), voice=int(rng.integers(2, 7)), gaming=int(rng.integers(1, 6)), cvideo=int(rng.integers(1, 4)),
                      bvideo=int(rng.integers(1, 4)), tcp=int(rng.integers(1, 3)), igame=int(rng.integers(1, 4)), be=3)
        if sum(counts.values()) <= 24:
            break
    heavy = float(rng.uniform(1.8, 3.0)) if (counts["gaming"] >= 2 and rng.random() < (0.7 if hard else 0.35)) else None
    rhos = [float(rng.uniform(1.0, 1.4) if hard else rng.uniform(0.5, 1.5)) for _ in range(segments)]
    return shares, counts, heavy, rhos


class UpfEnv(gym.Env):
    metadata = {"render_modes": []}

    def __init__(self, seed=0, pcf=False, segments=SEGMENTS, seg_s=SEG_S, stories=None, start_cid=None):
        super().__init__()
        self.rng = np.random.default_rng(seed)
        self.pcf = pcf
        self.segments, self.seg_s = segments, seg_s
        self.stories = stories                                     # fixed list of (shares, counts, heavy, rhos) for evaluation, or None
        self.story_i = 0
        self.action_space = spaces.MultiDiscrete([4, 2]) if pcf else spaces.MultiDiscrete([8, 4, 4, 2, 3])
        self.observation_space = spaces.Box(low=-1.0, high=50.0, shape=(19 + 21 + 8,), dtype=np.float32)
        self.start_cid = start_cid or (cid_of_pcf((0, 0)) if pcf else "1pf|OHOL|WFQ-pdb|FIFO|late|none")   # PCF: SP, no bucket on its base
        self.env = None
        self.rates = {}

    def _obs(self):
        s = self.env.observe(self.rates)                           # 19 + 5 + 8
        return np.asarray(list(s[:19]) + T7.setup_feats(self.env.cid) + list(s[24:]), dtype=np.float32)

    def reset(self, seed=None, options=None):
        if seed is not None:
            self.rng = np.random.default_rng(seed)
        if self.stories:
            shares, counts, heavy, rhos = self.stories[self.story_i % len(self.stories)]
            self.story_i += 1
        else:
            shares, counts, heavy, rhos = sample_story(self.rng, self.segments)
        import overnight7.live7 as V
        rep = int(self.rng.integers(1, 1_000_000))
        mx0 = M.mix(shares, rhos[0], counts, heavy, label="story")
        rows, sched0 = [], None
        for i, rho in enumerate(rhos):
            mx = M.mix(shares, rho, counts, heavy, label=f"story-{i}")
            t0, t1 = i * self.seg_s, (i + 1) * self.seg_s
            sched = [V.seg_schedule(f, t0, t1, rep, i) for f in mx["flows"]]
            if i == 0:
                sched0 = sched
            rows += E.rows_of(mx, sched, t0, t1)
        rows.sort(key=lambda r: (r[0], r[1], r[4]))
        self.env = E.Env(mx0, sched0, rep, rows=rows)
        self.n_steps = self.segments * STEPS_PER_SEG
        self.k = 0
        self.rates = {}
        self.env.reset(self.start_cid)
        self.info_story = dict(shares=shares, counts=counts, heavy=heavy, rhos=rhos)
        return self._obs(), {}

    def step(self, action):
        cid = cid_of_pcf(action) if self.pcf else cid_of(action)
        r, s, done_seg, info = self.env.step(cid)
        self.k += 1
        self.rates = {}                                            # observe() recomputes rates from the window inside step; keep what env returned
        self.rates = self._rates_from_state(s)
        terminated = self.k >= self.n_steps
        truncated = False
        return self._obs(), float(r), terminated, truncated, dict(penalty=info["penalty"], flushed=info["flushed"], cid=cid)

    def _rates_from_state(self, s):
        return self.env._last_rates if hasattr(self.env, "_last_rates") else {}


# fqi_env.Env.step computes the window rates internally for the next state; expose them for the gym wrapper
_orig_step = E.Env.step


def _step_keep_rates(self, cid):
    n_fl = self._swap(cid) if cid != self.cid else 0
    t0, t1 = self.t, self.t + E.DECIDE_S
    self._advance(t1)
    self.t, self.k = t1, self.k + 1
    g, rates = self.window_metrics(t0, t1)
    self._last_rates = rates
    pen = -M.score_sla(g) if all(n in g for n in M.SCORED) else E.P_MAX
    r = 1.0 - pen / E.P_MAX
    done = self.k >= E.NDEC
    s2 = self.observe(rates)
    return r, s2, done, dict(penalty=pen, flushed=n_fl, groups=g, score7=(M.score7(g) if all(n in g for n in M.SCORED) else float("nan")))


E.Env.step = _step_keep_rates


def held_out_stories(n=20, seed=9901, hard=False):
    rng = np.random.default_rng(seed + (7 if hard else 0))
    return [sample_story(rng, hard=hard) for _ in range(n)]
