#!/usr/bin/env python3
"""Overnight 6 analysis of a live run directory (copied from live_cont.analyse, not edited there): per-packet one-way
delays with the per-10-s clock baseline, late = queueing delay above 20 ms (voice, gaming) / 300 ms (best effort), lost =
not delivered within 5 s; per window (10 s, or 1 s for switching runs): sent, lost, late, delivered bytes per class,
score6 = -gaming late-or-lost % - 100 x [voice late-or-lost % > 1 %]; segment label per window from the plan.
Output <run>/metrics6.json. Usage: python3 overnight6/analyse6.py <run dir> [win_s]"""
import json
import os
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
for p in ("scripts/rl", "scripts/rl/ps_agent", "scripts/rl/ps_theory"):
    sys.path.insert(0, os.path.join(ROOT, p))
sys.path.insert(0, ROOT)
import ps_testbed as P                                             # noqa: E402

BUDGET_MS = {"voice": 20.0, "gaming": 20.0, "gaming_heavy": 20.0, "be": 300.0}
CLS = ("voice", "gaming", "gaming_heavy", "be")
PRE = 3.0
C = 20e6


def score6(gaming_lol_pct, voice_lol_pct):
    if np.isnan(gaming_lol_pct):
        return float("nan")
    return -float(gaming_lol_pct) - (100.0 if (not np.isnan(voice_lol_pct) and voice_lol_pct > 1.0) else 0.0)


