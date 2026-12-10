#!/usr/bin/env python3
"""Side test (outside the grid): one gaming flow at 2x and 4x its guaranteed rate in the near-capacity cell rho 1.0,
split 5/75/20. Scored on the compliant flows (core20, lambda 20). Shows per-flow isolation: the best setup with a
per-flow bucket against the best without any bucket, the oracle, the best single safe setup of the grid, PCF-reach.
Output results/grid_sweep/side_test.md"""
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

OUT = os.path.join(ROOT, "results", "grid_sweep")


def main():
    J = G.register_all()
    cells = list(J["side"])
    R, n_err = AG.load_runs(os.path.join(OUT, "side"))
    M = AG.summarise(R, cells)
    setups = sorted(set.intersection(*[set(M[k]) for k in cells]) - {sla.SHARED_QUEUE})
    gates = json.load(open(os.path.join(OUT, "gates.json")))
    bss = gates["best_single_safe"]
    best = lambda cands, k: max(cands, key=lambda c: (M[k][c]["s20"], -M[k][c]["gaming"], M[k][c]["be_thr"]))
    L = ["# Side test: one flow above its guarantee (core20, lambda 20, compliant flows scored)", "",
         f"Base cell {J['side'][cells[0]]['base']} (8 calls, 7 gaming flows, best effort 0.184 of the link); the first gaming flow at 2x and 4x of 2.2 Mbit/s. Runs: {sum(len(v) for k in cells for v in R[k].values())}, {n_err} errors.", "",
         "| point | policy | setup | compliant gaming late-or-lost % | heavy flow late-or-lost % | voice % | best effort Mbit/s | score | gap to oracle (pp) |", "|---|---|---|---|---|---|---|---|---|"]
    out = {}
    for k in cells:
        orc = best(setups, k)
        pol = [("oracle", orc), ("best single safe setup (grid)", bss), ("best setup with a bucket per flow", best([c for c in setups if S.parse_cid(c)["tb"] == "flow"], k)),
               ("best setup with a bucket per class", best([c for c in setups if S.parse_cid(c)["tb"] == "class"], k)),
               ("best setup without any bucket", best([c for c in setups if S.parse_cid(c)["tb"] == "none"], k)),
               ("PCF-reach strict (best of 4)", best(sla.PCF_STRICT, k)), ("closed-form rule", sla.rule_cid(J["side"][k]["vg_ach"])),
               ("strict priority (vendor default)", sla.STRICT_PRIORITY)]
        out[k] = {}
        for name, c in pol:
            m = M[k][c]
            hv = float(np.nanmean([x.get("heavy", float("nan")) for x in R[k][c].values()]))
            L.append(f"| {k} | {name} | {AG.words(c)} | {m['gaming']:.2f} | {hv:.2f} | {m['voice']:.2f} | {m['be_thr']:.2f} | {m['s20']:.2f} | {m['gaming'] - M[k][orc]['gaming']:+.2f} |")
            out[k][name] = dict(setup=c, gaming=m["gaming"], heavy=hv, voice=m["voice"], be=m["be_thr"], score=m["s20"], gap=m["gaming"] - M[k][orc]["gaming"])
    open(os.path.join(OUT, "side_test.md"), "w").write("\n".join(L) + "\n")
    json.dump(out, open(os.path.join(OUT, "side_test.json"), "w"), indent=1)
    print("\n".join(L))


if __name__ == "__main__":
    main()
