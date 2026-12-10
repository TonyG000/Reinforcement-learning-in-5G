#!/usr/bin/env python3
"""Link the queueing theory (E3 / E5 bounds, A2 / A4) to the continuous live run and the agent (14 Oct 2026).
For each 5-minute live period, from its ACTUAL packets: voice and gaming wire rates, bursts b(R) (A3), and the theory's
verdict per rule, the sufficient (bound) region of E5 generalised to the period's flow counts:
  strict priority meets the requirements if  lam_g <= C - lam_v - 1 Mbit/s (best effort not starved)  and
      (b_v + b_g(C - lam_v) + L) / (C - lam_v) <= 50 ms;
  WFQ (guaranteed-rate weights, gaming share w_g) meets them if  lam_g <= w_g C  and  b_g(w_g C) / (w_g C) + L / C <= 50 ms
      (best effort keeps its weight, >= 5 % of the link).
The class aggregate includes the heavy flow (it shares the class's queues unless a per-flow queue or bucket isolates it,
which A4 does not model). Voice meets its budget under both (its bound is under 1 ms in every period). Requirements as in E5: gaming misses <= 1 %,
voice misses <= 1 %, best effort >= 1 Mbit/s while waiting. Then: what each live policy ran and what it got on the
testbed in that period, and whether the theory's verdict for the rule it ran matches the testbed outcome.
The bound region is SUFFICIENT: "not predicted" does not mean "fails". "Neither rule predicted" periods are those where
someone must lose; there the configuration decides who.
Output results/pktsched/qtheory/link_live.json, fig_live_on_map.png"""
import glob
import json
import os
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.dirname(HERE))
sys.path.insert(0, os.path.join(os.path.dirname(HERE), "ps_agent"))
import common as Q                                                 # noqa: E402
import live_cont as LC                                             # noqa: E402

S, P = Q.S, Q.P
C, D = 20e6, 0.050
LIVE = os.path.join(P.ROOT, "results", "pktsched", "live_cont")


def rule_of(cfg):
    o = S.parse_cid(cfg)["outer"]
    return "SP" if o == "SP" else "WFQ"


def period_theory(sched, p):
    cls = {int(f): c for f, c in p["classes"].items()}
    t0, t1 = p["t0"], p["t1"]
    arr = {"voice": [], "gaming": []}
    for f, c in cls.items():
        if c not in arr:
            continue
        a = np.array(sched[f], dtype=float).reshape(-1, 2)
        a = a[(a[:, 0] >= t0) & (a[:, 0] < t1)]
        arr[c].append(a)
    out = {}
    for c, L_ in arr.items():
        a = np.concatenate(L_) if L_ else np.zeros((0, 2))
        a = a[np.argsort(a[:, 0], kind="stable")]
        out[c] = (a[:, 0], np.array([P.wire(int(x)) * 8 for x in a[:, 1]]))
    nv, ng = p["mix"][0], p["mix"][1]
    lam_v = nv * S.VOICE_WIRE
    lam_g = out["gaming"][1].sum() / (t1 - t0)
    Lb = Q.L_max_bits()
    b_v = Q.b_of_R(*out["voice"], max(lam_v, 1.0))
    R_sp = C - lam_v
    b_sp = Q.b_of_R(*out["gaming"], R_sp)
    key = LC.count_key(nv, ng, LC.N_BE)
    w = S.wfq_weights("gbr", key)
    R_wfq = w[1] / sum(w) * C
    b_wfq = Q.b_of_R(*out["gaming"], R_wfq)
    sp_ok = bool(lam_g <= R_sp - 1e6 and (b_v + b_sp + Lb) / R_sp <= D)
    wfq_ok = bool(lam_g <= R_wfq and b_wfq / R_wfq + Lb / C <= D)
    return dict(lam_v_mbps=lam_v / 1e6, lam_g_mbps=lam_g / 1e6, b_v_kbit=b_v / 1e3, b_g_sp_mbit=b_sp / 1e6, b_g_wfq_mbit=b_wfq / 1e6,
                R_sp_mbps=R_sp / 1e6, R_wfq_mbps=R_wfq / 1e6, bound_sp_ms=1e3 * (b_v + b_sp + Lb) / R_sp,
                bound_wfq_ms=1e3 * (b_wfq / R_wfq + Lb / C), sp_predicted=sp_ok, wfq_predicted=wfq_ok,
                region="both" if sp_ok and wfq_ok else ("strict priority only" if sp_ok else ("WFQ only" if wfq_ok else "neither")))


