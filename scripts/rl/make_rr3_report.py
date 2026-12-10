#!/usr/bin/env python3
"""
make_rr3_report.py — figures and numbers for the three-queue round-robin (rr3) campaign.

Reads   sla_compare_rr3/<experiment>/testbed_results.json   (run_rr3_campaign.sh)
Writes  figures/rr3/fig*_{light,dark}.png  and  figures/rr3/rr3_summary.json

Every testbed number is compared with the simulator's queue model through
validate_queue.run_validation (same unit handling: per-UE vs aggregate, GTP-U
encapsulation, delay on the round-trip basis because the n3 queue is downlink-only).

Figures (all testbed measurements, model predictions drawn as ink diamonds):
  fig1_across     strict priority (strict2) vs round robin across classes (rr3), rho 1.0/1.2/1.4
  fig2_weights    rr3 equal weights vs gaming weight 2, rho 1.4
  fig3_within     rr3fifo (one shared queue per class) vs rr3 (per-flow round robin), 4M + 20M best-effort
  fig4_model      every class-level measurement against the model's prediction
  fig5_socket     where packets went before / after the UPF socket send-buffer fix

Colour = queue design, fixed across every figure (validated with the dataviz
validator, light and dark): strict2 blue, rr3 orange, rr3fifo aqua; rr3 with
gaming weight 2 violet (validated against orange).

    python3 scripts/rl/make_rr3_report.py
"""
from __future__ import annotations
import json, math, os, subprocess, sys
from types import SimpleNamespace

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, "..", ".."))
sys.path.insert(0, HERE)

import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import matplotlib.ticker
from matplotlib.lines import Line2D
from matplotlib.patches import Patch

import validate_queue as vq

RESULTS = os.path.join(ROOT, "sla_compare_rr3")
OUT = os.path.join(ROOT, "figures", "rr3")
BE_MBR = 25.0                       # provisioned best-effort ceiling for this campaign (with headroom)

THEMES = {
    "light": dict(surface="#fcfcfb", ink="#0b0b0b", ink2="#52514e", muted="#898781", grid="#e1e0d9",
                  base="#c3c2b7", strict2="#2a78d6", rr3="#eb6834", rr3fifo="#1baf7a", rr3_w2="#4a3aa7",
                  delivered="#898781", qdrop="#c3c2b7", hidden="#d03b3b", ref="#b00020"),
    "dark": dict(surface="#1a1a19", ink="#ffffff", ink2="#c3c2b7", muted="#898781", grid="#2c2c2a",
                 base="#383835", strict2="#3987e5", rr3="#d95926", rr3fifo="#199e70", rr3_w2="#9085e9",
                 delivered="#898781", qdrop="#52514e", hidden="#d03b3b", ref="#e66767"),
}
LABEL = {"strict2": "Strict priority (two queues)", "rr3": "Round robin (three queues)",
         "rr3fifo": "Round robin across classes, one shared queue per class",
         "rr3_w2": "Round robin, gaming weight 2"}
T95 = {1: 12.706, 2: 4.303, 3: 3.182, 4: 2.776, 5: 2.571, 6: 2.447, 7: 2.365, 8: 2.306, 9: 2.262}


def ci(values):
    v = [x for x in values if x == x]
    n = len(v)
    if n == 0:
        return float("nan"), float("nan"), 0
    m = float(np.mean(v))
    if n < 2:
        return m, 0.0, n
    return m, T95.get(n - 1, 1.96) * float(np.std(v, ddof=1)) / math.sqrt(n), n


def load(exp):
    p = os.path.join(RESULTS, exp, "testbed_results.json")
    return json.load(open(p)) if os.path.exists(p) else None


def model_rows(exp):
    """Class-level and per-flow measured-vs-model rows for one experiment."""
    if load(exp) is None:
        return [], []
    args = SimpleNamespace(results=os.path.join(RESULTS, exp), tc_profile="current", gbr_rate=None, be_rate=None,
                           gbr_limit=None, be_limit=None, pkt_bytes=None, seconds=8, delay_basis="rtt",
                           profile_confirmed=True, be_mbr=BE_MBR, queue="auto", out=OUT, sweep=None)
    r = vq.run_validation(args)
    return r["rows"], r["flow_rows"]


def class_stats(rec, cls, metric):
    """Measured mean and 95% CI across repetitions. Delay on the RTT basis (x2)."""
    vals = [rep[cls][metric] for rep in rec.get("per_rep", [])]
    if metric == "delay_ms":
        vals = [v * 2.0 for v in vals]
    if metric == "loss_frac":
        vals = [v * 100.0 for v in vals]
    return ci(vals)


def flow_stats(rec, cls, idx, metric):
    vals = []
    for ex in rec.get("per_rep_extras") or []:
        for row in (ex.get("per_ue") or {}).get(cls, []):
            if int(row["idx"]) == idx:
                vals.append(row[metric] * (100.0 if metric == "loss_frac" else 1.0))
    return ci(vals)


