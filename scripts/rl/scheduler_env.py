#!/usr/bin/env python3
"""
scheduler_env.py — choosing the PIPELINE (admission x outer x inner scheduler) as a decision process.

Every `period_s` (5 s, the PCF's cadence) a controller picks one of the grid's 54 pipelines
(scheduler_grid.pipelines(): admission in {none, yellow} x scheduler.catalogue()); the live Pipeline switches the
scheduler and the admission stage in place, keeping queues and buckets.

  obs (23): class shares (voice/gaming/BE) and UE count; last window's load (offered / link); gaming loss, delay/PDB,
            peak-to-mean; best-effort delivered share, worst-second share, peak-to-mean; worst-UE SLA margin; class
            backlog fractions; the current pipeline (outer one-hot, inner one-hot, yellow, floor).
  action  Discrete(54)
  reward  gbr_worst_ue + LAMBDA * be_frac - starve_pen * max(0, STARVE_MIN - be_starve) / STARVE_MIN
          (starve_pen = 0 is the unconstrained objective the grid's oracle used; 1 penalises starving best-effort)

Traffic: cells drawn from traffic_model.MODELS (a subset for training, the rest held out).
Baselines with the same loop: FixedPipeline, LookupPipeline (per traffic model — privileged: it is told the model),
and the per-episode brute-force best fixed pipeline (the oracle of a fixed choice).
"""
from __future__ import annotations
import numpy as np

from admission import AdmissionConfig
from admission_env import Pipeline
from scheduler_grid import pipelines, _admission, SCHEDS, outer_family
from traffic_model import MODELS

LAMBDA = 0.25
STARVE_MIN = 0.05
PIPES = pipelines()                                  # [(name, admission, sched name)]
PIPE_NAMES = [p[0] for p in PIPES]
N_ACT = len(PIPES)
HELDOUT = ("voice-heavy", "gaming heavy hitter")
TRAIN_MODELS = tuple(m for m in MODELS if m not in HELDOUT)


def pipe_parts(name):
    """'yellow|pq-vgb/wrrx3' -> ('yellow', 'pq-vgb', 'wrr', 3); inner fifo -> 1 queue; no suffix -> None (one per UE)."""
    a, s = name.split("|")
    outer, inner = s.split("/")
    base, _, k = inner.partition("x")
    return a, outer, base, (1 if base == "fifo" else (int(k) if k else None))


def project_queues(name, K):
    """The pipeline closest to `name` that keeps K queues per class (the queue count is fixed after the first decision):
    K = 1 -> inner fifo; K > 1 -> same inner rule (fifo becomes round robin over the K queues)."""
    a, outer, base, _ = pipe_parts(name)
    if K == 1:
        return f"{a}|{outer}/fifo"
    base = "wrr" if base == "fifo" else base
    return f"{a}|{outer}/{base}{'x' + str(K) if K else ''}"


def pipe_features(name):
    a, s = name.split("|")
    of = outer_family(s)
    inner = s.split("/")[-1]
    return [of == "fifo", of == "wrr", of == "pq", inner == "fifo", inner == "wrr", inner == "pq", a == "yellow", "floor" in s]


def observe(cell, row, pname, queues=False):
    nv, ng, nn = cell.mix
    n = nv + ng + nn
    link_app = cell.capacity_mbps() * 512 / 576
    offered = sum(row[f]["tx_mbps"] for f in ("voice", "gaming", "nongbr"))
    g, b = row["gaming"], row["nongbr"]
    bf = row["backlog_frac"]
    x = [nv / n, ng / n, nn / n, n / 15.0, offered / max(1e-6, link_app),
         min(1.0, g["loss_frac"] * 5), min(4.0, g["delay_ms"] / 50.0), min(5.0, g.get("peak_to_mean", 1.0) / 5.0),
         row["be_frac"], row.get("be_starve", 1.0), min(5.0, b.get("peak_to_mean", 1.0) / 5.0),
         row.get("gbr_worst_ue", row["gbr_score"]), bf.get("voice", 0.0), bf.get("gaming", 0.0), bf.get("be", 0.0)]
    x += [float(v) for v in pipe_features(pname)]
    if queues:                                           # the current queue count per class: 1..4 -> k/5, one per UE -> 1
        k = pipe_parts(pname)[3]
        x.append(1.0 if k is None else k / 5.0)
    return np.asarray(x, dtype=np.float32)


