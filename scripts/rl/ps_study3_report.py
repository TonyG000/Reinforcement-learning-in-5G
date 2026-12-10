#!/usr/bin/env python3
"""ps_study3_report.py — results/pktsched/v3/REPORT_V3.pdf: computes every table, graph and number from the run files and
writes the parts (v3/parts/*.md, v3/figures/*.png) plus numbers.json. The prose is v3/text_*.md, assembled by --pdf."""
import json
import math
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import numpy as np

import ps_study3 as S
import ps_study3_an as A
import ps_study3_parts as Q
import ps_study3_pipeline as PL

V3 = S.OUT
NUM = {}


def L(name):
    p = os.path.join(V3, name)
    return A.load(p) if os.path.exists(p) else {}


T1, TF, TMX = L("tb_grid1.csv"), L("tb_fast.csv"), L("tb_mix.csv")
S1, ST, S2, SM = L("sim_grid1.csv"), L("sim_tbucket.csv"), L("sim_grid2.csv"), L("sim_mix.csv")
W = json.load(open(os.path.join(V3, "plan_fast_winner.json")))
ROB = W["robust_winner"]
RD = S.parse_cid(ROB)
PTS = PL.PTS


def g_of(s):
    return s.get("gaming_normal", s.get("gaming", {}))


def put(k, v):
    NUM[k] = v
    return v


# ------------------------------------------------------------------ answer table
def answer():
    rows = ["| traffic type (offered, as fraction of the link) | best full configuration | voice + gaming misses: best − baseline, percentage points (95 % interval; negative = better) | cost to the other classes | evidence |",
            "|---|---|---|---|---|"]
    # main study traffic, testbed
    for p, label in (("g0.90", "Gaming-heavy, near the link rate: 4 calls 0.02, 8 gaming flows 0.9, best-effort 0.18"),
                     ("g1.10", "Gaming overload: 4 calls 0.02, 8 gaming flows 1.1, best-effort 0.1"),
                     ("m2x", "One gaming flow at 2 × its guaranteed rate, 7 at 0.8 ×; 4 calls; best-effort 0.24")):
        sel = json.load(open(os.path.join(V3, "grid1_tb_plan.json")))["selected"]
        best = A.rank(T1, p, sel)[0][0]
        b, r = A.summary(T1, p, S.BASELINE), A.summary(T1, p, best)
        m, hw, n = A.paired(T1, p, S.BASELINE, best, None, "score")
        bm, bhw, _ = A.paired(T1, p, S.BASELINE, best, "be", "thr_mbps")
        put(f"ans_{p}", dict(best=best, gain=m, hw=hw, n=n, be=bm, behw=bhw, base=b, rob=r))
        cost = (f"best-effort {bm:+.2f} Mbit/s (± {bhw:.2f}); baseline {'fails: ' + b['fail_reason'] if not b['pass'] else 'passes'}; "
                f"voice {r.get('voice', {}).get('miss_pct', 0):.2f} % missed")
        rows.append(f"| {label} | {S.full_name(best)} | {Q.ci(m, hw)} | {cost} | testbed, {n} reps |")
    # traffic mixes, simulator (10 reps) with testbed checks where run
    mixes = [("gaming-heavy", "Gaming-heavy mix: 4 calls 0.02, 8 gaming flows 0.75, best-effort to 0.9 / 1.1"),
             ("voice-heavy", "Voice-heavy mix (6 Mbit/s link): 24 calls 0.46, 1 gaming flow 0.25, best-effort to 0.9 / 1.1"),
             ("be-heavy", "Best-effort-heavy mix: 4 calls 0.02, 4 gaming flows 0.2, best-effort to 0.9 / 1.1"),
             ("balanced", "Balanced mix: 12 calls 0.07, 8 gaming flows 0.45, best-effort to 0.9 / 1.1"),
             ("gaming-only", "Gaming only: 8 gaming flows at 0.9 / 1.1")]
    cand = json.load(open(os.path.join(V3, "mix_sim_cfgs.json")))
    for m, label in mixes:
        pts = [f"mix-{m}-0.9", f"mix-{m}-1.1"]
        order = PL.winner(SM, cand, pts)
        best = order[0]
        gains, costs = [], []
        for p in pts:
            g, hw, n = A.paired(SM, p, S.BASELINE, best, None, "score")
            bm, bhw, _ = A.paired(SM, p, S.BASELINE, best, "be", "thr_mbps")
            gains.append(f"{p[-3:]} × link: {Q.ci(g, hw)}")
            costs.append(f"{p[-3:]}: best-effort {Q.ci(bm, bhw)} Mbit/s" if "be" in A.summary(SM, p, best) else f"{p[-3:]}: no other class")
        differs = any(A.differs(*A.paired(SM, p, best, S.BASELINE, None, "score")[:2]) for p in pts)
        if not differs:
            best = S.BASELINE
        put(f"mix_{m}", dict(best=best, gains=gains, differs=differs,
                             rob=[A.summary(SM, p, ROB) for p in pts], base=[A.summary(SM, p, S.BASELINE) for p in pts]))
        txt = S.full_name(best) + ("" if differs else " (forced: no configuration beats the baseline here)")
        tbv = [A.paired(TMX, p, S.BASELINE, ROB, None, "score") for p in pts if (p, ROB) in TMX]
        tbtxt = ("; testbed (2 reps), recommended configuration − baseline: " + ", ".join(Q.ci(x[0], x[1]) for x in tbv)) if tbv else ""
        rows.append(f"| {label} | {txt} | {'; '.join(gains) if differs else '0 (all configurations alike)'}{tbtxt} | {'; '.join(costs) if differs else 'none'} | simulator, 10 reps; testbed check, 2 reps |")
    rows.append("| Voice only (6 Mbit/s link): 24 calls 0.46 | " + S.full_name(S.BASELINE) +
                " (forced: the link is never full, so no packet waits) | 0 | none | simulator, 10 reps |")
    open(os.path.join(Q.PARTS, "answer.md"), "w").write("\n".join(rows) + "\n")


