#!/usr/bin/env python3
"""SLA mask at the 20 ms budget (brief T5, agent 3), from the analytic delay bounds of the 14 Oct report:
  Eq. 4  D_v(SP)  <= (b_v + L) / C
  Eq. 5  D_g(SP)  <= (b_v + b_g(C - lambda_v) + L) / (C - lambda_v)
  Eq. 6  D_x(WFQ) <= b_x(R_x) / R_x + L / R_x + 2 L / C,  valid while lambda_x <= R_x, R_x = w_x C
Bursts b_x(R) = the arrival envelope of class x at rate R (t1.envelope), measured on the generated traffic of the mix's
training seeds (max over seeds). Voice is always masked (bound <= 20 ms required); gaming is masked only in mixes where at
least one setup meets its bound; best effort is never masked. Queue structure, inner rule, drop rule and bucket do not
enter the bounds (class-level bounds). A setup not in the mask is projected to its nearest allowed setup (DECISIONS 13)."""
import json
import os
import sys
from functools import lru_cache

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
for p in ("scripts/rl", "scripts/rl/ps_agent", "scripts/rl/ps_theory"):
    sys.path.insert(0, os.path.join(ROOT, p))
sys.path.insert(0, ROOT)
import ps_study3 as S                                              # noqa: E402
import t1                                                          # noqa: E402

BUDGET_S = 0.020
L_BITS = 1514 * 8
OUTER_ORDER = ("WFQ-pdb", "WFQ-prio", "SP", "WFQ-gbr")           # projection preference when the outer rule must change


@lru_cache(maxsize=None)
def _arrivals(scn, rep):
    return t1.class_arrivals(scn, rep)


def _rates(scn, seeds):
    """mean offered rate per class (bit/s), max over seeds"""
    out = {}
    for c in S.CLS:
        out[c] = max(float(_arrivals(scn, r)[c][1].sum() / S.P.MEAS_S) if len(_arrivals(scn, r)[c][1]) else 0.0 for r in seeds)
    return out


@lru_cache(maxsize=None)
def _burst_c(scn, seeds, cls, R):
    return max(t1.envelope(*_arrivals(scn, r)[cls], R) for r in seeds)


def _burst(scn, seeds, cls, R):
    return _burst_c(scn, tuple(seeds), cls, float(R))


def bounds(scn, cid, seeds):
    """-> dict(voice_ms, gaming_ms) worst-case delay bounds of this setup on this mix (inf when the bound is invalid)"""
    d = S.parse_cid(cid)
    X = S.SCN[scn]
    C = float(X["C"])
    lam = _rates(scn, seeds)
    if d["outer"] == "SP" or d["setup"] == "1q":
        bv = _burst(scn, seeds, "voice", C)
        dv = (bv + L_BITS) / C
        avail = C - lam["voice"]
        bg = _burst(scn, seeds, "gaming", avail)
        dg = (bv + bg + L_BITS) / avail if lam["gaming"] < avail else float("inf")
        if d["setup"] == "1q":                                     # one shared queue: no class separation, no bound
            dv = dg = float("inf")
    elif d["outer"] == "WFQ":
        out = {}
        for c in ("voice", "gaming"):
            w = S.wfq_share(d["wfq"], scn, c)
            R = w * C
            if lam[c] <= R and R > 0:
                out[c] = _burst(scn, seeds, c, R) / R + L_BITS / R + 2 * L_BITS / C
            else:
                out[c] = float("inf")
        dv, dg = out["voice"], out["gaming"]
    else:
        dv = dg = float("inf")
    return dict(voice_ms=1e3 * dv, gaming_ms=1e3 * dg)


def build(mixes, seeds, cids, path):
    """mask table for a set of mixes -> {mix: dict(gaming_feasible, allowed: [cid...], bounds: {cid: (voice_ms, gaming_ms)})}"""
    out = {}
    for k in mixes:
        B = {c: bounds(k, c, seeds) for c in cids}
        feas = any(b["gaming_ms"] <= 1e3 * BUDGET_S for b in B.values())
        allowed = [c for c in cids if B[c]["voice_ms"] <= 1e3 * BUDGET_S and (not feas or B[c]["gaming_ms"] <= 1e3 * BUDGET_S)]
        out[k] = dict(gaming_feasible=feas, allowed=allowed, n_allowed=len(allowed),
                      bounds={c: [round(B[c]["voice_ms"], 3), round(B[c]["gaming_ms"], 3)] for c in cids},
                      rates_mbps={c: round(v / 1e6, 4) for c, v in _rates(k, seeds).items()})
    json.dump(dict(method=__doc__, budget_ms=1e3 * BUDGET_S, seeds=list(seeds), masks=out), open(path, "w"))
    return out


class Mask:
    def __init__(self, path):
        J = json.load(open(path))
        self.M = J["masks"]
        self.allowed = {k: set(v["allowed"]) for k, v in self.M.items()}

    def ok(self, mix, cid):
        return cid in self.allowed[mix]

    def project(self, mix, cid):
        """nearest allowed setup: first try changing only the outer rule (preference order), then the bucket, then the
        drop rule, then the setup with the most stages in common"""
        if cid in self.allowed[mix]:
            return cid
        d = S.parse_cid(cid)
        A = self.allowed[mix]
        if not A:
            return cid
        for o in OUTER_ORDER:
            outer, wfq = (o.split("-") + [None])[:2]
            c2 = S.cid(d["setup"], d["inner"], outer, wfq, d["order"], d["drop"], d["tb"])
            if c2 in A:
                return c2
        best, bs = None, -1
        for c in A:
            e = S.parse_cid(c)
            s = sum(e[f] == d[f] for f in ("setup", "inner", "outer", "wfq", "drop", "tb"))
            if s > bs:
                best, bs = c, s
        return best


if __name__ == "__main__":
    import overnight.grid as G
    import overnight.sla as sla
    J = G.register_all()
    cids = sla.all_setups()
    which = sys.argv[1] if len(sys.argv) > 1 else "both"
    if which in ("train", "both"):
        m = build(list(J["train"]), J["train_seeds"], cids, os.path.join(ROOT, "results", "grid_sweep", "mask_train.json"))
        print("train: allowed per mix", sorted(v["n_allowed"] for v in m.values()), "gaming feasible in", sum(v["gaming_feasible"] for v in m.values()), "of", len(m))
    if which in ("grid", "both"):
        m = build(list(J["grid"]), J["grid_seeds"], cids, os.path.join(ROOT, "results", "grid_sweep", "mask_grid.json"))
        for k, v in m.items():
            outs = sorted({S.parse_cid(c)["outer"] + ("-" + S.parse_cid(c)["wfq"] if S.parse_cid(c)["wfq"] else "") for c in v["allowed"]})
            print(f"{k}: allowed {v['n_allowed']} of {len(cids)}; gaming feasible {v['gaming_feasible']}; outer rules allowed {outs}; "
                  f"bounds SP voice {v['bounds']['1pc|-|SP|FIFO|tail|none'][0]:.1f} ms gaming {v['bounds']['1pc|-|SP|FIFO|tail|none'][1]:.1f} ms; "
                  f"WFQ-gbr voice {v['bounds']['1pc|-|WFQ-gbr|FIFO|tail|none'][0]:.1f} gaming {v['bounds']['1pc|-|WFQ-gbr|FIFO|tail|none'][1]:.1f}; "
                  f"WFQ-pdb voice {v['bounds']['1pc|-|WFQ-pdb|FIFO|tail|none'][0]:.1f} gaming {v['bounds']['1pc|-|WFQ-pdb|FIFO|tail|none'][1]:.1f}")
