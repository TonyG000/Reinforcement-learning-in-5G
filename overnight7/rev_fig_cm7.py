#!/usr/bin/env python3
"""11 Nov 2026 (Tony): Fig 4a / Fig 5 redrawn with within-window (Cousineau-Morey) 95 % CIs. Windows are aligned across
the four testbed arms (same ramp, same window index). Per plot unit (distribution for 4a, distribution x intensity for 5):
y'_{a,w} = y_{a,w} - mean_a y_{a,w} + grand mean of the unit; per arm a block bootstrap (3 windows, 2000 resamples) of the
mean of y'; half-width x sqrt(J/(J-1)), J = 4 arms; bars centred on the arm's raw mean. Outputs in results/rev_nov5/:
fig_tb_bars_cm.{pdf,png}, fig_tb_load_cm.{pdf,png}, testbed_mean_penalty_cm.csv, testbed_penalty_by_load_cm.csv."""
import csv
import os
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE)
sys.path.insert(0, ROOT); sys.path.insert(0, HERE)
import summary7 as S                                               # noqa: E402

OUT = os.path.join(ROOT, "results", "rev_nov5")
DISTS = ["balanced", "gaming-heavy", "video-heavy", "voice-video"]; RHOS = [0.6, 0.8, 1.0, 1.2, 1.4]
ARMS = [("fixed", "fixed"), ("rule", "rule"), ("dqnpcf", "RL-PCF"), ("dqn", "RL-UPF")]
COL = {"fixed": "#8C8C8C", "rule": "#3B8E5A", "dqnpcf": "#C9822B", "dqn": "#1F4E79"}
J = len(ARMS); MOREY = np.sqrt(J / (J - 1))


def cm_ci(Y):
    """Y: arms x windows (aligned). -> per arm (mean, lo, hi) with Cousineau normalisation + Morey correction"""
    Yn = Y - Y.mean(0, keepdims=True) + Y.mean()
    out = []
    for a in range(Y.shape[0]):
        lo, hi = S.block_boot(Yn[a]); m = Yn[a].mean(); half = (hi - lo) / 2 * MOREY; c = (hi + lo) / 2
        out.append((float(Y[a].mean()), float(Y[a].mean() + (c - half - m)), float(Y[a].mean() + (c + half - m))))
    return out


