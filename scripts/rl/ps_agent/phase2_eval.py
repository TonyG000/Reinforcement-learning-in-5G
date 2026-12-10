#!/usr/bin/env python3
"""Phase-2 evaluation on the 12 test epochs, seeds 1-10.
Policies: baseline (strict priority, 1 queue per class, no bucket); v3 one-setting-for-all; per-epoch best of a candidate set
(the 'oracle'; it knows the epoch's outcome in advance, so it is an upper reference, not a policy); per-epoch best SAFE
candidate (oracle restricted by the T5 shield); the agent without and with the shield (3 training seeds each).
Candidate set = union of the top 25 and the top 25 shield-safe configurations of each of the 8 phase-1 exhaustive models,
plus the reference configurations and every agent pick. The candidate oracle is validated against an exhaustive search on
two epochs (`phase2_eval.py exhaustive`).
Usage: phase2_eval.py candidates | exhaustive | report"""
import csv
import glob
import gzip
import json
import math
import os
import sys
from collections import defaultdict
from multiprocessing import Pool

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.dirname(HERE))
sys.path.insert(0, os.path.join(os.path.dirname(HERE), "ps_theory"))
import space as X                                                  # noqa: E402
import ps_study3 as S                                              # noqa: E402
import ps_study3_an as A                                           # noqa: E402
import phase2 as P2                                                # noqa: E402
import t5                                                          # noqa: E402

OUT = P2.OUT
REPS = list(range(1, 11))
BASE = S.BASELINE
V3 = "4pc.JSQB-flow|OHOL|WFQ-gbr|FIFO|tail|none"
EXH_EPOCHS = ["p2-v4-g8-0.90", "p2-v32-g4-0.70"]


def agent_picks():
    """tag -> {epoch: executed configuration}. A shielded agent executes the shield's version of its greedy pick."""
    out, raw = {}, {}
    for f in sorted(glob.glob(os.path.join(OUT, "train_s*.csv.done"))):
        j = json.load(open(f))
        tag = f"agent{'+shield' if j['shield'] else ''} s{j['seed']}"
        raw[tag] = j["test_picks"]
        out[tag] = {k: (t5.shield_or_flag(c, k)[0] if j["shield"] else c) for k, c in j["test_picks"].items()}
    return out, raw


def candidates():
    import evalc as E
    cs = {BASE, V3}
    for m in X.MODELS:
        D = E.load_truth(m)
        ranked = E.rank_all(D)
        cs.update(c for c, _ in ranked[:25])
        cs.update([c for c, _ in ranked if t5.check(c, m)[0]][:25])
    for tag, picks in agent_picks()[0].items():
        cs.update(picks.values())
    return sorted(cs)


def _job(a):
    scn, rep, cfgs = a
    sched = S.schedule(scn, rep)
    if scn not in S.MAXFRAME:
        S.MAXFRAME[scn] = S.max_frame_pkts(scn, range(1, 11))
    rows = []
    for c in cfgs:
        g, lf = S.sim_one(scn, rep, c, sched)
        v = g.get("voice", {}).get("miss_pct", 0.0)
        gk = "gaming_normal" if "gaming_normal" in g else "gaming"
        gg = g.get(gk, {}).get("miss_pct", 0.0)
        be = g.get("be")
        sh = lf["be_share_median"]
        fail = v > 1.0 or (be is not None and not math.isnan(sh) and sh < 0.05)
        rows.append([scn, c, rep, f"{v:.4f}", f"{gg:.4f}", f"{(be or {}).get('thr_mbps', 0):.4f}", f"{(be or {}).get('offered_mbps', 0):.4f}",
                     f"{sh:.5f}", int(fail)])
    return rows


COLS = ["scn", "cfg", "rep", "voice", "gaming", "be_mbps", "be_off", "be_share", "fail"]