def reward(row, starve_pen):
    pen = starve_pen * max(0.0, STARVE_MIN - row.get("be_starve", 1.0)) / STARVE_MIN
    return row["gbr_worst_ue"] + LAMBDA * row["be_frac"] - pen


class Controller:
    """Common interface: reset(cell, model_name) then act(cell, row) -> pipeline name."""
    def reset(self, cell, model_name=None):
        pass


class FixedPipeline(Controller):
    def __init__(self, name):
        self.name = name

    def act(self, cell, row):
        return self.name


class LookupPipeline(Controller):
    """Per traffic model: the grid's best fixed pipeline for that model (privileged: it is told which model)."""
    def __init__(self, table: dict, default: str):
        self.table, self.default, self.name = table, default, default

    def reset(self, cell, model_name=None):
        self.name = self.table.get(model_name, self.default)

    def act(self, cell, row):
        return self.name


class FeedbackPipeline(Controller):
    """A hand-written REACTING rule (no learning): run the fixed winner (strict priority, fastest protection); when
    best-effort's worst second in the last window falls below `trigger`, switch to the same design WITH the 10% floor;
    go back to the winner after `hold` windows (probe = True) or never (latch). Optionally leave the floor early when the
    guaranteed classes suffer under it (`sla_exit`: worst-UE score below this while best-effort is comfortable)."""
    def __init__(self, base="yellow|pq-vgb/fifo", safe="yellow|pq-vgb-floor/fifo", trigger=STARVE_MIN, hold=3,
                 probe=True, sla_exit=None, name="feedback", start="base", hyst=False, sla_need=0.98, up=0.25):
        self.base, self.safe, self.trigger, self.hold, self.probe, self.sla_exit, self.label = base, safe, trigger, hold, probe, sla_exit, name
        self.start, self.hyst, self.sla_need, self.up = start, hyst, sla_need, up
        self.cur, self.k = (base if start == "base" else safe), 0

    def reset(self, cell, model_name=None):
        self.cur, self.k = (self.base if self.start == "base" else self.safe), 0

    def act(self, cell, row):
        starve = row.get("be_starve", 1.0)
        if self.hyst:
            # two-way hysteresis: protect best-effort by default; escalate to full priority only when a guaranteed UE
            # is below its SLA AND best-effort has headroom; fall back as soon as best-effort nears starvation
            if self.cur == self.safe and row.get("gbr_worst_ue", 1.0) < self.sla_need and starve > self.up:
                self.cur = self.base
            elif self.cur == self.base and starve < self.trigger:
                self.cur = self.safe
            return self.cur
        if self.cur == self.base:
            if starve < self.trigger:
                self.cur, self.k = self.safe, 0
        else:
            self.k += 1
            if self.sla_exit is not None and row.get("gbr_worst_ue", 1.0) < self.sla_exit and starve > 3 * self.trigger:
                self.cur, self.k = self.base, 0
            elif self.probe and self.k >= self.hold:
                self.cur, self.k = self.base, 0
        return self.cur


FEEDBACK_VARIANTS = {
    "fb_latch": dict(probe=False),
    "fb_probe3": dict(probe=True, hold=3),
    "fb_probe6": dict(probe=True, hold=6),
    "fb_latch_slaexit": dict(probe=False, sla_exit=0.9),
    "fb_probe3_noyellow": dict(probe=True, hold=3, base="yellow|pq-vgb/fifo", safe="none|pq-vgb-floor/fifo"),
    "fb_latch_trig10": dict(probe=False, trigger=0.10),
    # second round (after seeing that the yellow-tier floor protects only green traffic): safe design WITHOUT the yellow tier
    "fb_latch_noyellow": dict(probe=False, safe="none|pq-vgb-floor/fifo"),
    "fb_early_noyellow": dict(probe=False, trigger=0.20, safe="none|pq-vgb-floor/fifo"),
    "fb_hyst": dict(hyst=True, start="safe", trigger=0.10, up=0.25, safe="none|pq-vgb-floor/fifo"),
    "fb_hyst_early": dict(hyst=True, start="safe", trigger=0.20, up=0.40, safe="none|pq-vgb-floor/fifo"),
}


