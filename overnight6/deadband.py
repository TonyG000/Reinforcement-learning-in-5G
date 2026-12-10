#!/usr/bin/env python3
"""Step 0.5: dead band. On the training mixes under score6, the voice+gaming load where the table-best strict-priority
setup and the table-best guaranteed-rate WFQ setup swap; lo = vg - 0.02, hi = vg + 0.02. Arms: 1pc|-|SP|FIFO|late|none below
lo, 1pc|-|WFQ-gbr|FIFO|late|none above hi, hold in between. If strict priority wins everywhere, say so.
Output results/v6/deadband.json. Usage: python3 overnight6/deadband.py"""
import json
import os
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
for p_ in ("scripts/rl", "scripts/rl/ps_agent", "scripts/rl/ps_theory"):
    sys.path.insert(0, os.path.join(ROOT, p_))
sys.path.insert(0, ROOT)
import overnight6.score6 as S6                                     # noqa: E402
import overnight4.gen4 as G4                                       # noqa: E402

SP, WFQ = "1pc|-|SP|FIFO|late|none", "1pc|-|WFQ-gbr|FIFO|late|none"


def main():
    J = G4.register_all()
    Mt, descr = S6.training_tables(J)
    train = sorted(Mt)
    # the two arms themselves (the dead band switches between exactly these two setups)
    pts = sorted((descr[k]["vg_ach"], Mt[k][SP]["s6"] - Mt[k][WFQ]["s6"]) for k in train)
    best_th, best_acc = None, -1
    for th in np.arange(0.60, 1.30, 0.005):
        acc = sum(1 for vg, d in pts if (d >= 0) == (vg <= th))
        if acc > best_acc:
            best_th, best_acc = float(round(th, 3)), acc
    sp_everywhere = all(d >= 0 for _, d in pts)
    # also the table-best of each family (any layout / bucket)
    import overnight.analyse_grid as AG
    pts2 = sorted((descr[k]["vg_ach"], max(Mt[k][c]["s6"] for c in S6.SETUPS if AG.outer_of(c) == "SP") - max(Mt[k][c]["s6"] for c in S6.SETUPS if AG.outer_of(c) == "WFQ-gbr")) for k in train)
    th2, acc2 = None, -1
    for th in np.arange(0.60, 1.30, 0.005):
        acc = sum(1 for vg, d in pts2 if (d >= 0) == (vg <= th))
        if acc > acc2:
            th2, acc2 = float(round(th, 3)), acc
    out = dict(swap_vg=best_th, agreement=f"{best_acc}/{len(pts)}", lo=round(best_th - 0.02, 3), hi=round(best_th + 0.02, 3), strict_priority_wins_everywhere=sp_everywhere,
               arm_below=SP, arm_above=WFQ, family_best_swap_vg=th2, family_best_agreement=f"{acc2}/{len(pts2)}",
               mean_sp_minus_wfq_by_bin={f"{lo:.1f}": float(np.mean([d for vg, d in pts if lo <= vg < lo + 0.1])) for lo in np.arange(0.2, 1.3, 0.1) if any(lo <= vg < lo + 0.1 for vg, _ in pts)},
               note="training mixes (UNIFORM + curriculum, seeds 11-15), score6; the threshold maximises the sign agreement of (SP - WFQ-gbr) with (vg <= threshold)")
    if sp_everywhere:
        out["arm2"] = SP
        out["note"] += "; strict priority wins on every training mix, so arm 2 is strict priority with drop late"
    os.makedirs(S6.V6, exist_ok=True)
    json.dump(out, open(os.path.join(S6.V6, "deadband.json"), "w"), indent=1)
    print(json.dumps(out, indent=1))


if __name__ == "__main__":
    main()
