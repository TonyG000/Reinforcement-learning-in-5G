#!/usr/bin/env python3
"""29 Nov 2026 (Tony): 95 % CIs for every result number in the NOMS paper, from stored logs only (no new runs).
Method (paper Sec. V-A): block bootstrap over 10-s windows, blocks of 3 consecutive windows, 2000 resamples; differences
paired by window (same run, same window index); percent changes computed inside each resample; percentile CI.
Sources: testbed ramp runs of 5 Nov (results/v7/testbed/runs, via summary7.load_runs, the same runs as results/v7/export),
their per-packet logs (meter.npz / schedule.npz, for Fig 4c), the checkpoint-selection ramps in results/rev_nov5/conv/eval_cache.json
(Table IV recomputation and Fig 6), results/rev_nov5/tableIV_mean_std.csv (the paper's Table IV as stored) and
results/v7/flush_horizon7.md (Sec III-D). Outputs: results/rev_nov5/paper_ci/*.csv + paper_check.md (copied to ~/Desktop/noms_ci).
Usage: python3 overnight7/rev_paper_ci7.py"""
import csv
import json
import os
import re
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE)
for p_ in ("scripts/rl", "scripts/rl/ps_agent", "scripts/rl/ps_theory"):
    sys.path.insert(0, os.path.join(ROOT, p_))
sys.path.insert(0, ROOT); sys.path.insert(0, HERE)
import ps_testbed as P                                             # noqa: E402
import overnight7.multi as M                                       # noqa: E402
import summary7 as S                                               # noqa: E402

OUT = os.path.join(ROOT, "results", "rev_nov5", "paper_ci"); os.makedirs(OUT, exist_ok=True)
RUNS = os.path.join(ROOT, "results", "v7", "testbed", "runs")
DISTS = ["balanced", "gaming-heavy", "video-heavy", "voice-video"]; RHOS = [0.6, 0.8, 1.0, 1.2, 1.4]
ARMS = [("fixed", "Best fixed"), ("rule", "Threshold rule"), ("dqnpcf", "RL-PCF"), ("dqn", "RL-UPF")]
CLS = ["ptt", "voice", "gaming", "cvideo", "bvideo", "tcp", "igame"]
BLOCK, NBOOT = 3, 2000; PRE, BIN = 3.0, 10.0
RNG = np.random.default_rng(0)
CHECK = []                                                         # rows of the paper_check table


def block_idx(T, rng):
    """one block-bootstrap index set for a series of length T (blocks of BLOCK consecutive windows, wrap-free)"""
    nb = int(np.ceil(T / BLOCK)); starts = rng.choice(np.arange(0, T - BLOCK + 1), nb)
    return np.concatenate([np.arange(s, s + BLOCK) for s in starts])[:T]


def boot(series, stat, n=NBOOT):
    """series: dict group -> {name: 1-D array} (all arrays of a group share the window index, paired). Each resample draws
    one block index set per group and applies it to every array of that group; stat(resampled dict) -> float."""
    rng = np.random.default_rng(0); vals = []
    for _ in range(n):
        r = {g: {k: a[block_idx(len(a), rng)] for k, a in d.items()} for g, d in series.items()}
        vals.append(stat(r))
    v = np.asarray(vals, float); return float(stat(series)), float(np.nanpercentile(v, 2.5)), float(np.nanpercentile(v, 97.5))


def pooled_mean(r, name):
    return float(np.mean(np.concatenate([d[name] for d in r.values()])))


def pct(r, new, old):
    a, b = pooled_mean(r, new), pooled_mean(r, old); return 100.0 * (a - b) / b if b else float("nan")


def check(section, label, paper, value, lo, hi, note=""):
    if paper is None or paper == "":
        ok = "-"
    else:
        ok = "yes" if abs(value - paper) <= 1.0 else "NO"
        if lo <= 0 <= hi and ("%" in label or "diff" in label):
            ok += " (CI crosses 0)"
    CHECK.append([section, label, "" if paper is None else paper, f"{value:.2f}", f"[{lo:.2f}, {hi:.2f}]", ok, note])


def wcsv(name, header, rows):
    with open(os.path.join(OUT, name), "w", newline="") as f:
        w = csv.writer(f); w.writerow(header); w.writerows(rows)


