#!/usr/bin/env python3
"""T5 validation on the 792-configuration space (13 Oct evening): the 660 reduced configurations (from the exhaustive
truth_<model>.csv.gz) + the 132 EDFV configurations (truth_edfv_<model>.csv.gz), 8 traffic models x seeds 1-10.
For every model: how many configurations the shield allows, how many runs under allowed configurations fail the gate (must
be 0), the price of safety (best allowed − best overall) and whether EDFV recovers EDF's gain.
Output results/pktsched/theory/t5_v3_validation.json"""
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.dirname(HERE))
sys.path.insert(0, os.path.join(os.path.dirname(HERE), "ps_agent"))
import ps_study3 as S                                              # noqa: E402
import space as X                                                  # noqa: E402
import evalc as E                                                  # noqa: E402
import t5                                                          # noqa: E402

AG = os.path.join(S.P.ROOT, "results", "pktsched", "agent1")


def load_v3(model):
    """the 792-configuration space from truth_v3_<model>.csv.gz (all 792 recomputed with the simulator after the 13 Oct
    drop-late fix); falls back to the older files only if the recomputation is missing"""
    import csv, gzip, math
    from collections import defaultdict
    p = os.path.join(AG, f"truth_v3_{model}.csv.gz")
    if not os.path.exists(p):
        raise FileNotFoundError(p + " (run truth.py --v3 first)")
    rows = defaultdict(dict)
    with gzip.open(p, "rt") as fh:
        for r in csv.DictReader(fh):
            rows[(r["cfg"], int(r["rep"]))][r["group"]] = r
    D = {}
    for (cfg, rep), g in rows.items():
        v = float(g["voice"]["miss_pct"]) if "voice" in g else 0.0
        gk = "gaming_normal" if "gaming_normal" in g else "gaming"
        gg = float(g[gk]["miss_pct"]) if gk in g else 0.0
        be = g.get("be")
        sh = float(be["be_share_median"]) if be else float("nan")
        D.setdefault(cfg, {})[rep] = dict(score=v + gg, fail=v > 1.0 or (be is not None and not math.isnan(sh) and sh < 0.05), voice=v, gaming=gg,
                                          be_mbps=float(be["thr_mbps"]) if be else 0.0, be_off=float(be["offered_mbps"]) if be else 0.0, be_share=sh)
    return D


def main():
    out = {}
    for m in X.MODELS:
        D = {c: v for c, v in load_v3(m).items() if c in set(X.all_cids_v4())}   # 528, no EDF
        ranked = sorted(((c, E.summ(D, c)) for c in D), key=lambda x: E.key(x[1]))
        safe = [(c, s) for c, s in ranked if t5.check(c, m)[0]]
        safe_runs = sum(len(D[c]) for c, _ in safe)
        safe_fail = sum(sum(1 for r in D[c].values() if r["fail"]) for c, _ in safe)
        best, sb = ranked[0]
        bsafe, sbs = safe[0]
        mm, hw, n = E.paired(D, best, bsafe, "score")
        best_edf = next(((c, s) for c, s in ranked if "|EDF|" in c), None)
        best_edfv = next(((c, s) for c, s in safe if "|EDFV|" in c), None)
        out[m] = dict(n_configs=len(D), n_safe=len(safe), safe_runs=safe_runs, safe_runs_failing_gate=safe_fail,
                      optimum=best, optimum_score=sb["score"], optimum_safe=t5.check(best, m)[0], best_safe=bsafe, best_safe_score=sbs["score"],
                      price_of_safety_pp=mm, price_hw=hw, price_equivalent=E.equivalent(D, best, bsafe),
                      best_plain_edf=(best_edf[0], best_edf[1]["score"], best_edf[1]["fail"]) if best_edf else None,
                      best_safe_edfv=(best_edfv[0], best_edfv[1]["score"]) if best_edfv else None)
        print(f"{m:22s} configs {len(D)} safe {len(safe)}  safe runs failing gate {safe_fail}/{safe_runs}  optimum {best} ({sb['score']:.2f}, safe={out[m]['optimum_safe']})"
              f"  price of safety {mm:+.2f} ± {hw:.2f} (equivalent {out[m]['price_equivalent']})", flush=True)
    json.dump(out, open(os.path.join(S.P.ROOT, "results", "pktsched", "theory", "t5_v4_validation.json"), "w"), indent=1, default=float)


if __name__ == "__main__":
    main()
