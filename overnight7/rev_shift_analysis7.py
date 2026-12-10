#!/usr/bin/env python3
"""27 Nov 2026 (Prof. Limam fairness check, steps 6-7): rebuild every table and figure from results/shift_exp/runs/*/ (windows.csv,
flows.csv, run.json). CIs: paired block bootstrap over traffic seeds (blocks of 3 windows, 2000 resamples). Outputs under
results/shift_exp/analysis/: table.md, summary.json, figA_penalty_time.pdf/png, figB_class_lol.pdf/png.
Usage: python3 overnight7/rev_shift_analysis7.py"""
import csv
import glob
import json
import os
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE)
sys.path.insert(0, ROOT)
import overnight7.multi as M                                       # noqa: E402

RUNS = os.path.join(ROOT, "results", "shift_exp", "runs"); OUT = os.path.join(ROOT, "results", "shift_exp", "analysis")
SCEN = ["S1", "S2", "S3", "S4"]; NW = 60; BLOCK = 3; NBOOT = 2000; RNG = np.random.default_rng(7)
CLS = ["ptt", "voice", "gaming", "cvideo", "bvideo", "tcp", "igame", "be"]
# 29 Nov 2026: SHIFT_PCF_ARM selects the fair PCF opponent: "pcf_base" (retrained on B*(pre), default) or "pcf_xfer" (the published
# network with its 8 actions remapped onto B*(pre)'s layout, no retraining). Output dir gets the suffix "_xfer" for the latter.
PCF = os.environ.get("SHIFT_PCF_ARM", "pcf_base"); PCF_NAME = {"pcf_base": "RL-PCF (B*-base, retrained)", "pcf_xfer": "RL-PCF (B*-base, transferred)"}[PCF]
if PCF != "pcf_base":
    OUT += "_" + PCF.split("_")[1]
SET = os.environ.get("SHIFT_SCEN_SET", ""); TSET = SET in ("T", "C", "M")   # 2 Dec 2026: C0-C3 (composition-only / load-only) analysed like T                       # 29 Nov 2026: T1-T3 = both agents start on the published default pipeline (see rev_shift_run7.T_SCEN)
if TSET:
    SCEN = {"T": ["T1", "T2", "T3"], "C": ["C0", "C1", "C2", "C3"], "M": ["M1", "M2", "M3"]}[SET]; PCF = "pcf_default"; PCF_NAME = "RL-PCF (published)"; OUT = os.path.join(ROOT, "results", "shift_exp", "analysis_" + SET)
ARMS = [("static", "Static B*(pre)"), ("pcf_default", "RL-PCF (default base)"), (PCF, PCF_NAME), ("upf", "RL-UPF"), ("oracle", "Oracle B*(post)")]
if TSET:
    ARMS = [("static", "Static start cfg"), ("static_late", "Static start cfg, drop-late only"), ("lookup", "Lookup baseline (nearest swept cell)"), (PCF, PCF_NAME), ("upf", "RL-UPF"), ("oracle", "Oracle B*(post)")]   # 2 Dec: + static_late, lookup (missing arms are skipped)
COL = {"static": "#4d4d4d", "static_late": "#9e9e9e", "lookup": "#e08214", "pcf_default": "#b2182b", PCF: "#d6604d", "upf": "#1a5fb4", "oracle": "#1b7837"}
LS = {"oracle": (0, (3, 2))}


def load():
    runs = []
    for d in sorted(glob.glob(os.path.join(RUNS, "*"))):
        if not os.path.exists(os.path.join(d, "run.json")):
            continue
        info = json.load(open(os.path.join(d, "run.json")))
        W = list(csv.DictReader(open(os.path.join(d, "windows.csv")))); F = list(csv.DictReader(open(os.path.join(d, "flows.csv"))))
        info["pen"] = np.array([float(r["penalty"]) for r in W]); info["cid"] = [r["cid"] for r in W]
        info["lol"] = {c: np.array([float(r[f"lol_{c}"]) if r[f"lol_{c}"] != "" else np.nan for r in W]) for c in CLS}
        info["flows"] = F
        runs.append(info)
    return runs


