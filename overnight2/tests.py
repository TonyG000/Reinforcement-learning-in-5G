#!/usr/bin/env python3
"""B6 unit tests: scorer, generator, mask, online environment. Usage: python3 overnight2/tests.py"""
import json
import os
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
for p in ("scripts/rl", "scripts/rl/ps_agent", "scripts/rl/ps_theory"):
    sys.path.insert(0, os.path.join(ROOT, p))
sys.path.insert(0, ROOT)
import overnight.sla as sla                                        # noqa: E402
import overnight.grid as G                                         # noqa: E402

C = 20e6


def test_score():
    assert sla.score(0.0, 0.0, 2e6) == 0.0                                   # nothing late, floor met
    assert sla.score(3.0, 0.0, 2e6) == -3.0                                  # gaming late-or-lost counts 1:1
    assert abs(sla.score(0.0, 0.0, 0.5e6) - (-20 * 0.5)) < 1e-9             # half the floor -> lambda/2
    assert sla.score(0.0, 1.5, 2e6) == -100.0                                # voice above 1 % -> -100
    assert sla.score(0.0, 0.0, 0.5e6, be_offered_bps=0.4e6) == 0.0          # floor = offered when offered < 5 % of C
    assert sla.score(0.0, 0.0, float("nan"), be_backlogged=False) == 0.0     # never backlogged -> no penalty
    assert sla.score(2.0, 0.0, 0.0, lam=0.0) == -2.0                         # lambda 0 ignores the floor
    assert sla.regime(0.64) == "light" and sla.regime(0.65) == "near capacity" and sla.regime(0.951) == "overload"
    assert sla.rule_cid(0.95) == "1pc|-|SP|FIFO|late|flow" and sla.rule_cid(0.96) == "1pc|-|WFQ-gbr|FIFO|late|flow"
    assert len(sla.PCF_STRICT) == 4 and len(sla.PCF_GENEROUS) == 8 and len(sla.all_setups()) == 528


def test_generator():
    d = G.derive(1.0, 5, 85)
    assert d["nv"] == 8 and d["ng"] == 8                                     # 1.0 Mbit/s voice / 0.128 -> 8; 17 Mbit/s / 2.2 -> 8
    assert abs(d["voice_ach"] + d["gaming_ach"] + d["be_ach"] - 1.0) < 1e-9  # rho exact
    cells = G.grid_cells()
    assert len(cells) == 12
    tr = G.train_mixes()
    assert len(tr) == 48 and all(not G.near_grid(v["rho"], v["split"][0], v["split"][1]) for v in tr.values())
    J = G.register_all()
    import ps_study3 as S
    k = list(J["grid"])[0]
    sched = S.schedule(k, 1)
    assert len(sched) == J["grid"][k]["nv"] + J["grid"][k]["ng"] + 6
    # knee cells hit their load exactly
    for kk, dd in J.get("knee", {}).items():
        assert abs(dd["vg_ach"] - float(kk.split("vg")[1])) < 1e-6


def test_mask():
    from overnight.mask import Mask
    m = Mask(os.path.join(ROOT, "results", "bounds", "mask_grid_v2.json"))
    k = "grid-r1.0-g75"
    assert m.ok(k, "1pc|-|SP|FIFO|late|none")
    assert m.project(k, "1pc|-|SP|FIFO|late|none") == "1pc|-|SP|FIFO|late|none"
    k2 = "grid-r0.6-g75"                                                     # gaming feasible: only strict priority allowed
    assert not m.ok(k2, "1pc|-|WFQ-gbr|FIFO|late|none")
    assert m.project(k2, "1pc|-|WFQ-gbr|FIFO|late|none") == "1pc|-|SP|FIFO|late|none"
    v2 = json.load(open(os.path.join(ROOT, "results", "bounds", "mask_grid_v2.json")))["masks"]
    assert all(v["n_voice_ok"] == 528 for v in v2.values())                  # corrected voice check forbids nothing on the grid


def test_online_env():
    import overnight2.online as ON
    W = ON.world()
    s = ON.Session(3, 0, 60, "G0", W["setups"])
    assert len(s.cell_at) == 60 and len(set(s.cell_at)) == 2                 # two 30-decision blocks
    o = s.obs()
    assert o.shape == (8,)
    orc = int(s.oracle_true[s.cell_at[0]])
    a = int(np.flatnonzero(s.aset == orc)[0])
    r, done = s.step(a, o)
    assert s.log["regret"][0] == 0.0 and not done                            # the oracle has zero regret on S_true
    s2 = ON.Session(3, 0, 60, "G1:1.8", W["setups"])
    hard_cell = int(np.flatnonzero(W["hard"])[0])
    late = int(np.flatnonzero(W["late"])[0])
    assert s2.shift[hard_cell, late] == -1.8 and s2.shift[hard_cell, int(np.flatnonzero(~W["late"])[0])] == 0.0
    s3 = ON.Session(3, 0, 60, "G2:1.0", W["setups"])
    assert abs(s3.shift.std() - 1.0) < 0.2                                   # Gaussian bias with sigma 1
    m = s.mask(o)
    assert m.dtype == bool and m.any()
    g = ON.GymSession(ON.Session(4, 0, 30, "G0", W["setups"]))
    ob, _ = g.reset()
    assert g.action_masks().shape == (528,)
    ob2, r, done, trunc, _ = g.step(0)
    assert ob2.shape == (8,) and not done


if __name__ == "__main__":
    for t in (test_score, test_generator, test_mask, test_online_env):
        t()
        print(t.__name__, "ok")
    print("ALL TESTS PASSED")