def model_of(rows, scenario, cls, metric):
    for r in rows:
        if r["scenario"] == scenario and r["policy"] == "static" and r["cls"] == cls:
            v = r[f"modelled_{metric}"]
            return v * 100.0 if metric == "loss_frac" else v
    return float("nan")


def style(ax, th, ylabel=None, title=None):
    ax.set_facecolor(th["surface"])
    for s in ("top", "right"):
        ax.spines[s].set_visible(False)
    for s in ("left", "bottom"):
        ax.spines[s].set_color(th["base"])
    ax.tick_params(colors=th["muted"], labelsize=9)
    ax.grid(axis="y", color=th["grid"], linewidth=0.8)
    ax.set_axisbelow(True)
    if ylabel:
        ax.set_ylabel(ylabel, color=th["ink2"], fontsize=9.5)
    if title:
        ax.set_title(title, color=th["ink"], fontsize=10.5, loc="left", pad=8)


def new_fig(th, nrows, ncols, w, h, suptitle, subtitle):
    """Header spacing is fixed in INCHES (title, subtitle, legend row), so short and
    tall figures get the same header instead of fractions that collide or gape."""
    fig, axes = plt.subplots(nrows, ncols, figsize=(w, h), squeeze=False)
    fig.patch.set_facecolor(th["surface"])
    frac = lambda inches: 1.0 - inches / h
    fig.text(0.008, frac(0.12), suptitle, color=th["ink"], fontsize=13, ha="left", va="top", fontweight="semibold")
    fig.text(0.008, frac(0.42), subtitle, color=th["ink2"], fontsize=9.5, ha="left", va="top")
    fig._y_legend = frac(0.68)
    fig._top = frac(1.05)
    return fig, axes


def grouped(ax, th, cats, series, bar_w=0.36, fmt="{:.1f}"):
    """series: list of (key, [(mean, ci, model), ...] per category). Bars + CI + model diamonds + value labels."""
    x = np.arange(len(cats))
    k = len(series)
    for i, (key, vals) in enumerate(series):
        off = (i - (k - 1) / 2) * (bar_w + 0.04)
        means = [v[0] for v in vals]
        errs = [v[1] if v[1] == v[1] else 0.0 for v in vals]
        ax.bar(x + off, means, bar_w, color=th[key], edgecolor=th["surface"], linewidth=2, zorder=2)
        ax.errorbar(x + off, means, yerr=errs, fmt="none", ecolor=th["ink"], elinewidth=1.2, capsize=3, zorder=3)
        models = [v[2] for v in vals]
        ax.scatter(x + off, models, marker="D", s=46, color=th["ink"], edgecolor=th["surface"], linewidth=1.2,
                   zorder=4)
        for xi, m, e, mv in zip(x + off, means, errs, models):
            if m == m:
                top = max(m + e, mv if mv == mv else m)          # clear both the error bar and the diamond
                ax.annotate(fmt.format(m), (xi, top), xytext=(0, 7), textcoords="offset points", ha="center",
                            va="bottom", fontsize=8, color=th["ink2"], zorder=5)
    ax.set_xticks(x)
    ax.set_xticklabels(cats, color=th["ink2"], fontsize=9.5)
    ax.margins(y=0.2)
    ax.set_ylim(bottom=0)
    ax.set_xlim(-0.6, len(cats) - 0.4 + 0.55)                  # right gutter keeps reference labels off the bars


def legend(fig, th, keys, y=None):
    y = fig._y_legend if y is None else y
    handles = [Patch(facecolor=th[k], edgecolor="none", label=LABEL[k]) for k in keys]
    handles.append(Line2D([], [], marker="D", linestyle="none", markersize=7, markerfacecolor=th["ink"],
                          markeredgecolor=th["surface"], label="Simulator queue model prediction"))
    handles.append(Line2D([], [], color=th["ink"], linewidth=1.2, label="95% confidence interval"))
    leg = fig.legend(handles=handles, loc="upper left", bbox_to_anchor=(0.005, y), ncol=len(handles),
                     frameon=False, fontsize=9, handlelength=1.2, columnspacing=1.4)
    for t in leg.get_texts():
        t.set_color(th["ink2"])


def ref_line(ax, th, y, text):
    ax.axhline(y, color=th["ref"], linewidth=1.2, linestyle=(0, (4, 3)), zorder=1)
    lo, hi = ax.get_ylim()
    if y > hi * 0.92:
        ax.set_ylim(lo, y * 1.12)
    ax.annotate(text, (ax.get_xlim()[1], y), xytext=(-2, 3), textcoords="offset points", color=th["ref"],
                fontsize=8, va="bottom", ha="right")


# ── figures ──────────────────────────────────────────────────────────────────

RHOS = ["A_1", "A_1.2", "A_1.4"]
RHO_LABEL = {"A_1": "1.0", "A_1.2": "1.2", "A_1.4": "1.4"}