def series(runs, arm, scen):
    """per traffic seed, mean over training seeds: (n_traffic_seeds, 120)"""
    by = {}
    for r in runs:
        if r["arm"] == arm and r["scenario"] == scen:
            by.setdefault(r["traffic_seed"], []).append(r["pen"])
    return np.array([np.mean(v, 0) for _, v in sorted(by.items())]) if by else None


def block_boot(x, stat=np.mean):
    """x: (seeds, windows) -> (mean, lo, hi) by resampling 3-window blocks within each seed (paired use: pass a difference)"""
    n, T = x.shape; nb = int(np.ceil(T / BLOCK)); out = []
    blocks = x[:, :nb * BLOCK].reshape(n, nb, -1) if T % BLOCK == 0 else np.concatenate([x, np.full((n, nb * BLOCK - T), np.nan)], 1).reshape(n, nb, -1)
    for _ in range(NBOOT):
        si = RNG.integers(0, n, n); bi = RNG.integers(0, nb, nb)
        out.append(np.nanmean(blocks[si][:, bi]))
    return float(np.nanmean(x)), float(np.percentile(out, 2.5)), float(np.percentile(out, 97.5))


def recovery(x):
    """windows after the shift until the 3-window moving average stays within 10 % of the arm's own steady state (mean windows 91-120)"""
    post = x.mean(0)[NW:]; ss = post[30:].mean(); ma = np.convolve(post, np.ones(3) / 3, "valid")
    ok = np.abs(ma - ss) <= 0.10 * max(abs(ss), 1e-9)
    for k in range(len(ok)):
        if ok[k:].all():
            return k + 3
    return None


