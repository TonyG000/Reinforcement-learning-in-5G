#!/usr/bin/env python3
"""Overnight 6 objective and rescoring (Step 0.1). score6 = -gaming late-or-lost % - 100 x [voice late-or-lost % > 1];
best effort has no floor and is logged, not scored. Regimes by achieved voice+gaming load: light < 0.65, near capacity
0.65 to 1.0, overload > 1.0. Wraps overnight.analyse_grid.load_runs (fields voice, gaming = late-or-lost % at the 20 ms
budget, be_thr, ...) without editing it. Tables: the stored v4 shards (T-A, T-W, T-B halving with seeds A 1-5 / B 6-10;
training trainU + curr with seeds 11-15; grid run 1 seeds 1-10). Oracles are approximate: the halving kept sets were
chosen under the old score. Usage: python3 overnight6/score6.py report -> results/v6/step0_rescore.md, step0.json"""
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

V4 = os.path.join(ROOT, "results", "v4")
V6 = os.path.join(ROOT, "results", "v6")
A_SEEDS, B_SEEDS = {1, 2, 3, 4, 5}, {6, 7, 8, 9, 10}
SETUPS = sla.all_setups()


def score6(gaming_lol_pct, voice_lol_pct):
    return -float(gaming_lol_pct) - (100.0 if float(voice_lol_pct) > 1.0 else 0.0)


def regime6(vg):
    return "light" if vg < 0.65 else ("near capacity" if vg <= 1.0 else "overload")


def structure(c):
    d = S.parse_cid(c)
    return f"{AG.outer_of(c)}|{d['drop']}|{d['tb']}|{d['setup']}"


def load_runs6(table_dir):
    """runs[mix][setup][seed] = dict(voice, gaming, be_thr, s6, viol)"""
    R, n_err = AG.load_runs(table_dir)
    for k in R:
        for c in R[k]:
            for r, x in R[k][c].items():
                x["s6"] = score6(x["gaming"], x["voice"])
    return R, n_err


def means(runs, seeds=None):
    """per setup: mean s6, gaming, voice, be_thr, viol count over the given seeds"""
    M = {}
    for c, rr in runs.items():
        xs = [x for r, x in rr.items() if seeds is None or r in seeds]
        if not xs:
            continue
        M[c] = dict(s6=float(np.mean([x["s6"] for x in xs])), gaming=float(np.mean([x["gaming"] for x in xs])), voice=float(np.mean([x["voice"] for x in xs])),
                    be=float(np.mean([x["be_thr"] for x in xs])), viol=int(sum(x["viol"] for x in xs)), n=len(xs))
    return M


class Table6:
    """a test part under score6: oracle-A (best mean s6 on seeds A, among kept setups) scored on seeds B"""

    def __init__(self, part, J):
        self.part, self.J = part, J
        self.descr = J[part]
        d = os.path.join(V4, part)
        R, _ = load_runs6(d)
        self.R = R
        self.mixes = [k for k in self.descr if k in R and R[k]]
        self.MA = {k: means(R[k], A_SEEDS) for k in self.mixes}
        self.MB = {k: means(R[k], B_SEEDS) for k in self.mixes}
        self.mixes = [k for k in self.mixes if self.MB[k]]
        self.oracle = {k: max([c for c in self.MA[k] if c != sla.SHARED_QUEUE and c in self.MB[k]], key=lambda c: (self.MA[k][c]["s6"], -self.MA[k][c]["gaming"])) for k in self.mixes}
        self.vg = {k: self.descr[k]["vg_ach"] for k in self.mixes}
        self.reg = {k: regime6(self.vg[k]) for k in self.mixes}
        self.kept = {k: set(self.MB[k]) for k in self.mixes}

    def score_b(self, k, c):
        if c in self.MB[k]:
            return self.MB[k][c]["s6"], False
        if c in self.MA[k]:
            return self.MA[k][c]["s6"], True
        return float("nan"), True

    def gap(self, k, c):
        s, unk = self.score_b(k, c)
        return self.MB[k][self.oracle[k]]["s6"] - s, unk

    def group(self, g):
        return [k for k in self.mixes if g == "all" or (g == "hard" and self.reg[k] != "light") or self.reg[k] == g]


