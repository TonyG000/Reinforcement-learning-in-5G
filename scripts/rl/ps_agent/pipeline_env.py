"""gymnasium environment: one step = one simulator run of the chosen configuration on a random training seed of the
fixed traffic model. Reward follows the v3 ranking rule (SPEC §11): fail if voice misses > 1 % or best-effort gets < 5 % of
the link while backlogged; otherwise minus (voice miss % + gaming miss %), with the best-effort delivered fraction as a small
tie-break term. Numbers: fail penalty 20 pp, tie-break weight 0.4 pp per unit of delivered fraction (both our choices)."""
import math
import os
import sys

import numpy as np
import gymnasium as gym

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.dirname(HERE))
import space as X                                                  # noqa: E402
import ps_study3 as S                                              # noqa: E402
import ps_study3_an as A                                           # noqa: E402

FAIL_PENALTY = 20.0
BE_WEIGHT = 0.4


def outcome(g, lf):
    """-> dict(score, fail, reason, be_frac, reward) from one run's group metrics"""
    v = g.get("voice", {}).get("miss_pct", 0.0)
    gg = g.get(A.gaming_group(g), {}).get("miss_pct", 0.0)
    be = g.get("be")
    sh = lf.get("be_share_median", float("nan"))
    fail, reason = False, ""
    if v > 1.0:
        fail, reason = True, "voice"
    elif be and not (isinstance(sh, float) and math.isnan(sh)) and sh < 0.05:
        fail, reason = True, "be-starved"
    be_frac = (be["thr_mbps"] / be["offered_mbps"]) if be and be["offered_mbps"] > 0 else 0.0
    score = v + gg
    r = -score - (FAIL_PENALTY if fail else 0.0) + BE_WEIGHT * be_frac
    return dict(score=score, fail=fail, reason=reason, be_frac=be_frac, reward=r, voice=v, gaming=gg,
                be_mbps=(be["thr_mbps"] if be else 0.0))


class PipelineEnv(gym.Env):
    metadata = {"render_modes": []}

    def __init__(self, model, train_reps=X.TRAIN_REPS, seed=0):
        self.model = model
        self.train_reps = list(train_reps)
        self.rng = np.random.default_rng(seed)
        self.action_space = gym.spaces.MultiDiscrete(list(X.NVEC))
        self.observation_space = gym.spaces.Box(0.0, 2.0, shape=(len(X.descriptor(model)),), dtype=np.float32)
        self.obs = np.array(X.descriptor(model), dtype=np.float32)
        self._sched = {}
        self.last = None

    def _schedule(self, rep):
        if rep not in self._sched:
            self._sched[rep] = S.schedule(self.model, rep)
        return self._sched[rep]

    def reset(self, *, seed=None, options=None):
        if seed is not None:
            self.rng = np.random.default_rng(seed)
        return self.obs.copy(), {}

    def step(self, action):
        rep = int(self.rng.choice(self.train_reps))
        cid = X.to_cid(action)
        try:
            g, lf = S.sim_one(self.model, rep, cid, self._schedule(rep))
            o = outcome(g, lf)
        except Exception as e:
            o = dict(score=float("nan"), fail=True, reason="error:" + repr(e)[:40], be_frac=0.0, reward=-FAIL_PENALTY * 2,
                     voice=float("nan"), gaming=float("nan"), be_mbps=0.0)
        o.update(cid=cid, rep=rep)
        self.last = o
        return self.obs.copy(), float(o["reward"]), True, False, o


if __name__ == "__main__":
    import time
    e = PipelineEnv("g0.90")
    e.reset(seed=1)
    for _ in range(3):
        a = e.action_space.sample()
        t = time.time()
        _, r, *_ , info = e.step(a)
        print(f"{time.time() - t:.2f}s", info["cid"], "rep", info["rep"], f"reward {r:.3f}", "fail", info["fail"], info["reason"],
              f"score {info['score']:.2f}")