def main():
    sched, plan = LC.schedule(1)
    runs = {}
    for d in sorted(glob.glob(os.path.join(LIVE, "runs", "live_*"))):
        if "smoke" in d or not os.path.exists(os.path.join(d, "analysis.json")):
            continue
        a = json.load(open(os.path.join(d, "analysis.json")))
        runs[a["policy"]] = a
    rows = []
    for p in plan:
        th = period_theory(sched, p)
        row = dict(period=p["period"], mix=p["mix"], theory=th, policies={})
        for pol, a in runs.items():
            x = a["periods"][p["period"]]
            w = x["whole"]
            met = bool(w["voice"] <= 1 and w["gaming"] <= 1 and w["be_mbps"] >= 1)
            st = x.get("settled", w)                               # after the period's switches settle: no switching losses
            met_settled = bool(st["voice"] <= 1 and st["gaming"] <= 1 and st["be_mbps"] >= 1)
            cfgs = x["configs_run"]
            rules = sorted({rule_of(c) for c in cfgs})
            pred = [th["sp_predicted"] if r == "SP" else th["wfq_predicted"] for r in rules]
            row["policies"][pol] = dict(configs=cfgs, rules=rules, testbed_met=met, voice=w["voice"], gaming=w["gaming"],
                                        be_mbps=w["be_mbps"], gaming_settled=st["gaming"], testbed_met_settled=met_settled,
                                        theory_predicted_met=all(pred),
                                        consistent=(not all(pred)) or met,          # sufficient condition: predicted => met
                                        consistent_settled=(not all(pred)) or met_settled)
        rows.append(row)
    agent = next((p for p in runs if p.startswith("agent")), None)
    summary = {}
    for pol in runs:
        xs = [r["policies"][pol] for r in rows]
        summary[pol] = dict(periods_met=sum(x["testbed_met"] for x in xs),
                            predicted_met=sum(x["theory_predicted_met"] for x in xs),
                            periods_met_settled=sum(x["testbed_met_settled"] for x in xs),
                            violations_of_sufficient_condition=[r["period"] + 1 for r in rows if not r["policies"][pol]["consistent"]],
                            violations_settled=[r["period"] + 1 for r in rows if not r["policies"][pol]["consistent_settled"]])
    if agent:
        summary["agent_in_predicted_rule"] = [dict(period=r["period"] + 1, region=r["theory"]["region"], agent_rules=r["policies"][agent]["rules"])
                                              for r in rows]
    shield = ("The T5 shield uses the same network-calculus bounds for voice: strict priority (sigma_v + L) / C, WFQ "
              "sigma_v / R_v + L / R_v + 2 L / C (t5.py; the task's A4 WFQ form b / (w C) + L / C omits the packetisation "
              "terms L / R_v + L / C, so the shield is the more conservative of the two), and the best-effort condition "
              "sigma_H <= 0.5 s (0.95 C - rho_H) is the A1/A2 conservation argument over the gate's 0.5 s window.")
    out = dict(method=__doc__, periods=rows, summary=summary, shield_link=shield)
    json.dump(out, open(os.path.join(Q.OUT, "link_live.json"), "w"), indent=1, default=float)
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    fig, ax = plt.subplots(figsize=(8, 5))
    col = {"both": "#2a9d8f", "strict priority only": "#e9c46a", "WFQ only": "#457b9d", "neither": "#e76f51"}
    for r in rows:
        th = r["theory"]
        ax.scatter(th["lam_g_mbps"], min(th["b_g_sp_mbit"], 30), s=90, color=col[th["region"]], edgecolor="k", zorder=3)
        lab = f"{r['period'] + 1}"
        if agent:
            lab += " " + "/".join(r["policies"][agent]["rules"])
        ax.annotate(lab, (th["lam_g_mbps"], min(th["b_g_sp_mbit"], 30)), textcoords="offset points", xytext=(6, 4), fontsize=8)
    for k, v in col.items():
        ax.scatter([], [], color=v, edgecolor="k", label=f"theory: {k}")
    ax.set_yscale("log")
    ax.set_xlabel("gaming offered rate in the period (Mbit/s, measured)")
    ax.set_ylabel("gaming burst b(C - voice) (Mbit, capped at 30)")
    ax.set_title("Live-run periods on the theory map (label: period, rule(s) the agent ran)")
    ax.legend(fontsize=7)
    fig.tight_layout()
    fig.savefig(os.path.join(Q.OUT, "fig_live_on_map.png"), dpi=130)
    for r in rows:
        th = r["theory"]
        print(r["period"] + 1, r["mix"], f"lam_g {th['lam_g_mbps']:.2f} b_sp {th['b_g_sp_mbit']:.3f} b_wfq {th['b_g_wfq_mbit']:.3f}", th["region"],
              {p_[:14]: (x["rules"], x["testbed_met"], x["testbed_met_settled"], x["consistent"]) for p_, x in r["policies"].items()})
    print(json.dumps({k: v for k, v in summary.items() if k != "agent_in_predicted_rule"}, indent=1))


if __name__ == "__main__":
    main()
