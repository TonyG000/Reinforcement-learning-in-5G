#!/usr/bin/env python3
"""T7: evaluate the frozen policies on the frozen test tables (T-A, T-B, T-W, slice W, grid): per regime mean gap with
bootstrap CI, gaming pp gap, voice violations, starvation; H1-H4 per set; W1, W1-W, W2 (distilled tree), H-G; surrogate
tracking on T-W. Output results/v4/eval/<part>_table.md, results/v4/eval/criteria.json, results/v4/summary_eval.md.
Usage: python3 overnight4/report4.py"""
import json
import os
import pickle
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
for p in ("scripts/rl", "scripts/rl/ps_agent", "scripts/rl/ps_theory"):
    sys.path.insert(0, os.path.join(ROOT, p))
sys.path.insert(0, ROOT)
import space as X                                                  # noqa: E402
import overnight.sla as sla                                        # noqa: E402
import overnight4.gen4 as G4                                       # noqa: E402
import overnight4.rules4 as R4                                     # noqa: E402
import overnight4.eval4 as E4                                      # noqa: E402
import overnight4.train4 as T4                                     # noqa: E402

V4 = os.path.join(ROOT, "results", "v4")
OUT = os.path.join(V4, "eval")
MODELS = os.path.join(ROOT, "FROZEN", "models")
SETUPS = sla.all_setups()


def load_policies():
    """name -> object with pick(states, allowed) ; plus non-learned callables"""
    pols = {}
    for pool in ("uniform", "curr"):
        d = os.path.join(MODELS, pool)
        if not os.path.isdir(d):
            continue
        for n in ("knn", "rf_cls", "hgb_cls", "hgb_reg", "mlp_reg"):
            p = os.path.join(d, f"{n}_s0.pkl")
            if os.path.exists(p):
                pols[f"{n} [{pool}]"] = E4.load_pickle(p)
        p = os.path.join(d, "ppo_s0.zip")
        if os.path.exists(p):
            pols[f"ppo [{pool}]"] = T4.PPOPolicy(p, None)
    # route 4 log-trained policies (eps 0.05, N 10k) if present
    p = os.path.join(V4, "route4", "policies_e0.05_n10000.pkl")
    if os.path.exists(p):
        for n, pol in E4.load_pickle(p).items():
            pols[f"route 4 {n} (eps 0.05, N 10k)"] = pol
    return pols


def nonlearned(M_train, train_mixes, descr_train):
    rs = pickle.load(open(os.path.join(V4, "rstar.pkl"), "rb"))
    NL = dict(R4.NONLEARNED)
    bss = R4.best_single_safe(M_train, train_mixes, SETUPS)
    NL["best single safe setup"] = lambda vg, vs, h, c=bss: c
    NL[f"R4 (a {rs['a']:.2f}, b {rs['b']:.1f})"] = R4.r4(rs["a"], rs["b"])
    for n, cands in R4.PCF_SETS.items():
        best = max(cands, key=lambda c: float(np.mean([M_train[k][c]["s20"] for k in train_mixes])))
        NL[n + " (best of set on training)"] = lambda vg, vs, h, c=best: c
    return NL, rs, bss


