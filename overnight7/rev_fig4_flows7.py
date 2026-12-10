#!/usr/bin/env python3
"""27 Nov 2026 (Prof. Limam: error bars that show the spread across flows). Fig. 4b regenerated from the stored testbed ramp runs'
per-packet records (meter.npz + schedule.npz, same runs as results/v7/export, same lateness rule as live7.analyse7): per
distribution, arm and class, the late-or-lost % of every flow over the scored windows; bars = median flow, whiskers = min-max across
flows, plus a bootstrap 95 % CI of the per-flow mean. Fig. 4a (penalty per window) has no per-flow form; its CIs are in
rev_fig_ci7.py. Outputs: results/rev_nov5/fig4b_flows.csv, fig4b_flows.pdf/png. Usage: python3 overnight7/rev_fig4_flows7.py"""
import csv
import json
import os
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE)
sys.path.insert(0, ROOT); sys.path.insert(0, HERE)
import overnight7.multi as M                                       # noqa: E402
import overnight7.summary7 as S7                                   # noqa: E402
import overnight7.live7 as V                                       # noqa: E402

P = V.P; PRE = V.PRE
OUT = os.path.join(ROOT, "results", "rev_nov5")
ARMS = [("fixed", "fixed"), ("rule", "rule"), ("dqnpcf", "DQN RL-PCF"), ("dqn", "DQN RL-UPF")]
COL = {"fixed": "#4d4d4d", "rule": "#1b7837", "dqnpcf": "#b2182b", "dqn": "#1a5fb4"}
CLS = ["ptt", "voice", "gaming", "cvideo", "bvideo", "tcp", "igame"]
RNG = np.random.default_rng(7)