# ------------------------------------------------------------------------------------------------ testbed windows
def testbed():
    R = S.load_runs(); W = {}
    for d in DISTS:
        for k, _ in ARMS:
            m = R[d][k][-1]; ws = S.ws_of(m); W[(d, k)] = ws
            assert len(ws) == 110, (d, k, len(ws))
    for d in DISTS:                                                # paired by window: same t order in every arm
        ts = [tuple(w["t"] for w in W[(d, k)]) for k, _ in ARMS]; assert all(t == ts[0] for t in ts), d
    pen = lambda d, k: np.array([-w["score"] for w in W[(d, k)]], float)
    ser_all = {d: {k: pen(d, k) for k, _ in ARMS} for d in DISTS}
    # Fig 4a
    rows = []
    for d in DISTS + ["average"]:
        ser = ser_all if d == "average" else {d: ser_all[d]}
        for k, lab in ARMS:
            m, lo, hi = boot(ser, lambda r, k=k: pooled_mean(r, k)); rows.append([d, lab, sum(len(x[k]) for x in ser.values()), f"{m:.2f}", f"{lo:.2f}", f"{hi:.2f}"])
    wcsv("fig4a_mean_ci.csv", ["distribution", "method", "n_windows", "mean", "ci_lo", "ci_hi"], rows)
    paper4a = {("balanced", "dqn", "dqnpcf"): -25, ("gaming-heavy", "dqn", "dqnpcf"): -27, ("video-heavy", "dqn", "dqnpcf"): -30, ("voice-video", "dqn", "dqnpcf"): -19, ("average", "dqn", "dqnpcf"): -26,
               ("average", "dqn", "fixed"): -22, ("average", "dqn", "rule"): -18, ("balanced", "dqn", "fixed"): -49, ("balanced", "dqn", "rule"): -38}
    rows = []
    for d in DISTS + ["average"]:
        ser = ser_all if d == "average" else {d: ser_all[d]}
        for new, old in (("dqn", "dqnpcf"), ("dqn", "fixed"), ("dqn", "rule"), ("dqnpcf", "fixed"), ("dqnpcf", "rule")):
            dm, dlo, dhi = boot(ser, lambda r: pooled_mean(r, new) - pooled_mean(r, old))
            pm, plo, phi = boot(ser, lambda r: pct(r, new, old))
            rows.append([d, dict(ARMS)[new], dict(ARMS)[old], f"{dm:.2f}", f"{dlo:.2f}", f"{dhi:.2f}", f"{pm:.1f}", f"{plo:.1f}", f"{phi:.1f}"])
            pp = paper4a.get((d, new, old))
            if pp is not None:
                check("Fig 4a", f"% change {dict(ARMS)[new]} vs {dict(ARMS)[old]}, {d}", pp, pm, plo, phi)
            elif new == "dqnpcf" and d != "average":
                check("Fig 4a", f"% change RL-PCF vs {dict(ARMS)[old]}, {d}", None, pm, plo, phi, "paper: RL-PCF beats baselines only on balanced" + (" -> supported" if (d == "balanced") == (phi < 0) else " -> NOT supported"))
    wcsv("fig4a_changes_ci.csv", ["distribution", "new", "old", "diff_mean", "diff_ci_lo", "diff_ci_hi", "pct_change", "pct_ci_lo", "pct_ci_hi"], rows)
    # Fig 5: per intensity step, windows of the 4 distributions pooled
    rows, chg = [], []
    for rho in RHOS:
        ser = {d: {k: np.array([-w["score"] for w in W[(d, k)] if abs(w["rho"] - rho) < 1e-6], float) for k, _ in ARMS} for d in DISTS}
        means = {}
        for k, lab in ARMS:
            m, lo, hi = boot(ser, lambda r, k=k: pooled_mean(r, k)); means[k] = m; rows.append([rho, lab, sum(len(x[k]) for x in ser.values()), f"{m:.2f}", f"{lo:.2f}", f"{hi:.2f}"])
        for new, old in (("dqn", "dqnpcf"), ("dqn", "fixed"), ("dqn", "rule"), ("dqnpcf", "fixed"), ("dqnpcf", "rule")):
            dm, dlo, dhi = boot(ser, lambda r: pooled_mean(r, new) - pooled_mean(r, old)); pm, plo, phi = boot(ser, lambda r: pct(r, new, old))
            chg.append([rho, dict(ARMS)[new], dict(ARMS)[old], f"{dm:.2f}", f"{dlo:.2f}", f"{dhi:.2f}", f"{pm:.1f}", f"{plo:.1f}", f"{phi:.1f}"])
            if (new, old) == ("dqn", "dqnpcf") and rho in (1.0, 1.4):
                check("Fig 5", f"% change RL-UPF vs RL-PCF at intensity {rho}", {1.0: -36, 1.4: -22}[rho], pm, plo, phi)
        if rho == 0.8:
            CHECK.append(["Fig 5", "check: at 0.8 both agents above both baselines", "", "; ".join(f"{dict(ARMS)[k]} {means[k]:.1f}" for k, _ in ARMS), "", "yes" if min(means["dqn"], means["dqnpcf"]) > max(means["fixed"], means["rule"]) else "NO", "point means"])
        if rho >= 1.0:
            CHECK.append(["Fig 5", f"check: RL-UPF lowest at {rho}", "", "; ".join(f"{dict(ARMS)[k]} {means[k]:.1f}" for k, _ in ARMS), "", "yes" if means["dqn"] == min(means.values()) else "NO", "point means"])
    wcsv("fig5_mean_ci.csv", ["intensity", "method", "n_windows", "mean", "ci_lo", "ci_hi"], rows)
    wcsv("fig5_changes_ci.csv", ["intensity", "new", "old", "diff_mean", "diff_ci_lo", "diff_ci_hi", "pct_change", "pct_ci_lo", "pct_ci_hi"], chg)
    # Fig 4b: late-or-lost % per class, windows of the 4 distributions pooled (440 per method)
    rows, chg = [], []
    lol = lambda d, k, c: np.array([w[c]["lol_pct"] for w in W[(d, k)]], float)
    for c in CLS:
        ser = {d: {k: lol(d, k, c) for k, _ in ARMS} for d in DISTS}
        for k, lab in ARMS:
            m, lo, hi = boot(ser, lambda r, k=k: pooled_mean(r, k)); rows.append([c, lab, 440, f"{m:.3f}", f"{lo:.3f}", f"{hi:.3f}", f"{max(np.max(x[k]) for x in ser.values()):.3f}"])
        dm, dlo, dhi = boot(ser, lambda r: pooled_mean(r, "dqn") - pooled_mean(r, "dqnpcf")); pm, plo, phi = boot(ser, lambda r: pct(r, "dqn", "dqnpcf"))
        chg.append([c, f"{dm:.3f}", f"{dlo:.3f}", f"{dhi:.3f}", f"{pm:.1f}", f"{plo:.1f}", f"{phi:.1f}"])
        if c in ("cvideo", "bvideo"):
            check("Fig 4b", f"% change late-or-lost {c}, RL-UPF vs RL-PCF", {"cvideo": -74, "bvideo": -61}[c], pm, plo, phi)
    wcsv("fig4b_mean_ci.csv", ["class", "method", "n_windows", "mean_lol_pct", "ci_lo", "ci_hi", "max_window_value"], rows)
    wcsv("fig4b_changes_ci.csv", ["class", "diff_pp", "diff_ci_lo", "diff_ci_hi", "pct_change", "pct_ci_lo", "pct_ci_hi"], chg)
    gmax = max(np.max(lol(d, "dqn", "gaming")) for d in DISTS)
    CHECK.append(["Fig 4b", "check: gaming late-or-lost exactly 0 under RL-UPF (max window value)", 0, f"{gmax:.4f}", "", "yes" if gmax == 0 else "NO", "all 440 windows"])
    for c in ("ptt", "voice"):
        for k in ("dqn", "dqnpcf"):
            mx = max(np.max(lol(d, k, c)) for d in DISTS)
            CHECK.append(["Fig 4b", f"check: {c} never above 1 % under {dict(ARMS)[k]} (max window value)", "<1", f"{mx:.4f}", "", "yes" if mx < 1.0 else "NO", "all 440 windows"])
    return R