def run(path, scns, cfgs, procs=24, chunk=30):
    keys = P2.test_keys()                                          # registers the test scenarios (forked workers inherit them)
    S.bucket_depths()
    for s in scns:
        if s not in S.MAXFRAME:
            S.MAXFRAME[s] = S.max_frame_pkts(s, range(1, 11))
    done = set()
    if os.path.exists(path):
        with gzip.open(path, "rt") as fh:
            for r in csv.DictReader(fh):
                done.add((r["scn"], r["cfg"], int(r["rep"])))
    jobs = []
    for s in scns:
        for r in REPS:
            todo = [c for c in cfgs if (s, c, r) not in done]
            for i in range(0, len(todo), chunk):
                jobs.append((s, r, todo[i:i + chunk]))
    new = not os.path.exists(path)
    with gzip.open(path, "at", newline="") as fh:
        w = csv.writer(fh)
        if new:
            w.writerow(COLS)
        with Pool(procs) as p:
            for k, rows in enumerate(p.imap_unordered(_job, jobs)):
                w.writerows(rows)
                if k % 50 == 0:
                    print(f"{os.path.basename(path)}: {k + 1}/{len(jobs)}", flush=True)
    return path


def load(path):
    D = defaultdict(lambda: defaultdict(dict))
    with gzip.open(path, "rt") as fh:
        for r in csv.DictReader(fh):
            D[r["scn"]][r["cfg"]][int(r["rep"])] = dict(score=float(r["voice"]) + float(r["gaming"]), fail=r["fail"] == "1",
                                                        voice=float(r["voice"]), gaming=float(r["gaming"]),
                                                        be=float(r["be_mbps"]), be_off=float(r["be_off"]))
    return D


def summ(R):
    xs = [R[r] for r in REPS if r in R]
    return dict(score=float(np.mean([x["score"] for x in xs])), fail=any(x["fail"] for x in xs), fail_reps=sum(x["fail"] for x in xs),
                be=float(np.mean([x["be"] for x in xs])), be_off=float(np.mean([x["be_off"] for x in xs])),
                voice=float(np.mean([x["voice"] for x in xs])), gaming=float(np.mean([x["gaming"] for x in xs])), n=len(xs))


def key(s):
    return (s["fail"], s["score"], -s["be"])


def paired(Ds, a, b):
    d = np.array([Ds[b][r]["score"] - Ds[a][r]["score"] for r in REPS if r in Ds[a] and r in Ds[b]])
    n = len(d)
    if n < 2:
        return float("nan"), float("nan")
    return float(d.mean()), float(A.tcrit(n - 1) * d.std(ddof=1) / math.sqrt(n))


DESC = {"p2-v4-g8-0.30": "4 calls, 8 gaming flows at 0.30 of the link (best-effort-heavy)",
        "p2-v4-g8-0.55": "4 calls, 8 gaming flows at 0.55", "p2-v4-g8-0.75": "4 calls, 8 gaming flows at 0.75 (gaming-heavy)",
        "p2-v4-g8-0.90": "4 calls, 8 gaming flows at 0.90", "p2-v4-g8-1.00": "4 calls, 8 gaming flows at 1.00 (gaming overload)",
        "p2-v4-g8-0.80-h2": "4 calls, 8 gaming flows at 0.80, one at 2 × its guarantee",
        "p2-v16-g6-0.60": "16 calls, 6 gaming flows at 0.60 (balanced)", "p2-v32-g4-0.40": "32 calls, 4 gaming flows at 0.40 (voice-heavy)",
        "p2-v32-g4-0.70": "32 calls, 4 gaming flows at 0.70", "p2-v24-g8-0.85-h4": "24 calls, 8 gaming flows at 0.85, one at 4 ×",
        "p2-v8-g2-0.20": "8 calls, 2 gaming flows at 0.20", "p2-v4-g8-0.95": "4 calls, 8 gaming flows at 0.95"}


