#!/usr/bin/env python3
"""T1b: corrected voice bound. Eq. 6 (WFQ) uses the class's OWN maximum packet size in the L/R_x term; the 2L/C term keeps
L = 1514 B. Eq. 4 (strict priority) keeps L = 1514 B (a packet of any class may be in transmission). Maximum packet sizes
are measured per class from the generated traffic (wire bytes). Outputs results/bounds/voice_bound.md and the corrected
masks results/bounds/mask_grid_v2.json, mask_train_v2.json (run 1's mask files are untouched). The legacy check stays in
overnight/mask.py. Usage: python3 overnight2/bounds.py"""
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
import overnight.grid as G                                         # noqa: E402
import overnight.sla as sla                                        # noqa: E402
import overnight.mask as MK                                        # noqa: E402

OUT = os.path.join(ROOT, "results", "bounds")
BUDGET_MS = 20.0
L_MAX = 1514 * 8


def max_pkt_bits(scn, seeds):
    """largest wire packet per class in the generated traffic (bits), max over seeds"""
    out = {c: 0 for c in S.CLS}
    for r in seeds:
        for f, s in zip(S.flows_of(scn), S.schedule(scn, r)):
            if s["pkts"]:
                out[f["cls"]] = max(out[f["cls"]], max(S.P.wire(p) * 8 for _, p in s["pkts"]))
    return out


def bounds_v2(scn, cid, seeds, lmax):
    d = S.parse_cid(cid)
    X = S.SCN[scn]
    C = float(X["C"])
    lam = MK._rates(scn, seeds)
    if d["outer"] == "SP" or d["setup"] == "1q":
        bv = MK._burst(scn, seeds, "voice", C)
        dv = (bv + L_MAX) / C
        avail = C - lam["voice"]
        bg = MK._burst(scn, seeds, "gaming", avail)
        dg = (bv + bg + L_MAX) / avail if lam["gaming"] < avail else float("inf")
        if d["setup"] == "1q":
            dv = dg = float("inf")
    elif d["outer"] == "WFQ":
        o = {}
        for c in ("voice", "gaming"):
            w = S.wfq_share(d["wfq"], scn, c)
            R = w * C
            o[c] = (MK._burst(scn, seeds, c, R) / R + lmax[c] / R + 2 * L_MAX / C) if (lam[c] <= R and R > 0) else float("inf")
        dv, dg = o["voice"], o["gaming"]
    else:
        dv = dg = float("inf")
    return dict(voice_ms=1e3 * dv, gaming_ms=1e3 * dg)


def build(mixes, seeds, cids, path, lm):
    out = {}
    for k in mixes:
        B = {c: bounds_v2(k, c, seeds, lm[k]) for c in cids}
        feas = any(b["gaming_ms"] <= BUDGET_MS for b in B.values())
        allowed = [c for c in cids if B[c]["voice_ms"] <= BUDGET_MS and (not feas or B[c]["gaming_ms"] <= BUDGET_MS)]
        voice_ok = [c for c in cids if B[c]["voice_ms"] <= BUDGET_MS]
        out[k] = dict(gaming_feasible=feas, allowed=allowed, n_allowed=len(allowed), n_voice_ok=len(voice_ok),
                      bounds={c: [round(B[c]["voice_ms"], 3), round(B[c]["gaming_ms"], 3)] for c in cids},
                      max_pkt_bytes={c: lm[k][c] // 8 for c in S.CLS}, rates_mbps={c: round(v / 1e6, 4) for c, v in MK._rates(k, seeds).items()})
    json.dump(dict(method=__doc__, budget_ms=BUDGET_MS, seeds=list(seeds), masks=out), open(path, "w"))
    return out


def main():
    os.makedirs(OUT, exist_ok=True)
    J = G.register_all()
    cids = sla.all_setups()
    lm = {}
    for part, seeds in (("grid", J["grid_seeds"]), ("train", J["train_seeds"])):
        for k in J[part]:
            lm[k] = max_pkt_bits(k, seeds[:3])
    old = json.load(open(os.path.join(ROOT, "results", "grid_sweep", "mask_grid.json")))["masks"]
    mg = build(list(J["grid"]), J["grid_seeds"], cids, os.path.join(OUT, "mask_grid_v2.json"), lm)
    mt = build(list(J["train"]), J["train_seeds"], cids, os.path.join(OUT, "mask_train_v2.json"), lm)
    L = ["# Corrected voice bound at the 20 ms budget (T1b)", "",
         "Eq. 4 (strict priority): D_v <= (b_v + L) / C with L = 1514 B. Eq. 6 (WFQ): D_x <= b_x(R_x) / R_x + L_x / R_x + 2 L / C with L_x the class's own largest packet "
         "(measured on the generated traffic) and L = 1514 B; valid while lambda_x <= R_x = w_x C. Bursts b from the arrival envelopes of the mix's seeds (max over seeds). "
         "Legacy = run 1's check with L = 1514 B in both terms.", "",
         f"Largest voice packet on the wire: {sorted({v['max_pkt_bytes']['voice'] for v in mg.values()})} B; gaming {sorted({v['max_pkt_bytes']['gaming'] for v in mg.values()})} B; best effort {sorted({v['max_pkt_bytes']['be'] for v in mg.values()})} B.", "",
         "| cell | voice+gaming load | SP voice (ms) | WFQ-gbr voice: legacy / corrected (ms) | WFQ-pdb voice | WFQ-prio voice | SP gaming (ms) | WFQ-gbr gaming | gaming feasible | setups forbidden by the voice check: legacy / corrected (of 528) | allowed (voice and gaming) legacy / corrected |",
         "|---|---|---|---|---|---|---|---|---|---|---|"]
    rep = {"SP": "1pc|-|SP|FIFO|tail|none", "gbr": "1pc|-|WFQ-gbr|FIFO|tail|none", "pdb": "1pc|-|WFQ-pdb|FIFO|tail|none", "prio": "1pc|-|WFQ-prio|FIFO|tail|none"}
    for k in J["grid"]:
        v, o = mg[k], old[k]
        legacy_forbid = 528 - sum(1 for c in cids if o["bounds"][c][0] <= BUDGET_MS)
        L.append(f"| {k} | {J['grid'][k]['vg_ach']:.3f} | {v['bounds'][rep['SP']][0]:.1f} | {o['bounds'][rep['gbr']][0]:.1f} / {v['bounds'][rep['gbr']][0]:.1f} | {v['bounds'][rep['pdb']][0]:.1f} | {v['bounds'][rep['prio']][0]:.1f} | "
                 f"{v['bounds'][rep['SP']][1]:.1f} | {v['bounds'][rep['gbr']][1]:.1f} | {'yes' if v['gaming_feasible'] else 'no'} | {legacy_forbid} / {528 - v['n_voice_ok']} | {o['n_allowed']} / {v['n_allowed']} |")
    L += ["", f"Training mixes: corrected voice check forbids {sorted({528 - v['n_voice_ok'] for v in mt.values()})} setups per mix (legacy: 132 or 0 depending on the mix); allowed sets {sorted({v['n_allowed'] for v in mt.values()})}.",
          "", "Reading: the L/R_v term for voice shrinks from 1514 B to the voice packet size, which cuts 13 to 17 ms off the guaranteed-rate WFQ bound; guaranteed-rate WFQ is admitted for voice wherever the corrected bound is at or below 20 ms (see the column). The gaming bounds are unchanged in spirit (gaming packets are near 1514 B)."]
    open(os.path.join(OUT, "voice_bound.md"), "w").write("\n".join(L) + "\n")
    print("\n".join(L))


if __name__ == "__main__":
    main()