def analyse6(d, win_s=10.0, settle_s=20.0, labels=None):
    meta = json.load(open(os.path.join(d, "meta.json")))
    recs = P.load_meter(d)
    sz = np.load(os.path.join(d, "schedule.npz"))
    plan = meta["periods"]
    dur = meta["dur"]
    epoch_s = meta["epoch_s"]
    fids = sorted(int(f) for f in sz.files)
    allp = {}
    for f in fids:
        st = sz[str(f)]
        a = P.parse_meter(recs[f], len(st)) if f in recs else None
        if a is None or not len(a) or not len(st):
            allp[f] = (st, None); continue
        _, first = np.unique(a["seq"], return_index=True)
        u = a[first]; u = u[u["seq"] < len(st)]
        allp[f] = (st, u)
    BIN = 10.0
    binmin = {}
    for f, (st, u) in allp.items():
        if u is None:
            continue
        owd = (u["rx"] - u["ns"]) / 1e6
        bi = (u["ns"] / 1e9 // BIN).astype(int)
        order = np.argsort(bi, kind="stable")
        bs, idx = np.unique(bi[order], return_index=True)
        mins_ = np.minimum.reduceat(owd[order], idx)
        for m, v in zip(bs, mins_):
            binmin[m] = min(binmin.get(m, v), float(v))
    ms = np.array(sorted(binmin)); base = np.array([binmin[m] for m in ms])
    sm = np.array([np.median(base[max(0, i - 1):i + 2]) for i in range(len(base))])
    basef = lambda t: np.interp(t / BIN, ms + 0.5, sm)
    period_of = lambda t: int(min(len(plan) - 1, max(0, (t - PRE) // epoch_s)))
    nwin = int(np.ceil((dur - PRE) / win_s))
    W = {c: np.zeros((nwin, 5)) for c in CLS}                       # sent, lost, late, delivered wire bytes, offered wire bytes
    for f, (st, u) in allp.items():
        tsend, pay = st[:, 0], st[:, 1]
        if not len(tsend):
            continue
        per = np.array([period_of(t) for t in tsend])
        cl = np.array([plan[p]["classes"].get(str(f), "be") for p in per])
        if f == 1:
            hv = np.array([bool(plan[p]["mix"][3]) for p in per])
            cl = np.where(hv & (cl == "gaming"), "gaming_heavy", cl)
        recv = np.zeros(len(st), bool); late = np.zeros(len(st), bool)
        if u is not None:
            owd = (u["rx"] - u["ns"]) / 1e6
            qd = owd - basef(u["ns"] / 1e9)
            ok = qd <= P.LOSS_TIMEOUT_MS
            recv[u["seq"][ok]] = True
            bud = np.array([BUDGET_MS.get(c, 50.0) for c in cl[u["seq"][ok]]])
            late[u["seq"][ok]] = qd[ok] > bud
        wi = np.clip(((tsend - PRE) // win_s).astype(int), 0, nwin - 1)
        for c in CLS:
            m = cl == c
            if not m.any():
                continue
            wb = np.array([P.wire(int(p)) for p in pay[m]])
            np.add.at(W[c][:, 0], wi[m], 1)
            np.add.at(W[c][:, 1], wi[m], (~recv[m]).astype(float))
            np.add.at(W[c][:, 2], wi[m], (recv[m] & late[m]).astype(float))
            np.add.at(W[c][:, 3], wi[m], recv[m] * wb)
            np.add.at(W[c][:, 4], wi[m], wb)
    dec = [json.loads(x) for x in open(os.path.join(d, "decisions.jsonl"))] if os.path.exists(os.path.join(d, "decisions.jsonl")) else []
    windows = []
    for i in range(nwin):
        lo = PRE + i * win_s
        p = period_of(lo)
        r = dict(t=lo, period=p, label=(labels[p] if labels and p < len(labels) else None), settle=bool(lo < PRE + settle_s))
        for c in CLS:
            s, lost, late_, dl, off = W[c][i]
            r[c] = dict(sent=int(s), lost_pct=(100 * lost / s if s else float("nan")), late_pct=(100 * late_ / s if s else float("nan")),
                        lol_pct=(100 * (lost + late_) / s if s else float("nan")), delivered_mbps=dl * 8 / win_s / 1e6, offered_mbps=off * 8 / win_s / 1e6)
        g = r["gaming"]["lol_pct"]
        r["score6"] = score6(g, r["voice"]["lol_pct"])
        r["voice_violation"] = bool(not np.isnan(r["voice"]["lol_pct"]) and r["voice"]["lol_pct"] > 1.0)
        dd = [e for e in dec if e["kind"] == "decide" and lo <= e["tau"] < lo + win_s]
        r["running"] = dd[-1]["running"] if dd else None
        r["installs"] = sum(1 for e in dd if e["action"] in ("reinstall", "inplace"))
        windows.append(r)
    scored = [w for w in windows if not w["settle"] and not np.isnan(w["score6"])]

    def agg(ws):
        if not ws:
            return {}
        out = dict(n_windows=len(ws), mean_score6=float(np.mean([w["score6"] for w in ws])), voice_violation_share=float(np.mean([w["voice_violation"] for w in ws])),
                   mean_gaming_lol=float(np.nanmean([w["gaming"]["lol_pct"] for w in ws])), mean_voice_lol=float(np.nanmean([w["voice"]["lol_pct"] for w in ws])),
                   be_delivered_mbps=float(np.mean([w["be"]["delivered_mbps"] for w in ws])), installs=int(sum(w["installs"] for w in ws)))
        for c in ("voice", "gaming"):
            sent = sum(w[c]["sent"] for w in ws); lost = sum(w[c]["sent"] * w[c]["lost_pct"] / 100 for w in ws if w[c]["sent"]); late = sum(w[c]["sent"] * w[c]["late_pct"] / 100 for w in ws if w[c]["sent"])
            out[f"{c}_delivery_ratio"] = float((sent - lost) / sent) if sent else float("nan")
            out[f"{c}_late_fraction"] = float(late / sent) if sent else float("nan")
        return out
    res = dict(run=meta["run"], policy=meta["policy"], tag=meta.get("tag6"), rep=meta["rep"], win_s=win_s, settle_s=settle_s, budgets_ms=BUDGET_MS,
               total=agg(scored), per_label={lab: agg([w for w in scored if w["label"] == lab]) for lab in sorted({w["label"] for w in scored if w["label"]})},
               per_period=[agg([w for w in scored if w["period"] == p]) for p in range(len(plan))], windows=windows,
               baseline_ms=dict(min=float(sm.min()) if len(sm) else float("nan"), max=float(sm.max()) if len(sm) else float("nan")),
               n_reinstall=meta.get("n_reinstall"), n_inplace=meta.get("n_inplace"), n_policy_switches=meta.get("n_policy_switches"), meter_done=meta.get("meter_done"))
    json.dump(res, open(os.path.join(d, f"metrics6{'' if win_s == 10.0 else '_' + str(int(win_s)) + 's'}.json"), "w"), indent=1, default=float)
    return res


if __name__ == "__main__":
    r = analyse6(sys.argv[1], float(sys.argv[2]) if len(sys.argv) > 2 else 10.0)
    print(json.dumps(r["total"], indent=1, default=float))