# ------------------------------------------------------------------ stage 1: queue setup (testbed)
def stage_queue():
    o, w = RD["outer"], RD["wfq"]
    cf = [S.cid(st, inn, o, w) for st, inn in (("1pc", "-"), ("1pf", "RR"), ("1pf", "LQF"), ("1pf", "OHOL"), ("4pc.JSQB-flow", "RR"),
                                                 ("4pc.JSQB-flow", "LQF"), ("4pc.JSQB-flow", "OHOL"), ("4pc.JSQB-pkt", "OHOL"))]
    put("queue_cfgs", cf)
    out = Q.stage_table(T1, "t_queue", cf, cf[0], ["g0.80", "g0.90", "g1.10", "m2x", "m4x"])
    put("queue", {f"{p}|{c}": dict(score=v["summary"]["score"], g=g_of(v["summary"]), d=v["score_diff"]) for (p, c), v in out.items()})
    Q.line_figure(T1, "f_queue", cf, PTS, lambda s: g_of(s).get("miss_pct", float("nan")), "gaming packets missed (%)",
                  "Gaming misses by queue setup (testbed, mean of 2 reps); all: " + S.full_name(cf[0]).split("; ")[0])
    # simulator check of the per-flow dispatch collapse
    cl = json.load(open(os.path.join(V3, "grid1_sim_classes.json")))
    put("sim_classes", dict(n=len(cl["reps"]), of=sum(len(v) for v in cl["members"].values())))


