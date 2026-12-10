#!/usr/bin/env python3
"""ps_study3_an.py — analysis of plan v3 (ranking rule, paired differences, simulator equivalence classes).

Ranking rule (SPEC §11, 2026-10-07): per test point, a configuration FAILS if voice misses (late or lost) > 1 % or if
best-effort, while it has packets waiting, receives < 5 % of the link. Passing configurations are ranked by
score = voice miss % + gaming miss % (gaming = the 7 well-behaved flows in the misbehaving-flow scenarios). Best-effort is
judged by its delivered rate. Two configurations differ only if the 95 % interval of the mean paired difference (over reps)
excludes 0 and the gap is >= 0.5 pp.
"""
import csv
import math
from collections import defaultdict

import numpy as np

T95 = {1: 12.706, 2: 4.303, 3: 3.182, 4: 2.776, 5: 2.571, 6: 2.447, 7: 2.365, 8: 2.306, 9: 2.262, 10: 2.228, 11: 2.201,
       12: 2.179, 13: 2.160, 14: 2.145, 15: 2.131, 19: 2.093, 29: 2.045}


def tcrit(df):
    if df in T95:
        return T95[df]
    k = max(x for x in T95 if x <= df)
    return T95[k]


def load(path, valid_only=True):
    """-> D[(scn, cfg)][rep][group] = row dict (floats)"""
    D = defaultdict(lambda: defaultdict(dict))
    for r in csv.DictReader(open(path)):
        if valid_only and r.get("valid", "1") != "1":
            continue
        rr = {}
        for k, v in r.items():
            try:
                rr[k] = float(v)
            except (TypeError, ValueError):
                rr[k] = v
        D[(r["scn"], r["cfg"])][int(r["rep"])][r["group"]] = rr
    return D


def gaming_group(groups):
    return "gaming_normal" if "gaming_normal" in groups else "gaming"


def score_of(g):
    """voice miss % + gaming miss % of one run (missing class counts 0)"""
    v = g.get("voice", {}).get("miss_pct", 0.0)
    gg = g.get(gaming_group(g), {}).get("miss_pct", 0.0)
    return v + gg


def gate_of(g, link_share_be=None):
    """-> (pass, reason)"""
    v = g.get("voice", {}).get("miss_pct", 0.0)
    if v > 1.0:
        return False, f"voice misses {v:.2f} % > 1 %"
    be = g.get("be", {})
    sh = be.get("be_share_median", float("nan")) if link_share_be is None else link_share_be
    if be and isinstance(sh, float) and not math.isnan(sh) and sh < 0.05:
        return False, f"best-effort starved ({100 * sh:.1f} % of the link while waiting)"
    return True, ""


def metric(D, scn, cfg, group, key, reps=None):
    R = D.get((scn, cfg), {})
    out = {}
    for rep, g in R.items():
        if reps and rep not in reps:
            continue
        if key == "score":
            out[rep] = score_of(g)
        elif group in g:
            out[rep] = g[group].get(key, float("nan"))
        elif group == "gaming*":
            out[rep] = g.get(gaming_group(g), {}).get(key, float("nan"))
    return out


def paired(D, scn, a, b, group, key, reps=None):
    """mean of (b - a) over common reps, 95 % half-width, n, and per-rep values"""
    x, y = metric(D, scn, a, group, key, reps), metric(D, scn, b, group, key, reps)
    common = sorted(set(x) & set(y))
    d = np.array([y[r] - x[r] for r in common], float)
    d = d[~np.isnan(d)]
    n = len(d)
    if n == 0:
        return float("nan"), float("nan"), 0
    m = float(d.mean())
    hw = float(tcrit(n - 1) * d.std(ddof=1) / math.sqrt(n)) if n > 1 else float("inf")
    return m, hw, n


def differs(m, hw, thr=0.5):
    return (not math.isnan(m)) and abs(m) >= thr and (m - hw > 0 or m + hw < 0)


def summary(D, scn, cfg, reps=None):
    """mean over reps of the per-class numbers a reader needs"""
    R = D.get((scn, cfg), {})
    reps_ = [r for r in R if not reps or r in reps]
    s = {"n": len(reps_)}
    for grp in ("voice", "gaming", "gaming_normal", "gaming_heavy", "be"):
        vals = [R[r][grp] for r in reps_ if grp in R[r]]
        if not vals:
            continue
        s[grp] = {k: float(np.nanmean([v.get(k, float("nan")) for v in vals])) for k in
                  ("miss_pct", "late_pct", "lost_pct", "thr_mbps", "d_p95", "d_mean", "reorder_mean", "reorder_worst",
                   "be_share_median", "fill_median", "ooo_pct", "flow_miss_worst")
                  if any(isinstance(v.get(k), float) for v in vals)}
    sc = [score_of(R[r]) for r in reps_]
    s["score"] = float(np.mean(sc)) if sc else float("nan")
    gates = [gate_of(R[r]) for r in reps_]
    s["pass"] = all(g[0] for g in gates) if gates else False
    s["fail_reason"] = next((g[1] for g in gates if not g[0]), "")
    return s


def rank(D, scn, cfgs, reps=None):
    """-> list of (cfg, summary) sorted: passing by score, then failing by score"""
    S = [(c, summary(D, scn, c, reps)) for c in cfgs if (scn, c) in D]
    return sorted(S, key=lambda x: (not x[1]["pass"], x[1]["score"], -x[1].get("be", {}).get("thr_mbps", 0.0)))


def equivalent(D, scns, a, b, groups=("voice", "gaming", "gaming_normal", "gaming_heavy", "be")):
    """the simulator cannot tell a and b apart: at every point and group, miss % and best-effort rate do not differ by the
    rule, and the p95 delay of voice / gaming differs by < 1 ms on average"""
    for scn in scns:
        for grp in groups:
            m, hw, n = paired(D, scn, a, b, grp, "miss_pct")
            if n and differs(m, hw):
                return False
            if grp == "be":
                m, hw, n = paired(D, scn, a, b, grp, "thr_mbps")
                if n and differs(m, hw, thr=0.1):
                    return False
            elif grp != "be":
                m, hw, n = paired(D, scn, a, b, grp, "d_p95")
                if n and differs(m, hw, thr=1.0):
                    return False
    return True


def classes(D, scns, cfgs):
    """greedy equivalence classes in the given order (first member = representative)"""
    reps = []
    members = {}
    for c in cfgs:
        for r in reps:
            if equivalent(D, scns, r, c):
                members[r].append(c)
                break
        else:
            reps.append(c)
            members[c] = [c]
    return reps, members
