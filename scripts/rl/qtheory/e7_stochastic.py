#!/usr/bin/env python3
"""E7 - stochastic cross-check (B1-B3) under strict priority, 1 queue per class, arrival order, drop when full,
no token bucket.

B1 Cobham (M/G/1 non-preemptive priority, Poisson arrivals): W_k = W0 / ((1 - sum_{i<k} s_i)(1 - sum_{i<=k} s_i)),
   W0 = sum_i lam_i E[S_i^2] / 2. Best effort is always waiting at these loads, so its share of the server is taken as
   s_b = 1 - s_v - s_g (link always busy) and its term in W0 as s_b E[S_b^2] / (2 E[S_b]).
B3 corrections (both computed; the batch one is the primary):
   batch arrivals (M^X/G/1 priority, frames = batches arriving as a Poisson stream):
     W_g = W0 / ((1 - s_v)(1 - s_v - s_g)) + B_g E[S_g] / (1 - s_v - s_g),  B = E[X(X-1)] / (2 E[X])
     (B = mean number of packets of the same frame ahead of a tagged packet; voice packets come one at a time, B_v = 0)
   Kingman-style scaling: W_k^K = W_k^Cobham x (ca_k^2 + cs_k^2) / (1 + cs_k^2), with the measured squared
     coefficients of variation of the class's packet inter-arrival times (ca^2) and service times (cs^2).
B2 M/M/1/K for gaming loads 0.90 ... 1.10: mu = (C - lam_v) / (8 E[L_g]) packets/s, rho = lam_g / mu,
   K = packets that fit in one 50 ms budget at mu; also K = 88 (the simulator's gaming buffer) for reference.
The link is ONE server; "4 queues per class" are queues, not servers, so M/M/c is not used.

usage: nice -n 19 python3 e7_stochastic.py [--reps 1 2 ...]
"""
import argparse
import csv
import json
import os
import sys

import numpy as np

import common as Q

S, P = Q.S, Q.P
DLOADS = (0.70, 0.80, 0.88, 0.90)
LLOADS = (0.90, 0.95, 1.00, 1.05, 1.10)
CFG = Q.SP_1PC
D = 0.050
BUF = S.buffers(20e6)["gaming"]


def scn_of(g):
    k = f"g{g:.2f}"
    if k not in S.SCN:
        Q.register(k, [g * 20e6 / 8] * 8)
    elif k not in S.MAXFRAME:
        S.MAXFRAME[k] = S.max_frame_pkts(k, range(1, 11))
    return k


def scv(x):
    x = np.asarray(x, float)
    return float(x.var() / x.mean() ** 2) if len(x) > 1 and x.mean() > 0 else float("nan")


def stats_job(a):
    scn, rep = a
    sc = S.schedule(scn, rep)
    out = dict(scn=scn, rep=rep)
    for c in S.CLS:
        t, b = Q.class_arrivals(sc, scn, c, Q.T_LO, Q.T_HI)
        s = b / Q.C
        out[f"{c}_lam_pps"] = len(t) / Q.MEAS
        out[f"{c}_ES"] = float(s.mean())
        out[f"{c}_ES2"] = float((s ** 2).mean())
        out[f"{c}_cs2"] = scv(s)
        out[f"{c}_ca2"] = scv(np.diff(t))
        out[f"{c}_mean_bytes"] = float(b.mean() / 8)
        out[f"{c}_rate_mbps"] = float(b.sum() / Q.MEAS / 1e6)
    X, ft = [], []
    for f, s_ in zip(S.flows_of(scn), sc):
        if f["cls"] != "gaming":
            continue
        fr = [x for x in Q.frames_of(s_["pkts"], Q.T_LO) if x[0] < Q.T_HI]
        X += [len(x[1]) for x in fr]
        ft += [x[0] for x in fr]
    X = np.asarray(X, float)
    out["gaming_EX"] = float(X.mean())
    out["gaming_B"] = float((X * (X - 1)).mean() / (2 * X.mean()))
    out["gaming_frame_ca2"] = scv(np.diff(np.sort(ft)))
    out["voice_B"] = 0.0
    # size histograms (bytes) for the record
    for c in ("voice", "gaming", "be"):
        t, b = Q.class_arrivals(sc, scn, c, Q.T_LO, Q.T_HI)
        h, _ = np.histogram(b / 8, bins=[0, 100, 200, 300, 400, 600, 800, 1000, 1200, 1300, 1386, 1387])
        out[f"{c}_size_hist"] = json.dumps(h.tolist())
    return out