def per_flow_lol(d, win_s=10.0, settle_s=20.0):
    """{fid: (class, lol %)} over the scored windows of run directory d (lateness rule copied from live7.analyse7)"""
    meta = json.load(open(os.path.join(d, "meta.json"))); recs = P.load_meter(d); sz = np.load(os.path.join(d, "schedule.npz"))
    plan, dur, epoch_s = meta["periods"], meta["dur"], meta["epoch_s"]
    cls_of = {f["fid"]: f["cls"] for f in meta["flows"]}; heavy = {f["fid"] for f in meta["flows"] if f["heavy"]}
    allp = {}
    for f in sorted(int(f) for f in sz.files):
        st = sz[str(f)]; a = P.parse_meter(recs[f], len(st)) if f in recs else None
        if a is None or not len(a) or not len(st):
            allp[f] = (st, None); continue
        _, first = np.unique(a["seq"], return_index=True); u = a[first]; allp[f] = (st, u[u["seq"] < len(st)])
    BIN = 10.0; binmin = {}
    for f, (st, u) in allp.items():
        if u is None:
            continue
        owd = (u["rx"] - u["ns"]) / 1e6; bi = (u["ns"] / 1e9 // BIN).astype(int); order = np.argsort(bi, kind="stable")
        bs, idx = np.unique(bi[order], return_index=True); mins_ = np.minimum.reduceat(owd[order], idx)
        for m, v in zip(bs, mins_):
            binmin[m] = min(binmin.get(m, v), float(v))
    ms = np.array(sorted(binmin)); base = np.array([binmin[m] for m in ms]); sm = np.array([np.median(base[max(0, i - 1):i + 2]) for i in range(len(base))])
    basef = lambda t: np.interp(t / BIN, ms + 0.5, sm)
    period_of = lambda t: int(min(len(plan) - 1, max(0, (t - PRE) // epoch_s)))
    nwin = int(np.ceil((dur - PRE) / win_s))
    scored = np.array([not (PRE + i * win_s < PRE + settle_s or PRE + i * win_s < plan[period_of(PRE + i * win_s)]["t0"] + settle_s) for i in range(nwin)])
    out = {}
    for f, (st, u) in allp.items():
        tsend = st[:, 0]
        if not len(tsend):
            continue
        c = cls_of[f]; bud = M.BY[c]["budget"]
        recv = np.zeros(len(st), bool); late = np.zeros(len(st), bool)
        if u is not None:
            qd = (u["rx"] - u["ns"]) / 1e6 - basef(u["ns"] / 1e9); okk = qd <= P.LOSS_TIMEOUT_MS
            recv[u["seq"][okk]] = True; late[u["seq"][okk]] = qd[okk] > bud
        wi = np.clip(((tsend - PRE) // win_s).astype(int), 0, nwin - 1); m = scored[wi]
        n = int(m.sum())
        if n:
            out[f] = (c, int(f in heavy), 100.0 * float(((~recv) | late)[m].sum()) / n)
    return out


def main():
    R = S7.load_runs(); dists = [d for d in ["balanced", "gaming-heavy", "video-heavy", "voice-video"] if d in R]
    rows = []; stats = {}
    for d in dists:
        for key, lab in ARMS:
            if key not in R[d]:
                continue
            run = R[d][key][-1]; rd = os.path.join(S7.RUNS, run["run"])
            if not os.path.exists(os.path.join(rd, "meter.npz")):
                cands = [p for p in __import__("glob").glob(os.path.join(S7.RUNS, "*", "metrics7.json")) if json.load(open(p))["run"] == run["run"]]
                rd = os.path.dirname(cands[0]) if cands else rd
            fl = per_flow_lol(rd)
            for c in CLS:
                v = np.array([x[2] for x in fl.values() if x[0] == c])
                if not len(v):
                    continue
                bs = [RNG.choice(v, len(v)).mean() for _ in range(2000)]
                st = dict(n=len(v), min=v.min(), med=float(np.median(v)), max=v.max(), mean=v.mean(), lo=np.percentile(bs, 2.5), hi=np.percentile(bs, 97.5))
                stats[(d, key, c)] = st; rows.append([d, lab, c, len(v)] + [f"{st[k]:.2f}" for k in ("min", "med", "max", "mean", "lo", "hi")])
            print(d, lab, run["run"], len(fl), "flows", flush=True)
    with open(os.path.join(OUT, "fig4b_flows.csv"), "w", newline="") as f:
        w = csv.writer(f); w.writerow(["distribution", "arm", "class", "n_flows", "min", "median", "max", "mean", "ci_lo", "ci_hi"]); w.writerows(rows)
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    plt.rcParams.update({"font.family": "serif", "font.serif": ["Times New Roman", "DejaVu Serif"], "font.size": 9, "pdf.fonttype": 42})
    fig, axs = plt.subplots(1, len(dists), figsize=(1.9 * len(dists) + 0.6, 2.5), sharey=True)
    for ax, d in zip(np.atleast_1d(axs), dists):
        xx = np.arange(len(CLS)); wdt = 0.8 / len(ARMS)
        for j, (key, lab) in enumerate(ARMS):
            med = np.array([stats.get((d, key, c), {}).get("med", np.nan) for c in CLS]); mn = np.array([stats.get((d, key, c), {}).get("min", np.nan) for c in CLS]); mx = np.array([stats.get((d, key, c), {}).get("max", np.nan) for c in CLS])
            ax.bar(xx + (j - (len(ARMS) - 1) / 2) * wdt, med, wdt, color=COL[key], label=lab, yerr=[med - mn, mx - med], error_kw=dict(lw=0.5, capsize=1.2))
        for i, c in enumerate(CLS):
            ax.hlines(M.SLA[c][0], i - 0.45, i + 0.45, color="k", lw=0.7, ls="--")
        ax.set_xticks(xx); ax.set_xticklabels(CLS, rotation=60, fontsize=7); ax.set_title(d, fontsize=9); ax.set_yscale("symlog", linthresh=1); ax.grid(alpha=0.25, lw=0.4, axis="y")
    np.atleast_1d(axs)[0].set_ylabel("late-or-lost % (median flow,\nmin–max across flows)"); h, l = np.atleast_1d(axs)[0].get_legend_handles_labels(); fig.legend(h, l, loc="upper center", ncol=len(ARMS), frameon=False, fontsize=8, bbox_to_anchor=(0.55, 1.02))
    fig.tight_layout(rect=(0, 0, 1, 0.93)); fig.savefig(os.path.join(OUT, "fig4b_flows.pdf")); fig.savefig(os.path.join(OUT, "fig4b_flows.png"), dpi=200)
    print("wrote", os.path.join(OUT, "fig4b_flows.csv"))


if __name__ == "__main__":
    main()
