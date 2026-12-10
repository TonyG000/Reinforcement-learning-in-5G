#!/usr/bin/env python3
"""T4 analysis of results/online/sessions/*.json: cumulative regret (mean, std, bootstrap 95 % CI over schedules), regret
per regime, decisions to within epsilon (20-decision moving average of regret below 0.3, overall and per cell block),
violations per 100 decisions, switches per hour, fallback triggers, mask override rate; verdicts D3 to D6.
Outputs results/online/online_summary.md, regret_curves.csv/.png, decisions_to_epsilon.md, violations.md, ablations.md."""
import glob
import json
import os
import sys
from collections import defaultdict

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, ROOT)
OUT = os.path.join(ROOT, "results", "online")
SESS = os.path.join(OUT, "sessions")
EPS = 0.3
WIN = 20
NAMES = {"M1": "M1 frozen offline selector", "M2": "M2 PPO cold start (masked, 528)", "M3": "M3 PPO warm start (masked, 528)", "M4": "M4 = M3 + safe fallback",
         "M5": "M5 PCF-reach warm start (8 setups, drop-late default)", "M6": "M6 LinUCB (ridge prior)", "M7a": "M7 eps-greedy 0.05 on the selector", "M7b": "M7 eps-greedy 0.10 on the selector",
         "M3nomask": "M3 without the mask", "M3kappa1": "M3 with kappa = 1 (switch penalty)", "M3lag1": "M3 with lag = 1"}


def load():
    D = defaultdict(list)
    for f in glob.glob(os.path.join(SESS, "*.json")):
        d = json.load(open(f))
        D[(d["method"], d["job"]["gap"], d["H"])].append(d)
    return D


def boot_ci(x, n=2000, seed=0):
    x = np.asarray(x, float)
    if len(x) < 2:
        return (float(x.mean()), float(x.mean()))
    rng = np.random.default_rng(seed)
    m = [rng.choice(x, len(x)).mean() for _ in range(n)]
    return (float(np.percentile(m, 2.5)), float(np.percentile(m, 97.5)))


def within_eps(regret):
    r = np.asarray(regret, float)
    if len(r) < WIN:
        return len(r)
    ma = np.convolve(r, np.ones(WIN) / WIN, mode="valid")
    ok = ma < EPS
    for i in range(len(ma)):
        if ok[i:].all():
            return i + WIN
    return len(r) + 1


def within_eps_block(regret, cells, block=30):
    """per cell block: decisions from the block start until the regret stays below EPS to the block end"""
    r = np.asarray(regret, float)
    out = []
    for b in range(0, len(r), block):
        rb = r[b:b + block]
        n = len(rb) + 1
        for i in range(len(rb)):
            if (rb[i:] < EPS).all():
                n = i
                break
        out.append(n)
    return float(np.mean(out))


_T = {}


def regime_of_cells(cells):
    import overnight2.metrics as MT
    if "T" not in _T:
        _T["T"] = MT.Table()
    T = _T["T"]
    return [T.reg[T.cells[c]] for c in cells], T


