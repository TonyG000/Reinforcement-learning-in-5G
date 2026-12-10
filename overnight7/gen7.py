#!/usr/bin/env python3
"""Generalisation over distributions (simulator, 21 Oct 07:40): 30 random distributions of the eight classes, random shares of
the elastic load AND random flow counts (push-to-talk 0-2, voice 2-6, gaming 1-5, conversational video 1-3, buffered video
1-3, TCP 1-2, interactive gaming 1-3, 3 best effort; at most 24 flows; a heavy gaming flow in about a third), each on the
ramp 0.6, 0.8, 1.0, 1.2, 1.4 (150 points, one seed, held out from the policy's training mixes). All 528 setups are simulated;
the frozen policy (results/v7/dm7.pkl), the PCF-reach policy, the threshold rule, the best single safe setup and strict
priority are compared with the oracle. Output: results/v7/generalisation7.{md,json}, fig_gen.png.
Usage: python3 overnight7/gen7.py sweep | eval"""
import json
import os
import pickle
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, ROOT)
import overnight7.multi as M                                       # noqa: E402
import overnight7.train7 as T7                                     # noqa: E402

PATH = os.path.join(M.OUT, "gen_sweep.jsonl")
ELASTIC = ("gaming", "cvideo", "bvideo", "tcp", "igame")


def distributions(n=30, seed=7801):
    rng = np.random.default_rng(seed)
    out = []
    while len(out) < n:
        sh = rng.dirichlet([2.0, 2.0, 2.0, 1.0, 1.0])
        counts = dict(ptt=int(rng.integers(0, 3)), voice=int(rng.integers(2, 7)), gaming=int(rng.integers(1, 6)), cvideo=int(rng.integers(1, 4)),
                      bvideo=int(rng.integers(1, 4)), tcp=int(rng.integers(1, 3)), igame=int(rng.integers(1, 4)), be=3)
        if sum(counts.values()) > 24:
            continue
        heavy = float(rng.uniform(1.8, 3.0)) if (counts["gaming"] >= 2 and rng.random() < 0.35) else None
        out.append(dict(name=f"gen{len(out):02d}", shares={k: float(v) for k, v in zip(ELASTIC, sh)}, counts=counts, heavy=heavy))
    return out


def points():
    pts = []
    for d in distributions():
        for rho in M.RHOS:
            mx = M.mix(d["shares"], rho, d["counts"], d["heavy"], label=f"{d['name']}-r{rho:.1f}")
            mx["dist"] = d["name"]
            pts.append(mx)
    return pts