class AgentController(Controller):
    def __init__(self, model, deterministic=True, queues=False):
        self.model, self.det, self.queues = model, deterministic, queues
        self.cur, self.K = "none|wrr1-1-1/wrr", "unset"

    def reset(self, cell, model_name=None):
        self.cur, self.K = "none|wrr1-1-1/wrr", "unset"

    def act(self, cell, row):
        a, _ = self.model.predict(observe(cell, row, self.cur, self.queues), deterministic=self.det)
        self.cur = PIPE_NAMES[int(a)]
        if self.queues:
            if self.K == "unset":
                self.K = pipe_parts(self.cur)[3]
            else:
                self.cur = project_queues(self.cur, self.K)
        return self.cur


def apply(pipe: Pipeline, cell, name):
    a, s = name.split("|")
    adm = _admission(cell, a)
    pipe.set_sched(SCHEDS[s])
    pipe.set_admission(adm)


def run_controller(cell, ctrl, seed=0, period_s=5.0, steps=12, warm_steps=1, model_name=None, starve_pen=1.0):
    """-> dict of means over scored steps: gbr_worst_ue, be_frac, be_starve (min), reward, and the pipelines used."""
    first = "none|wrr1-1-1/wrr"
    pipe = Pipeline(cell, _admission(cell, "none"), seed=seed, sched=SCHEDS[first.split("|")[1]])
    ctrl.reset(cell, model_name)
    row = pipe.advance(period_s)
    out, used = [], []
    for k in range(steps):
        name = ctrl.act(cell, row)
        apply(pipe, cell, name)
        row = pipe.advance(period_s)
        used.append(name)
        if k >= warm_steps:
            out.append((row["gbr_worst_ue"], row["be_frac"], row["be_starve"], reward(row, starve_pen)))
    a = np.array(out)
    return dict(gbr_worst_ue=float(a[:, 0].mean()), be_frac=float(a[:, 1].mean()), be_starve=float(a[:, 2].min()),
                reward=float(a[:, 3].mean()), used=used)


try:
    import gymnasium as gym
    from gymnasium import spaces

    class SchedulerEnv(gym.Env):
        metadata = {"render_modes": []}

        def __init__(self, seed=0, models=TRAIN_MODELS, period_s=5.0, steps_per_episode=12, starve_pen=1.0, loss_floor_max=0.0,
                     queues=False):
            super().__init__()
            self.queues = queues
            self.rng = np.random.default_rng(seed)
            self.models, self.period_s, self.T, self.starve_pen = tuple(models), period_s, steps_per_episode, starve_pen
            self.loss_floor_max = loss_floor_max
            self.action_space = spaces.Discrete(N_ACT)
            self.observation_space = spaces.Box(low=-1.0, high=6.0, shape=(24 if queues else 23,), dtype=np.float32)

        def reset(self, *, seed=None, options=None):
            if seed is not None:
                self.rng = np.random.default_rng(seed)
            m = self.models[int(self.rng.integers(len(self.models)))]
            self.cell = MODELS[m].sample(self.rng)
            if self.loss_floor_max > 0 and self.rng.uniform() < 0.5:
                self.cell.loss_floor = float(self.rng.uniform(0, self.loss_floor_max))
            self.cur = "none|wrr1-1-1/wrr"
            self.pipe = Pipeline(self.cell, _admission(self.cell, "none"), seed=int(self.rng.integers(1 << 30)),
                                 sched=SCHEDS[self.cur.split("|")[1]])
            row = self.pipe.advance(self.period_s)
            self.k = 0
            self.K = "unset"
            return observe(self.cell, row, self.cur, self.queues), {}

        def step(self, action):
            self.cur = PIPE_NAMES[int(action)]
            if self.queues:                              # the first decision fixes the queue count for the episode
                if self.K == "unset":
                    self.K = pipe_parts(self.cur)[3]
                else:
                    self.cur = project_queues(self.cur, self.K)
            apply(self.pipe, self.cell, self.cur)
            row = self.pipe.advance(self.period_s)
            self.k += 1
            r = reward(row, self.starve_pen)
            return observe(self.cell, row, self.cur, self.queues), float(r), self.k >= self.T, False, dict(gbr_worst_ue=row["gbr_worst_ue"])
except ImportError:
    SchedulerEnv = None