def main():
    os.makedirs(OUT, exist_ok=True)
    J = G4.register_all()
    G4.install_schedule_wrapper()
    # training table for the non-learned choices and the rule gap
    M_train, descr_train = {}, {}
    for p in ("trainU", "curr"):
        if J.get(p):
            Mp, _ = R4.load_table(p)
            for k in J[p]:
                if k in Mp and len(Mp[k]) >= len(SETUPS):
                    M_train[k] = Mp[k]; descr_train[k] = J[p][k]
    train_mixes = list(M_train)
    NL, rs, bss = nonlearned(M_train, train_mixes, descr_train)
    rstar_name = rs["rstar"]
    rstar_fn = NL.get(rstar_name) or R4.r4(rs["a"], rs["b"])
    pols = load_policies()
    masks = {}
    for part in ("ta", "tb", "tw", "gridv"):
        p = os.path.join(V4, f"mask_{part}.json")
        if os.path.exists(p):
            masks.update({k: v["allowed"] for k, v in json.load(open(p))["masks"].items()})
    tables = {}
    parts = ("ta", "tb", "tw")
    for i, a in enumerate(sys.argv):
        if a == "--parts":
            parts = tuple(sys.argv[i + 1].split(","))
    for part in parts:
        if os.path.isdir(os.path.join(V4, part)) and all(os.path.exists(os.path.join(V4, part, f"{k}__r10.csv.gz")) for k in list(J[part])[:3]):
            tables[part] = E4.TestTable(part, J)
    crit = {}
    all_rows = {}
    W = E4.slice_w(list(tables.values()), rstar_fn, {k: J[p][k] for p in tables for k in J[p]})
    Wset = {(p, k) for p, k in W}
    crit["W"] = dict(size=len(W), prevalence_TA=(sum(1 for p, k in W if p == "ta") / len(tables["ta"].mixes)) if "ta" in tables else None, members=W)
    for part, T in tables.items():
        descr = J[part]
        picks = {}
        for n, f in NL.items():
            picks[n] = {k: [f(*R4.feats(descr[k]))] for k in T.mixes}
        for n, pol in pols.items():
            use_mask = n.startswith("hgb_reg") or n.startswith("ppo")
            picks[n] = {k: pol.pick(T.states[k], masks.get(k) if use_mask else None) for k in T.mixes}
        res = {n: T.gaps(pk) for n, pk in picks.items()}
        rows = {}
        for n, per in res.items():
            rm = T.regime_means(per)
            hard = [k for k in T.mixes if T.reg[k] != "light"]
            ci = E4.boot_ci([per[k]["gap"] for k in hard])
            rows[n] = dict(regimes={r: v[0] for r, v in rm.items()}, n={r: v[1] for r, v in rm.items()}, hard_ci=ci,
                           gaming_gap_hard=float(np.mean([per[k]["gaming_gap"] for k in hard])), viol_hard=float(np.sum([per[k]["viol"] for k in hard])),
                           starved_hard=float(np.sum([per[k]["starved"] for k in hard])), unkept=float(np.mean([per[k]["unkept"] for k in T.mixes])),
                           per_mix={k: per[k]["gap"] for k in T.mixes})
        all_rows[part] = rows
        # hardness
        hz = E4.hardness(T, picks["best single safe setup"], picks[rstar_name] if rstar_name in picks else picks[list(NL)[3]], picks["PCF-reach generous, drop-late (best of set on training)"])
        crit[f"hardness_{part}"] = hz
        # table
        L = [f"# {part}: gaps to the deployable oracle (oracle-A scored on B; APPROXIMATE oracle from halving), 100 noisy states per mix", "",
             f"Mixes {len(T.mixes)}; regimes light {T.regime_means(res[list(res)[0]])['light'][1]}, near capacity {T.regime_means(res[list(res)[0]])['near capacity'][1]}, overload {T.regime_means(res[list(res)[0]])['overload'][1]}. "
             f"Hardness: H1 {hz['H1']:.2f} ({'pass' if hz['H1_pass'] else 'fail'}), H2 {hz['H2']:.2f} ({'pass' if hz['H2_pass'] else 'fail'}), H3 {hz['H3']:.2f} ({'pass' if hz['H3_pass'] else 'fail'}), H4 {hz['H4']} structures ({'pass' if hz['H4_pass'] else 'fail'}) -> **{'HARD' if hz['HARD'] else 'EASY'}**.", "",
             "| policy | light | near capacity | overload | hard (95 % CI) | all | gaming pp gap (hard) | voice-violating picks (hard) | starving picks (hard) | unkept picks |", "|---|---|---|---|---|---|---|---|---|---|"]
        for n, r in sorted(rows.items(), key=lambda x: x[1]["regimes"]["hard"]):
            L.append(f"| {n} | {r['regimes']['light']:.2f} | {r['regimes']['near capacity']:.2f} | {r['regimes']['overload']:.2f} | {r['regimes']['hard']:.2f} [{r['hard_ci'][0]:.2f}, {r['hard_ci'][1]:.2f}] | {r['regimes']['all']:.2f} | {r['gaming_gap_hard']:+.2f} | {r['viol_hard']:.1f} | {r['starved_hard']:.1f} | {r['unkept']:.3f} |")
        L += ["", "Oracle structures over hard-regime mixes: " + ", ".join(f"{s}: {v:.2f}" for s, v in sorted(hz["H4_structures"].items(), key=lambda x: -x[1]))]
        open(os.path.join(OUT, f"{part}_table.md"), "w").write("\n".join(L) + "\n")
    # W1: best learned/hybrid vs best non-learned on T-A hard
    if "ta" in tables:
        rows = all_rows["ta"]
        T = tables["ta"]
        hard = [k for k in T.mixes if T.reg[k] != "light"]
        nl_names = [n for n in rows if n in NL]
        ln_names = [n for n in rows if n not in NL]
        best_nl = min(nl_names, key=lambda n: rows[n]["regimes"]["hard"])
        best_ln = min(ln_names, key=lambda n: rows[n]["regimes"]["hard"]) if ln_names else None
        if best_ln:
            ci, mean = E4.paired_ci([rows[best_nl]["per_mix"][k] for k in hard], [rows[best_ln]["per_mix"][k] for k in hard])
            crit["W1"] = dict(best_nonlearned=best_nl, best_learned=best_ln, nl_gap=rows[best_nl]["regimes"]["hard"], ln_gap=rows[best_ln]["regimes"]["hard"], diff=mean, ci=ci,
                              passed=bool(crit["hardness_ta"]["HARD"] and mean >= 0.3 and ci[0] > 0), hard_set=crit["hardness_ta"]["HARD"])
        # W1-W on slice W (all parts)
        wk = [(p, k) for p, k in W if p in all_rows]
        if wk and best_ln:
            a = [all_rows[p][best_nl]["per_mix"][k] for p, k in wk]
            b = [all_rows[p][best_ln]["per_mix"][k] for p, k in wk]
            ci, mean = E4.paired_ci(a, b)
            crit["W1W"] = dict(n=len(wk), nl_gap=float(np.mean(a)), ln_gap=float(np.mean(b)), diff=mean, ci=ci, passed=bool(mean >= 0.3 and ci[0] > 0))
        # H-G: curriculum vs uniform for each learner family
        hg = {}
        for n in ("knn", "rf_cls", "hgb_cls", "hgb_reg", "mlp_reg", "ppo"):
            u, c = f"{n} [uniform]", f"{n} [curr]"
            if u in rows and c in rows and wk:
                wu = float(np.mean([all_rows[p][u]["per_mix"][k] for p, k in wk])); wc = float(np.mean([all_rows[p][c]["per_mix"][k] for p, k in wk]))
                hu, hc = rows[u]["regimes"]["hard"], rows[c]["regimes"]["hard"]
                hg[n] = dict(W_uniform=wu, W_curr=wc, TA_hard_uniform=hu, TA_hard_curr=hc, passed=bool(wu - wc >= 0.2 and hc - hu <= 0.1))
        crit["HG"] = hg
        # W2: distilled tree from the best learned policy
        if best_ln:
            from sklearn.tree import DecisionTreeClassifier
            pol = pols[best_ln]
            st = json.load(open(G4.STATES))
            Xs = np.array([o for p in ("trainU", "curr") for k in J.get(p, {}) if k in st for sd in st[k].values() for o in sd])[:20000]
            labels = pol.pick(Xs, None)
            y = np.array([T4.IDX[c] for c in labels])
            w2 = {}
            for depth in (3, 4, 5):
                tree = DecisionTreeClassifier(max_depth=depth, random_state=0).fit(Xs, y)
                picks_t = {k: [SETUPS[int(i)] for i in tree.predict(T.states[k])] for k in T.mixes}
                g = T.gaps(picks_t)
                hv = float(np.mean([g[k]["gap"] for k in hard]))
                w2[depth] = dict(hard_gap=hv, leaves=int(tree.get_n_leaves()), n_distinct_setups=len(set(labels)))
            crit["W2"] = dict(policy=best_ln, policy_hard_gap=rows[best_ln]["regimes"]["hard"], trees=w2, passed=bool(w2[4]["hard_gap"] - rows[best_ln]["regimes"]["hard"] <= 0.3))
    # surrogate tracking on T-W
    if "tw" in tables:
        T = tables["tw"]
        from scipy.stats import spearmanr
        pred = [J["tw"][k]["pred_gap"] for k in T.mixes]
        act = [T.MA[k][T.oracle[k]]["s20"] - T.MA[k][rstar_fn(*R4.feats(J["tw"][k]))]["s20"] if rstar_fn(*R4.feats(J["tw"][k])) in T.MA[k] else np.nan for k in T.mixes]
        ok = ~np.isnan(act)
        crit["surrogate_tw"] = dict(spearman=float(spearmanr(np.array(pred)[ok], np.array(act)[ok]).correlation), n=int(ok.sum()), mean_pred=float(np.mean(pred)), mean_actual=float(np.nanmean(act)))
    json.dump(dict(criteria=crit, rows={p: {n: {k: v for k, v in r.items() if k != "per_mix"} for n, r in rows.items()} for p, rows in all_rows.items()}), open(os.path.join(OUT, "criteria.json"), "w"), indent=1, default=float)
    print(json.dumps({k: v for k, v in crit.items() if k != "W"}, indent=1, default=float)[:3000])


if __name__ == "__main__":
    main()