def evaluate():
    pts = {p["label"]: p for p in points()}
    T = {}
    for ln in open(PATH):
        r = json.loads(ln)
        if "error" in r:
            continue
        T.setdefault(r["mix"], {})[r["cid"]] = M.obj_of(r)
    pol = json.load(open(os.path.join(M.OUT, "policy7.json")))
    pk = pickle.load(open(os.path.join(M.OUT, "dm7.pkl"), "rb"))
    dm = T7.DM7(pk["model"], pk["setups"], pk["safe"])
    rows = []
    for k, d in T.items():
        if len(d) < 500:
            continue
        mx = pts[k]
        x = T7.state_feats(mx)
        orc = max(d, key=d.get)
        picks = dict(policy=dm.pick(x)[0], pcf=dm.pick(x, T7.PCF8)[0], rule=pol["rule"][M.regime(mx["rho_ach"])], bss=pol["bss"], sp="1pc|-|SP|FIFO|tail|none")
        rows.append(dict(point=k, dist=mx["dist"], rho=mx["rho"], rho_ach=mx["rho_ach"], regime=M.regime(mx["rho_ach"]), heavy=bool(mx["heavy_k"]), oracle=orc, oracle_value=d[orc],
                         **{f"gap_{a}": d[orc] - d[c] for a, c in picks.items()}, **{f"pick_{a}": c for a, c in picks.items()}))
    arms = [("policy", "UPF policy (all setups)"), ("pcf", "PCF-reach policy"), ("rule", "threshold rule"), ("bss", "best single safe (fixed)"), ("sp", "strict priority")]
    g = lambda rs, a: float(np.mean([r[f"gap_{a}"] for r in rs])) if rs else float("nan")
    groups = [("all points", rows)] + [(rg, [r for r in rows if r["regime"] == rg]) for rg in ("light", "near capacity", "overload")] + [("with a heavy gaming flow", [r for r in rows if r["heavy"]]), ("without", [r for r in rows if not r["heavy"]])]
    dists = sorted({r["dist"] for r in rows})
    L = [f"# Generalisation over 30 random distributions of the eight classes (simulator, objective `{M.OBJ}`)", "",
         f"{len(rows)} ramp points ({len(dists)} distributions x 5 intensities), one seed, 528 setups each, held out from training. Mean gap to the oracle in objective points (lower is better):", "",
         "| group | points | " + " | ".join(n for _, n in arms) + " |", "|---|---|" + "---|" * len(arms)]
    for name, rs in groups:
        L.append(f"| {name} | {len(rs)} | " + " | ".join(f"{g(rs, a):.2f}" for a, _ in arms) + " |")
    better = sum(1 for r in rows if r["gap_bss"] - r["gap_policy"] > 2)
    worse = sum(1 for r in rows if r["gap_policy"] - r["gap_bss"] > 2)
    wins = sum(1 for dn in dists if np.mean([r["gap_bss"] - r["gap_policy"] for r in rows if r["dist"] == dn]) > 0)
    L += ["", f"Points where the UPF policy is more than 2 points better than the best single safe setup: {better} of {len(rows)}; more than 2 points worse: {worse}. Per distribution (mean over its 5 intensities) the policy beats the fixed setup on {wins} of {len(dists)} distributions.", "",
          "| distribution | counts (ptt, voice, gaming, cvideo, bvideo, tcp, igame) | shares (gaming, cvideo, bvideo, tcp, igame) | heavy | policy | pcf | rule | fixed | strict priority |", "|---|---|---|---|---|---|---|---|---|"]
    D = {d["name"]: d for d in distributions()}
    for dn in dists:
        rs = [r for r in rows if r["dist"] == dn]
        d = D[dn]
        c = d["counts"]
        L.append(f"| {dn} | {c['ptt']}, {c['voice']}, {c['gaming']}, {c['cvideo']}, {c['bvideo']}, {c['tcp']}, {c['igame']} | " + ", ".join(f"{d['shares'][k]:.2f}" for k in ELASTIC) + f" | {round(d['heavy'], 1) if d['heavy'] else '-'} | "
                 + " | ".join(f"{g(rs, a):.1f}" for a, _ in arms) + " |")
    json.dump(dict(rows=rows, groups={n: {a: g(rs, a) for a, _ in arms} for n, rs in groups}), open(os.path.join(M.OUT, "generalisation7.json"), "w"), indent=1)
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    fig, ax = plt.subplots(figsize=(8, 3.6))
    bins = np.linspace(0, max(1.0, max(r[f"gap_{a}"] for r in rows for a, _ in arms)), 30)
    for (a, n), col in zip(arms, ("tab:blue", "tab:orange", "tab:green", "gray", "black")):
        ax.hist([r[f"gap_{a}"] for r in rows], bins=bins, histtype="step", lw=1.5, color=col, label=f"{n} (mean {g(rows, a):.1f})")
    ax.set_xlabel("gap to the oracle (objective points)")
    ax.set_ylabel("ramp points")
    ax.set_title("30 random distributions x 5 intensities, held out (simulator)", fontsize=9)
    ax.legend(fontsize=7)
    ax.grid(alpha=0.3)
    fig.tight_layout()
    fig.savefig(os.path.join(M.OUT, "fig_gen.png"), dpi=150)
    L += ["", "![generalisation](fig_gen.png)"]
    open(os.path.join(M.OUT, "generalisation7.md"), "w").write("\n".join(L) + "\n")
    print("\n".join(L[:12]))


if __name__ == "__main__":
    if sys.argv[1] == "sweep":
        M.sweep(reps=(1,), procs=12, pts=points(), path=PATH)
    else:
        evaluate()