def models(st):
    sv = st["voice_lam_pps"] * st["voice_ES"]
    sg = st["gaming_lam_pps"] * st["gaming_ES"]
    sb = max(0.0, 1 - sv - sg)
    W0 = st["voice_lam_pps"] * st["voice_ES2"] / 2 + st["gaming_lam_pps"] * st["gaming_ES2"] / 2 + sb * st["be_ES2"] / (2 * st["be_ES"])
    Wv = W0 / (1 - sv)
    Wg = W0 / ((1 - sv) * (1 - sv - sg)) if sv + sg < 1 else float("inf")
    Wg_b = Wg + st["gaming_B"] * st["gaming_ES"] / (1 - sv - sg) if sv + sg < 1 else float("inf")
    kv = (st["voice_ca2"] + st["voice_cs2"]) / (1 + st["voice_cs2"])
    kg = (st["gaming_ca2"] + st["gaming_cs2"]) / (1 + st["gaming_cs2"])
    return dict(sigma_v=sv, sigma_g=sg, sigma_b_served=sb, W0_ms=1e3 * W0, cobham_voice_ms=1e3 * Wv, cobham_gaming_ms=1e3 * Wg,
                batch_voice_ms=1e3 * Wv, batch_gaming_ms=1e3 * Wg_b, kingman_voice_ms=1e3 * Wv * kv, kingman_gaming_ms=1e3 * Wg * kg,
                kingman_factor_voice=kv, kingman_factor_gaming=kg)


def mm1k(rho, K):
    if abs(rho - 1) < 1e-9:
        return 1.0 / (K + 1)
    return (1 - rho) * rho ** K / (1 - rho ** (K + 1))