def fig1_across(th, summary):
    exps = [("strict2", "across_strict2"), ("rr3", "across_rr3")]
    data = {k: (load(e), model_rows(e)[0]) for k, e in exps}
    present = [k for k in data if data[k][0]]
    if not present:
        return None
    panels = [("gaming", "thr_mbps", "Gaming throughput per UE (Mbps)", "{:.1f}"),
              ("gaming", "loss_frac", "Gaming packet loss (%)", "{:.0f}"),
              ("gaming", "delay_ms", "Gaming queueing delay, round trip (ms)", "{:.0f}"),
              ("nongbr", "thr_mbps", "Best-effort throughput per UE (Mbps)", "{:.1f}")]
    fig, axes = new_fig(th, 2, 2, 13, 8.6, "Round robin across classes protects gaming under a best-effort flood",
                        "Testbed, static policy (best-effort never throttled). 1 voice + 2 gaming + 2 best-effort UEs. "
                        "x axis: traffic intensity rho = offered load / link capacity.")
    out = {}
    for ax, (cls, metric, ylabel, fmt) in zip(axes.flat, panels):
        series = []
        for k in present:
            rec_all, rows = data[k]
            vals = []
            for sc in RHOS:
                rec = (rec_all.get(sc) or {}).get("static")
                m, c, n = class_stats(rec, cls, metric) if rec else (float("nan"), float("nan"), 0)
                vals.append((m, c, model_of(rows, sc, cls, metric)))
                out.setdefault(k, {}).setdefault(f"{cls}_{metric}", {})[RHO_LABEL[sc]] = dict(
                    measured=m, ci95=c, n=n, model=vals[-1][2])
            series.append((k, vals))
        grouped(ax, th, [RHO_LABEL[s] for s in RHOS], series, fmt=fmt)
        style(ax, th, ylabel)
        ax.set_xlabel("traffic intensity rho", color=th["muted"], fontsize=9)
        if metric == "thr_mbps" and cls == "gaming":
            ref_line(ax, th, 10.0, "guaranteed 10 Mbps")
        if metric == "delay_ms" and cls == "gaming":
            ref_line(ax, th, 50.0, "delay budget 50 ms")
    legend(fig, th, present, y=fig._y_legend)
    fig.tight_layout(rect=[0, 0, 1, fig._top])
    summary["fig1_across"] = out
    return fig


def fig2_weights(th, summary):
    base, w2 = load("across_rr3"), load("weights_g2")
    if not (base and w2):
        return None
    rows_b, rows_w = model_rows("across_rr3")[0], model_rows("weights_g2")[0]
    classes = [("voice", "Voice"), ("gaming", "Gaming"), ("nongbr", "Best-effort")]
    fig, axes = new_fig(th, 1, 2, 13, 4.9, "The round-robin weights steer how the link is shared",
                        "Testbed, rho 1.4, static policy. Doubling gaming's weight gives it twice best-effort's "
                        "turn at the link.")
    out = {}
    for ax, (metric, ylabel, fmt) in zip(axes.flat, [("thr_mbps", "Throughput per UE (Mbps)", "{:.1f}"),
                                                     ("loss_frac", "Packet loss (%)", "{:.0f}")]):
        series = []
        for key, rec_all, rows in (("rr3", base, rows_b), ("rr3_w2", w2, rows_w)):
            rec = rec_all["A_1.4"]["static"]
            vals = [(*class_stats(rec, c, metric)[:2], model_of(rows, "A_1.4", c, metric)) for c, _ in classes]
            series.append((key, vals))
            out.setdefault(key, {})[metric] = {lbl: dict(measured=v[0], ci95=v[1], model=v[2])
                                              for (c, lbl), v in zip(classes, vals)}
        grouped(ax, th, [lbl for _, lbl in classes], series, fmt=fmt)
        style(ax, th, ylabel)
    legend(fig, th, ["rr3", "rr3_w2"], y=fig._y_legend)
    fig.tight_layout(rect=[0, 0, 1, fig._top])
    summary["fig2_weights"] = out
    return fig


