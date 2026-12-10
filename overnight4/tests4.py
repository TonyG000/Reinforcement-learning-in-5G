#!/usr/bin/env python3
"""Backlog 4: unit tests for the overnight 4 generators, metrics, bootstrap, online environment and hybrid.
Usage: python3 overnight4/tests4.py  (tests that need outputs not yet produced are skipped with a message)"""
import json
import os
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
for p in ("scripts/rl", "scripts/rl/ps_agent", "scripts/rl/ps_theory"):
    sys.path.insert(0, os.path.join(ROOT, p))
sys.path.insert(0, ROOT)
import overnight4.gen4 as G4                                       # noqa: E402
import overnight4.eval4 as E4                                      # noqa: E402
import overnight4.rules4 as R4                                     # noqa: E402


def test_generator():
    rng = np.random.default_rng(1)
    for _ in range(200):
        d = G4.sample_ta(rng)
        assert 0.4 <= d["rho"] <= 1.4 and 3 <= d["split"][0] <= 8 and 40 <= d["split"][1] <= 90 and d["split"][2] >= 5
        assert 2 <= d["ng"] <= 12 and d["nv"] >= 1
        comp = [r for i, r in enumerate(d["rates"]) if i != d["heavy"]]
        assert all(1.8e6 - 1 <= r <= 2.6e6 + 1 for r in comp)
        if d["heavy"] is not None:
            assert 2 * G4.GFBR - 1 <= d["rates"][0] <= 4 * G4.GFBR + 1
        assert abs(d["voice_ach"] + d["gaming_ach"] + d["be_ach"] - d["rho"]) < 1e-9
        assert d["regime"] == G4.regime(d["vg_ach"])
    a = dict(rho=1.0, split=[5, 60, 35]); b = dict(rho=1.02, split=[6, 61, 33]); c = dict(rho=1.03, split=[5, 60, 35])
    assert G4.too_close(a, [b]) and not G4.too_close(a, [c])
    J = json.load(open(G4.DATA))
    assert len(J["ta"]) == 150 and len(J["tb"]) == 60 and len(J["trainU"]) == 192
    assert all(sum(1 for d in J["ta"].values() if d["regime"] == r) >= 40 for r in ("light", "near capacity", "overload"))
    assert all("x4" in d for d in J["tb"].values())


def test_wrapper():
    import ps_study3 as S
    J = G4.register_all()
    G4.install_schedule_wrapper()
    k = list(J["tb"])[0]
    sched = S.schedule(k, 1)
    vp = J["tb"][k]["x4"]["voice_pay"]
    voice = [s for s in sched if s["cls"] == "voice"][0]
    assert all(p == vp for _, p in voice["pkts"][5:]) and len(voice["pkts"]) < 50 * 35       # payload replaced; on/off removed packets
    gaming = [s for s in sched if s["cls"] == "gaming"][0]
    assert len(gaming["pkts"]) > 100


def test_rules():
    assert R4.r4(0.9, 0.0)(0.89, 0.05, 0) == "1pc|-|SP|FIFO|late|none"
    assert R4.r4(0.9, 0.0)(0.91, 0.05, 0) == "1pc|-|WFQ-gbr|FIFO|late|none"
    assert R4.r4(0.9, 0.0)(0.5, 0.05, 1).endswith("|flow")
    assert R4.r4(1.0, 2.0)(0.91, 0.05, 0) == "1pc|-|WFQ-gbr|FIFO|late|none"                # theta = 1.0 - 2 x 0.05 = 0.90 < 0.91 -> WFQ
    vg, vs, h = R4.feats(dict(vg_ach=0.8, voice_ach=0.05, gaming_ach=0.75, be_ach=0.2, heavy=None))
    assert abs(vg - 0.8) < 1e-9 and abs(vs - 0.05) < 1e-9 and h == 0.0


def test_bootstrap():
    x = np.array([1.0, 1.1, 0.9, 1.05, 0.95] * 10)
    lo, hi = E4.boot_ci(x)
    assert lo < 1.0 < hi and hi - lo < 0.1
    ci, mean = E4.paired_ci(x + 0.5, x)
    assert abs(mean - 0.5) < 1e-9 and ci[0] > 0.49


def test_online_env():
    p = os.path.join(ROOT, "results", "v4", "online", "family.json")
    if not os.path.exists(p):
        print("  (online env test skipped: family not built yet)"); return
    import overnight4.online4 as O4
    W = O4.world()
    s = O4.Session("S1", 3, 0, "G0")
    o = s.obs(); assert o.shape == (8,)
    orc = int(s.oracle_true[s.cell_at[0]])
    r, done = s.step(orc, o)
    assert s.log["regret"][0] == 0.0
    s2 = O4.Session("S1", 3, 0, "G1:1.8")
    assert s2.shift.min() == -1.8
    ag = O4.Hybrid(len(W["F"]), np.random.default_rng(0))
    a, pri = ag.pick(o, s.rstar()); assert 0 <= a < len(W["F"])
    ag.update(o, a, -1.0, pri)


if __name__ == "__main__":
    for t in (test_generator, test_wrapper, test_rules, test_bootstrap, test_online_env):
        t(); print(t.__name__, "ok")
    print("ALL TESTS PASSED")