def job(a):
    scn, rep = a
    r = Q.run_sim(scn, rep, CFG)
    r.pop("gaming_flows")
    return r


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--reps", type=int, nargs="*", default=list(range(1, 11)))
    a = ap.parse_args()
    print("seeds:", a.reps)
    Q.log("E7 start")
    dk = [scn_of(g) for g in DLOADS]
    lk = [scn_of(g) for g in LLOADS]
    keys = sorted(set(dk + lk))
    st = Q.pool_run(stats_job, [(k, r) for k in keys for r in a.reps])
    st.sort(key=lambda x: (x["scn"], x["rep"]))
    with open(os.path.join(Q.OUT, "e7_traffic_stats.csv"), "w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=list(st[0]))
        w.writeheader()
        w.writerows(st)
    pts_d, pts_l = [], []
    for x in st:
        if x["scn"] in dk:
            pts_d.append(dict(scn=x["scn"], rep=x["rep"], **models(x)))
        if x["scn"] in lk:
            lam_v = x["voice_rate_mbps"] * 1e6
            mu = (Q.C - lam_v) / (8 * x["gaming_mean_bytes"])
            rho = x["gaming_lam_pps"] / mu
            K = int(D * mu)
            pts_l.append(dict(scn=x["scn"], rep=x["rep"], mu_pps=mu, rho=rho, K_budget=K, P_loss_K_budget=100 * mm1k(rho, K),
                              P_loss_K88=100 * mm1k(rho, BUF), P_loss_limit=100 * max(0.0, 1 - 1 / rho)))
    pred = dict(
        formulas={"B1": "Cobham: W_k = W0/((1 - sum_{i<k} s_i)(1 - sum_{i<=k} s_i)), W0 = sum lam_i E[S_i^2]/2",
                  "B3_batch (primary)": "W_g = W0/((1-s_v)(1-s_v-s_g)) + B_g E[S_g]/(1-s_v-s_g), B = E[X(X-1)]/(2E[X])",
                  "B3_kingman": "W_k^K = W_k^Cobham (ca^2 + cs^2)/(1 + cs^2)",
                  "B2": "P_loss = (1-rho) rho^K / (1 - rho^(K+1)), K = floor(50 ms x mu)"},
        assumptions=["S = 8 x wire size / C; inter-arrival and size statistics from the measured window of each seed",
                     "best effort is always waiting: its server share is 1 - s_v - s_g and only its residual service "
                     "enters W0 (it cannot be modelled as a Poisson class: it offers more than the link leaves)",
                     "Cobham assumes Poisson arrivals; gaming arrives as 60 fps frames of several back-to-back packets",
                     "the batch correction assumes frames arrive as a Poisson stream (they are 8 periodic streams)",
                     "simulated mean wait = transmission start - arrival, delivered packets of the measured window "
                     "(the model's W, without the packet's own service time)",
                     "M/M/1/K: Poisson arrivals, exponential sizes, buffer of K packets; the simulator buffer is 88 packets",
                     "7 of 280 gaming flow pairs in seeds 1-10 (load 0.8) follow the same trace window (rate correlation "
                     ">= 0.998 in 0.1 s bins), so the 8 flows are not always independent"],
        mean_wait_points=pts_d, loss_points=pts_l,
        expected="Poisson (Cobham) underestimates the gaming wait; the batch correction moves it towards the simulator; "
                 "voice is close to Cobham (its wait is mostly the residual service of the packet on the wire)",
        pass_criteria={"Cobham voice": "simulated/predicted mean wait within 0.5-2",
                       "Cobham gaming": "within 0.5-2 (expected to FAIL)",
                       "batch gaming": "within 0.5-2, and closer to the simulator than Cobham",
                       "M/M/1/K": "simulated loss within a factor 2 of the prediction, or both <= 0.1 %"},
    )
    Q.save_prediction("E7", pred)
    res = Q.pool_run(job, [(k, r) for k in keys for r in a.reps])
    res.sort(key=lambda r: (r["scn"], r["rep"]))
    with open(os.path.join(Q.OUT, "e7_runs.csv"), "w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=list(res[0]))
        w.writeheader()
        w.writerows(res)
    analyse()
    Q.log("E7 done")


def analyse():
    pe = Q.load_prediction("E7")["predictions"]
    res = Q.read_csv(os.path.join(Q.OUT, "e7_runs.csv"))
    st = Q.read_csv(os.path.join(Q.OUT, "e7_traffic_stats.csv"))
    rm = {(r["scn"], r["rep"]): r for r in res}
    rows = []
    for p in pe["mean_wait_points"]:
        r = rm[(p["scn"], p["rep"])]
        rows.append(dict(p, sim_voice_ms=r["voice_wait_mean_ms"], sim_gaming_ms=r["gaming_wait_mean_ms"],
                         sim_gaming_lost=r["gaming_lost_pct"], lam_g=r["gaming_off"]))
    summ = []
    for scn in sorted(set(r["scn"] for r in rows)):
        rr = [r for r in rows if r["scn"] == scn]
        d = dict(scn=scn, lam_g=np.mean([r["lam_g"] for r in rr]))
        for k in ("sigma_v", "sigma_g", "W0_ms", "cobham_voice_ms", "cobham_gaming_ms", "batch_gaming_ms", "kingman_voice_ms",
                  "kingman_gaming_ms", "kingman_factor_gaming", "sim_voice_ms", "sim_gaming_ms", "sim_gaming_lost"):
            d[k] = float(np.mean([r[k] for r in rr]))
        for m in ("cobham", "batch", "kingman"):
            d[f"ratio_gaming_{m}"] = float(np.mean([r["sim_gaming_ms"] / r[f"{m}_gaming_ms"] for r in rr]))
        d["ratio_voice_cobham"] = float(np.mean([r["sim_voice_ms"] / r["cobham_voice_ms"] for r in rr]))
        d["ratio_voice_kingman"] = float(np.mean([r["sim_voice_ms"] / r["kingman_voice_ms"] for r in rr]))
        ss = [s for s in st if s["scn"] == scn]
        for k in ("gaming_ca2", "gaming_cs2", "voice_ca2", "voice_cs2", "gaming_EX", "gaming_B", "gaming_frame_ca2",
                  "gaming_mean_bytes", "be_mean_bytes"):
            d[k] = float(np.mean([s[k] for s in ss]))
        summ.append(d)
    lrows = []
    for p in pe["loss_points"]:
        r = rm[(p["scn"], p["rep"])]
        lrows.append(dict(p, sim_lost=r["gaming_lost_pct"], sim_miss=r["gaming_miss_pct"], lam_g=r["gaming_off"]))
    lsum = []
    for scn in sorted(set(r["scn"] for r in lrows)):
        rr = [r for r in lrows if r["scn"] == scn]
        d = dict(scn=scn, lam_g=np.mean([r["lam_g"] for r in rr]))
        for k in ("rho", "K_budget", "P_loss_K_budget", "P_loss_K88", "P_loss_limit", "sim_lost", "sim_miss"):
            d[k] = float(np.mean([r[k] for r in rr]))
        d["sim_lost_ci"] = Q.mean_ci([r["sim_lost"] for r in rr])[1]
        d["ratio_sim_over_mm1k"] = d["sim_lost"] / d["P_loss_K_budget"] if d["P_loss_K_budget"] > 0 else float("inf")
        lsum.append(d)
    for nm, rr in (("e7_meanwait.csv", summ), ("e7_loss.csv", lsum)):
        with open(os.path.join(Q.OUT, nm), "w", newline="") as fh:
            w = csv.DictWriter(fh, fieldnames=list(rr[0]))
            w.writeheader()
            w.writerows(rr)
    inr = lambda x: 0.5 <= x <= 2.0
    out = dict(mean_wait=summ, loss=lsum, verdicts={
        "Cobham voice within 0.5-2": {s["scn"]: inr(s["ratio_voice_cobham"]) for s in summ},
        "Cobham gaming within 0.5-2": {s["scn"]: inr(s["ratio_gaming_cobham"]) for s in summ},
        "batch gaming within 0.5-2": {s["scn"]: inr(s["ratio_gaming_batch"]) for s in summ},
        "batch closer than Cobham": {s["scn"]: bool(abs(np.log(s["ratio_gaming_batch"])) < abs(np.log(s["ratio_gaming_cobham"]))) for s in summ},
        "kingman gaming within 0.5-2": {s["scn"]: inr(s["ratio_gaming_kingman"]) for s in summ},
        "M/M/1/K within factor 2": {s["scn"]: (s["sim_lost"] <= 0.1 and s["P_loss_K_budget"] <= 0.1) or
                                    (s["P_loss_K_budget"] > 0 and 0.5 <= s["sim_lost"] / s["P_loss_K_budget"] <= 2) for s in lsum}})
    json.dump(out, open(os.path.join(Q.OUT, "e7_verdict.json"), "w"), indent=1, default=float)
    for s in summ:
        print(f"{s['scn']} lam_g {s['lam_g']:.2f} s_v {s['sigma_v']:.4f} s_g {s['sigma_g']:.3f} W0 {s['W0_ms']:.3f} ms | voice sim {s['sim_voice_ms']:.3f}"
              f" Cobham {s['cobham_voice_ms']:.3f} (ratio {s['ratio_voice_cobham']:.2f}) Kingman {s['kingman_voice_ms']:.3f} | gaming sim "
              f"{s['sim_gaming_ms']:.2f} Cobham {s['cobham_gaming_ms']:.2f} (x{s['ratio_gaming_cobham']:.1f}) batch {s['batch_gaming_ms']:.2f} "
              f"(x{s['ratio_gaming_batch']:.2f}) Kingman {s['kingman_gaming_ms']:.2f} (x{s['ratio_gaming_kingman']:.2f}) | ca2 g {s['gaming_ca2']:.2f}"
              f" cs2 g {s['gaming_cs2']:.3f} ca2 v {s['voice_ca2']:.2f} E[X] {s['gaming_EX']:.2f} B {s['gaming_B']:.2f}")
    for s in lsum:
        print(f"{s['scn']} lam_g {s['lam_g']:.2f} rho {s['rho']:.3f} K {s['K_budget']:.0f}: M/M/1/K {s['P_loss_K_budget']:.3f}% (K=88: "
              f"{s['P_loss_K88']:.3f}%, limit 1-1/rho {s['P_loss_limit']:.2f}%)  sim lost {s['sim_lost']:.3f}% +- {s['sim_lost_ci']:.3f}  miss {s['sim_miss']:.3f}%")
    print(json.dumps(out["verdicts"], indent=1, default=str))
    plot(summ, lsum)


def plot(summ, lsum):
    import matplotlib.pyplot as plt
    from plotstyle import BLUE, ORANGE, AQUA, VIOLET, INK2
    fig, ax = plt.subplots(1, 3, figsize=(13, 4))
    x = [s["lam_g"] for s in summ]
    a_ = ax[0]
    a_.plot(x, [s["sim_gaming_ms"] for s in summ], "o", color=INK2, ms=7, label="simulator (mean of 10 seeds)")
    a_.plot(x, [s["cobham_gaming_ms"] for s in summ], "-", color=BLUE, label="Cobham, Poisson (B1)")
    a_.plot(x, [s["batch_gaming_ms"] for s in summ], "--", color=ORANGE, label="batch arrivals, frames (B3, primary)")
    a_.plot(x, [s["kingman_gaming_ms"] for s in summ], ":", color=VIOLET, label="Kingman scaling (B3, secondary)")
    a_.set_yscale("log")
    a_.set_title("Gaming mean wait, strict priority")
    a_.set_ylabel("mean wait before transmission (ms, log)")
    a_.legend(fontsize=7)
    a_ = ax[1]
    a_.plot(x, [s["sim_voice_ms"] for s in summ], "o", color=INK2, ms=7, label="simulator")
    a_.plot(x, [s["cobham_voice_ms"] for s in summ], "-", color=BLUE, label="Cobham (B1)")
    a_.plot(x, [s["kingman_voice_ms"] for s in summ], ":", color=VIOLET, label="Kingman scaling")
    a_.set_ylim(0, max(max(s["cobham_voice_ms"] for s in summ), max(s["sim_voice_ms"] for s in summ)) * 1.4)
    a_.set_title("Voice mean wait, strict priority")
    a_.set_ylabel("mean wait (ms)")
    a_.legend(fontsize=7)
    a_ = ax[2]
    xl = [s["lam_g"] for s in lsum]
    a_.errorbar(xl, [max(s["sim_lost"], 1e-3) for s in lsum], yerr=[s["sim_lost_ci"] for s in lsum], fmt="o", color=INK2, ms=6,
                capsize=2, label="simulator, gaming lost")
    a_.plot(xl, [max(s["P_loss_K_budget"], 1e-3) for s in lsum], "-", color=BLUE, label="M/M/1/K, K = one 50 ms budget")
    a_.plot(xl, [max(s["P_loss_K88"], 1e-3) for s in lsum], "--", color=AQUA, label="M/M/1/K, K = 88 (simulator buffer)")
    a_.plot(xl, [max(s["P_loss_limit"], 1e-3) for s in lsum], ":", color=INK2, label="1 - 1/rho")
    a_.set_yscale("log")
    a_.set_ylim(1e-3, 30)
    a_.set_title("Gaming loss vs M/M/1/K, strict priority")
    a_.set_ylabel("lost packets (%, log; 0 drawn at 0.001)")
    a_.legend(fontsize=7)
    for a_ in ax:
        a_.set_xlabel("gaming offered on the wire, measured (Mbit/s)")
    fig.tight_layout()
    fig.savefig(os.path.join(Q.OUT, "fig_stochastic.png"), bbox_inches="tight")


if __name__ == "__main__":
    if "--analyse" in sys.argv:
        analyse()
    else:
        main()