def training_tables(J):
    M, descr = {}, {}
    for p in ("trainU", "curr"):
        if not J.get(p):
            continue
        R, _ = load_runs6(os.path.join(V4, p))
        for k in J[p]:
            if k in R and len(R[k]) >= len(SETUPS):
                M[k] = means(R[k]); descr[k] = J[p][k]
    return M, descr


def best_single_safe(M, mixes, setups=SETUPS):
    safe = [c for c in setups if all(M[k][c]["viol"] == 0 for k in mixes)]
    return max(safe or setups, key=lambda c: float(np.mean([M[k][c]["s6"] for k in mixes])))


def boot_ci(x, n=2000, seed=0):
    x = np.asarray(x, float); x = x[~np.isnan(x)]
    if len(x) < 2:
        return (float("nan"), float("nan"))
    rng = np.random.default_rng(seed)
    m = np.array([rng.choice(x, len(x)).mean() for _ in range(n)])
    return (float(np.percentile(m, 2.5)), float(np.percentile(m, 97.5)))


def report():
    os.makedirs(V6, exist_ok=True)
    J = G4.register_all()
    Mt, descr = training_tables(J)
    train = sorted(Mt)
    bss = best_single_safe(Mt, train)
    out = dict(best_single_safe=bss, n_training_mixes=len(train))
    L = ["# Step 0.1: stored runs rescored with score6 (no best-effort floor, overload line at voice+gaming = 1.0)", "",
         "Oracles are approximate: the halving kept sets were chosen under the old score; a pick outside a mix's kept set is scored with its seed-A1 run only and counted as 'unkept'.", "",
         f"Best single safe setup under score6 on the {len(train)} training mixes (no voice violation on any training seed, best mean score6): `{bss}` = {AG.words(bss)}.", ""]
    # per-regime oracle structure and knee on the training mixes
    L += ["## Training mixes: per-regime oracle structure under score6", "", "| regime | mixes | oracle structures (share) |", "|---|---|---|"]
    for reg in ("light", "near capacity", "overload"):
        ks = [k for k in train if regime6(descr[k]["vg_ach"]) == reg]
        st = {}
        for k in ks:
            o = max(SETUPS, key=lambda c: (Mt[k][c]["s6"], -Mt[k][c]["gaming"]))
            st[structure(o)] = st.get(structure(o), 0) + 1
        top = sorted(st.items(), key=lambda x: -x[1])[:5]
        L.append(f"| {reg} | {len(ks)} | " + ", ".join(f"{s} {v / max(1, len(ks)):.2f}" for s, v in top) + " |")
    # knee: best SP vs best WFQ-gbr by vg on training mixes
    pts = []
    for k in train:
        sp = max([c for c in SETUPS if AG.outer_of(c) == "SP"], key=lambda c: Mt[k][c]["s6"])
        wf = max([c for c in SETUPS if AG.outer_of(c) == "WFQ-gbr"], key=lambda c: Mt[k][c]["s6"])
        pts.append((descr[k]["vg_ach"], Mt[k][sp]["s6"] - Mt[k][wf]["s6"]))
    pts.sort()
    best_th, best_acc = None, -1
    for th in np.arange(0.60, 1.30, 0.01):
        acc = sum(1 for vg, d in pts if (d >= 0) == (vg <= th))
        if acc > best_acc:
            best_th, best_acc = float(th), acc
    sp_wins_all = all(d >= 0 for _, d in pts)
    out["knee"] = dict(threshold=best_th, agreement=best_acc, n=len(pts), strict_priority_wins_everywhere=sp_wins_all,
                       sp_minus_wfq_by_vg_bin={f"{lo:.1f}-{lo + 0.1:.1f}": float(np.mean([d for vg, d in pts if lo <= vg < lo + 0.1])) for lo in np.arange(0.2, 1.3, 0.1) if any(lo <= vg < lo + 0.1 for vg, _ in pts)})
    L += ["", f"## Knee (training mixes): strict priority minus guaranteed-rate WFQ (best setup of each) by voice+gaming load", "",
          "| vg bin | mean (strict priority - WFQ-gbr), score6 points | mixes |", "|---|---|---|"]
    for lo in np.arange(0.2, 1.3, 0.1):
        ds = [d for vg, d in pts if lo <= vg < lo + 0.1]
        if ds:
            L.append(f"| {lo:.1f}-{lo + 0.1:.1f} | {np.mean(ds):+.2f} | {len(ds)} |")
    L.append(f"\nThreshold that best separates the sign: vg = {best_th:.2f} (agreement {best_acc} of {len(pts)}); strict priority wins everywhere: {sp_wins_all}.")
    # test sets: hardness H1-H4 POST-HOC under score6 and the new regimes
    old = json.load(open(os.path.join(V4, "eval", "criteria.json")))["criteria"]
    import overnight2.rules as RU
    rs = json.load(open(os.path.join(V4, "rstar.json")))
    L += ["", "## Test sets: H1 to H4 under score6 (POST-HOC; criteria from FROZEN/prereg.md; old values from results/v4/eval/criteria.json)", "",
          "| set | hard mixes | H1 best single safe gap (old) | H2 best rule gap (old) | H3 PCF-reach drop-late gap (old) | H4 structures >= 10 % (old) | verdict (old) | unkept fraction of the best single safe picks |", "|---|---|---|---|---|---|---|---|"]
    out["sets"] = {}
    for part in ("ta", "tw", "tb"):
        if not os.path.isdir(os.path.join(V4, part)):
            continue
        T = Table6(part, J)
        hard = T.group("hard")
        # rules on score6 training tables: the best of R0..R3, R4 by mean training score6
        import overnight4.rules4 as R4
        rules = {n: f for n, f in R4.NONLEARNED.items() if f is not None}
        rules["R4"] = R4.r4(rs["r4_a"], rs["r4_b"])
        rule_score = {n: float(np.mean([Mt[k][f(*R4.feats(descr[k]))]["s6"] for k in train])) for n, f in rules.items()}
        rbest = max(rule_score, key=rule_score.get)
        pcf = max(RU.PCF_VARIANTS["PCF-reach generous, drop-late default"], key=lambda c: float(np.mean([Mt[k][c]["s6"] for k in train])))
        g1 = [T.gap(k, bss)[0] for k in hard]; unk = [T.gap(k, bss)[1] for k in hard]
        g2 = [T.gap(k, rules[rbest](*R4.feats(T.descr[k])))[0] for k in hard]
        g3 = [T.gap(k, pcf)[0] for k in hard]
        st = {}
        for k in hard:
            s = structure(T.oracle[k]); st[s] = st.get(s, 0) + 1
        share = {s: v / len(hard) for s, v in st.items()}
        h4 = sum(1 for v in share.values() if v >= 0.10)
        h1, h2, h3 = float(np.nanmean(g1)), float(np.nanmean(g2)), float(np.nanmean(g3))
        hardv = h1 >= 2.0 and h2 >= 1.0 and h3 >= 1.0 and h4 >= 4
        o = old.get(f"hardness_{part}", {})
        out["sets"][part] = dict(n_hard=len(hard), H1=h1, H2=h2, H2_rule=rbest, H3=h3, H3_setup=pcf, H4=h4, structures=share, HARD=hardv, unkept_bss=float(np.mean(unk)),
                                 regimes={r: len(T.group(r)) for r in ("light", "near capacity", "overload")})
        L.append(f"| {part} | {len(hard)} | {h1:.2f} ({o.get('H1', float('nan')):.2f}) | {h2:.2f} [{rbest}] ({o.get('H2', float('nan')):.2f}) | {h3:.2f} ({o.get('H3', float('nan')):.2f}) | {h4} ({o.get('H4', 'na')}) | {'HARD' if hardv else 'EASY'} ({'HARD' if o.get('HARD') else 'EASY'}) | {np.mean(unk):.2f} |")
        L.append(f"|  | structures: " + ", ".join(f"{s} {v:.2f}" for s, v in sorted(share.items(), key=lambda x: -x[1])[:6]) + " | | | | | | |")
    out["rule_best"] = rbest
    out["rule_training_score6"] = rule_score
    L += ["", f"Rules on the training mixes under score6 (mean score6): " + ", ".join(f"{n} {v:.2f}" for n, v in sorted(rule_score.items(), key=lambda x: -x[1])) + ".",
          "", "Plain reading: see the HARD/EASY column; H1 (best single safe gap) says whether a fixed setup is enough, H4 whether the oracle's structure varies."]
    open(os.path.join(V6, "step0_rescore.md"), "w").write("\n".join(L) + "\n")
    json.dump(out, open(os.path.join(V6, "step0.json"), "w"), indent=1, default=float)
    print("\n".join(L))


if __name__ == "__main__":
    report()