# ------------------------------------------------------------------ stage 2: token bucket
def stage_bucket():
    cf = [S.cid("1pc", "-", "SP", tb=t) for t in ("none", "flow", "class", "link")]
    cfw = [S.cid("1pf", "RR", "WFQ", "gbr", tb=t) for t in ("none", "flow", "class", "link")]
    rows = ["| test point | configuration (token bucket) | normal gaming flows: missed % | lost % | late % | misbehaving flow: delivered Mbit/s | voice missed % | best-effort Mbit/s | normal flows − no bucket (pp, 95 % interval) | evidence |",
            "|" + "---|" * 10]
    data = {}
    for p in ("m2x", "m4x"):
        for group in (cf, cfw):
            for c in group:
                for D, ev in ((ST, "simulator, 10 reps"), (TF, "testbed, 2 reps")):
                    if (p, c) not in D:
                        continue
                    s = A.summary(D, p, c)
                    gn, gh = s["gaming_normal"], s["gaming_heavy"]
                    m, hw, n = A.paired(D, p, group[0], c, "gaming_normal", "miss_pct")
                    rows.append(f"| {Q.POINT_NAME[p]} | {S.full_name(c)} | {Q.f(gn['miss_pct'])} | {Q.f(gn['lost_pct'])} | {Q.f(gn['late_pct'])} | "
                                f"{Q.f(gh['thr_mbps'])} | {Q.f(s['voice']['miss_pct'])} | {Q.f(s['be']['thr_mbps'])} | {'–' if c == group[0] else Q.ci(m, hw)} | {ev} |")
                    data[f"{p}|{c}|{ev[:3]}"] = dict(normal=gn, heavy=gh, be=s["be"]["thr_mbps"], voice=s["voice"]["miss_pct"], diff=(m, hw, n))
    open(os.path.join(Q.PARTS, "t_bucket.md"), "w").write("\n".join(rows) + "\n")
    put("bucket", data)
    put("depth", json.load(open(os.path.join(V3, "bucket_depth_curve.json"))))
    put("depths", {k: v for k, v in json.load(open(os.path.join(V3, "bucket_depths.json"))).items() if k != "per_seed"})
    names = ["no token bucket", "per flow", "per class", "whole link"]
    vals = [[A.summary(ST, p, c)["gaming_normal"]["miss_pct"] for p in ("m2x", "m4x")] for c in cf]
    Q.bar_figure("f_bucket", ["one flow at 2 × its guaranteed rate", "one flow at 4 × (overload reference)"], names, vals,
                 "normal gaming flows: packets missed (%)",
                 "Normal-flow misses by token-bucket placement (simulator, 10 reps); strict priority, 1 queue per class")


# ------------------------------------------------------------------ stage 3: order and drop policy (simulator + testbed check)
def stage_order():
    base = S.parse_cid(ROB)
    cf = [S.cid(base["setup"], base["inner"], base["outer"], base["wfq"], od, dr) for od in S.ORDERS for dr in S.DROPS]
    cf1 = [S.cid("1pc", "-", base["outer"], base["wfq"], od, dr) for od in S.ORDERS for dr in S.DROPS]
    put("order_cfgs", cf)
    out = Q.stage_table(S2, "t_order", cf, cf[0], ["g0.90", "g1.10", "m2x", "m4x"])
    out1 = Q.stage_table(S2, "t_order_1pc", cf1, cf1[0], ["g0.90", "g1.10"])
    put("order", {f"{p}|{c}": dict(score=v["summary"]["score"], g=g_of(v["summary"]), d=v["score_diff"]) for (p, c), v in {**out, **out1}.items()})
    # testbed check at g1.10 (2 reps) + how often send-time order differs from arrival order
    chk = {}
    for c in [ROB] + [x for x in cf if x != ROB]:
        if ("g1.10", c) in TF or ("g1.10", c) in T1:
            D = TF if ("g1.10", c) in TF else T1
            s = A.summary(D, "g1.10", c)
            chk[c] = dict(score=s["score"], g=g_of(s), n=s["n"], ooo=g_of(s).get("ooo_pct", float("nan")))
    put("order_tb", chk)
    labels = [f"{od}/{dr}" for od in S.ORDERS for dr in S.DROPS]
    Q.plt_style()
    import matplotlib.pyplot as plt
    fig, ax = plt.subplots(figsize=(9.5, 3.6))
    pts = ["g0.90", "g1.10", "m2x", "m4x"]
    names = {"FIFO": "arrival order", "EDFSEND": "deadline = send time + budget", "EDFVC": "virtual clock"}
    dn = {"tail": "drop when full", "late": "drop late packets", "RED": "RED", "CODEL": "CoDel"}
    for k, c in enumerate(cf):
        d = S.parse_cid(c)
        x = np.arange(len(pts)) + (k - 5.5) * 0.065
        y = [g_of(A.summary(S2, p, c)).get("miss_pct", np.nan) for p in pts]
        ax.plot(x, y, ls="none", marker=Q.MARK[S.DROPS.index(d["drop"])], color=Q.PAL[S.ORDERS.index(d["order"])], ms=6,
                markeredgecolor="#fcfcfb", markeredgewidth=0.8, label=f"{names[d['order']]}; {dn[d['drop']]}")
    ax.set_xticks(range(len(pts)))
    ax.set_xticklabels([Q.POINT_NAME[p].replace(" (overload reference)", "\n(overload reference)") for p in pts], fontsize=7.5)
    ax.set_ylabel("gaming packets missed (%)")
    ax.set_xlabel("test point (traffic offered)")
    fig.legend(loc="lower center", ncol=3, fontsize=7, bbox_to_anchor=(0.5, 0.0))
    import textwrap
    fig.suptitle("\n".join(textwrap.wrap("Gaming misses by order inside the queue (colour) and drop policy (marker); simulator, 10 reps; all: "
                 + "; ".join(S.full_name(ROB).split("; ")[:2]), 120)), fontsize=8.5)
    fig.tight_layout(rect=(0, 0.2, 1, 1))
    fig.savefig(os.path.join(Q.FIG, "f_order.png"), dpi=170)
    plt.close(fig)