def fig3_within(th, summary):
    rr, ff = load("within_rr3"), load("within_rr3fifo")
    if not (rr and ff):
        return None
    fr = {"rr3": model_rows("within_rr3")[1], "rr3fifo": model_rows("within_rr3fifo")[1]}
    cr = {"rr3": model_rows("within_rr3")[0], "rr3fifo": model_rows("within_rr3fifo")[0]}
    recs = {"rr3": rr["A_1.4"]["static"], "rr3fifo": ff["A_1.4"]["static"]}
    fig, axes = new_fig(th, 1, 3, 15, 4.9, "Round robin inside a class shields a light flow from a heavy one",
                        "Testbed, 30 Mbit link, static policy. Two best-effort flows sending 4 Mbps (light) and "
                        "20 Mbps (heavy); gaming and voice unchanged.")
    flows = [(0, "Light flow, 4 Mbps"), (1, "Heavy flow, 20 Mbps")]
    out = {}
    order = ["rr3fifo", "rr3"]
    for ax, (metric, ylabel, fmt) in zip(axes.flat[:2], [("thr_mbps", "Best-effort throughput per flow (Mbps)", "{:.2f}"),
                                                         ("loss_frac", "Best-effort loss per flow (%)", "{:.0f}")]):
        series = []
        for key in order:
            vals = []
            for idx, lbl in flows:
                m, c, n = flow_stats(recs[key], "nongbr", idx, metric)
                mod = next((r for r in fr[key] if r["cls"] == "nongbr" and r["flow"] == idx), None)
                mv = (mod["modelled_thr_mbps"] if metric == "thr_mbps" else mod["modelled_loss_frac"] * 100) if mod else float("nan")
                vals.append((m, c, mv))
                out.setdefault(key, {}).setdefault(metric, {})[lbl] = dict(measured=m, ci95=c, n=n, model=mv)
            series.append((key, vals))
        grouped(ax, th, [lbl for _, lbl in flows], series, fmt=fmt)
        style(ax, th, ylabel)
    ax = axes.flat[2]
    series = []
    for key in order:
        m, c, n = class_stats(recs[key], "nongbr", "delay_ms")
        series.append((key, [(m, c, model_of(cr[key], "A_1.4", "nongbr", "delay_ms"))]))
        out.setdefault(key, {})["light_flow_delay_ms"] = dict(measured=m, ci95=c, n=n, model=series[-1][1][0][2])
    grouped(ax, th, ["Light flow"], series, fmt="{:.0f}")
    style(ax, th, "Light flow queueing delay, round trip (ms)")
    legend(fig, th, order, y=fig._y_legend)
    fig.tight_layout(rect=[0, 0, 1, fig._top])
    summary["fig3_within"] = out
    return fig


def fig4_model(th, summary):
    exps = [("across_strict2", "strict2"), ("across_rr3", "rr3"), ("weights_g2", "rr3_w2"),
            ("within_rr3", "rr3"), ("within_rr3fifo", "rr3fifo")]
    pts = []
    for exp, key in exps:
        rows, _ = model_rows(exp)
        for r in rows:
            pts.append(dict(r, key=key, exp=exp))
    if not pts:
        return None
    shape = {"voice": "o", "gaming": "s", "nongbr": "^"}
    fig, axes = new_fig(th, 1, 3, 15, 5.2, "The simulator's queue model against every testbed measurement",
                        "Each point is one experiment, one traffic class (mean of its repetitions). On the diagonal = "
                        "model and testbed agree. Shape = class, colour = queue design.")
    out = {}
    for ax, (metric, label, scale) in zip(axes.flat, [("thr_mbps", "Throughput per UE (Mbps)", 1.0),
                                                      ("loss_frac", "Packet loss (%)", 100.0),
                                                      ("delay_ms", "Queueing delay, round trip (ms)", 1.0)]):
        xs, ys = [], []
        for p in pts:
            mx, my = p[f"measured_{metric}"] * scale, p[f"modelled_{metric}"] * scale
            if mx != mx or my != my:
                continue
            ax.scatter(mx, my, marker=shape[p["cls"]], s=62, color=th[p["key"]], edgecolor=th["surface"],
                       linewidth=1.5, zorder=3)
            xs.append(mx); ys.append(my)
        lim = max(xs + ys) * 1.08 if xs else 1
        ax.plot([0, lim], [0, lim], color=th["muted"], linewidth=1.2, linestyle=(0, (4, 3)), zorder=1)
        ax.set_xlim(0, lim); ax.set_ylim(0, lim)
        style(ax, th, f"Model: {label.lower()}")
        ax.set_xlabel(f"Testbed: {label.lower()}", color=th["ink2"], fontsize=9.5)
        ax.grid(axis="x", color=th["grid"], linewidth=0.8)
        per_cls = {}
        for c in ("voice", "gaming", "nongbr"):
            e = [(p[f"measured_{metric}"] - p[f"modelled_{metric}"]) * scale for p in pts
                 if p["cls"] == c and p[f"measured_{metric}"] == p[f"measured_{metric}"]]
            per_cls[c] = float(np.sqrt(np.mean(np.square(e)))) if e else float("nan")
        unit = {"thr_mbps": "Mbps", "loss_frac": "pts", "delay_ms": "ms"}[metric]
        ax.text(0.03, 0.97, "RMS error\n" + "\n".join(f"{n}: {per_cls[c]:.1f} {unit}" for c, n in
                                                        (("voice", "voice"), ("gaming", "gaming"), ("nongbr", "best-effort"))),
                transform=ax.transAxes, va="top", fontsize=8.5, color=th["ink2"])
        out[metric] = dict(rmse=per_cls, n_points=len(xs))
    keys = [k for k in ("strict2", "rr3", "rr3fifo", "rr3_w2") if any(p["key"] == k for p in pts)]
    handles = [Patch(facecolor=th[k], label=LABEL[k]) for k in keys]
    handles += [Line2D([], [], marker=shape[c], linestyle="none", markersize=8, markerfacecolor=th["muted"],
                       markeredgecolor=th["surface"], label=n)
                for c, n in (("voice", "voice"), ("gaming", "gaming"), ("nongbr", "best-effort"))]
    leg = fig.legend(handles=handles, loc="upper left", bbox_to_anchor=(0.005, fig._y_legend), ncol=len(handles),
                     frameon=False, fontsize=9, handlelength=1.2, columnspacing=1.2)
    for t in leg.get_texts():
        t.set_color(th["ink2"])
    fig.tight_layout(rect=[0, 0, 1, fig._top])
    summary["fig4_model"] = dict(out, points=[{k: p[k] for k in ("exp", "key", "scenario", "cls",
                                                               "measured_thr_mbps", "modelled_thr_mbps",
                                                               "measured_loss_frac", "modelled_loss_frac",
                                                               "measured_delay_ms", "modelled_delay_ms")}
                                              for p in pts])
    return fig