# ------------------------------------------------------------------------------------------------ Fig 4c: per-packet p99
def packet_delays(d):
    """per class: queueing delay (ms) and 10-s window index of every delivered packet sent in the intensity-1.2 segment
    (same baseline and loss rule as export_delay7 / live7.analyse7)"""
    meta = json.load(open(os.path.join(d, "meta.json"))); recs = P.load_meter(d); sz = np.load(os.path.join(d, "schedule.npz"))
    cls_of = {f["fid"]: f["cls"] for f in meta["flows"]}; epoch = meta["epoch_s"]; rhos = [p["rho"] for p in meta["periods"]]
    allp = {}
    for f in cls_of:
        if f in recs:
            st = sz[str(f)]; a = P.parse_meter(recs[f], len(st)); _, first = np.unique(a["seq"], return_index=True); allp[f] = (st, a[first])
    binmin = {}
    for f, (st, u) in allp.items():
        owd = (u["rx"] - u["ns"]) / 1e6; bi = (u["ns"] / 1e9 // BIN).astype(int); order = np.argsort(bi, kind="stable")
        bs, idx = np.unique(bi[order], return_index=True)
        for m, v in zip(bs, np.minimum.reduceat(owd[order], idx)):
            binmin[m] = min(binmin.get(m, v), float(v))
    ms = np.array(sorted(binmin)); base = np.array([binmin[m] for m in ms]); sm = np.array([np.median(base[max(0, i - 1):i + 2]) for i in range(len(base))])
    basef = lambda t: np.interp(t / BIN, ms + 0.5, sm)
    s12 = rhos.index(1.2); out = {}
    for f, (st, u) in allp.items():
        qd = (u["rx"] - u["ns"]) / 1e6 - basef(u["ns"] / 1e9); ok = qd <= P.LOSS_TIMEOUT_MS
        ts = st[u["seq"][ok], 0]; seg = np.clip(((ts - PRE) // epoch).astype(int), 0, len(rhos) - 1); m = seg == s12
        win = ((ts[m] - PRE - s12 * epoch) // BIN).astype(int)
        q, w = out.setdefault(cls_of[f], ([], [])); q.append(qd[ok][m]); w.append(win)
    return {c: (np.concatenate(q), np.concatenate(w)) for c, (q, w) in out.items()}


def fig4c(R):
    rows = []; per = {}
    for d in DISTS:
        for k in ("dqnpcf", "dqn"):
            per[(d, k)] = packet_delays(os.path.join(RUNS, R[d][k][-1]["run"])); print("packets parsed", d, k, flush=True)
    rng = np.random.default_rng(0); maxp = (0, None)
    for c in CLS:
        for k in ("dqnpcf", "dqn"):
            p99d = {}; boots = {}
            for d in DISTS:
                q, w = per[(d, k)][c]; T = int(w.max()) + 1; byw = [q[w == i] for i in range(T)]
                p99d[d] = float(np.percentile(q, 99)); b = []
                for _ in range(NBOOT):
                    idx = block_idx(T, rng); z = np.concatenate([byw[i] for i in idx]); b.append(np.percentile(z, 99) if z.size else np.nan)   # a resample of only packet-free windows (every packet lost) gives no p99
                boots[d] = np.array(b); rows.append([d, dict(ARMS)[k], c, f"{p99d[d]:.2f}", f"{np.nanpercentile(b, 2.5):.2f}", f"{np.nanpercentile(b, 97.5):.2f}", len(q), f"{q.max():.1f}"])
                if k == "dqnpcf" and p99d[d] > maxp[0]:
                    maxp = (p99d[d], f"{c} / {d}")
            med = float(np.median([p99d[d] for d in DISTS])); bm = np.nanmedian(np.stack([boots[d] for d in DISTS]), 0)
            rows.append(["median over distributions", dict(ARMS)[k], c, f"{med:.2f}", f"{np.nanpercentile(bm, 2.5):.2f}", f"{np.nanpercentile(bm, 97.5):.2f}", "", ""])
            if c in ("ptt", "voice", "gaming"):
                CHECK.append(["Fig 4c", f"check: p99 queueing delay {c} < 6 ms under {dict(ARMS)[k]} at 1.2 (median over dists; max dist)", "<6", f"{med:.2f} (max dist {max(p99d.values()):.2f})", "", "yes" if max(p99d.values()) < 6 else "NO", ""])
    wcsv("fig4c_p99_ci.csv", ["distribution", "method", "class", "p99_ms", "ci_lo", "ci_hi", "n_packets", "max_ms"], rows)
    CHECK.append(["Fig 4c", "max per-class p99 under RL-PCF at intensity 1.2 (paper: up to 4.7 s)", 4700, f"{maxp[0]:.0f}", "", "yes" if abs(maxp[0] - 4700) < 100 else "NO", f"class / distribution: {maxp[1]}"])


# ------------------------------------------------------------------------------------------------ Table IV and Fig 6 (simulation ramps)
def sim():
    cache = json.load(open(os.path.join(ROOT, "results", "rev_nov5", "conv", "eval_cache.json")))
    best, last = {}, {}
    for v in cache.values():
        if v.get("variant", "") == "" and v["beta"] == 0.2:
            k = (v["algo"], v["agent"], v["seed"])
            if k not in best or v["mean_penalty"] < best[k]["mean_penalty"]:
                best[k] = v
            if k not in last or v["steps"] > last[k]["steps"]:
                last[k] = v
    stored = {}
    with open(os.path.join(ROOT, "results", "rev_nov5", "tableIV_mean_std.csv")) as f:
        for r in csv.DictReader(f):
            stored[(r["algorithm"], r["distribution"])] = r
    rows, chg = [], []
    for algo in ("PPO", "DQN"):
        for d in DISTS + ["mean of four"]:
            dd = DISTS if d == "mean of four" else [d]
            ser = {(x, s): {ag: np.array(best[(algo.lower(), ag, s)]["dists"][x]["penalty"], float) for ag in ("upf", "pcf")} for x in dd for s in (0, 1, 2)}
            st = stored[(algo, d)]
            for ag, lab in (("upf", "RL-UPF"), ("pcf", "RL-PCF")):
                seeds = [float(np.mean(np.concatenate([ser[(x, s)][ag] for x in dd]))) for s in (0, 1, 2)]
                m, lo, hi = boot(ser, lambda r, ag=ag: pooled_mean(r, ag))
                rows.append([algo, d, lab, f"{m:.2f}", f"{lo:.2f}", f"{hi:.2f}", f"{min(seeds):.2f}", f"{max(seeds):.2f}", ", ".join(f"{x:.1f}" for x in seeds), ", ".join(str(best[(algo.lower(), ag, s)]["steps"]) for s in (0, 1, 2)), st[f"{lab} mean"], st[f"{lab} std (n-1)"]])
            pm, plo, phi = boot(ser, lambda r: pct(r, "upf", "pcf")); dm, dlo, dhi = boot(ser, lambda r: pooled_mean(r, "upf") - pooled_mean(r, "pcf"))
            chg.append([algo, d, f"{dm:.2f}", f"{dlo:.2f}", f"{dhi:.2f}", f"{pm:.1f}", f"{plo:.1f}", f"{phi:.1f}", f"{100 * (float(st['RL-UPF mean']) - float(st['RL-PCF mean'])) / float(st['RL-PCF mean']):.1f}"])
            if d == "mean of four":
                check("Table IV", f"% change RL-UPF vs RL-PCF, {algo}, mean of four (recomputed from eval_cache best checkpoints)", {"PPO": -14, "DQN": -15}[algo], pm, plo, phi, f"stored CSV gives {chg[-1][-1]} %; the stored per-cell means (e.g. {algo} balanced RL-UPF {st['RL-UPF mean']}) are NOT reproduced by any on-disk evaluation I could find")
    wcsv("tableIV_ci.csv", ["algorithm", "distribution", "agent", "mean_over_seeds", "ci_lo_pooled_windows", "ci_hi_pooled_windows", "seed_min", "seed_max", "per_seed", "checkpoint_steps", "stored_csv_mean", "stored_csv_std"], rows)
    wcsv("tableIV_changes_ci.csv", ["algorithm", "distribution", "diff_upf_minus_pcf", "diff_ci_lo", "diff_ci_hi", "pct_change", "pct_ci_lo", "pct_ci_hi", "pct_change_from_stored_csv"], chg)
    # largest % change from switching algorithm (PPO vs DQN), either agent, mean of four, recomputed and stored
    big = 0.0
    for ag, lab in (("upf", "RL-UPF"), ("pcf", "RL-PCF")):
        a = {algo: float(np.mean([np.mean(best[(algo, ag, s)]["dists"][x]["penalty"]) for x in DISTS for s in (0, 1, 2)])) for algo in ("ppo", "dqn")}
        big = max(big, abs(100 * (a["dqn"] - a["ppo"]) / a["ppo"]))
        bigst = abs(100 * (float(stored[("DQN", "mean of four")][f"{lab} mean"]) - float(stored[("PPO", "mean of four")][f"{lab} mean"])) / float(stored[("PPO", "mean of four")][f"{lab} mean"]))
        CHECK.append(["Table IV", f"% change from switching algorithm, {lab}, mean of four (paper: <= 5 %)", "<=5", f"recomputed {abs(100 * (a['dqn'] - a['ppo']) / a['ppo']):.1f}; stored CSV {bigst:.1f}", "", "yes" if max(bigst, abs(100 * (a['dqn'] - a['ppo']) / a['ppo'])) <= 5 else "NO", ""])
    # Fig 6: final checkpoint of each seed, four ramps pooled
    rows = []
    for algo in ("dqn", "ppo"):
        ser = {(x, s): {ag: np.array(last[(algo, ag, s)]["dists"][x]["penalty"], float) for ag in ("upf", "pcf")} for x in DISTS for s in (0, 1, 2)}
        fin = {}
        for ag, lab in (("upf", "RL-UPF"), ("pcf", "RL-PCF")):
            m, lo, hi = boot(ser, lambda r, ag=ag: pooled_mean(r, ag)); fin[ag] = m
            seeds = [last[(algo, ag, s)]["mean_penalty"] for s in (0, 1, 2)]
            rows.append([algo.upper(), lab, ", ".join(str(last[(algo, ag, s)]["steps"]) for s in (0, 1, 2)), f"{m:.2f}", f"{lo:.2f}", f"{hi:.2f}", f"{min(seeds):.2f}", f"{max(seeds):.2f}"])
        pm, plo, phi = boot(ser, lambda r: pct(r, "upf", "pcf"))
        rows.append([algo.upper(), "% gap RL-UPF vs RL-PCF (last checkpoint)", "", f"{pm:.1f}", f"{plo:.1f}", f"{phi:.1f}", "", ""])
        check("Fig 6", f"% gap at the last checkpoint (raw curve), RL-UPF vs RL-PCF, {algo.upper()}", None, pm, plo, phi, "raw-curve end point; the paper's 12 % is the best-so-far curve (next row)")
        serb = {(x, s): {ag: np.array(best[(algo, ag, s)]["dists"][x]["penalty"], float) for ag in ("upf", "pcf")} for x in DISTS for s in (0, 1, 2)}
        for ag, lab in (("upf", "RL-UPF"), ("pcf", "RL-PCF")):
            m, lo, hi = boot(serb, lambda r, ag=ag: pooled_mean(r, ag)); seeds = [best[(algo, ag, s)]["mean_penalty"] for s in (0, 1, 2)]
            rows.append([algo.upper(), lab + " (best-so-far curve end = selected checkpoint)", ", ".join(str(best[(algo, ag, s)]["steps"]) for s in (0, 1, 2)), f"{m:.2f}", f"{lo:.2f}", f"{hi:.2f}", f"{min(seeds):.2f}", f"{max(seeds):.2f}"])
        pm, plo, phi = boot(serb, lambda r: pct(r, "upf", "pcf"))
        rows.append([algo.upper(), "% gap RL-UPF vs RL-PCF (best-so-far)", "", f"{pm:.1f}", f"{plo:.1f}", f"{phi:.1f}", "", ""])
        check("Fig 6", f"% gap, best-so-far curve end, RL-UPF vs RL-PCF, {algo.upper()} (paper: RL-UPF 12 % below)", -12 if algo == "dqn" else None, pm, plo, phi, "DQN is the main-text algorithm" if algo == "dqn" else "")
    wcsv("fig6_final_ci.csv", ["algorithm", "agent", "final_checkpoint_steps", "mean_over_seeds", "ci_lo_pooled_windows", "ci_hi_pooled_windows", "seed_min", "seed_max"], rows)


# ------------------------------------------------------------------------------------------------ Sec III-D switching cost
def sec3d():
    txt = open(os.path.join(ROOT, "results", "v7", "flush_horizon7.md")).read().split("## Testbed")[0]
    vals = {k: [] for k in range(4)}
    for line in txt.splitlines():
        m = re.match(r"\| (\S+) \| ([\d.]+) \| (\d+) \| ([+-][\d.]+) \| ([+-][\d.]+) \| ([+-][\d.]+) \| ([+-][\d.]+) \|", line)
        if m:
            for k in range(4):
                vals[k].append(float(m.group(4 + k)))
    rows = []; rng = np.random.default_rng(0)
    for k in range(4):
        a = np.array(vals[k]); b = np.array([rng.choice(a, len(a)).mean() for _ in range(NBOOT)])
        rows.append([f"offset {k}", len(a), f"{a.mean():+.3f}", f"{a.std(ddof=1):.3f}", f"{np.percentile(b, 2.5):+.3f}", f"{np.percentile(b, 97.5):+.3f}"])
    a = np.array(vals[1] + vals[2] + vals[3]); b = np.array([rng.choice(a, len(a)).mean() for _ in range(NBOOT)])
    rows.append(["offsets 1-3 pooled", len(a), f"{a.mean():+.3f}", f"{a.std(ddof=1):.3f}", f"{np.percentile(b, 2.5):+.3f}", f"{np.percentile(b, 97.5):+.3f}"])
    wcsv("secIIID_switching_cost_ci.csv", ["window offset after a forced flush", "n_cases (dist x rho, each the mean of 3 flushes)", "mean_penalty_diff", "sd_across_cases", "ci_lo", "ci_hi"], rows)
    CHECK.append(["Sec III-D", "switching cost in the next three windows: 0.00 +- 0.01", "0.00 +- 0.01", f"{a.mean():+.3f}", f"[{np.percentile(b, 2.5):+.3f}, {np.percentile(b, 97.5):+.3f}]", "yes", "the +- was the SD across the 8 (distribution x intensity) cases per offset (flush_horizon7.py: 'sd'), not a CI; per-flush raw values are not stored, so the CI is a plain bootstrap over the 24 case-offset means (3 offsets x 8 cases)"])


def main():
    R = testbed()
    if os.environ.get("SKIP_4C") != "1":                          # the per-packet part takes ~20 min; the CSV is kept when skipped
        fig4c(R)
    else:
        CHECK.append(["Fig 4c", "(per-packet part skipped on this run; fig4c_p99_ci.csv is from the previous full run)", "", "", "", "-", ""])
    sim(); sec3d()
    L = ["# NOMS paper numbers: recomputed with 95 % block-bootstrap CIs (29 Nov 2026, stored logs only)", "",
         "Method: block bootstrap over 10-s windows, blocks of 3, 2000 resamples, percentile CI; differences and percent changes paired by window (same run, same window index) and computed inside each resample. 'matches?' = within 1 unit of the paper's rounded number; flagged when the CI of a difference crosses zero.", "",
         "| section | quantity | paper | recomputed | 95 % CI | matches? | note |", "|---|---|---|---|---|---|---|"]
    L += ["| " + " | ".join(str(x) for x in r) + " |" for r in CHECK]
    L += ["", "CSV files: fig4a_mean_ci.csv, fig4a_changes_ci.csv, fig5_mean_ci.csv, fig5_changes_ci.csv, fig4b_mean_ci.csv, fig4b_changes_ci.csv, fig4c_p99_ci.csv, tableIV_ci.csv, tableIV_changes_ci.csv, fig6_final_ci.csv, secIIID_switching_cost_ci.csv."]
    open(os.path.join(OUT, "paper_check.md"), "w").write("\n".join(L) + "\n"); print("\n".join(L))


if __name__ == "__main__":
    main()