# ------------------------------------------------------------------ stage 4: outer rule (testbed)
def stage_outer():
    for st, inn, nm in ((RD["setup"], RD["inner"], "t_outer"), ("1pc", "-", "t_outer_1pc")):
        cf = [S.cid(st, inn, o, w) for o, w in S.OUTERS]
        out = Q.stage_table(T1, nm, cf, cf[0], PTS)
        put(nm, {f"{p}|{c}": dict(score=v["summary"]["score"], g=g_of(v["summary"]), be=v["summary"].get("be", {}),
                                  voice=v["summary"].get("voice", {}), passed=v["summary"]["pass"], why=v["summary"]["fail_reason"],
                                  d=v["score_diff"], bed=v["be_diff"]) for (p, c), v in out.items()})
        if nm == "t_outer":
            Q.line_figure(T1, "f_outer", cf, PTS, lambda s: s.get("be", {}).get("thr_mbps", float("nan")),
                          "best-effort delivered (Mbit/s)",
                          "Best-effort delivered rate by outer rule (testbed, mean of 2 reps); all: " + "; ".join(S.full_name(ROB).split("; ")[1:2]))
            Q.line_figure(T1, "f_outer_score", cf, PTS, lambda s: s.get("score", float("nan")),
                          "voice + gaming packets missed (percentage points)",
                          "Score by outer rule (testbed, mean of 2 reps); all: " + "; ".join(S.full_name(ROB).split("; ")[1:2]))
    put("weights", {k: [S.wfq_weights(k, "g0.90")[i] / sum(S.wfq_weights(k, "g0.90")) for i in range(3)] for k in ("gbr", "prio", "pdb")})