def fig5_socket(th, summary):
    ev = os.path.join(RESULTS, "socket_fix_evidence")
    runs = [("before", "Before the fix (208 KB UPF socket buffer)"), ("after", "After the fix (8 MB)")]
    vals = {}
    for key, _ in runs:
        p = os.path.join(ev, key, "testbed_results.json")
        if not os.path.exists(p):
            return None
        rec = json.load(open(p))["A_1.4"]["static"]
        tc = rec["per_rep_extras"][0]["tc"]; off = rec["offered"]; dur = tc["dur_s"]
        offered = sum(sum(off[c]["per_ue_list_mbps"]) for c in ("voice", "gaming", "nongbr")) * 1e6 / 8 * dur * 576 / 512 / 576
        sent, qdrop = tc["sent_bytes"] / 576, tc["dropped_pkts"]
        hidden = max(0.0, tc["upf_sndbuf_errors"] - qdrop)
        vals[key] = dict(offered=offered, sent_by_queue=sent, dropped_by_queue=qdrop, dropped_before_queue=hidden,
                         light_flow=[r for r in rec["per_rep_extras"][0]["per_ue"]["nongbr"] if r["idx"] == 0][0])
    fig, axes = new_fig(th, 1, 1, 13, 3.6, "A hidden bottleneck in front of the queue, found and removed",
                        "Testbed, same load both times (rr3, 30 Mbit, best-effort 4 + 20 Mbps). Packets offered in a "
                        "20 s window, by where they ended up.")
    ax = axes[0, 0]
    segs = [("sent_by_queue", "delivered through the queue", "delivered"),
            ("dropped_by_queue", "dropped by the queue (by design)", "qdrop"),
            ("dropped_before_queue", "⚠ dropped at the UPF socket, before any queue", "hidden")]
    for yi, (key, lbl) in enumerate(runs):
        left = 0.0
        for sk, sl, col in segs:
            w = vals[key][sk]
            ax.barh(yi, w, left=left, color=th[col], edgecolor=th["surface"], linewidth=2, height=0.55)
            if w > 12000:
                ax.text(left + w / 2, yi, f"{w/1000:.0f}k", ha="center", va="center", fontsize=9,
                        color=th["surface"] if col != "qdrop" else th["ink"])
            left += w
    ax.set_yticks(range(len(runs)))
    ax.set_yticklabels([l for _, l in runs], color=th["ink2"], fontsize=9.5)
    ax.invert_yaxis()
    style(ax, th)
    ax.grid(axis="y", visible=False); ax.grid(axis="x", color=th["grid"], linewidth=0.8)
    ax.set_xlabel("packets", color=th["muted"], fontsize=9)
    ax.xaxis.set_major_formatter(matplotlib.ticker.FuncFormatter(lambda v, _: f"{v/1000:.0f}k" if v else "0"))
    handles = [Patch(facecolor=th[c], label=l) for _, l, c in segs]
    leg = fig.legend(handles=handles, loc="upper left", bbox_to_anchor=(0.005, fig._y_legend), ncol=3, frameon=False, fontsize=9)
    for t in leg.get_texts():
        t.set_color(th["ink2"])
    fig.tight_layout(rect=[0, 0, 1, fig._top])
    summary["fig5_socket"] = vals
    return fig