def main():
    os.makedirs(OUT, exist_ok=True); runs = load(); summ = {}
    md = ["# Same start + traffic shift (results/shift_exp)", "", f"{len(runs)} runs. Penalty = SLA penalty per 10-s window; CI = 95 % paired block bootstrap (blocks of 3 windows, {NBOOT} resamples) over traffic seeds, training seeds averaged first.", ""]
    md += ["## Pre / post mean penalty, gain, recovery", "", "| scenario | arm | pre mean [CI] | post mean [CI] | recovery (windows) |", "|---|---|---|---|---|"]
    for s in SCEN:
        summ[s] = {}
        for a, name in ARMS:
            x = series(runs, a, s)
            if x is None:
                continue
            pre = block_boot(x[:, :NW]); post = block_boot(x[:, NW:]); rec = recovery(x)
            summ[s][a] = dict(pre=pre, post=post, recovery=rec)
            md.append(f"| {s} | {name} | {pre[0]:.1f} [{pre[1]:.1f}, {pre[2]:.1f}] | {post[0]:.1f} [{post[1]:.1f}, {post[2]:.1f}] | {rec if rec is not None else '-'} |")
    md += ["", f"## Headline: RL-UPF vs {PCF_NAME}, post-shift, paired", "", f"| scenario | {PCF_NAME} | RL-UPF | difference UPF - PCF [CI] | gain (PCF - UPF) / PCF |", "|---|---|---|---|---|"]
    for s in SCEN:
        u, p = series(runs, "upf", s), series(runs, PCF, s)
        if u is None or p is None or len(u) != len(p):
            md.append(f"| {s} | - | - | - | - |"); continue
        d = block_boot((u - p)[:, NW:]); pm = p[:, NW:].mean(); um = u[:, NW:].mean()
        summ[s]["headline"] = dict(diff=d, gain_pct=100 * (pm - um) / pm)
        md.append(f"| {s} | {pm:.1f} | {um:.1f} | {d[0]:+.1f} [{d[1]:+.1f}, {d[2]:+.1f}] | {100 * (pm - um) / pm:+.0f} % |")
    md += ["", "## Settings RL-UPF uses (share of windows, pre | post): queues.inner / drop", ""]
    for s in SCEN:
        cnt = {"pre": {}, "post": {}}
        for r in runs:
            if r["arm"] == "upf" and r["scenario"] == s:
                for i, c in enumerate(r["cid"]):
                    p = c.split("|"); key = f"{p[0]}.{p[1]} / {p[4]}"; ph = "pre" if i < NW else "post"; cnt[ph][key] = cnt[ph].get(key, 0) + 1
        tot = {ph: sum(v.values()) or 1 for ph, v in cnt.items()}
        keys = sorted(set(cnt["pre"]) | set(cnt["post"]), key=lambda k: -(cnt["post"].get(k, 0)))
        md.append(f"- **{s}**: " + "; ".join(f"{k}: {100 * cnt['pre'].get(k, 0) / tot['pre']:.0f} % | {100 * cnt['post'].get(k, 0) / tot['post']:.0f} %" for k in keys[:6]))
        b = [r for r in runs if r["scenario"] == s]
        if b:
            md.append(f"  B*(pre) = `{b[0]['b_pre']}`, B*(post) = `{b[0]['b_post']}`")
    md += ["", "## Per-flow late-or-lost % post-shift (min / median / max across flows; CI of the per-flow mean)", "", f"| scenario | class | SLA thr | {PCF_NAME} | RL-UPF |", "|---|---|---|---|---|"]
    perflow = {}
    for s in SCEN:
        for c in CLS:
            cells = []
            for a in (PCF, "upf"):
                vals = []
                for r in runs:
                    if r["arm"] == a and r["scenario"] == s:
                        agg = {}
                        for f in r["flows"]:
                            if f["phase"] == "post" and f["cls"] == c:
                                g = agg.setdefault(f["fid"], [0, 0]); g[0] += int(f["sent"]); g[1] += int(f["late"]) + int(f["lost"])
                        vals += [100 * v[1] / v[0] for v in agg.values() if v[0]]
                if vals:
                    v = np.array(vals); bs = [RNG.choice(v, len(v)).mean() for _ in range(NBOOT)]
                    perflow[(s, c, a)] = dict(min=float(v.min()), med=float(np.median(v)), max=float(v.max()), mean=float(v.mean()), lo=float(np.percentile(bs, 2.5)), hi=float(np.percentile(bs, 97.5)))
                    cells.append(f"{v.min():.1f} / {np.median(v):.1f} / {v.max():.1f} (mean {v.mean():.1f} [{np.percentile(bs, 2.5):.1f}, {np.percentile(bs, 97.5):.1f}])")
                else:
                    cells.append("-")
            thr = M.SLA[c][0] if c in M.SLA else "-"
            md.append(f"| {s} | {c} | {thr} | {cells[0]} | {cells[1]} |")
    md += ["", "## Sanity checks", ""]
    for s in SCEN:
        if s not in summ or "static" not in summ[s]:
            continue
        st = summ[s]["static"]["pre"][0]
        for a in (PCF, "upf"):
            if a in summ[s]:
                dv = summ[s][a]["pre"][0] - st
                md.append(f"- {s}: {a} pre-shift {summ[s][a]['pre'][0]:.1f} vs static {st:.1f} ({dv:+.1f}){'  **FLAG: agent moves away from B*(pre) and gets worse**' if dv > 0.1 * max(st, 1) + 1 else ''}")
        if PCF in summ[s] and "pcf_default" in summ[s]:
            dv = summ[s][PCF]["post"][0] - summ[s]["pcf_default"]["post"][0]
            md.append(f"- {s}: {PCF_NAME} post {summ[s][PCF]['post'][0]:.1f} vs RL-PCF (default) {summ[s]['pcf_default']['post'][0]:.1f} ({dv:+.1f}){'  **FLAG: B*-base worse than default base**' if dv > 0 else ''}")
        for a in ("static", "oracle", PCF, "upf"):                         # switches and config-change flushes per run
            rr = [r for r in runs if r["arm"] == a and r["scenario"] == s]
            if rr:
                md.append(f"- {s}: {a} switches/run {np.mean([r['switches'] for r in rr]):.1f}, flushed pkts/run {np.mean([r['flushed_pkts'] for r in rr]):.0f}")
    open(os.path.join(OUT, "table.md"), "w").write("\n".join(md) + "\n"); json.dump(dict(summary=summ, perflow={"|".join(k): v for k, v in perflow.items()}), open(os.path.join(OUT, "summary.json"), "w"), indent=1, default=str)
    print("\n".join(md))
    figures(runs, perflow)


