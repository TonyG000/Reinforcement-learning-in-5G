#!/usr/bin/env python3
"""Overnight 4 evaluation core: tables with A/B seeds (halving or full), deployable oracle (oracle-A scored on B), policy
scoring on 100 noisy states per mix, gaps, regimes, paired bootstrap CIs, hardness H1-H4, slice W.
A policy here is a callable pick(states (n x 8), mix_key) -> list of setups, or a dict mix -> [setups]."""
import json
import os
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
for p in ("scripts/rl", "scripts/rl/ps_agent", "scripts/rl/ps_theory"):
    sys.path.insert(0, os.path.join(ROOT, p))
sys.path.insert(0, ROOT)
import ps_study3 as S                                              # noqa: E402
import overnight.sla as sla                                        # noqa: E402
import overnight.analyse_grid as AG                                # noqa: E402
import overnight4.gen4 as G4                                       # noqa: E402
import overnight4.rules4 as R4                                     # noqa: E402

V4 = os.path.join(ROOT, "results", "v4")
A_SEEDS, B_SEEDS = {1, 2, 3, 4, 5}, {6, 7, 8, 9, 10}


def load_pickle(path):
    """pickles written by train4.py / route4.py / offline_selectors.py run as scripts reference classes under __main__"""
    import pickle
    import __main__
    import overnight4.train4 as T4
    import overnight4.route4 as RT4
    import overnight2.offline_selectors as OSel
    __main__.Policy = T4.Policy
    __main__.LogPolicy = RT4.LogPolicy
    __main__.Selector = OSel.Selector
    return pickle.load(open(path, "rb"))
N_STATES = 100
REGIMES = ("light", "near capacity", "overload")


def structure(c):
    d = S.parse_cid(c)
    return f"{AG.outer_of(c)}|{d['drop']}|{d['tb']}|{d['setup']}"


class TestTable:
    """one test part: per mix, means on A and on B; oracle-A; kept set; states"""

    def __init__(self, part, J=None, states=None):
        self.part = part
        self.J = J or G4.register_all()
        self.descr = self.J[part]
        self.mixes = list(self.descr)
        R, _ = AG.load_runs(os.path.join(V4, part))
        self.MA, self.MB, self.M1 = {}, {}, {}
        for k in self.mixes:
            runs = R.get(k, {})
            ra = {c: {r: x for r, x in v.items() if r in A_SEEDS} for c, v in runs.items()}
            rb = {c: {r: x for r, x in v.items() if r in B_SEEDS} for c, v in runs.items()}
            self.MA[k] = AG.summarise({k: {c: v for c, v in ra.items() if v}}, [k])[k]
            self.MB[k] = AG.summarise({k: {c: v for c, v in rb.items() if v}}, [k])[k]
            self.M1[k] = {c: x for c, x in self.MA[k].items()}
        self.mixes = [k for k in self.mixes if self.MB[k]]
        self.oracle = {k: max([c for c in self.MA[k] if c != sla.SHARED_QUEUE and c in self.MB[k]], key=lambda c: (self.MA[k][c]["s20"], -self.MA[k][c]["gaming"])) for k in self.mixes}
        self.reg = {k: self.descr[k]["regime"] for k in self.mixes}
        st = states or json.load(open(G4.STATES))
        rng = np.random.default_rng(44)
        self.states = {}
        for k in self.mixes:
            all_s = [o for sd in st.get(k, {}).values() for o in sd]
            if not all_s:
                continue
            idx = rng.choice(len(all_s), size=min(N_STATES, len(all_s)), replace=False)
            self.states[k] = np.array([all_s[i] for i in idx], np.float32)
        self.mixes = [k for k in self.mixes if k in self.states]

    def score_b(self, k, c):
        """B-seed score of setup c in mix k; falls back to the A1-only score if c was not kept (flagged)"""
        if c in self.MB[k]:
            return self.MB[k][c]["s20"], False
        if c in self.MA[k]:
            return self.MA[k][c]["s20"], True
        return float("nan"), True

    def gaps(self, picks_by_mix):
        """per mix: mean gap over picks (score points), gaming pp gap, violations, starvations, fraction of unkept picks"""
        out = {}
        for k in [m for m in self.mixes if m in picks_by_mix]:
            picks = picks_by_mix[k]
            orc = self.oracle[k]
            so = self.MB[k][orc]["s20"]
            g, gg, vi, st, unk = [], [], 0, 0, 0
            for c in picks:
                s, flag = self.score_b(k, c)
                unk += flag
                g.append(so - s)
                m = self.MB[k].get(c, self.MA[k].get(c))
                gg.append(m["gaming"] - self.MB[k][orc]["gaming"])
                vi += m["viol"] > 0
                st += m["starved"] > 0
            out[k] = dict(gap=float(np.nanmean(g)), gaming_gap=float(np.mean(gg)), viol=vi / len(picks), starved=st / len(picks), unkept=unk / len(picks))
        return out

    def regime_means(self, per_mix, field="gap"):
        res = {}
        for r in REGIMES + ("hard", "all"):
            ks = [k for k in self.mixes if (r == "all") or (r == "hard" and self.reg[k] != "light") or self.reg[k] == r]
            res[r] = (float(np.mean([per_mix[k][field] for k in ks])) if ks else float("nan"), len(ks))
        return res