def fig6_live(th, summary):
    """Per-second goodput of every gaming and best-effort flow while the weights change."""
    p = os.path.join(RESULTS, "live_weights", "live_weights.json")
    if not os.path.exists(p):
        return None
    d = json.load(open(p))
    ps, dur, tch = d["per_second"], d["dur_s"], d["t_change_s"]
    b, a = d["before_weights"], d["after_weights"]
    wtxt = lambda w: f"{w['voice']:g} : {w['gaming']:g} : {w['be']:g}"
    fig, axes = new_fig(th, 1, 1, 13, 4.9, "Re-weighting the live queue: the shares move on the next second",
                        f"Testbed, {d['link_mbps']:.0f} Mbit link, static policy, traffic never stopped. Weights "
                        f"voice : gaming : best-effort {wtxt(b)} → {wtxt(a)} at t = {tch:.0f} s ('tc class change'). "
                        f"Voice, 0.12 Mbps, unchanged; not shown.")
    ax = axes[0, 0]
    t = np.arange(1, dur + 1)
    colour = {"gaming": th["rr3"], "nongbr": th["muted"]}
    for cls in ("gaming", "nongbr"):
        for i, series in enumerate(ps[cls]):
            if series:
                ax.plot(t[:len(series)], series, color=colour[cls], linewidth=2, zorder=3,
                        linestyle="-" if i == 0 else (0, (5, 2)), alpha=1.0 if i == 0 else 0.85)
    # model levels for each phase, as short dashed ink segments
    wb, wa = d["windows"]["before"], d["windows"]["after"]
    for cls in ("gaming", "nongbr"):
        for (lo, hi), lvl in ((wb, d["model"]["before"][cls]), (wa, d["model"]["after"][cls])):
            ax.hlines(lvl, lo, hi, color=th["ink"], linewidth=1.2, linestyle=(0, (3, 3)), zorder=4)
            ax.annotate(f"model {lvl:.2f}", (hi, lvl), xytext=(4, 0), textcoords="offset points",
                        fontsize=8, color=th["ink2"], va="center", ha="left")
    ax.axvline(tch, color=th["ref"], linewidth=1.2, linestyle=(0, (4, 3)), zorder=2)
    style(ax, th, "Goodput per flow (Mbps)")
    ax.set_xlabel("time (s)", color=th["ink2"], fontsize=9.5)
    ax.set_xlim(0, dur + 6)                                     # right gutter for the model labels
    top = max(max(s_) for cls in ("gaming", "nongbr") for s_ in ps[cls] if s_)
    top = max(top, *(d["model"][ph][c] for ph in ("before", "after") for c in ("gaming", "nongbr")))
    ax.set_ylim(0, top * 1.28)                                  # headroom so the change label clears the model line
    ax.annotate(f"weights {wtxt(b)} → {wtxt(a)}", (tch, top * 1.28), xytext=(4, -3), textcoords="offset points",
                color=th["ref"], fontsize=8, va="top", ha="left")
    handles = [Line2D([], [], color=colour["gaming"], linewidth=2, label="Gaming flows (2, one per UE)"),
               Line2D([], [], color=colour["nongbr"], linewidth=2, label="Best-effort flows (2)"),
               Line2D([], [], color=th["ink"], linewidth=1.2, linestyle=(0, (3, 3)), label="Simulator queue model level"),
               Line2D([], [], color=th["ref"], linewidth=1.2, linestyle=(0, (4, 3)), label="Weight change")]
    leg = fig.legend(handles=handles, loc="upper left", bbox_to_anchor=(0.005, fig._y_legend), ncol=4,
                     frameon=False, fontsize=9, handlelength=1.6, columnspacing=1.4)
    for tx in leg.get_texts():
        tx.set_color(th["ink2"])
    fig.tight_layout(rect=[0, 0, 1, fig._top])
    summary["fig6_live"] = dict(link_mbps=d["link_mbps"], before_weights=b, after_weights=a, t_change_s=tch,
                                quanta_after=d["quanta_after"], measured=d["measured"], model=d["model"],
                                checks=d["checks"], passed=d["passed"], timestamp_utc=d.get("timestamp_utc"))
    return fig


