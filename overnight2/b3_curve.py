#!/usr/bin/env python3
"""B3: selector gap against the number of training mixes (12, 24, 48, 96, 144), kNN and the boosted-tree classifier
(the best selector of T3) and the MLP score regressor, 3 seeds, evaluated on the 12 grid cells with 100 noisy states per
cell. Needs results/grid_sweep/train, train96, train144 and results/offline/obs_dense.json (dense states are generated here
for the new mixes). Output results/offline/b3_curve.md, b3_curve.csv, fig_b3_curve.png."""
import csv
import json
import os
import sys
from multiprocessing import Pool

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
for p in ("scripts/rl", "scripts/rl/ps_agent", "scripts/rl/ps_theory"):
    sys.path.insert(0, os.path.join(ROOT, p))
sys.path.insert(0, ROOT)
import overnight.sla as sla                                        # noqa: E402
import overnight.grid as G                                         # noqa: E402
import overnight.analyse_grid as AG                                # noqa: E402
import overnight2.metrics as MT                                    # noqa: E402
import overnight2.offline_selectors as OS                          # noqa: E402

OUT = os.path.join(ROOT, "results", "offline")
SIZES = (12, 24, 48, 96, 144)
KINDS = ("knn", "hgb_cls")                                        # the MLP regressor is too slow at 144 mixes for tonight


def _obs_job(a):
    scn, rep = a
    return scn, rep, G.obs_samples(scn, rep, windows=OS.WINDOWS)


def main():
    T = MT.Table()
    J = T.J
    big = list(J["train144"])
    tables = {}
    for name in ("train", "train96", "train144"):
        d = os.path.join(ROOT, "results", "grid_sweep", name)
        if os.path.isdir(d):
            R, _ = AG.load_runs(d)
            tables[name] = AG.summarise(R, [k for k in big if k in R])
    M = {}
    for name in ("train", "train96", "train144"):
        for k, v in tables.get(name, {}).items():
            if v and k not in M:
                M[k] = v
    setups = T.setups
    have = [k for k in big if k in M and len(M[k]) >= len(setups)]
    print(f"{len(have)} training mixes with a full table", flush=True)
    scores = {k: np.array([M[k][c]["s20"] for c in setups]) for k in have}
    dense = json.load(open(OS.OBS_DENSE))["samples"]
    missing = [(k, r) for k in have if k not in dense for r in J["train_seeds"]]
    if missing:
        with Pool(24) as pool:
            for scn, rep, o in pool.map(_obs_job, missing, chunksize=4):
                dense.setdefault(scn, {})[str(rep)] = o
        json.dump(dict(windows_s=OS.WINDOWS, samples=dense), open(OS.OBS_DENSE, "w"))
    states_tr = {k: [o for sd in dense[k].values() for o in sd] for k in have}
    mask2 = json.load(open(os.path.join(ROOT, "results", "bounds", "mask_grid_v2.json")))["masks"]
    allowed = {k: set(mask2[k]["allowed"]) for k in J["grid"]}
    rng = np.random.default_rng(1)
    eval_states = {}
    for k in J["grid"]:
        all_s = [o for sd in dense[k].values() for o in sd]
        eval_states[k] = [all_s[i] for i in rng.choice(len(all_s), size=100, replace=False)]
    res = {}
    for n in SIZES:
        if n > len(have):
            continue
        for kind in KINDS:
            vals = []
            for seed in range(3):
                keys = list(rng.choice(have, size=n, replace=False)) if n < len(have) else have
                sel = OS.fit(kind, keys, scores, states_tr, seed)
                sel.setups = setups
                sel.idx = {c: i for i, c in enumerate(setups)}
                picks = {k: sel.pick(eval_states[k], [allowed[k]] * 100 if kind == "mlp_reg" else None) for k in J["grid"]}
                r = T.policy_metrics(picks)
                vals.append((r["agg"]["hard"]["score_gap_20"], r["agg"]["all"]["score_gap_20"], r["agg"]["hard"]["gaming_gap"]))
                print(f"{n} mixes {kind} seed {seed}: hard {vals[-1][0]:.2f}", flush=True)
            res[(n, kind)] = np.array(vals)
    L = ["# B3: selector gap against the number of training mixes (hard cells SLA score gap, mean ± std over 3 seeds; all-cells gap; hard gaming gap)", "",
         "| mixes | " + " | ".join(OS.main.__globals__.get("names", {}).get(k, k) if False else k for k in KINDS) + " |", "|---|" + "---|" * len(KINDS)]
    rows = []
    for n in SIZES:
        if (n, KINDS[0]) not in res:
            continue
        cells = []
        for kind in KINDS:
            v = res[(n, kind)]
            cells.append(f"{v[:, 0].mean():.2f} ± {v[:, 0].std():.2f} / {v[:, 1].mean():.2f} / {v[:, 2].mean():+.2f}")
            rows.append(dict(mixes=n, kind=kind, hard_mean=v[:, 0].mean(), hard_std=v[:, 0].std(), all_mean=v[:, 1].mean(), hard_gaming=v[:, 2].mean()))
        L.append(f"| {n} | " + " | ".join(cells) + " |")
    L += ["", "PPO gap against the number of mixes: not run tonight (DECISIONS2 16)."]
    open(os.path.join(OUT, "b3_curve.md"), "w").write("\n".join(L) + "\n")
    with open(os.path.join(OUT, "b3_curve.csv"), "w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    fig, ax = plt.subplots(figsize=(6, 3.8))
    for kind in KINDS:
        xs = [n for n in SIZES if (n, kind) in res]
        ax.errorbar(xs, [res[(n, kind)][:, 0].mean() for n in xs], yerr=[res[(n, kind)][:, 0].std() for n in xs], marker="o", capsize=3, label=kind)
    ax.set_xlabel("training mixes"); ax.set_ylabel("hard-cell SLA score gap to the oracle (points)")
    ax.set_title("B3: offline selector against training-set size (3 seeds, 100 noisy states per cell)", fontsize=9)
    ax.grid(alpha=0.3); ax.legend(fontsize=8)
    fig.tight_layout(); fig.savefig(os.path.join(OUT, "fig_b3_curve.png"), dpi=140)
    print("\n".join(L))


if __name__ == "__main__":
    main()