def figures(runs, perflow):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    plt.rcParams.update({"font.family": "serif", "font.serif": ["Times New Roman", "DejaVu Serif"], "font.size": 9, "axes.labelsize": 9, "legend.fontsize": 8, "pdf.fonttype": 42})
    fig, axs = plt.subplots(2, 2, figsize=(7.0, 4.6), sharex=True)
    for ax, s in zip(axs.flat, SCEN):
        for a, name in ARMS:
            x = series(runs, a, s)
            if x is None:
                continue
            t = np.arange(1, x.shape[1] + 1) * 10 / 60
            m = x.mean(0)
            lo, hi = np.zeros_like(m), np.zeros_like(m)
            for k in range(0, len(m), BLOCK):                      # CI per 3-window block, bootstrap over seeds
                bs = [x[RNG.integers(0, len(x), len(x))][:, k:k + BLOCK].mean() for _ in range(300)]
                lo[k:k + BLOCK], hi[k:k + BLOCK] = np.percentile(bs, 2.5), np.percentile(bs, 97.5)
            ax.plot(t, m, color=COL[a], lw=1.0 if a != "oracle" else 0.8, ls=LS.get(a, "-"), label=name)
            if a != "oracle":
                ax.fill_between(t, lo, hi, color=COL[a], alpha=0.18, lw=0)
        ax.axvline(10, color="k", lw=0.6, ls=":")
        pre, post = runs[0]["pre"], runs[0]["post"]
        b = [r for r in runs if r["scenario"] == s]
        if b:
            ax.set_title(f"{s}: {b[0]['pre'][0]} {b[0]['pre'][1]} → {b[0]['post'][0]} {b[0]['post'][1]}", fontsize=9)
        ax.set_ylim(bottom=0); ax.grid(alpha=0.25, lw=0.4)
    for ax in axs[1]:
        ax.set_xlabel("time (min)")
    for ax in axs[:, 0]:
        ax.set_ylabel("SLA penalty per window")
    h, l = axs[0, 0].get_legend_handles_labels()   # 29 Nov: legend above the panels (as Fig 4b), it overlapped the S1 curves inside the axes
    fig.legend(h, l, loc="upper center", ncol=3, frameon=False, bbox_to_anchor=(0.5, 1.0))
    fig.tight_layout(rect=(0, 0, 1, 0.92)); fig.savefig(os.path.join(OUT, "figA_penalty_time.pdf")); fig.savefig(os.path.join(OUT, "figA_penalty_time.png"), dpi=200); plt.close(fig)
    fig, axs = plt.subplots(1, 4, figsize=(7.2, 2.4), sharey=False)
    cls = [c for c in CLS if c in M.SLA]
    for ax, s in zip(axs, SCEN):
        xx = np.arange(len(cls)); wdt = 0.38
        for j, (a, name) in enumerate(((PCF, PCF_NAME), ("upf", "RL-UPF"))):
            med = [perflow.get((s, c, a), {}).get("med", np.nan) for c in cls]; mn = [perflow.get((s, c, a), {}).get("min", np.nan) for c in cls]; mx = [perflow.get((s, c, a), {}).get("max", np.nan) for c in cls]
            ax.bar(xx + (j - 0.5) * wdt, med, wdt, color=COL[a], label=name, yerr=[np.array(med) - np.array(mn), np.array(mx) - np.array(med)], error_kw=dict(lw=0.6, capsize=1.5))
        for i, c in enumerate(cls):
            ax.hlines(M.SLA[c][0], i - 0.5, i + 0.5, color="k", lw=0.7, ls="--")
        ax.set_xticks(xx); ax.set_xticklabels(cls, rotation=60, fontsize=7); ax.set_title(s, fontsize=9); ax.set_yscale("symlog", linthresh=1); ax.grid(alpha=0.25, lw=0.4, axis="y")
    axs[0].set_ylabel("late-or-lost % (post-shift)\nmedian flow, min–max whiskers"); axs[0].legend(frameon=False, fontsize=7)
    fig.tight_layout(); fig.savefig(os.path.join(OUT, "figB_class_lol.pdf")); fig.savefig(os.path.join(OUT, "figB_class_lol.png"), dpi=200); plt.close(fig)


if __name__ == "__main__":
    main()