def fig7_ceiling(th, summary):
    """Testbed characterisation: delivered goodput, CPU and socket errors vs UE count with the N3 shaper wide open."""
    p = os.path.join(RESULTS, "gnb_ceiling", "gnb_ceiling.json")
    if not os.path.exists(p):
        return None
    d = json.load(open(p))
    S = {int(k): v for k, v in d["summary"].items()}
    ns = sorted(S)
    if not ns:
        return None
    fig, axes = new_fig(th, 1, 3, 15, 4.9, "The testbed's downlink ceiling is the UPF's forwarding loop, not the radio",
                        f"Testbed, N3 shaper opened to {d['tc']}, all-best-effort UDP downlink at {d['rate_per_ue']} per UE "
                        f"(512-byte packets), {d['reps']} × {d['dur_s']} s per point. Every lost packet is dropped at the UPF's TUN device.")
    ax = axes[0, 0]
    off = [S[n]["offered_mbps"] for n in ns]
    dlv = [S[n]["delivered_mbps"] for n in ns]
    sent = [S[n]["upf_sent_mbps_payload"] for n in ns]
    ax.plot(ns, off, color=th["ink2"], linewidth=1.4, linestyle=(0, (4, 3)), marker="o", markersize=5, label="Offered by the sources")
    ax.plot(ns, sent, color=th["rr3fifo"], linewidth=2, marker="o", markersize=6, label="Sent by the UPF on N3")
    ax.plot(ns, dlv, color=th["rr3"], linewidth=2.4, marker="o", markersize=7, label="Delivered at the UEs")
    for n, v in zip(ns, dlv):
        ax.annotate(f"{v:.0f}", (n, v), xytext=(0, -14), textcoords="offset points", ha="center", fontsize=8, color=th["ink2"])
    style(ax, th, "Aggregate rate (Mbps)")
    ax.set_xlabel("number of UEs", color=th["ink2"], fontsize=9.5)
    ax.set_ylim(bottom=0)
    ax.margins(y=0.15)
    ax = axes[0, 1]
    for key, col, lbl in (("gnb", "strict2", "gNB"), ("ue", "rr3", "UE (all tunnels)"), ("upf", "rr3fifo", "UPF")):
        ys = [S[n]["cores"][key] for n in ns]
        ax.plot(ns, ys, color=th[col], linewidth=2, marker="o", markersize=6, label=lbl)
        ax.annotate(lbl, (ns[-1], ys[-1]), xytext=(6, 0), textcoords="offset points", va="center", ha="left",
                    fontsize=8.5, color=th["ink2"])
    style(ax, th, "CPU used (cores, averaged over the run)")
    ax.set_xlabel("number of UEs", color=th["ink2"], fontsize=9.5)
    ax.set_xlim(right=ns[-1] + 0.25 * (ns[-1] - ns[0]))             # right gutter for the direct labels
    ax.set_ylim(bottom=0)
    ax.margins(y=0.15)
    ax = axes[0, 2]
    x = np.arange(len(ns))
    fwd = [S[n].get("upf_packets", {}).get("forwarded_n3", 0) / 1000 for n in ns]
    tun = [S[n].get("upf_packets", {}).get("dropped_tun", 0) / 1000 for n in ns]
    sock = [(S[n]["rcvbuf_errors"]["gnb"] + S[n]["rcvbuf_errors"]["ue"] + S[n]["sndbuf_errors"]["upf"]) / 1000 for n in ns]
    ax.bar(x, fwd, 0.6, color=th["delivered"], edgecolor=th["surface"], linewidth=1.5, zorder=2)
    ax.bar(x, tun, 0.6, bottom=fwd, color=th["hidden"], edgecolor=th["surface"], linewidth=1.5, zorder=2)
    ax.bar(x, sock, 0.6, bottom=[a + b for a, b in zip(fwd, tun)], color=th["strict2"], edgecolor=th["surface"], linewidth=1.5, zorder=2)
    for xi, a_, b_ in zip(x, fwd, tun):
        ax.annotate(f"{a_:.0f}k", (xi, a_ / 2), ha="center", va="center", fontsize=8, color=th["surface"])
        if b_ > 0.06 * max(a_ + b_ for a_, b_ in zip(fwd, tun)):
            ax.annotate(f"{b_:.0f}k", (xi, a_ + b_ / 2), ha="center", va="center", fontsize=8, color=th["surface"])
    style(ax, th, "Packets in one run (thousands)")
    ax.set_xlabel("number of UEs", color=th["ink2"], fontsize=9.5)
    ax.set_xticks(x)
    ax.set_xticklabels([str(n) for n in ns], color=th["ink2"], fontsize=9.5)
    ax.set_ylim(bottom=0)
    ax.margins(y=0.15)
    handles = [Line2D([], [], color=th["ink2"], linewidth=1.4, linestyle=(0, (4, 3)), marker="o", label="Offered by the sources"),
               Line2D([], [], color=th["rr3fifo"], linewidth=2, marker="o", label="Sent by the UPF on N3"),
               Line2D([], [], color=th["rr3"], linewidth=2.4, marker="o", label="Delivered at the UEs"),
               Patch(facecolor=th["delivered"], label="Forwarded by the UPF to N3"),
               Patch(facecolor=th["hidden"], label="Dropped at the UPF's TUN device"),
               Patch(facecolor=th["strict2"], label="Socket errors (gNB, UE, UPF)")]
    leg = fig.legend(handles=handles, loc="upper left", bbox_to_anchor=(0.005, fig._y_legend), ncol=6,
                     frameon=False, fontsize=8.5, handlelength=1.6, columnspacing=1.1)
    for tx in leg.get_texts():
        tx.set_color(th["ink2"])
    fig.tight_layout(rect=[0, 0, 1, fig._top])
    summary["fig7_ceiling"] = dict(rate_per_ue=d["rate_per_ue"], tc=d["tc"], dur_s=d["dur_s"], reps=d["reps"],
                                   points={str(n): S[n] for n in ns})
    return fig


def _jain(xs):
    xs = [x for x in xs if x == x]
    return (sum(xs) ** 2 / (len(xs) * sum(x * x for x in xs))) if xs and sum(x * x for x in xs) > 0 else float("nan")


