#!/usr/bin/env python3
"""Phase 1a analysis with score6 (copy of overnight4/validate_testbed.py adapted to the live run directories): per cell,
Spearman rank correlation between the simulator's score6 (run 1 grid table, seeds 1-10) and the testbed score6 over the
setups run, the testbed gap of the simulator's oracle (best testbed score minus the testbed score of the simulator's
oracle), and drop-late versus drop-when-full where both were run. Testbed score per run = score6 of the run after the first
60 s (windows pooled). Output results/v6/validation6.md/.json. Usage: python3 overnight6/validate_testbed6.py"""
import glob
import json
import os
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
for p_ in ("scripts/rl", "scripts/rl/ps_agent", "scripts/rl/ps_theory"):
    sys.path.insert(0, os.path.join(ROOT, p_))
sys.path.insert(0, ROOT)
import ps_study3 as S                                              # noqa: E402
import overnight.sla as sla                                        # noqa: E402
import overnight.analyse_grid as AG                                # noqa: E402
import overnight6.score6 as S6                                     # noqa: E402

TB = os.path.join(S6.V6, "testbed", "runs")


def run_score(d, skip_s=60.0):
    m = json.load(open(os.path.join(d, "metrics6.json")))
    ws = [w for w in m["windows"] if w["t"] >= 3.0 + skip_s and not np.isnan(w["score6"])]
    if not ws:
        return None
    sent_g = sum(w["gaming"]["sent"] for w in ws); sent_v = sum(w["voice"]["sent"] for w in ws)
    g = 100 * sum(w["gaming"]["sent"] * w["gaming"]["lol_pct"] / 100 for w in ws if w["gaming"]["sent"]) / sent_g if sent_g else float("nan")
    v = 100 * sum(w["voice"]["sent"] * w["voice"]["lol_pct"] / 100 for w in ws if w["voice"]["sent"]) / sent_v if sent_v else float("nan")
    return dict(score6=S6.score6(g, v), gaming_lol=g, voice_lol=v, voice_violation_share=float(np.mean([w["voice_violation"] for w in ws])), be_mbps=float(np.mean([w["be"]["delivered_mbps"] for w in ws])), n_windows=len(ws))


def main():
    from scipy.stats import spearmanr
    spec = json.load(open(os.path.join(S6.V6, "phase1_validation.json")))["cells"]
    R, _ = S6.load_runs6(os.path.join(ROOT, "results", "grid_sweep", "grid"))
    L = ["# Phase 1a: testbed validation under score6 (3 cells x up to 6 setups x 3 min; score after the first 60 s)", ""]
    out = {}
    for lab, cs in spec.items():
        cell = cs["cell"]
        M = S6.means(R[cell])
        rows = {}
        for d in sorted(glob.glob(os.path.join(TB, f"*p1v_{lab.replace(' ', '_')}*")) + glob.glob(os.path.join(TB, f"*p1v_{lab}*"))):
            meta = json.load(open(os.path.join(d, "meta.json")))
            cid = meta["policy"][6:] if meta["policy"].startswith("fixed:") else meta.get("arm6", "")[6:]
            if os.path.exists(os.path.join(d, "metrics6.json")):
                rows[cid] = run_score(d)
        if not rows:
            L.append(f"## {lab} ({cell}): no runs"); continue
        common = [c for c in rows if c in M and rows[c]]
        rho = spearmanr([M[c]["s6"] for c in common], [rows[c]["score6"] for c in common]).correlation if len(common) >= 3 else float("nan")
        orc = cs["oracle_sim"]
        best_tb = max(common, key=lambda c: rows[c]["score6"])
        gap = rows[best_tb]["score6"] - rows[orc]["score6"] if orc in rows and rows[orc] else float("nan")
        L += [f"## {lab} ({cell}): Spearman {rho:.2f} over {len(common)} setups; simulator oracle {AG.words(orc)}: testbed gap {gap:+.2f} (best on the testbed: {AG.words(best_tb)})", "",
              "| setup | simulator score6 | testbed score6 | testbed gaming lol % | voice lol % | voice-violation windows | best effort Mbit/s |", "|---|---|---|---|---|---|---|"]
        for c in sorted(common, key=lambda c: -rows[c]["score6"]):
            r = rows[c]
            L.append(f"| {AG.words(c)} | {M[c]['s6']:.2f} | {r['score6']:.2f} | {r['gaming_lol']:.2f} | {r['voice_lol']:.2f} | {r['voice_violation_share']:.2f} | {r['be_mbps']:.2f} |")
        pairs = [(c, S.cid(**dict(S.parse_cid(c), drop="tail"))) for c in common if S.parse_cid(c)["drop"] == "late"]
        for a, b in pairs:
            if b in rows and rows[b]:
                L.append(f"\ndrop late vs drop when full ({AG.words(a)}): testbed {rows[a]['score6'] - rows[b]['score6']:+.2f}, simulator {M[a]['s6'] - M.get(b, {'s6': float('nan')})['s6']:+.2f}")
        out[lab] = dict(cell=cell, spearman=rho, oracle_sim=orc, testbed_gap_of_oracle=gap, best_testbed=best_tb, rows={c: dict(sim=M[c]["s6"], **rows[c]) for c in common})
        L.append("")
    open(os.path.join(S6.V6, "validation6.md"), "w").write("\n".join(L) + "\n")
    json.dump(out, open(os.path.join(S6.V6, "validation6.json"), "w"), indent=1, default=float)
    print("\n".join(L))


if __name__ == "__main__":
    main()
