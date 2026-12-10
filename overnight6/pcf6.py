#!/usr/bin/env python3
"""Step 0.4 (simulator analysis): PCF ceiling under score6 on T-A hard and T-W hard: per mix the best-in-set for PCF strict
and PCF generous with both drop defaults, picked on seeds A and scored on seeds B, against the family F ceiling and the
full (approximate) oracle; mean gap with paired bootstrap 95 % CI over mixes. Output results/v6/pcf_ceiling.md/.json."""
import json
import os
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
for p_ in ("scripts/rl", "scripts/rl/ps_agent", "scripts/rl/ps_theory"):
    sys.path.insert(0, os.path.join(ROOT, p_))
sys.path.insert(0, ROOT)
import overnight2.rules as RU                                      # noqa: E402
import overnight4.gen4 as G4                                       # noqa: E402
import overnight6.score6 as S6                                     # noqa: E402


def main():
    J = G4.register_all()
    F = json.load(open(os.path.join(S6.V6, "family_v6.json")))["F"]
    sets = dict(RU.PCF_VARIANTS)
    sets["family F (v6)"] = F
    L = ["# PCF ceiling under score6 (simulator analysis; approximate oracle; picks on seeds A, scores on seeds B)", "",
         "| set | T-A hard: mean gap to the full oracle [95 % CI] | T-W hard: mean gap [95 % CI] | T-A hard: gap of the full oracle's pick vs F ceiling |", "|---|---|---|---|"]
    out = {}
    for part in ("ta", "tw"):
        T = S6.Table6(part, J)
        hard = T.group("hard")
        out[part] = {}
        for name, cands in sets.items():
            gaps = []
            for k in hard:
                av = [c for c in cands if c in T.MA[k]]
                if not av:
                    gaps.append(np.nan); continue
                pick = max(av, key=lambda c: T.MA[k][c]["s6"])
                gaps.append(T.gap(k, pick)[0])
            gaps = np.array(gaps, float)
            out[part][name] = dict(mean=float(np.nanmean(gaps)), ci=S6.boot_ci(gaps), n=int((~np.isnan(gaps)).sum()))
    for name in sets:
        a, w = out["ta"][name], out["tw"][name]
        L.append(f"| {name} | {a['mean']:.2f} [{a['ci'][0]:.2f}, {a['ci'][1]:.2f}] (n {a['n']}) | {w['mean']:.2f} [{w['ci'][0]:.2f}, {w['ci'][1]:.2f}] (n {w['n']}) | |")
    L += ["", "Reading: the gap of a set is the score6 the oracle's setup gains over the best setup that the PCF (or F) can reach, picked on seeds A; a pick outside a mix's kept set is scored with its seed-A1 run (approximate)."]
    open(os.path.join(S6.V6, "pcf_ceiling.md"), "w").write("\n".join(L) + "\n")
    json.dump(out, open(os.path.join(S6.V6, "pcf_ceiling.json"), "w"), indent=1, default=float)
    print("\n".join(L))


if __name__ == "__main__":
    main()