# ------------------------------------------------------------------ stage 5: traffic mixes (simulator + testbed check)
def stage_mix():
    rows = ["| traffic mix | total offered | configuration | pass | voice missed % | gaming missed % | best-effort Mbit/s | score − baseline (pp, 95 % interval) | evidence |",
            "|" + "---|" * 9]
    cand = json.load(open(os.path.join(V3, "mix_sim_cfgs.json")))
    figv = {}
    for m in PL.MIXES:
        pts = [f"mix-{m}-0.9", f"mix-{m}-1.1"]
        best = PL.winner(SM, cand, pts)[0]
        for p in pts:
            for c in dict.fromkeys([S.BASELINE, ROB, best]):
                s = A.summary(SM, p, c)
                g, hw, n = A.paired(SM, p, S.BASELINE, c, None, "score")
                tag = " (baseline)" if c == S.BASELINE else (" (recommended overall)" if c == ROB else " (best for this mix)")
                rows.append(f"| {m} | {p[-3:]} × link | {S.full_name(c)}{tag} | {'yes' if s['pass'] else 'no: ' + s['fail_reason']} | "
                            f"{Q.f(s.get('voice', {}).get('miss_pct'))} | {Q.f(g_of(s).get('miss_pct'))} | {Q.f(s.get('be', {}).get('thr_mbps'))} | "
                            f"{'–' if c == S.BASELINE else Q.ci(g, hw)} | simulator, 10 reps |")
                figv[(m, p[-3:], c == ROB)] = s["score"]
        for p in pts:
            for c in (S.BASELINE, ROB):
                if (p, c) not in TMX:
                    continue
                s = A.summary(TMX, p, c)
                g, hw, n = A.paired(TMX, p, S.BASELINE, c, None, "score")
                tag = " (baseline)" if c == S.BASELINE else " (recommended overall)"
                rows.append(f"| {m} | {p[-3:]} × link | {S.full_name(c)}{tag} | {'yes' if s['pass'] else 'no: ' + s['fail_reason']} | "
                            f"{Q.f(s.get('voice', {}).get('miss_pct'))} | {Q.f(g_of(s).get('miss_pct'))} | {Q.f(s.get('be', {}).get('thr_mbps'))} | "
                            f"{'–' if c == S.BASELINE else Q.ci(g, hw)} | testbed, {s['n']} reps |")
                put(f"mixtb|{p}|{'rob' if c == ROB else 'base'}", dict(score=s["score"], voice=s.get("voice", {}).get("miss_pct"),
                    g=g_of(s).get("miss_pct"), be=s.get("be", {}).get("thr_mbps"), d=(g, hw, n)))
    open(os.path.join(Q.PARTS, "t_mix.md"), "w").write("\n".join(rows) + "\n")
    groups = [f"{m}\n{T}" for m in PL.MIXES for T in ("0.9", "1.1")]
    vals = [[figv.get((m, T, False), np.nan) for m in PL.MIXES for T in ("0.9", "1.1")],
            [figv.get((m, T, True), np.nan) for m in PL.MIXES for T in ("0.9", "1.1")]]
    Q.bar_figure("f_mix", groups, ["baseline", "recommended overall configuration"], vals, "voice + gaming missed (percentage points)",
                 "Score per traffic mix and total load (simulator, 10 reps)")


def sim_vs_tb():
    rows = []
    for (p, c), R in T1.items():
        for rep, g in R.items():
            sm = S1.get((p, c), {}).get(rep)
            if not sm:
                continue
            for grp in ("voice", "gaming", "gaming_normal", "be"):
                if grp in g and grp in sm:
                    rows.append((S.parse_cid(c)["outer"], grp, g[grp]["miss_pct"] - sm[grp]["miss_pct"], g[grp]["thr_mbps"] - sm[grp]["thr_mbps"]))
    noedf = [r for r in rows if r[0] != "EDF"]
    put("simtb", dict(n=len(rows), miss_mean=float(np.mean([r[2] for r in noedf])), miss_absmean=float(np.mean([abs(r[2]) for r in noedf])),
                      miss_p95=float(np.percentile([abs(r[2]) for r in noedf], 95)), thr_absmax=float(np.max([abs(r[3]) for r in noedf])),
                      edf_absmean=float(np.mean([abs(r[2]) for r in rows if r[0] == "EDF"]))))
    plan = json.load(open(os.path.join(V3, "grid1_tb_plan.json")))
    cl = json.load(open(os.path.join(V3, "grid1_sim_classes.json")))
    chk = []
    for c in plan["check"]:
        rep = next(r for r, m in cl["members"].items() if c in m)
        cmp_ = rep if rep in plan["selected"] else S.cid("4pc.JSQB-pkt", "OHOL", S.parse_cid(c)["outer"], S.parse_cid(c)["wfq"])
        chk.append(dict(check=c, compared=cmp_, equivalent=A.equivalent(T1, PTS, cmp_, c)))
    put("simcheck", chk)


def runs_count():
    import csv
    n = {}
    for f in ("tb_grid1.csv", "tb_fast.csv", "tb_pilot.csv"):
        p = os.path.join(V3, f)
        if os.path.exists(p):
            rs = list(csv.DictReader(open(p)))
            n[f] = dict(valid=len({r["run"] for r in rs if r["valid"] == "1"}), invalid=len({r["run"] for r in rs if r["valid"] != "1"}))
    put("runs", n)


if __name__ == "__main__":
    for fn in (answer, stage_queue, stage_bucket, stage_order, stage_outer, stage_mix, sim_vs_tb, runs_count):
        fn()
        print("ok", fn.__name__, flush=True)
    json.dump(NUM, open(os.path.join(Q.PARTS, "numbers.json"), "w"), indent=1, default=lambda x: str(x))
