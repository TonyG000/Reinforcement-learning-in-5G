#!/usr/bin/env python3
"""Simulator-only prototype (13 Oct 2026): a hybrid outer rule — voice always first (strict priority), earliest deadline
first only between gaming and best-effort. Question: does it keep what EDF across classes gains at gaming 0.9 / 1.1 of the
link while taking voice off the deadline knife edge? The shared simulator is not edited: make_outer is swapped in this
process only, for configurations whose outer rule is EDF. Compared on seeds 1-10 with the plain-EDF versions and with the
best non-EDF configurations (from the exhaustive truth). Output results/pktsched/hybrid/hybrid_proto.json"""
import json
import os
import sys
from multiprocessing import Pool

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
sys.path.insert(0, os.path.join(os.path.dirname(HERE), "ps_agent"))
import ps_study3 as S                                              # noqa: E402
import pktsched.outer as O                                         # noqa: E402
import pktsched.sim as SIM                                         # noqa: E402
import evalc as E                                                  # noqa: E402
import ps_study3_an as A                                           # noqa: E402

OUT = os.path.join(S.P.ROOT, "results", "pktsched", "hybrid")


class OuterVoiceFirstEDF(O.OuterEDF):
    """voice (class 0) whenever it has a packet; otherwise EDF between gaming and best-effort"""

    def select(self, backlogged, cand_deadline):
        if backlogged[0] == 0:
            return 0
        return super().select(backlogged, cand_deadline)


_orig = O.make_outer


def hybrid_make_outer(cfg, gsum):
    if cfg.outer == "edf":
        return OuterVoiceFirstEDF()
    return _orig(cfg, gsum)


def run(a):
    scn, rep, cid, hybrid = a
    if hybrid:
        O.make_outer = hybrid_make_outer
        SIM.make_outer = hybrid_make_outer
    g, lf = S.sim_one(scn, rep, cid)
    v = g.get("voice", {}).get("miss_pct", 0.0)
    gk = "gaming_normal" if "gaming_normal" in g else "gaming"
    gg = g.get(gk, {}).get("miss_pct", 0.0)
    be = g.get("be", {})
    sh = lf["be_share_median"]
    fail = v > 1.0 or (be and not np.isnan(sh) and sh < 0.05)
    return dict(scn=scn, rep=rep, cfg=cid, hybrid=hybrid, voice=v, gaming=gg, score=v + gg, fail=bool(fail),
                be=be.get("thr_mbps", 0.0), voice_p95=g.get("voice", {}).get("d_p95", float("nan")))


def main():
    os.makedirs(OUT, exist_ok=True)
    pts = ["g0.90", "g1.10", "m2x", "mix-gaming-heavy-1.1"]
    edf_cfgs = {}
    for scn in pts:
        D = E.load_truth(scn)
        ranked = E.rank_all(D)
        edf = [c for c, s in ranked if S.parse_cid(c)["outer"] == "EDF" and S.parse_cid(c)["order"] == "FIFO" and S.parse_cid(c)["drop"] in ("tail", "late") and S.parse_cid(c)["tb"] != "link"][:6]
        edf_cfgs[scn] = edf
    jobs = [(scn, r, c, h) for scn in pts for c in edf_cfgs[scn] for r in range(1, 11) for h in (False, True)]
    with Pool(int(sys.argv[1]) if len(sys.argv) > 1 else 8) as p:
        res = p.map(run, jobs)
    out = {}
    for scn in pts:
        D = E.load_truth(scn)
        ranked = E.rank_all(D)
        best_non_edf = next(c for c, s in ranked if S.parse_cid(c)["outer"] != "EDF" and S.parse_cid(c)["order"] == "FIFO"
                            and S.parse_cid(c)["drop"] in ("tail", "late") and S.parse_cid(c)["tb"] != "link")
        bn = E.summ(D, best_non_edf)
        rows = []
        for c in edf_cfgs[scn]:
            for h in (False, True):
                xs = [x for x in res if x["scn"] == scn and x["cfg"] == c and x["hybrid"] == h]
                d = np.array([x["score"] - D[best_non_edf][x["rep"]]["score"] for x in xs])
                hw = float(A.tcrit(len(d) - 1) * d.std(ddof=1) / np.sqrt(len(d)))
                rows.append(dict(cfg=c, hybrid=h, score=float(np.mean([x["score"] for x in xs])), voice=float(np.mean([x["voice"] for x in xs])),
                                 gaming=float(np.mean([x["gaming"] for x in xs])), fails=sum(x["fail"] for x in xs), be=float(np.mean([x["be"] for x in xs])),
                                 voice_p95=float(np.mean([x["voice_p95"] for x in xs])), vs_best_non_edf=float(d.mean()), hw=hw))
        out[scn] = dict(best_non_edf=best_non_edf, best_non_edf_score=bn["score"], best_non_edf_be=bn["be_mbps"], rows=rows)
        print(f"\n{scn}: best non-EDF (reduced space) {best_non_edf} misses {bn['score']:.2f} %")
        for r in rows:
            print(f"  {'HYBRID' if r['hybrid'] else 'EDF   '} {r['cfg']:44s} misses {r['score']:6.2f} (voice {r['voice']:5.2f}, gaming {r['gaming']:5.2f}) "
                  f"gate fails {r['fails']}/10  voice p95 {r['voice_p95']:5.1f} ms  vs best non-EDF {r['vs_best_non_edf']:+.2f} ± {r['hw']:.2f}")
    json.dump(out, open(os.path.join(OUT, "hybrid_proto.json"), "w"), indent=1, default=float)


if __name__ == "__main__":
    main()