def main():
    D = load()
    if not D:
        print("no sessions")
        return
    reg_cache = {}
    rows = {}
    for (m, gap, H), L in sorted(D.items()):
        per_sch = defaultdict(list)
        for d in L:
            per_sch[d["job"]["schedule"]].append(d["cum_regret"])
        sch_means = [np.mean(v) for v in per_sch.values()]
        cum = np.array([d["cum_regret"] for d in L])
        per_reg = {}
        regs_of = {}
        for d in L:
            key = tuple(d["cell"])
            if key not in regs_of:
                regs_of[key] = regime_of_cells(d["cell"])[0]
        for rname in ("light", "near capacity", "overload"):
            vals = []
            for d in L:
                rr = regs_of[tuple(d["cell"])]
                vals.append(np.mean([x for x, g in zip(d["regret"], rr) if g == rname]) if any(g == rname for g in rr) else np.nan)
            per_reg[rname] = float(np.nanmean(vals))
        te = [within_eps(d["regret"]) for d in L]
        teb = [within_eps_block(d["regret"], d["cell"]) for d in L]
        rows[(m, gap, H)] = dict(n=len(L), cum_mean=float(cum.mean()), cum_std=float(cum.std()), ci=boot_ci(sch_means), mean_regret=float(np.mean([d["mean_regret"] for d in L])),
                                 per_reg=per_reg, t_eps_mean=float(np.mean(te)), t_eps_frac=float(np.mean([t <= H for t in te])), t_eps_block=float(np.mean(teb)),
                                 viol100=float(np.mean([d["viol_per100"] for d in L])), starv100=float(np.mean([d["starved_per100"] for d in L])),
                                 switches_h=float(np.mean([d["switches"] * 360 / d["H"] for d in L])), fallback=float(np.mean([d["fallback_triggers"] for d in L])),
                                 override=(float(np.nanmean([d["override_rate"] for d in L if d["override_rate"] is not None])) if any(d["override_rate"] is not None for d in L) else None),
                                 curve=np.mean([np.cumsum(d["regret"]) for d in L], axis=0).tolist())
    gaps = sorted({g for (_, g, _) in rows}, key=lambda g: (g[:2], g))
    L = ["# Online learning (T4): cumulative regret over H decisions on S_true (ASSUMED reality gap, DECISIONS2 7), 20 schedules x 3 learner seeds per cell of the table", "",
         "Values: cumulative regret mean ± std [bootstrap 95 % CI over schedules] / mean regret per decision / decisions to within epsilon (20-decision moving average below 0.3; fraction of sessions that get there) / violations per 100 decisions (voice, best-effort starvation) / switches per hour / fallback triggers / mask override rate.", ""]
    for H in sorted({h for (_, _, h) in rows}):
        L += [f"## H = {H}", "", "| method | " + " | ".join(gaps) + " |", "|---|" + "---|" * len(gaps)]
        for m in NAMES:
            if not any((m, g, H) in rows for g in gaps):
                continue
            cells = []
            for g in gaps:
                r = rows.get((m, g, H))
                cells.append("" if r is None else f"{r['cum_mean']:.1f} ± {r['cum_std']:.1f} [{r['ci'][0]:.1f}, {r['ci'][1]:.1f}] / {r['mean_regret']:.3f} / {r['t_eps_mean']:.0f} ({r['t_eps_frac']:.2f}) / {r['viol100']:.2f}, {r['starv100']:.2f} / {r['switches_h']:.1f} / {r['fallback']:.1f} / " + ("–" if r["override"] is None else f"{r['override']:.3f}"))
            L.append(f"| {NAMES[m]} | " + " | ".join(cells) + " |")
        L.append("")
    L += ["## Regret per regime (mean per decision, H = 360)", "", "| method | gap | light | near capacity | overload |", "|---|---|---|---|---|"]
    for (m, g, H), r in rows.items():
        if H == 360:
            L.append(f"| {NAMES.get(m, m)} | {g} | {r['per_reg']['light']:.3f} | {r['per_reg']['near capacity']:.3f} | {r['per_reg']['overload']:.3f} |")
    # verdicts
    V = {}
    def cum(m, g, H=360):
        r = rows.get((m, g, H))
        return None if r is None else r["cum_mean"]
    d3 = {}
    for g in ("G1:1.8", "G2:1.0"):
        m3, m1, m6 = cum("M3", g), cum("M1", g), cum("M6", g)
        if None not in (m3, m1, m6):
            d3[g] = dict(M3=m3, M1=m1, M6=m6, vs_M1=(1 - m3 / m1) if m1 else None, vs_M6=(1 - m3 / m6) if m6 else None,
                         passed=bool(m1 and m6 and m3 <= 0.8 * m1 and m3 <= 0.8 * m6))
    V["D3"] = d3
    d4 = {}
    for H in (360, 1080):
        for g in ("G1:1.8", "G2:1.0"):
            r = rows.get(("M2", g, H))
            if r:
                d4[f"{g}|H{H}"] = dict(t_eps=r["t_eps_mean"], frac=r["t_eps_frac"], reached=bool(r["t_eps_frac"] >= 0.5))
    V["D4"] = d4
    d5 = {}
    for g in gaps:
        r3, r5 = rows.get(("M3", g, 360)), rows.get(("M5", g, 360))
        if r3 and r5:
            d5[g] = dict(M3_t_eps=r3["t_eps_mean"], M5_t_eps=r5["t_eps_mean"], M3_final=float(np.mean(r3["curve"][-30:]) - np.mean(r3["curve"][-60:-30])) / 30, M5_final=float(np.mean(r5["curve"][-30:]) - np.mean(r5["curve"][-60:-30])) / 30,
                         M3_cum=r3["cum_mean"], M5_cum=r5["cum_mean"])
    V["D5"] = d5
    d6 = {}
    for g in ("G1:1.8", "G2:1.0"):
        a, b = rows.get(("M3", g, 360)), rows.get(("M3nomask", g, 360))
        if a and b:
            va, vb = a["viol100"] + a["starv100"], b["viol100"] + b["starv100"]
            d6[g] = dict(masked_viol100=va, unmasked_viol100=vb, masked_cum=a["cum_mean"], unmasked_cum=b["cum_mean"],
                         passed=bool(vb > 0 and va <= 0.5 * vb and a["cum_mean"] <= b["cum_mean"] * 1.0001))
    V["D6"] = d6
    L += ["", "## Verdicts", ""]
    for g, x in d3.items():
        L.append(f"- D3 online value at {g}: M3 {x['M3']:.1f} vs M1 {x['M1']:.1f} ({100 * x['vs_M1']:+.0f} %) and M6 {x['M6']:.1f} ({100 * x['vs_M6']:+.0f} %): {'PASS (at least 20 % lower than both)' if x['passed'] else 'FAIL: no online gain in simulation by the 20 % criterion'}")
    for k, x in d4.items():
        L.append(f"- D4 cold start at {k}: decisions to epsilon {x['t_eps']:.0f}, reached in {100 * x['frac']:.0f} % of sessions: {'feasible' if x['reached'] else 'cold start infeasible at this decision rate'}")
    for g, x in d5.items():
        L.append(f"- D5 action set at {g}: M3 (528) decisions to epsilon {x['M3_t_eps']:.0f}, cumulative {x['M3_cum']:.1f}; M5 (PCF-reach 8) {x['M5_t_eps']:.0f}, {x['M5_cum']:.1f}")
    for g, x in d6.items():
        L.append(f"- D6 mask at {g}: violations per 100 decisions masked {x['masked_viol100']:.2f} vs unmasked {x['unmasked_viol100']:.2f}; cumulative regret {x['masked_cum']:.1f} vs {x['unmasked_cum']:.1f}: {'mask claim stands' if x['passed'] else 'mask claim does not stand'}")
    open(os.path.join(OUT, "online_summary.md"), "w").write("\n".join(L) + "\n")
    json.dump(dict(rows={f"{m}|{g}|{H}": {k: v for k, v in r.items() if k != "curve"} for (m, g, H), r in rows.items()}, verdicts=V), open(os.path.join(OUT, "online_results.json"), "w"), indent=1, default=float)
    # curves
    import csv
    with open(os.path.join(OUT, "regret_curves.csv"), "w", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(["method", "gap", "H", "decision", "mean_cumulative_regret"])
        for (m, g, H), r in rows.items():
            for t, v in enumerate(r["curve"], 1):
                w.writerow([m, g, H, t, f"{v:.4f}"])
    try:
        import matplotlib
        matplotlib.use("Agg")
        import matplotlib.pyplot as plt
        g360 = [g for g in gaps if any((m, g, 360) in rows for m in NAMES)]
        fig, axes = plt.subplots(1, len(g360), figsize=(4.2 * len(g360), 3.8), sharey=False)
        axes = np.atleast_1d(axes)
        for ax, g in zip(axes, g360):
            for m in ("M1", "M2", "M3", "M4", "M5", "M6", "M7a", "M3nomask"):
                r = rows.get((m, g, 360))
                if r:
                    ax.plot(range(1, 361), r["curve"], label=NAMES[m].split(" (")[0], lw=1.2)
            ax.set_title(f"gap {g} (ASSUMED)", fontsize=9)
            ax.set_xlabel("decisions (10 s each)")
            ax.set_ylabel("cumulative regret on S_true (score points)")
            ax.grid(alpha=0.3)
        axes[0].legend(fontsize=7)
        fig.suptitle("Online learning, H = 360, 20 schedules x 3 seeds; the reality gap is an assumption (DECISIONS2 7)", fontsize=9)
        fig.tight_layout()
        fig.savefig(os.path.join(OUT, "regret_curves.png"), dpi=130)
        fig, axes = plt.subplots(1, len(g360), figsize=(4.2 * len(g360), 3.8))
        axes = np.atleast_1d(axes)
        for ax, g in zip(axes, g360):
            for m in ("M1", "M3", "M4", "M5", "M6", "M7a", "M3nomask"):
                r = rows.get((m, g, 360))
                if r:
                    ax.plot(range(1, 361), r["curve"], label=NAMES[m].split(" (")[0], lw=1.2)
            ax.set_title(f"gap {g} (ASSUMED)", fontsize=9); ax.set_xlabel("decisions (10 s each)"); ax.set_ylabel("cumulative regret on S_true"); ax.grid(alpha=0.3)
        axes[0].legend(fontsize=7)
        fig.suptitle("Online learning without the cold start (M2 off the scale: 3400 to 4400), H = 360", fontsize=9)
        fig.tight_layout()
        fig.savefig(os.path.join(OUT, "regret_curves_nocold.png"), dpi=130)
    except Exception as e:
        print("plot failed", repr(e))
    # decisions to epsilon, violations, ablations
    E = ["# Decisions to within epsilon (20-decision moving average of regret below 0.3)", "", "| method | gap | H | overall (mean; fraction reaching) | per cell block (mean decisions after a change) |", "|---|---|---|---|---|"]
    for (m, g, H), r in rows.items():
        E.append(f"| {NAMES.get(m, m)} | {g} | {H} | {r['t_eps_mean']:.0f} ({r['t_eps_frac']:.2f}) | {r['t_eps_block']:.1f} |")
    open(os.path.join(OUT, "decisions_to_epsilon.md"), "w").write("\n".join(E) + "\n")
    Vv = ["# SLA violations during learning (per 100 decisions; sampled run flags of the installed setup)", "", "| method | gap | H | voice violations | best-effort starvations | fallback triggers | switches per hour | mask override rate |", "|---|---|---|---|---|---|---|---|"]
    for (m, g, H), r in rows.items():
        Vv.append(f"| {NAMES.get(m, m)} | {g} | {H} | {r['viol100']:.2f} | {r['starv100']:.2f} | {r['fallback']:.1f} | {r['switches_h']:.1f} | " + ("–" if r["override"] is None else f"{r['override']:.3f}") + " |")
    open(os.path.join(OUT, "violations.md"), "w").write("\n".join(Vv) + "\n")
    A = ["# Ablations (H = 360): cumulative regret mean ± std / violations per 100 / decisions to epsilon", "", "| comparison | gap | A | B |", "|---|---|---|---|"]
    for g in ("G1:1.8", "G2:1.0"):
        for name, a, b in (("mask on (M3) vs off (M3nomask)", "M3", "M3nomask"), ("warm (M3) vs cold (M2)", "M3", "M2"), ("UPF 528 (M3) vs PCF-reach (M5)", "M3", "M5"), ("kappa 0 (M3) vs kappa 1 (M3kappa1)", "M3", "M3kappa1"), ("lag 0 (M3) vs lag 1 (M3lag1)", "M3", "M3lag1")):
            ra, rb = rows.get((a, g, 360)), rows.get((b, g, 360))
            if ra and rb:
                f = lambda r: f"{r['cum_mean']:.1f} ± {r['cum_std']:.1f} / {r['viol100'] + r['starv100']:.2f} / {r['t_eps_mean']:.0f}"
                A.append(f"| {name} | {g} | {f(ra)} | {f(rb)} |")
    for g in gaps:
        for name, a, b in (("gap level: M3", "M3", "M1"),):
            ra, rb = rows.get((a, g, 360)), rows.get((b, g, 360))
            if ra and rb:
                A.append(f"| M3 vs M1 at every gap | {g} | {ra['cum_mean']:.1f} ± {ra['cum_std']:.1f} | {rb['cum_mean']:.1f} ± {rb['cum_std']:.1f} |")
    open(os.path.join(OUT, "ablations.md"), "w").write("\n".join(A) + "\n")
    print("\n".join(L[-12:]))


if __name__ == "__main__":
    main()