def boot_ci(x, n=2000, seed=0):
    x = np.asarray(x, float)
    x = x[~np.isnan(x)]
    if len(x) < 2:
        return (float("nan"), float("nan"))
    rng = np.random.default_rng(seed)
    m = np.array([rng.choice(x, len(x)).mean() for _ in range(n)])
    return (float(np.percentile(m, 2.5)), float(np.percentile(m, 97.5)))


def paired_ci(a, b, n=2000, seed=0):
    """CI of mean(a - b) over mixes (paired bootstrap)"""
    d = np.asarray(a, float) - np.asarray(b, float)
    return boot_ci(d, n, seed), float(np.nanmean(d))


def hardness(T, picks_bss, picks_rule, picks_pcf):
    """H1..H4 on seeds B over hard-regime mixes"""
    hard = [k for k in T.mixes if T.reg[k] != "light"]
    g_bss = T.gaps(picks_bss)
    g_rule = T.gaps(picks_rule)
    g_pcf = T.gaps(picks_pcf)
    h1 = float(np.mean([g_bss[k]["gap"] for k in hard]))
    h2 = float(np.mean([g_rule[k]["gap"] for k in hard]))
    h3 = float(np.mean([g_pcf[k]["gap"] for k in hard]))
    structs = {}
    for k in hard:
        s = structure(T.oracle[k])
        structs[s] = structs.get(s, 0) + 1
    share = {s: v / len(hard) for s, v in structs.items()}
    h4 = sum(1 for v in share.values() if v >= 0.10)
    res = dict(H1=h1, H2=h2, H3=h3, H4=h4, H4_structures=share, n_hard=len(hard),
               H1_pass=h1 >= 2.0, H2_pass=h2 >= 1.0, H3_pass=h3 >= 1.0, H4_pass=h4 >= 4)
    res["HARD"] = all(res[f"H{i}_pass"] for i in range(1, 5))
    return res


def slice_w(tables, rstar_fn, descr_of):
    """mixes of the given test tables where the best non-learned baseline's gap, measured on seeds A only, is >= 1.0"""
    W = []
    for T in tables:
        for k in T.mixes:
            orc = T.oracle[k]
            c = rstar_fn(*R4.feats(descr_of[k]))
            if c in T.MA[k]:
                gap_a = T.MA[k][orc]["s20"] - T.MA[k][c]["s20"]
                if gap_a >= 1.0:
                    W.append((T.part, k))
    return W
