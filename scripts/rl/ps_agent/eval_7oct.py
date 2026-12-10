#!/usr/bin/env python3
"""The agents on the 7 Oct test points (14 Oct 2026): for each point of the 7 Oct report that has an exhaustive table
(results/pktsched/agent1/truth_v3_<point>.csv.gz: all 528 configurations x seeds 1-10), the best configuration in
hindsight, the 7 Oct per-type recommendation, the 7 Oct one-setting-for-all, and what each shielded agent (phase 2d and
phase 2c, seeds 0-4) picks on the point's exact descriptor, with voice + gaming misses (compliant flows) and the gate.
Output results/pktsched/phase2d/eval_7oct.json + markdown."""
import csv
import glob
import gzip
import json
import os
import sys
from collections import defaultdict

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.dirname(HERE))
sys.path.insert(0, os.path.join(os.path.dirname(HERE), "ps_theory"))
import space as X                                                  # noqa: E402
import ps_study3 as S                                              # noqa: E402
import ps_study3_an as A                                           # noqa: E402
import t5                                                          # noqa: E402

R = os.path.join(S.P.ROOT, "results", "pktsched")
POINTS = [("g0.70", "gaming 0.7 of the link (4 calls, 8 flows)"), ("g0.90", "gaming 0.9"), ("g1.10", "gaming 1.1 (overload)"),
          ("m2x", "one flow at 2x its guarantee, 7 at 0.8x"), ("m4x", "one flow at 4x, 7 at 0.8x"),
          ("mix-gaming-heavy-1.1", "gaming-heavy mix (gaming 0.75)"), ("mix-be-heavy-1.1", "best-effort-heavy mix (gaming 0.20)"),
          ("mix-voice-heavy-1.1", "voice-heavy mix (6 Mbit/s link, 24 calls, gaming 0.25)")]
V3ALL = "4pc.JSQB-flow|OHOL|WFQ-gbr|FIFO|tail|none"
REC7 = {"g0.70": "4pc.RR-flow|OHOL|SP|FIFO|tail|none", "g0.90": "4pc.RR-flow|OHOL|SP|FIFO|tail|none",
        "g1.10": "4pc.RR-flow|OHOL|WFQ-gbr|FIFO|tail|none", "m2x": "1pf|RR|WFQ-gbr|FIFO|tail|flow", "m4x": "1pf|RR|WFQ-gbr|FIFO|tail|flow",
        "mix-gaming-heavy-1.1": "4pc.RR-flow|OHOL|WFQ-gbr|FIFO|tail|none", "mix-be-heavy-1.1": "any", "mix-voice-heavy-1.1": "4pc.RR-flow|OHOL|WFQ-gbr|FIFO|tail|none"}


def load(scn):
    D = defaultdict(dict)
    with gzip.open(os.path.join(R, "agent1", f"truth_v3_{scn}.csv.gz"), "rt") as fh:
        for r in csv.DictReader(fh):
            D[(r["cfg"], int(r["rep"]))][r["group"]] = r
    out = defaultdict(dict)
    for (c, rep), g in D.items():
        gk = "gaming_normal" if "gaming_normal" in g else "gaming"
        gg = {k: {kk: float(vv) if kk in ("miss_pct", "thr_mbps") else vv for kk, vv in v.items()} for k, v in g.items()}
        be = gg.get("be", {})
        be["be_share_median"] = float(g["be"]["be_share_median"]) if "be" in g and g["be"]["be_share_median"] not in ("", "nan") else float("nan")
        out[c][rep] = dict(voice=gg["voice"]["miss_pct"], gaming=gg[gk]["miss_pct"] if gk in gg else 0.0,
                           score=gg["voice"]["miss_pct"] + (gg[gk]["miss_pct"] if gk in gg else 0.0),
                           be=be.get("thr_mbps", 0.0), fail=not A.gate_of(gg)[0])
    return out


def summ(rs):
    return dict(voice=float(np.mean([r["voice"] for r in rs])), gaming=float(np.mean([r["gaming"] for r in rs])),
                score=float(np.mean([r["score"] for r in rs])), be=float(np.mean([r["be"] for r in rs])), fails=int(sum(r["fail"] for r in rs)))


def picks(d, scn):
    from stable_baselines3 import PPO
    import torch
    out = {}
    for zp in sorted(glob.glob(os.path.join(R, d, "ppo_s*_shield.zip"))):
        m = PPO.load(zp, device="cpu")
        with torch.no_grad():
            a = m.policy.get_distribution(torch.as_tensor(np.array([X.descriptor(scn)], dtype=np.float32))).mode().cpu().numpy()[0]
        out[os.path.basename(zp)[4:-4]] = t5.shield_or_flag(X.to_cid_v4(a), scn)[0]
    return out


def main():
    res = {}
    for scn, desc in POINTS:
        D = load(scn)
        allc = [c for c in X.all_cids_v4() if len(D.get(c, {})) == 10]
        key = lambda c: (summ(D[c].values())["fails"] > 0, summ(D[c].values())["score"], -summ(D[c].values())["be"])
        best = min(allc, key=key)
        rows = {"best in hindsight": best, "7 Oct per-type recommendation": REC7[scn], "7 Oct one setting for all": V3ALL, "baseline": S.BASELINE}
        for d in ("phase2d", "phase2c"):
            for s, c in picks(d, scn).items():
                rows[f"{d} agent {s}"] = c
        res[scn] = dict(desc=desc, rows={})
        print(f"\n### {scn}: {desc}\n| policy | configuration | voice % | gaming % | best-effort Mbit/s | gate failures of 10 |\n|---|---|---|---|---|---|")
        for name, c in rows.items():
            if c not in D or len(D[c]) < 10:
                res[scn]["rows"][name] = dict(cfg=c, note="not in table")
                print(f"| {name} | `{c}` | – | – | – | not in the table |")
                continue
            s_ = summ(D[c].values())
            res[scn]["rows"][name] = dict(cfg=c, **s_)
            print(f"| {name} | `{c}` | {s_['voice']:.2f} | {s_['gaming']:.2f} | {s_['be']:.2f} | {s_['fails']} |")
    json.dump(dict(method=__doc__, points=res), open(os.path.join(R, "phase2d", "eval_7oct.json"), "w"), indent=1)


if __name__ == "__main__":
    main()