def fig8_scale(th, summary):
    """System-scale sweep S: N UEs at constant rho 1.2, per-UE rate scaled by 5/N. rr3 vs strict2, static policy."""
    exps = [(k, load(e), e) for k, e in (("rr3", "scale_rr3"), ("strict2", "scale_strict2")) if load(e)]
    if not exps:
        return None
    ns = sorted({int(sc.split("_")[1].rstrip("UE")) for _, d, _ in exps for sc in d})
    cats = [str(n) for n in ns]
    fig, axes = new_fig(th, 1, 3, 15, 4.9, "Growing the UE population at constant load: the queue is session-count invariant",
                        "Testbed, rho 1.2, capacity 53.4 Mbit, static policy. 1 : 2 : 2 mix scaled to N UEs, per-UE rate scaled by 5/N "
                        "(gaming 12 / 6 / 3 / 2 Mbps). What grows is sessions and sub-queues, not packets per second.")
    out = {}
    series = {m: [] for m in ("frac", "loss", "jain")}
    for key, d, exp in exps:
        rows, _ = model_rows(exp)
        vals = {m: [] for m in series}
        for n in ns:
            sc = f"S_{n}UE"
            rec = d.get(sc, {}).get("static")
            if not rec:
                for m in vals:
                    vals[m].append((float("nan"), float("nan"), float("nan")))
                continue
            offered = rec["offered"]["gaming"]["per_ue_mbps"]
            thr, thr_ci, _ = class_stats(rec, "gaming", "thr_mbps")
            loss, loss_ci, _ = class_stats(rec, "gaming", "loss_frac")
            mthr = model_of(rows, sc, "gaming", "thr_mbps")
            mloss = model_of(rows, sc, "gaming", "loss_frac")
            jains = [_jain([u["thr_mbps"] for u in ex["per_ue"]["nongbr"]]) for ex in rec.get("per_rep_extras") or []]
            jg = [_jain([u["thr_mbps"] for u in ex["per_ue"]["gaming"]]) for ex in rec.get("per_rep_extras") or []]
            jm, jci, _ = ci(jains)
            vals["frac"].append((100 * thr / offered, 100 * thr_ci / offered, 100 * mthr / offered))
            vals["loss"].append((loss, loss_ci, mloss))
            vals["jain"].append((jm, jci, float("nan")))
            out.setdefault(key, {})[str(n)] = dict(offered_per_ue=offered, gaming_thr=thr, gaming_thr_ci=thr_ci, gaming_thr_model=mthr,
                                                  delivered_pct=100 * thr / offered, gaming_loss=loss, gaming_loss_ci=loss_ci,
                                                  gaming_loss_model=mloss, jain_be=jm, jain_be_ci=jci, jain_gaming=ci(jg)[0],
                                                  nongbr_thr=class_stats(rec, "nongbr", "thr_mbps")[0],
                                                  gaming_delay_rtt=class_stats(rec, "gaming", "delay_ms")[0],
                                                  hidden_drops=max((ex["tc"].get("hidden_socket_drops_pkts", 0) for ex in rec.get("per_rep_extras") or []), default=0))
        for m in series:
            series[m].append((key, vals[m]))
    for ax, (m, ylabel, fmt) in zip(axes.flat, (("frac", "Gaming delivered, % of what each UE sends", "{:.0f}"),
                                                 ("loss", "Gaming packet loss (%)", "{:.0f}"),
                                                 ("jain", "Fairness across best-effort UEs (Jain's index)", "{:.2f}"))):
        grouped(ax, th, cats, series[m], fmt=fmt)
        style(ax, th, ylabel)
        ax.set_xlabel("number of UEs", color=th["ink2"], fontsize=9.5)
        if m == "jain":
            ax.set_ylim(0, 1.15)
        if m == "frac":
            ax.set_ylim(0, 125)
    legend(fig, th, [k for k, _, _ in exps])
    fig.tight_layout(rect=[0, 0, 1, fig._top])
    summary["fig8_scale"] = out
    return fig


def run_tests():
    res = {}
    for t in ("test_rr_queue.py", "test_queue_model.py", "test_sla_margin.py"):
        p = subprocess.run([sys.executable, os.path.join(HERE, t)], capture_output=True, text=True, cwd=ROOT)
        lines = [l for l in p.stdout.splitlines() if l.startswith(("PASS", "FAIL", "ok ", "ok\t", "FAILED"))
                 or l.startswith("ok")]
        res[t] = dict(exit_code=p.returncode, lines=lines,
                      passed=sum(1 for l in lines if l.startswith(("PASS", "ok"))),
                      failed=sum(1 for l in lines if l.startswith("FAIL")))
    return res


def main():
    os.makedirs(OUT, exist_ok=True)
    summary = {}
    makers = [("fig1_across", fig1_across), ("fig2_weights", fig2_weights), ("fig3_within", fig3_within),
              ("fig4_model", fig4_model), ("fig5_socket", fig5_socket), ("fig6_live", fig6_live),
              ("fig7_ceiling", fig7_ceiling), ("fig8_scale", fig8_scale)]
    for mode, th in THEMES.items():
        plt.rcParams.update({"font.family": "DejaVu Sans", "figure.dpi": 150})
        for name, fn in makers:
            fig = fn(th, summary)
            if fig is None:
                if mode == "light":
                    print(f"skip {name}: experiment data not there yet")
                continue
            path = os.path.join(OUT, f"{name}_{mode}.png")
            fig.savefig(path, facecolor=th["surface"], dpi=150)
            plt.close(fig)
            if mode == "light":
                print("wrote", os.path.relpath(path, ROOT))
    summary["tests"] = run_tests()
    with open(os.path.join(OUT, "rr3_summary.json"), "w") as f:
        json.dump(summary, f, indent=1, default=float)
    print("wrote", os.path.relpath(os.path.join(OUT, "rr3_summary.json"), ROOT))
    for t, r in summary["tests"].items():
        print(f"  {t}: {r['passed']} passed, {r['failed']} failed (exit {r['exit_code']})")


if __name__ == "__main__":
    main()
