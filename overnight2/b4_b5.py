#!/usr/bin/env python3
"""B4 robustness (per-flow gaming rate -20 % / +20 %, 12 cells x 10 seeds) and B5 link scale (C = 10 and 40 Mbit/s,
hard cells, 5 seeds): is the oracle's structure (drop rule, outer rule, policer) stable, and where does the knee move?
Output results/master/b4_robust.md, b5_link.md. Usage: python3 overnight2/b4_b5.py"""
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
import overnight.grid as G                                         # noqa: E402
import overnight.analyse_grid as AG                                # noqa: E402
import overnight2.metrics as MT                                    # noqa: E402
import overnight2.rules as RU                                      # noqa: E402

OUT = os.path.join(ROOT, "results", "master")


def family(c):
    d = S.parse_cid(c)
    return f"{AG.outer_of(c)}, {d['drop']}, bucket {d['tb']}, {d['setup']}"


def analyse(part, title, fname, base_T):
    J = G.register_all()
    cells = list(J[part])
    d = os.path.join(ROOT, "results", "grid_sweep", part)
    if not os.path.isdir(d):
        print(part, "missing")
        return None
    R, n_err = AG.load_runs(d)
    cells = [k for k in cells if R.get(k)]
    if not cells:
        return None
    M = AG.summarise(R, cells)
    setups = sorted(set.intersection(*[set(M[k]) for k in cells]) - {sla.SHARED_QUEUE})
    best = lambda cands, k: max(cands, key=lambda c: (M[k][c]["s20"], -M[k][c]["gaming"], M[k][c]["be_thr"]))
    bss = json.load(open(os.path.join(ROOT, "results", "grid_sweep", "gates.json")))["best_single_safe"]
    L = [f"# {title}", "", f"Runs {sum(len(v) for k in cells for v in R[k].values())}, errors {n_err}; {len(cells)} cells with data.", "",
         "| cell | C Mbit/s | voice+gaming | base cell oracle (grid) | oracle here | same family | oracle gaming % | best single safe gap | rule R1 (0.91) gap | PCF-reach drop-late gap | PCF-reach drop-when-full gap | best SP gap | best WFQ gap |",
         "|---|---|---|---|---|---|---|---|---|---|---|---|---|"]
    same = 0
    for k in cells:
        dd = J[part][k]
        basek = k.split("-rate")[0].split("-C")[0]
        orc_base = base_T.oracle["s20"][basek]
        orc = best(setups, k)
        vg = dd["vg_ach"]
        gp = lambda c: f"{M[k][orc]['s20'] - M[k][c]['s20']:.2f}"
        fam_same = family(orc) == family(orc_base)
        same += fam_same
        L.append(f"| {k} | {dd.get('C', 20e6) / 1e6:.0f} | {vg:.3f} | {family(orc_base)} | {family(orc)} | {'yes' if fam_same else 'no'} | {M[k][orc]['gaming']:.2f} | {gp(bss)} | {gp(RU.r1(0.91, vg))} | "
                 f"{gp(best(RU.PCF_VARIANTS['PCF-reach generous, drop-late default'], k))} | {gp(best(RU.PCF_VARIANTS['PCF-reach generous, drop-when-full default'], k))} | {gp(best([c for c in setups if AG.outer_of(c) == 'SP'], k))} | {gp(best([c for c in setups if AG.outer_of(c).startswith('WFQ')], k))} |")
    L += ["", f"Oracle family (outer rule, drop rule, bucket, queue layout) unchanged from the base cell in {same} of {len(cells)} cells; drop late in {sum(S.parse_cid(best(setups, k))['drop'] == 'late' for k in cells)} of {len(cells)}."]
    open(os.path.join(OUT, fname), "w").write("\n".join(L) + "\n")
    print("\n".join(L[-2:]))
    return L


def main():
    base_T = MT.Table()
    analyse("robust", "B4 robustness: per-flow gaming rate scaled by 0.8 and 1.2 (guarantee 2.2 Mbit/s unchanged), 12 cells x 10 seeds, core20 lambda 20", "b4_robust.md", base_T)
    analyse("link", "B5 link scale: C = 10 and 40 Mbit/s, hard cells with calls and flows scaled with the link, 5 seeds (outside the main claim)", "b5_link.md", base_T)


if __name__ == "__main__":
    main()