def report():
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    keys = P2.test_keys()
    D = load(os.path.join(OUT, "eval_candidates.csv.gz"))
    cs = json.load(open(os.path.join(OUT, "candidates.json")))
    picks, raw = agent_picks()
    pol = {"baseline": {k: BASE for k in keys}, "v3 one-setting-for-all": {k: V3 for k in keys}}
    orc, sorc = {}, {}
    for k in keys:
        ranked = sorted(((c, summ(D[k][c])) for c in D[k] if len(D[k][c]) == len(REPS)), key=lambda x: key(x[1]))
        orc[k] = ranked[0][0]
        sorc[k] = next(c for c, _ in ranked if t5.check(c, k)[0])
    pol["best candidate per epoch (oracle)"] = orc
    # best single configuration in hindsight: the candidate that, kept for all 12 epochs, never fails the gate and has the
    # lowest mean misses (ties: more best-effort) -> the value of adapting on this trajectory = it minus the per-epoch oracle
    full = [c for c in cs if all(c in D[k] and len(D[k][c]) == len(REPS) for k in keys)]
    def fixed_key(c):
        ss = [summ(D[k][c]) for k in keys]
        return (sum(x["fail"] for x in ss), float(np.mean([x["score"] for x in ss])), -float(np.mean([x["be"] for x in ss])))
    best_fixed = min(full, key=fixed_key)
    pol["best single configuration in hindsight"] = {k: best_fixed for k in keys}
    safe_full = [c for c in full if all(t5.check(c, k)[0] for k in keys)]
    pol["best single safe configuration in hindsight"] = {k: min(safe_full, key=fixed_key) for k in keys}
    pol["best safe candidate per epoch (oracle + shield)"] = sorc
    pol.update(picks)
    res = {}
    for name, P_ in pol.items():
        rows = []
        for k in keys:
            c = P_[k]
            if c not in D[k] or len(D[k][c]) < len(REPS):
                rows.append(None)
                continue
            s_ = summ(D[k][c])
            m, hw = paired(D[k], orc[k], c)
            rows.append(dict(epoch=k, cfg=c, **s_, regret=m, regret_hw=hw, safe=t5.check(c, k)[0]))
        res[name] = rows
    # aggregate: mean misses over epochs, gate failures (epoch x seed), regret pooled over epoch x seed with 95 % interval
    agg = {}
    for name, rows in res.items():
        if any(r is None for r in rows):
            continue
        d = np.array([D[r["epoch"]][r["cfg"]][s]["score"] - D[r["epoch"]][orc[r["epoch"]]][s]["score"] for r in rows for s in REPS])
        fails = sum(D[r["epoch"]][r["cfg"]][s]["fail"] for r in rows for s in REPS)
        agg[name] = dict(mean_misses=float(np.mean([r["score"] for r in rows])), gate_failures=int(fails), runs=len(rows) * len(REPS),
                         epochs_failing=sum(r["fail"] for r in rows), regret=float(d.mean()),
                         regret_hw=float(A.tcrit(len(d) - 1) * d.std(ddof=1) / math.sqrt(len(d))),
                         be=float(np.mean([r["be"] for r in rows])), unsafe_epochs=sum(not r["safe"] for r in rows))
    # gate failures during training (each update's batch: fail_frac x runs in that update)
    train_fails = {}
    for f in sorted(glob.glob(os.path.join(OUT, "train_s*.csv"))):
        rr = list(csv.DictReader(open(f)))
        prev, nf, nr = 0, 0, 0
        for r in rr:
            n = int(r["runs"]) - prev
            prev = int(r["runs"])
            nf += round(float(r["fail_frac"]) * n)
            nr += n
        tag = os.path.basename(f)[6:-4]
        train_fails[tag] = dict(failing=nf, runs=nr, last100_failing=sum(round(float(r["fail_frac"]) * 40) for r in rr[-100:]))
    # shield interventions at test time
    interv = {tag: sum(raw[tag][k] != picks[tag][k] for k in keys) for tag in picks if "shield" in tag}
    # exhaustive validation of the candidate oracle
    val = {}
    ep = os.path.join(OUT, "eval_exhaustive.csv.gz")
    if os.path.exists(ep):
        DE = load(ep)
        for k in EXH_EPOCHS:
            full = [c for c in DE[k] if len(DE[k][c]) == len(REPS)]
            if len(full) < len(X.all_cids()):                      # exhaustive run not finished: no validation yet
                val[k] = dict(n=len(full), incomplete=True)
                continue
            ranked = sorted(((c, summ(DE[k][c])) for c in full), key=lambda x: key(x[1]))
            best = ranked[0][0]
            m, hw = paired(DE[k], best, orc[k]) if orc[k] in DE[k] else (float("nan"), float("nan"))
            val[k] = dict(n=len(full), exhaustive_best=best, exhaustive_score=ranked[0][1]["score"], candidate_best=orc[k],
                          candidate_score=summ(D[k][orc[k]])["score"], gap=m, gap_hw=hw,
                          rank_of_candidate_best=next(i for i, (c, _) in enumerate(ranked) if c == orc[k]) + 1 if orc[k] in DE[k] else None)
    out = dict(epochs=keys, policies={n: [r for r in rows] for n, rows in res.items()}, aggregate=agg, shield_interventions=interv,
               candidate_validation=val, train_fails=train_fails, n_candidates=len(cs), n_candidates_full=len(full), n_candidates_safe_everywhere=len(safe_full))
    json.dump(out, open(os.path.join(OUT, "phase2_results.json"), "w"), indent=1, default=float)
    # training curves
    fig, ax = plt.subplots(1, 3, figsize=(11, 3.2))
    for f in sorted(glob.glob(os.path.join(OUT, "train_s*.csv"))):
        rr = list(csv.DictReader(open(f)))
        u = [int(r["update"]) for r in rr]
        sh = "shield" in f
        col = "#d1713b" if sh else "#3b6ea5"
        lab = ("shielded" if sh else "unshielded") if f.endswith(("s0.csv", "s0_shield.csv")) else None
        sm = lambda xs: np.convolve(xs, np.ones(10) / 10, mode="valid")
        ax[0].plot(u[9:], sm([float(r["reward_mean"]) for r in rr]), color=col, lw=1, label=lab)
        ax[1].plot(u[9:], sm([float(r["fail_frac"]) for r in rr]), color=col, lw=1)
        ax[2].plot(u, [int(r["test_picks_changed"]) for r in rr], color=col, lw=0.8)
    ax[0].set_ylabel("training reward\n(batch mean, 10-update average)")
    ax[1].set_ylabel("training runs failing\nthe gate (fraction)")
    ax[2].set_ylabel("test epochs whose\ngreedy pick changed")
    for a in ax:
        a.set_xlabel("PPO update (40 simulator runs each)")
        a.spines[["top", "right"]].set_visible(False)
    ax[0].legend(fontsize=7, frameon=False)
    fig.tight_layout()
    os.makedirs(os.path.join(OUT, "figures"), exist_ok=True)
    fig.savefig(os.path.join(OUT, "figures", "p2_training.png"), dpi=150)
    plt.close(fig)
    # per-epoch figure: misses per policy
    fig, ax = plt.subplots(figsize=(11, 3.4))
    show = ["baseline", "v3 one-setting-for-all", "best candidate per epoch (oracle)"] + [n for n in res if n.startswith("agent")]
    xs = np.arange(len(keys))
    for i, n in enumerate(show):
        if n not in agg:
            continue
        y = [r["score"] for r in res[n]]
        f_ = [r["fail"] for r in res[n]]
        col = {"baseline": "#888888", "v3 one-setting-for-all": "#9b59b6", "best candidate per epoch (oracle)": "#000000"}.get(n, "#d1713b" if "shield" in n else "#3b6ea5")
        ax.plot(xs, y, "o-" if not n.startswith("agent") else ".-", color=col, lw=1.2 if not n.startswith("agent") else 0.7, ms=4,
                label=n if not n.startswith("agent") or n.endswith("s0") else None)
        ax.scatter([x for x, f in zip(xs, f_) if f], [v for v, f in zip(y, f_) if f], marker="x", s=40, color=col)
    ax.set_xticks(xs)
    ax.set_xticklabels([str(i + 1) for i in range(len(keys))])
    ax.set_xlabel("test epoch (the mix shifts; total offered load 1.1 of the link throughout)")
    ax.set_ylabel("voice + gaming misses, % (seeds 1–10)")
    ax.legend(fontsize=7, frameon=False, ncol=2)
    ax.spines[["top", "right"]].set_visible(False)
    fig.tight_layout()
    fig.savefig(os.path.join(OUT, "figures", "p2_epochs.png"), dpi=150)
    plt.close(fig)
    print(json.dumps(agg, indent=1, default=float))
    print("interventions", interv, "validation", val)


if __name__ == "__main__":
    cmd = sys.argv[1] if len(sys.argv) > 1 else "candidates"
    keys = P2.test_keys()
    if cmd == "candidates":
        cs = candidates()
        print(len(cs), "candidate configurations")
        json.dump(cs, open(os.path.join(OUT, "candidates.json"), "w"))
        run(os.path.join(OUT, "eval_candidates.csv.gz"), keys, cs)
    elif cmd == "report":
        report()
    elif cmd == "exhaustive":
        run(os.path.join(OUT, "eval_exhaustive.csv.gz"), EXH_EPOCHS, X.all_cids(), procs=int(sys.argv[2]) if len(sys.argv) > 2 else 24, chunk=60)