def main():
    R = S.load_runs()
    W = {}
    for d in DISTS:
        for k, _ in ARMS:
            ws = S.ws_of(R[d][k][-1]); W[d, k] = ws
    n = {d: {len(W[d, k]) for k, _ in ARMS} for d in DISTS}
    assert all(len(v) == 1 for v in n.values()), n                 # aligned windows
    pen = lambda ws: np.array([-w["score"] for w in ws], float)
    rows_a, rows_b, res_a, res_b = [], [], {}, {}
    for d in DISTS + ["mean of four"]:
        if d == "mean of four":
            Y = np.array([np.concatenate([pen(W[x, k]) for x in DISTS]) for k, _ in ARMS])
            rho = np.concatenate([np.array([w["rho"] for w in W[x, "fixed"]]) for x in DISTS])
        else:
            Y = np.array([pen(W[d, k]) for k, _ in ARMS]); rho = np.array([w["rho"] for w in W[d, "fixed"]])
        res_a[d] = cm_ci(Y)
        for (k, lab), (m, lo, hi) in zip(ARMS, res_a[d]):
            rows_a.append([d, lab, Y.shape[1], f"{m:.2f}", f"{lo:.2f}", f"{hi:.2f}"])
        for r in RHOS:
            sel = np.abs(rho - r) < 1e-6
            res_b[d, r] = cm_ci(Y[:, sel])
            for (k, lab), (m, lo, hi) in zip(ARMS, res_b[d, r]):
                rows_b.append([d, lab, r, int(sel.sum()), f"{m:.2f}", f"{lo:.2f}", f"{hi:.2f}"])
    with open(os.path.join(OUT, "testbed_mean_penalty_cm.csv"), "w", newline="") as f:
        w = csv.writer(f); w.writerow(["distribution", "arm", "n_windows", "mean", "ci_lo", "ci_hi"]); w.writerows(rows_a)
    with open(os.path.join(OUT, "testbed_penalty_by_load_cm.csv"), "w", newline="") as f:
        w = csv.writer(f); w.writerow(["distribution", "arm", "rho", "n_windows", "mean", "ci_lo", "ci_hi"]); w.writerows(rows_b)
    # overlap report RL-UPF vs RL-PCF
    print("overlap RL-UPF vs RL-PCF (Cousineau-Morey):")
    for d in DISTS + ["mean of four"]:
        (mp, lp, hp), (mu, lu, hu) = res_a[d][2], res_a[d][3]
        print(f"  4a {d:13s} PCF {mp:6.1f} [{lp:6.1f},{hp:6.1f}]  UPF {mu:6.1f} [{lu:6.1f},{hu:6.1f}]  overlap={'YES' if (lu <= hp and lp <= hu) else 'no'}")
        for r in RHOS:
            (mp, lp, hp), (mu, lu, hu) = res_b[d, r][2], res_b[d, r][3]
            print(f"     rho {r}  PCF {mp:6.1f} [{lp:6.1f},{hp:6.1f}]  UPF {mu:6.1f} [{lu:6.1f},{hu:6.1f}]  overlap={'YES' if (lu <= hp and lp <= hu) else 'no'}")
    # figures
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    plt.rcParams.update({"font.family": "serif", "font.size": 7.2, "pdf.fonttype": 42, "ps.fonttype": 42, "axes.linewidth": 0.5, "xtick.major.width": 0.5, "ytick.major.width": 0.5, "legend.fontsize": 6.5, "axes.labelsize": 7.2})
    eb = dict(ecolor="black", elinewidth=0.6, capsize=1.8, capthick=0.6)
    fig, ax = plt.subplots(figsize=(3.3, 1.9))
    X = np.arange(len(DISTS)); wd = 0.2
    for i, (k, lab) in enumerate(ARMS):
        m = [res_a[d][i][0] for d in DISTS]; lo = [res_a[d][i][1] for d in DISTS]; hi = [res_a[d][i][2] for d in DISTS]
        ax.bar(X + (i - 1.5) * wd, m, wd, color=COL[k], label=lab, yerr=[np.subtract(m, lo), np.subtract(hi, m)], error_kw=eb)
    ax.set_xticks(X); ax.set_xticklabels(DISTS); ax.set_ylabel("SLA penalty per window"); ax.grid(axis="y", lw=0.4, alpha=0.4)
    for sp in ("top", "right"):
        ax.spines[sp].set_visible(False)
    ax.legend(frameon=False, ncol=4, loc="upper right", handlelength=1.0, columnspacing=0.8)
    fig.tight_layout(pad=0.3); fig.savefig(os.path.join(OUT, "fig_tb_bars_cm.pdf")); fig.savefig(os.path.join(OUT, "fig_tb_bars_cm.png"), dpi=300); plt.close(fig)
    fig, ax = plt.subplots(figsize=(3.3, 1.9))
    for i, (k, lab) in enumerate(ARMS):
        m = [res_b["mean of four", r][i][0] for r in RHOS]; lo = [res_b["mean of four", r][i][1] for r in RHOS]; hi = [res_b["mean of four", r][i][2] for r in RHOS]
        xs = np.array(RHOS) + (i - 1.5) * 0.012
        ax.errorbar(xs, m, yerr=[np.subtract(m, lo), np.subtract(hi, m)], color=COL[k], marker="o", ms=2.5, lw=1.2, label=lab, **eb)
    ax.set_xlabel("traffic intensity"); ax.set_ylabel("SLA penalty per window"); ax.set_xticks(RHOS); ax.grid(axis="y", lw=0.4, alpha=0.4)
    for sp in ("top", "right"):
        ax.spines[sp].set_visible(False)
    ax.legend(frameon=False, loc="upper left", handlelength=1.6)
    fig.tight_layout(pad=0.3); fig.savefig(os.path.join(OUT, "fig_tb_load_cm.pdf")); fig.savefig(os.path.join(OUT, "fig_tb_load_cm.png"), dpi=300); plt.close(fig)
    print("wrote figures")


if __name__ == "__main__":
    main()
