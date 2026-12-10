#!/usr/bin/env python3
"""
pl_s6.py — spec Task S6 / Section 6: adaptive controllers (RL vs simple rule) with the separate metrics.

  python3 pl_s6.py tune     # TRAINING traffic only (split "seen", seeds 1000-1019): fixed winner, no-starvation fixed,
                            # simple-rule threshold/floor grid -> results/csv/s6_tuning_*.csv, results/csv/s6_choice.json
  python3 pl_s6.py eval     # evaluation seeds 0-19, paired seen and unseen scenario sets -> results/csv/controllers.csv
  python3 pl_s6.py report   # tables + figures from results/csv/controllers.csv and fixed_{seen,unseen}.csv

Selection rules (all on training traffic, never on evaluation seeds):
  fixed winner          the menu design with the highest oracle match rate over the menu on the training scenarios
  no-starvation fixed   the menu design with a best-effort floor (O-SPF) with the highest match rate on training
  simple rule           default = fixed winner; if the worst best-effort second of the last 5 s interval is below
                        THRESHOLD of its demand, switch for good to the same admission and queues with outer rule
                        strict priority + best-effort floor FLOOR. THRESHOLD in {0.05, 0.1, 0.2, 0.3, 0.4} and FLOOR in
                        {0.05, 0.1, 0.2} are chosen by the spec 6.5 decision rule on training traffic: keep settings whose
                        mean worst-flow SLA is within 2 pp of the best, then highest best-effort, then lowest starvation.
                        The spec's default (0.2, 0.1) is also evaluated, labelled as such.
"""
from __future__ import annotations
import csv, glob, hashlib, json, os, sys, time
from multiprocessing import Pool

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from pl_config import CFG, ROOT, config_hash, code_version, regime_of                  # noqa: E402
from pl_metrics import METRICS, compute, scenario_stats                                 # noqa: E402
from pl_sim import FixedController, SimpleRule, ToggleRule, SlaKeyedRule, FeasibilityRule, pipeline_label, run   # noqa: E402
from pl_rl import MENU, MENU_LABELS, AGENT_DIR, TRAIN_SEED0, P_SLA, P_STARVE            # noqa: E402
from traffic_model import MODELS                                                        # noqa: E402

R = os.path.join(ROOT, "results")
EPS_PP = 100.0 * CFG["oracle_epsilon"]
TUNE_SEEDS = list(range(TRAIN_SEED0, TRAIN_SEED0 + 20))
THRESHOLDS = (0.05, 0.1, 0.2, 0.3, 0.4)
FLOORS = (0.05, 0.1, 0.2)


def make_ctrl(spec):
    kind = spec[0]
    if kind == "fixed":
        return FixedController(spec[1])
    if kind == "rule":
        base, th, fl = spec[1], spec[2], spec[3]
        return SimpleRule(base, dict(base, outer="O-SPF", floor=fl), threshold=th)
    if kind == "toggle":
        base, th = spec[1], spec[2]
        return ToggleRule(base, dict(base, outer="O-SPF", floor=0.10), threshold=th)
    if kind == "slakeyed":
        base, th, fl = spec[1], spec[2], spec[3]
        return SlaKeyedRule(base, dict(base, outer="O-SPF", floor=fl), threshold=th)
    if kind == "feas":
        base, fl = spec[1], spec[2]
        return FeasibilityRule(base, dict(base, outer="O-SPF", floor=fl))
    if kind == "rl":
        from pl_rl import AgentController
        return AgentController(spec[1])
    raise ValueError(kind)


def job(args):
    name, spec, model, seed, split = args
    if spec[0] == "rl":
        import torch
        torch.set_num_threads(1)
    r = run(model, seed, make_ctrl(spec), split=split)
    m = compute(r)
    st = scenario_stats(r["cell"], r["records"])
    from pl_rl import window_stats
    recs = [x for x in r["records"] if x["t"] >= CFG["warmup_seconds"]]
    P = CFG["decision_period_s"]
    wins = [recs[i:i + P] for i in range(0, len(recs), P)]
    m["intervals_sla_fail"] = 100.0 * float(np.mean([window_stats(w)["sla_frac"] < 1.0 - 1e-12 for w in wins])) if wins else 0.0
    ser = [(rec["t"], rec["pipeline"], k, round(dd["tx"], 6), round(dd["srv"], 6), round(dd["drop_a"], 6), round(dd["drop_q"], 6),
            round(dd["delay"], 4)) for rec in r["records"] for k, dd in rec["flows"].items()]
    return name, model, seed, split, m, st, r["labels_used"], ser


def run_many(ctrls, seeds, splits, procs=24, series_path=None):
    import gzip
    jobs = [(n, s, m, sd, sp) for n, s in ctrls.items() for m in MODELS for sd in seeds for sp in splits]
    rows = []
    g = gzip.open(series_path, "wt", newline="") if series_path else None
    gw = csv.writer(g) if g else None
    if gw:
        gw.writerow(["controller", "traffic_model", "seed", "seen_or_unseen", "t", "pipeline", "flow", "offered_mbit", "delivered_mbit",
                     "dropped_admission_mbit", "dropped_queue_mbit", "mean_delay_ms"])
    with Pool(procs) as pool:
        for n, m, sd, sp, met, st, used, ser in pool.imap_unordered(job, jobs, chunksize=2):
            rows.append(dict(controller=n, traffic_model=m, regime=regime_of(m), seed=sd, seen_or_unseen=sp, **met, **st,
                             pipelines_used=" > ".join(used)))
            if gw:
                for x in ser:
                    gw.writerow((n, m, sd, sp) + x)
    if g:
        g.close()
    return pd.DataFrame(rows)


def oracle_rows(d, key=("traffic_model", "seed", "seen_or_unseen")):
    out = []
    for k, g in d.groupby(list(key)):
        best = g.sla_worst_flow.max()
        kept = g[g.sla_worst_flow >= best - EPS_PP - 1e-9]
        o = kept.sort_values(["be_delivered", "starvation_rate"], ascending=[False, True]).iloc[0]
        out.append(o)
    return pd.DataFrame(out)


def match_rates(d):
    """match rate of each design (controller) against the per-scenario oracle over the same set."""
    orc = oracle_rows(d).set_index(["traffic_model", "seed", "seen_or_unseen"])
    best = d.groupby(["traffic_model", "seed", "seen_or_unseen"]).sla_worst_flow.max()
    dd = d.join(best.rename("best"), on=["traffic_model", "seed", "seen_or_unseen"])
    dd = dd.join(orc.be_delivered.rename("obe"), on=["traffic_model", "seed", "seen_or_unseen"])
    dd["match"] = (dd.sla_worst_flow >= dd.best - EPS_PP - 1e-9) & (dd.be_delivered >= dd.obe - np.maximum(1.0, CFG["improvement_rule"]["min_relative"] * dd.obe))
    return dd.groupby("controller").match.mean().sort_values(ascending=False) * 100


def decision_pick(summary):
    """spec 6.5 on pooled means: SLA worst flow within eps of the best, then max BE, then min starvation."""
    best = summary.sla_worst_flow.max()
    kept = summary[summary.sla_worst_flow >= best - EPS_PP]
    return kept.sort_values(["be_delivered", "starvation_rate"], ascending=[False, True]).index[0]


def tune():
    os.makedirs(os.path.join(R, "csv"), exist_ok=True)
    t0 = time.time()
    fixed = run_many({l: ("fixed", p) for l, p in zip(MENU_LABELS, MENU)}, TUNE_SEEDS, ["seen"])
    fixed = fixed[[c for c in fixed.columns]]
    fixed.to_csv(os.path.join(R, "csv", "s6_tuning_fixed.csv"), index=False)
    mr = match_rates(fixed)
    winner = mr.index[0]
    spf = [l for l in mr.index if "O-SPF" in l]
    nostarve = spf[0]
    print("fixed-design match rates on TRAINING traffic:\n", mr.round(1).to_string(), f"\n({time.time() - t0:.0f}s)")
    base = MENU[MENU_LABELS.index(winner)]
    rules = {f"rule th={th:g} floor={fl:g}": ("rule", base, th, fl) for th in THRESHOLDS for fl in FLOORS}
    tr = run_many(rules, TUNE_SEEDS, ["seen"])
    tr.to_csv(os.path.join(R, "csv", "s6_tuning_rule.csv"), index=False)
    summ = tr.groupby("controller")[["sla_worst_flow", "be_delivered", "starvation_rate", "sla_mean_all"]].mean()
    pick = decision_pick(summ)
    print(summ.round(2).sort_values("sla_worst_flow", ascending=False).to_string(), "\npick:", pick)
    th, fl = rules[pick][2], rules[pick][3]
    choice = dict(fixed_winner=winner, fixed_winner_cfg=base, no_starvation_fixed=nostarve,
                  no_starvation_fixed_cfg=MENU[MENU_LABELS.index(nostarve)], rule_threshold=th, rule_floor=fl,
                  training_match_rates=mr.round(2).to_dict(), tuning_seeds=TUNE_SEEDS, tuning_split="seen",
                  selection="spec 6.5 decision rule on pooled training means", config_hash=config_hash({"s6": "tune", "menu": MENU_LABELS, "thresholds": THRESHOLDS, "floors": FLOORS, "seeds": TUNE_SEEDS}),
                  code_version=code_version())
    choice["tuning_grid"] = dict(thresholds=THRESHOLDS, floors=FLOORS, menu=MENU_LABELS)
    choice["config"] = CFG
    json.dump(choice, open(os.path.join(R, "csv", "s6_choice.json"), "w"), indent=1, default=str)
    for f_ in ("s6_tuning_fixed.csv", "s6_tuning_rule.csv"):
        x = pd.read_csv(os.path.join(R, "csv", f_)); x["config_hash"] = choice["config_hash"]
        for k, v in choice["code_version"].items():
            x[k] = v
        x.to_csv(os.path.join(R, "csv", f_), index=False)
    print(f"tuning done in {time.time() - t0:.0f}s")


def tune2():
    """Round 4, on TRAINING traffic only (split seen, seeds 1000-1019): (a) threshold of the reverting toggle rule on two
    bases (the fixed winner and Q2/full), chosen by the spec 6.5 rule; (b) RL model selection: the one checkpoint (of the
    5 training runs) that the spec 6.5 rule prefers on the training scenarios."""
    ch = json.load(open(os.path.join(R, "csv", "s6_choice.json")))
    q2full = MENU[MENU_LABELS.index("ADM-0|Q2/full|O-SP")]
    bases = {"fixed winner": ch["fixed_winner_cfg"], "Q2/full": q2full}
    ctrls = {f"toggle[{b}] th={th:g}": ("toggle", cfg, th) for b, cfg in bases.items() for th in THRESHOLDS}
    for p in sorted(glob.glob(os.path.join(AGENT_DIR, "ppo_chooser_s*.zip"))):
        ctrls["RL " + os.path.basename(p).replace(".zip", "")] = ("rl", p)
    d = run_many(ctrls, TUNE_SEEDS, ["seen"])
    h = config_hash({"s6": "tune2", "controllers": sorted(ctrls), "seeds": TUNE_SEEDS})
    d["config_hash"] = h
    for k, v in code_version().items():
        d[k] = v
    d.to_csv(os.path.join(R, "csv", "s6_tuning_toggle_rl.csv"), index=False)
    summ = d.groupby("controller")[["sla_worst_flow", "be_delivered", "starvation_rate"]].mean()
    print(summ.round(2).to_string())
    for b in bases:
        pick = decision_pick(summ[summ.index.str.startswith(f"toggle[{b}]")])
        ch[f"toggle_threshold[{b}]"] = ctrls[pick][2]
    rlpick = decision_pick(summ[summ.index.str.startswith("RL ")])
    ch["rl_selected"] = ctrls[rlpick][1]
    ch["tune2_config_hash"] = h
    ch["tune2_selection"] = "spec 6.5 decision rule on pooled training means (split seen, seeds 1000-1019)"
    json.dump(ch, open(os.path.join(R, "csv", "s6_choice.json"), "w"), indent=1, default=str)
    print("picked:", {k: v for k, v in ch.items() if k.startswith("toggle_threshold") or k == "rl_selected"})


def menu_fixed(seeds=None, out="menu_fixed.csv"):
    """All 32 menu designs as fixed controllers on the evaluation seeds, seen and unseen (round 5): the oracle and the
    best-fixed-per-stratum baselines of S6 are computed over exactly the menu the adaptive controllers choose from."""
    seeds = seeds or CFG["seeds"]
    d = run_many({l: ("fixed", p) for l, p in zip(MENU_LABELS, MENU)}, seeds, ["seen", "unseen"])
    h = config_hash({"s6": "menu_fixed", "menu": MENU_LABELS, "seeds": list(seeds)})
    d["config_hash"] = h
    for k, v in code_version().items():
        d[k] = v
    d.to_csv(os.path.join(R, "csv", out), index=False)
    print(f"menu fixed: {len(d)} runs -> {out} (config {h})")


EXTRA_TH = (0.0, 0.1, 0.25, 0.5)
EXTRA_FL = (0.01, 0.02, 0.05, 0.10)


def extra():
    """Round 7: stronger non-learned baselines for the infeasible-stratum trade-off. (1) SLA-keyed rule on Q2/full
    (floor on when the last interval had SLA misses above a threshold), (threshold, floor) tuned on TRAINING traffic
    (seen, seeds 1000-1019) by the 6.5 rule restricted to the infeasible scenarios with the in-profile guard; (2)
    feasibility-keyed rule (floor iff mean guaranteed demand > capacity), floor tuned the same way; (3) fixed
    Q2/full|O-SPF at floors 1, 2, 5 %. Evaluated on seeds 0-19 and 20-59, seen and unseen, against the best fixed design of
    the infeasible stratum and the model-selected RL."""
    from pl_stats import paired
    lab = dict(zip(MENU_LABELS, MENU))
    q2 = lab["ADM-0|Q2/full|O-SP"]
    pr = json.load(open(os.path.join(R, "csv", "s6_prereg.json")))
    # --- tuning on training traffic
    cand = {f"sla-keyed th={th:g} fl={fl:g}": ("slakeyed", q2, th, fl) for th in EXTRA_TH for fl in EXTRA_FL}
    cand.update({f"feasibility fl={fl:g}": ("feas", q2, fl) for fl in EXTRA_FL})
    cand["base " + pr["best_fixed_infeasible"]] = ("fixed", lab[pr["best_fixed_infeasible"]])
    tr = run_many(cand, TUNE_SEEDS, ["seen"])
    tr = tr[tr.feasibility == "infeasible"]
    b = tr[tr.controller == "base " + pr["best_fixed_infeasible"]].set_index(["traffic_model", "seed"]).sort_index()
    rows = []
    for c in cand:
        if c.startswith("base"):
            continue
        g = tr[tr.controller == c].set_index(["traffic_model", "seed"]).sort_index().loc[b.index]
        rows.append(dict(controller=c, sla_worst_flow=(g.sla_worst_flow - b.sla_worst_flow).mean(),
                         inprofile=(g.gaming_inprofile_delivery - b.gaming_inprofile_delivery).mean(),
                         be_delivered=(g.be_delivered - b.be_delivered).mean(), starvation_rate=(g.starvation_rate - b.starvation_rate).mean()))
    t = pd.DataFrame(rows).set_index("controller")
    t.to_csv(os.path.join(R, "csv", "s6_extra_tuning.csv"))
    ok = t[(t.sla_worst_flow >= -2.0) & (t.inprofile >= -2.0)]           # guards, then most best-effort (6.5 order)
    pick = {}
    for fam in ("sla-keyed", "feasibility"):
        f_ = ok[ok.index.str.startswith(fam)]
        pick[fam] = f_.sort_values(["be_delivered", "starvation_rate"], ascending=[False, True]).index[0] if len(f_) else None
    print("training (infeasible, vs best fixed):\n", t.round(2).to_string(), "\npicked:", pick)
    # --- evaluation
    ctrls = {"best fixed infeasible (" + pr["best_fixed_infeasible"] + ")": ("fixed", lab[pr["best_fixed_infeasible"]]),
             "RL, model-selected": ("rl", pr["rl_checkpoint"])}
    for fam, c in pick.items():
        if c:
            ctrls[f"{fam} rule, tuned ({c.split(' ', 1)[1]})"] = cand[c]
    for fl in (0.01, 0.02, 0.05):
        ctrls[f"fixed ADM-0|Q2/full|O-SPF floor {fl:g}"] = ("fixed", dict(q2, outer="O-SPF", floor=fl))
    out = []
    for seeds, tag in ((CFG["seeds"], "evaluation 0-19"), (CONFIRM_SEEDS, "fresh 20-59")):
        d = run_many(ctrls, seeds, ["seen", "unseen"])
        d["seed_set"] = tag
        out.append(d)
    d = pd.concat(out, ignore_index=True)
    h = config_hash({"s6": "extra", "picked": pick, "controllers": {k: str(v) for k, v in ctrls.items()}})
    d["config_hash"] = h
    for k, v in code_version().items():
        d[k] = v
    d.to_csv(os.path.join(R, "csv", "s6_extra_baselines.csv"), index=False)
    key = ["traffic_model", "seed"]
    rows = []
    base = "best fixed infeasible (" + pr["best_fixed_infeasible"] + ")"
    for (tag, sp), g in d[d.feasibility == "infeasible"].groupby(["seed_set", "seen_or_unseen"]):
        A = g[g.controller == base].set_index(key).sort_index()
        for c in ctrls:
            if c == base:
                continue
            B = g[g.controller == c].set_index(key).sort_index().loc[A.index]
            m, lo, hi, rel = paired(A.be_delivered.values, B.be_delivered.values)
            wf = paired(A.sla_worst_flow.values, B.sla_worst_flow.values)
            ip = paired(A.gaming_inprofile_delivery.values, B.gaming_inprofile_delivery.values)
            st = paired(A.starvation_rate.values, B.starvation_rate.values)
            passes = (m > 0) and (lo > 0) and rel >= 5.0 and wf[0] >= -2.0 and ip[0] >= -2.0
            rows.append(dict(seed_set=tag, set=sp, n=len(A), controller=c, baseline=base, be_diff=m, be_lo=lo, be_hi=hi, be_rel=rel,
                             worst_flow_diff=wf[0], worst_flow_lo=wf[1], inprofile_diff=ip[0], inprofile_lo=ip[1], inprofile_hi=ip[2],
                             starvation_diff=st[0], passes_claim_rule_with_guards=bool(passes), config_hash=h))
    out = pd.DataFrame(rows)
    out.to_csv(os.path.join(R, "csv", "s6_extra_tests.csv"), index=False)
    print(out[["seed_set", "set", "controller", "be_diff", "be_lo", "be_rel", "worst_flow_diff", "inprofile_diff", "passes_claim_rule_with_guards"]].round(2).to_string())


def h7():
    """Round 8: RL vs non-learned rules, head to head (s6_prereg_h7.json). Runs RL, the pre-registered SLA-keyed rule, the
    round-7 SLA-keyed rule, the spec simple rule, the tuned simple rule and the best fixed design on seeds 0-19 and 20-59
    (exploratory) and 60-99 (confirmatory); writes the paired RL - rule table per stratum and set and the H7-H9 verdicts."""
    from pl_stats import paired
    pr = json.load(open(os.path.join(R, "csv", "s6_prereg_h7.json")))
    p1 = json.load(open(os.path.join(R, "csv", "s6_prereg.json")))
    ch = json.load(open(os.path.join(R, "csv", "s6_choice.json")))
    lab = dict(zip(MENU_LABELS, MENU))
    sk = pr["sla_keyed_rule"]; sr = pr["spec_simple_rule"]
    ctrls = {"RL, model-selected": ("rl", pr["rl_checkpoint"]),
             "SLA-keyed rule (th=0.5, fl=0.1)": ("slakeyed", lab[sk["base"]], sk["threshold"], sk["floor"]),
             "SLA-keyed rule (th=0.1, fl=0.1)": ("slakeyed", lab[sk["base"]], 0.1, 0.1),
             "spec simple rule (th=0.2, fl=0.1)": ("rule", lab[sr["base"]], sr["threshold"], sr["floor"]),
             f"tuned simple rule (th={ch['rule_threshold']:g}, fl={ch['rule_floor']:g})": ("rule", lab[sr["base"]], ch["rule_threshold"], ch["rule_floor"]),
             "best fixed infeasible (" + p1["best_fixed_infeasible"] + ")": ("fixed", lab[p1["best_fixed_infeasible"]])}
    out = []
    for seeds, tag in ((CFG["seeds"], "evaluation 0-19"), (CONFIRM_SEEDS, "fresh 20-59"), (pr["seeds"], "confirmatory 60-99")):
        d = run_many(ctrls, seeds, ["seen", "unseen"]); d["seed_set"] = tag; out.append(d)
    d = pd.concat(out, ignore_index=True)
    h = config_hash({"s6": "h7", "prereg": pr, "controllers": {k: str(v) for k, v in ctrls.items()}})
    d["config_hash"] = h
    for k, v in code_version().items():
        d[k] = v
    d.to_csv(os.path.join(R, "csv", "s6_h7_runs.csv"), index=False)
    key = ["traffic_model", "seed"]
    rows = []
    for (tag, sp), g in d.groupby(["seed_set", "seen_or_unseen"]):
        for stratum in ("infeasible", "feasible", "all"):
            gg = g if stratum == "all" else g[g.feasibility == stratum]
            B = gg[gg.controller == "RL, model-selected"].set_index(key).sort_index()
            for c in ctrls:
                if c.startswith("RL"):
                    continue
                A = gg[gg.controller == c].set_index(key).sort_index().loc[B.index]
                r = dict(seed_set=tag, set=sp, stratum=stratum, n=len(B), rule=c, config_hash=h)
                for k in ("sla_worst_flow", "be_delivered", "starvation_rate", "gaming_inprofile_delivery", "sla_mean_gaming"):
                    m, lo, hi, rel = paired(A[k].values, B[k].values)          # RL minus rule
                    r.update({f"{k}_diff": m, f"{k}_lo": lo, f"{k}_hi": hi, f"{k}_rel": rel})
                wf, bel, ip = r["sla_worst_flow_diff"], r["be_delivered_lo"], r["gaming_inprofile_delivery_diff"]
                r["rule_eliminated_step1"] = bool(wf > 2.0 and r["sla_worst_flow_lo"] > 0)
                r["rl_beats_rule_on_be"] = bool(r["be_delivered_diff"] > 0 and bel > 0 and r["be_delivered_rel"] >= 5.0 and wf >= -2.0 and ip >= -2.0)
                r["rl_necessary_vs_rule"] = r["rule_eliminated_step1"] or r["rl_beats_rule_on_be"]
                rows.append(r)
    t = pd.DataFrame(rows)
    t.to_csv(os.path.join(R, "csv", "s6_h7_tests.csv"), index=False)
    conf = t[t.seed_set == "confirmatory 60-99"]
    names = {"H7": ("infeasible", "SLA-keyed rule (th=0.5, fl=0.1)"), "H8": ("infeasible", "spec simple rule (th=0.2, fl=0.1)"),
             "H9": ("feasible", "spec simple rule (th=0.2, fl=0.1)")}
    for hid, (st_, rule) in names.items():
        x = conf[(conf.stratum == st_) & (conf.rule == rule)]
        print(hid, st_, rule, "RL necessary on both sets:", bool(x.rl_necessary_vs_rule.all()),
              x[["set", "n", "sla_worst_flow_diff", "sla_worst_flow_lo", "sla_worst_flow_hi", "be_delivered_diff", "be_delivered_lo", "be_delivered_hi",
                 "gaming_inprofile_delivery_diff"]].round(2).to_string(index=False))


def evaluate():
    ch = json.load(open(os.path.join(R, "csv", "s6_choice.json")))
    base = ch["fixed_winner_cfg"]
    ctrls = {"fixed winner (" + ch["fixed_winner"] + ")": ("fixed", base),
             "no-starvation fixed (" + ch["no_starvation_fixed"] + ")": ("fixed", ch["no_starvation_fixed_cfg"]),
             f"simple rule (tuned: th={ch['rule_threshold']:g}, floor={ch['rule_floor']:g})": ("rule", base, ch["rule_threshold"], ch["rule_floor"])}
    if (ch["rule_threshold"], ch["rule_floor"]) != (0.2, 0.1):
        ctrls["simple rule (spec default: th=0.2, floor=0.1)"] = ("rule", base, 0.2, 0.1)
    for p in sorted(glob.glob(os.path.join(AGENT_DIR, "ppo_chooser_s*.zip"))):
        ctrls["RL agent " + os.path.basename(p).replace(".zip", "")] = ("rl", p)
    # round 4 baselines and model-selected RL (all chosen on training traffic by tune2)
    q2full = MENU[MENU_LABELS.index("ADM-0|Q2/full|O-SP")]
    ctrls["fixed ADM-0|Q2/full|O-SP"] = ("fixed", q2full)
    ctrls["fixed ADM-0|Q2/full|O-SPF"] = ("fixed", MENU[MENU_LABELS.index("ADM-0|Q2/full|O-SPF")])
    if "toggle_threshold[Q2/full]" in ch:
        ctrls[f"toggle rule on Q2/full (th={ch['toggle_threshold[Q2/full]']:g})"] = ("toggle", q2full, ch["toggle_threshold[Q2/full]"])
        ctrls[f"toggle rule on fixed winner (th={ch['toggle_threshold[fixed winner]']:g})"] = ("toggle", base, ch["toggle_threshold[fixed winner]"])
        ctrls["RL, model-selected (" + os.path.basename(ch["rl_selected"]).replace(".zip", "") + ")"] = ("rl", ch["rl_selected"])
    t0 = time.time()
    os.makedirs(os.path.join(R, "series"), exist_ok=True)
    d = run_many(ctrls, CFG["seeds"], ["seen", "unseen"], series_path=os.path.join(R, "series", "controllers_series.csv.gz"))
    extra = dict(s6="eval", controllers={k: str(v) for k, v in ctrls.items()}, reward=dict(P_SLA=P_SLA, P_STARVE=P_STARVE),
                 menu=MENU_LABELS, eval_seeds=CFG["seeds"], splits=["seen", "unseen"], choice=ch,
                 agent_sha256={os.path.basename(p): hashlib.sha256(open(p, "rb").read()).hexdigest()[:16]
                               for p in sorted(glob.glob(os.path.join(AGENT_DIR, "ppo_chooser_s*.zip")))})
    h = config_hash(extra)
    cv = code_version()
    json.dump(dict(config=CFG, extra=extra, config_hash=h, code_version=cv), open(os.path.join(R, "csv", "controllers.meta.json"), "w"),
              indent=1, default=str)
    d["config_hash"] = h
    for k, v in cv.items():
        d[k] = v
    d.to_csv(os.path.join(R, "csv", "controllers.csv"), index=False)
    print(f"eval done: {len(d)} runs in {time.time() - t0:.0f}s, config {h}")


GAMING_COST = ("sla_worst_flow", "gaming_delivery_ratio", "gaming_inprofile_delivery", "gaming_excess_delivery",
               "loss_gaming_queue", "gaming_delay_fail_p95", "gaming_delay_fail_p95_only", "be_delivered", "starvation_rate")


def gaming_cost(ctl_df, base_df, controller, baselines, key=("traffic_model", "seed", "seen_or_unseen")):
    """Round 6: the gaming-traffic cost of an adaptive controller in the infeasible stratum, vs each baseline, over all
    infeasible scenarios and over the subset in which the controller used the best-effort floor (O-SPF) at least once."""
    from pl_stats import paired
    key = list(key)
    rows = []
    for sp in ("seen", "unseen"):
        B0 = ctl_df[(ctl_df.controller == controller) & (ctl_df.seen_or_unseen == sp) & (ctl_df.feasibility == "infeasible")].set_index(key).sort_index()
        switched = B0.pipelines_used.str.contains("O-SPF")
        for bname in baselines:
            A0 = base_df[(base_df.controller == bname) & (base_df.seen_or_unseen == sp)].set_index(key).sort_index()
            for subset, idx in (("all infeasible", B0.index), ("controller used the floor", B0.index[switched.values])):
                if len(idx) < 3:
                    continue
                for k in GAMING_COST:
                    m, lo, hi, rel = paired(A0.loc[idx, k].values, B0.loc[idx, k].values)
                    rows.append(dict(set=sp, controller=controller, baseline=bname, subset=subset, n=len(idx), metric=k, diff=m,
                                     ci_lo=lo, ci_hi=hi, rel_pct=rel, baseline_mean=float(A0.loc[idx, k].mean()),
                                     controller_mean=float(B0.loc[idx, k].mean())))
    return pd.DataFrame(rows)


CONFIRM_SEEDS = list(range(20, 60))


def confirm():
    """Round 5: pre-registered confirmatory evaluation on FRESH scenario seeds 20-59 (never used before). Hypotheses,
    controllers, strata and baselines are fixed in results/PREREGISTRATION.md (read here from s6_prereg.json) before
    this runs; the claim rule is applied exactly as stated there."""
    pr = json.load(open(os.path.join(R, "csv", "s6_prereg.json")))
    lab = dict(zip(MENU_LABELS, MENU))
    ctrls = {"fixed winner (" + pr["fixed_winner"] + ")": ("fixed", lab[pr["fixed_winner"]]),
             "best fixed infeasible (" + pr["best_fixed_infeasible"] + ")": ("fixed", lab[pr["best_fixed_infeasible"]]),
             "no-starvation fixed (" + pr["no_starvation_fixed"] + ")": ("fixed", lab[pr["no_starvation_fixed"]]),
             "simple rule, tuned": ("rule", lab[pr["fixed_winner"]], pr["rule_threshold"], pr["rule_floor"]),
             "toggle rule on Q2/full": ("toggle", lab["ADM-0|Q2/full|O-SP"], pr["toggle_threshold"]),
             "RL, model-selected": ("rl", pr["rl_checkpoint"]),
             "fixed ADM-0|Q2/full|O-SP": ("fixed", lab["ADM-0|Q2/full|O-SP"])}      # round 6: equal-memory baseline for the cost table only
    d = run_many(ctrls, CONFIRM_SEEDS, ["seen", "unseen"])
    h = config_hash({"s6": "confirm", "prereg": pr, "seeds": CONFIRM_SEEDS})
    d["config_hash"] = h
    for k, v in code_version().items():
        d[k] = v
    d.to_csv(os.path.join(R, "csv", "controllers_confirm.csv"), index=False)
    from pl_stats import paired
    key = ["traffic_model", "seed"]
    rows = []
    for t in pr["tests"]:
        for sp in ("seen", "unseen"):
            A = d[(d.controller == t["baseline"]) & (d.seen_or_unseen == sp)].set_index(key).sort_index()
            if t["stratum"] != "all":
                A = A[A.feasibility == t["stratum"]]
            B = d[(d.controller == t["controller"]) & (d.seen_or_unseen == sp)].set_index(key).sort_index().loc[A.index]
            m, lo, hi, rel = paired(A[t["metric"]].values, B[t["metric"]].values)
            g, glo, ghi, _ = paired(A["sla_worst_flow"].values, B["sla_worst_flow"].values)
            better = (m > 0) if t["direction"] == "higher" else (m < 0)
            ok = better and (lo > 0 or hi < 0) and abs(rel) >= 5.0 and g >= -2.0
            rows.append(dict(test=t["id"], set=sp, stratum=t["stratum"], n=len(A), controller=t["controller"], baseline=t["baseline"],
                             metric=t["metric"], diff=m, ci_lo=lo, ci_hi=hi, rel_pct=rel, worst_flow_diff=g, worst_flow_ci_lo=glo,
                             worst_flow_ci_hi=ghi, passes_claim_rule=bool(ok), config_hash=h))
    out = pd.DataFrame(rows)
    out.to_csv(os.path.join(R, "csv", "s6_confirm_tests.csv"), index=False)
    gc = gaming_cost(d.assign(seen_or_unseen=d.seen_or_unseen), d, "RL, model-selected",
                     ["best fixed infeasible (" + pr["best_fixed_infeasible"] + ")", "fixed ADM-0|Q2/full|O-SP"], key=("traffic_model", "seed", "seen_or_unseen"))
    gc["config_hash"] = h
    gc.to_csv(os.path.join(R, "csv", "s6_confirm_gaming_cost.csv"), index=False)
    print(out[["test", "set", "n", "diff", "ci_lo", "ci_hi", "rel_pct", "worst_flow_diff", "passes_claim_rule"]].round(2).to_string())


COLS = [("sla_mean_all", "SLA mean %"), ("sla_mean_voice", "SLA voice %"), ("sla_mean_gaming", "SLA gaming %"),
        ("sla_worst_flow", "SLA worst flow %"), ("worst_flow_delivery_ratio", "worst flow delivered/entitled %"),
        ("be_delivered", "best-effort %"), ("starvation_rate", "starvation %"), ("switches", "switches / run"),
        ("gaming_delay_p95", "gaming p95 ms"), ("be_delay_p95", "best-effort p95 ms")]
PAIRED = ("sla_worst_flow", "sla_mean_voice", "sla_mean_gaming", "worst_flow_delivery_ratio", "be_delivered", "starvation_rate")
HIGHER_BETTER = {"sla_worst_flow": True, "sla_mean_voice": True, "sla_mean_gaming": True, "sla_mean_all": True,
                 "worst_flow_delivery_ratio": True, "be_delivered": True, "starvation_rate": False, "gaming_delay_p95": False,
                 "gaming_delay_p99": False, "be_delay_p95": False}
CLAIM_METRICS = ("sla_worst_flow", "sla_mean_voice", "sla_mean_gaming", "be_delivered", "starvation_rate", "gaming_delay_p95",
                 "be_delay_p95")


def claim_table(allc, fw, controllers, key):
    """Spec claim rule applied per set x stratum x regime x controller x metric, B = controller vs A = fixed winner.
    verdict: IMPROVES = better by >= 5 % relative with CI excluding 0 and worst-flow SLA not lower by > 2 pp (CI-mean);
             WORSE = worse with CI excluding 0 (any size); no claim = otherwise."""
    from pl_stats import paired
    rows = []
    regimes = {"all": None, **{r: ms for r, ms in CFG["regimes"].items()}}
    for sp in ("seen", "unseen"):
        for stratum in ("all", "feasible", "infeasible"):
            for reg, ms in regimes.items():
                A = allc[(allc.controller == fw) & (allc.seen_or_unseen == sp)].set_index(key).sort_index()
                if stratum != "all":
                    A = A[A.feasibility == stratum]
                if ms is not None:
                    A = A[A.index.get_level_values("traffic_model").isin(ms)]
                if len(A) < 5:
                    continue
                for c in controllers:
                    B = allc[(allc.controller == c) & (allc.seen_or_unseen == sp)].set_index(key).sort_index().loc[A.index]
                    dsla = paired(A["sla_worst_flow"].values, B["sla_worst_flow"].values)[0]
                    for k in CLAIM_METRICS:
                        m, lo, hi, rel = paired(A[k].values, B[k].values)
                        good = (m > 0) == HIGHER_BETTER[k]
                        excl = lo > 0 or hi < 0
                        if excl and good and abs(rel) >= 5.0 and dsla >= -2.0:
                            v = "IMPROVES"
                        elif excl and not good:
                            v = "WORSE"
                        else:
                            v = "no claim"
                        rows.append(dict(set=sp, stratum=stratum, regime=reg, n=len(A), controller=c, metric=k, diff=m, ci_lo=lo,
                                         ci_hi=hi, rel_pct=rel, sla_worst_diff=dsla, verdict=v))
    return pd.DataFrame(rows)


def decision_winner(allc, controllers, sp, stratum):
    """spec 6.5 on the stratum's means: worst-flow SLA within 2 pp of the best, then most best-effort, then least starvation."""
    g = allc[(allc.seen_or_unseen == sp) & (allc.controller.isin(controllers))]
    if stratum != "all":
        g = g[g.feasibility == stratum]
    m = g.groupby("controller")[["sla_worst_flow", "be_delivered", "starvation_rate", "be_delay_p95"]].mean()
    return decision_pick(m), m


def report():
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from pl_stats import boot_ci, paired, fmt
    d = pd.read_csv(os.path.join(R, "csv", "controllers.csv"))
    h = d.config_hash.iloc[0]
    fxm = pd.read_csv(os.path.join(R, "csv", "menu_fixed.csv"))          # all 32 menu designs, same scenarios (round 5)
    assert fxm.controller.nunique() == len(MENU_LABELS), "menu_fixed.csv must contain every menu design"
    orc = oracle_rows(fxm).assign(controller="oracle (best fixed menu design per scenario)")
    allc = pd.concat([d, orc[d.columns.intersection(orc.columns)]], ignore_index=True)
    allc.to_csv(os.path.join(R, "csv", "controllers_with_oracle.csv"), index=False)
    T = os.path.join(R, "tables"); F = os.path.join(R, "figures")
    order = list(dict.fromkeys(d.controller.tolist())) + ["oracle (best fixed menu design per scenario)"]
    rl = [c for c in order if c.startswith("RL agent")]
    rule = [c for c in order if c.startswith("simple rule (tuned")][0]
    lines = [f"# S6: adaptive controllers, seen vs unseen traffic (mean [95 % bootstrap CI over the {d.seed.nunique()} seeds x "
             f"{d.traffic_model.nunique()} traffic models = {d.groupby(['traffic_model','seed']).ngroups} scenarios per set])\n",
             f"Source: results/csv/controllers.csv (config {h}) + results/csv/fixed_seen.csv / fixed_unseen.csv for the oracle; "
             "script scripts/rl/pl_s6.py report. Seen and unseen scenarios are paired: same flows, mix and load; only the "
             "best-effort time shape differs (unseen = Pareto or Amazon Prime trace, never used in training or tuning).\n"]
    key = ["traffic_model", "seed", "seen_or_unseen"]
    fw = [c for c in order if c.startswith("fixed winner")][0]
    STRATA = (("all scenarios", None), ("feasible scenarios (mean voice+gaming demand <= capacity)", "feasible"),
              ("infeasible scenarios", "infeasible"))
    for sp in ("seen", "unseen"):
        for sname, sv in STRATA:
            sub = allc[(allc.seen_or_unseen == sp) & ((allc.feasibility == sv) if sv else True)]
            n = sub[sub.controller == fw].shape[0]
            lines.append(f"\n## {sp} traffic, {sname}: {n} scenarios\n\n| controller | " + " | ".join(nm_ for _, nm_ in COLS) + " |\n|" + "---|" * (len(COLS) + 1))
            for c in order:
                g = sub[sub.controller == c]
                lines.append(f"| {c} | " + " | ".join(fmt(*boot_ci(g[k].values), nd=(2 if k == "switches" else 1)) for k, _ in COLS) + " |")
    lines.append(f"\n## Paired differences, controller minus fixed winner ({fw}), same scenarios, mean [95 % CI] (relative %)\n")
    hdr = " | ".join(f"{dict(COLS)[k]} diff" for k in PAIRED)
    lines.append(f"| set | stratum | controller | {hdr} |\n|" + "---|" * (3 + len(PAIRED)))
    for sp in ("seen", "unseen"):
        for sname, sv in STRATA:
            A = allc[(allc.controller == fw) & (allc.seen_or_unseen == sp)].set_index(key).sort_index()
            if sv:
                A = A[A.feasibility == sv]
            for c in order:
                if c == fw:
                    continue
                B = allc[(allc.controller == c) & (allc.seen_or_unseen == sp)].set_index(key).sort_index().loc[A.index]
                cells = []
                for k in PAIRED:
                    m, lo, hi, rel = paired(A[k].values, B[k].values)
                    cells.append(f"{fmt(m, lo, hi, 2)} ({rel:+.1f} %)")
                lines.append(f"| {sp} | {sname.split(' (')[0]} | {c} | " + " | ".join(cells) + " |")
    # RL across training seeds: two-level bootstrap (resample training seeds, then scenarios), paired vs fixed winner
    lines.append(f"\n## RL agents pooled over their {len(rl)} training seeds vs fixed winner (two-level bootstrap: training seeds, then scenarios; "
                 "the CI includes training-seed variance)\n")
    lines.append("| set | metric | mean diff | 95 % CI | relative % | per-seed means |\n|---|---|---|---|---|---|")
    rng = np.random.default_rng(0)
    pooled_rows = []
    for sp, stratum in [(a_, b_) for a_ in ("seen", "unseen") for b_ in ("all", "feasible", "infeasible")]:
        A = allc[(allc.controller == fw) & (allc.seen_or_unseen == sp)].set_index(key).sort_index()
        if stratum != "all":
            A = A[A.feasibility == stratum]
        for k in PAIRED + ("gaming_delay_p95", "be_delay_p95"):
            M = np.array([allc[(allc.controller == c) & (allc.seen_or_unseen == sp)].set_index(key).sort_index().loc[A.index][k].values - A[k].values
                          for c in rl])                                           # seeds x scenarios
            bs = []
            for _ in range(CFG["bootstrap_resamples"]):
                si = rng.integers(0, M.shape[0], M.shape[0]); sj = rng.integers(0, M.shape[1], M.shape[1])
                bs.append(np.nanmean(M[np.ix_(si, sj)]))
            mu = float(np.nanmean(M)); base = float(np.nanmean(A[k].values))
            pooled_rows.append(dict(set=sp, stratum=stratum, metric=k, mean_diff=mu, ci_lo=float(np.percentile(bs, 2.5)), ci_hi=float(np.percentile(bs, 97.5)),
                                    rel_pct=100 * mu / base, per_seed_means=";".join(f"{x:.3f}" for x in np.nanmean(M, axis=1)),
                                    vs=fw, seeds=len(rl), config_hash=h))
            lines.append(f"| {sp} {stratum} | {dict(COLS).get(k, k)} | {mu:.2f} | [{np.percentile(bs, 2.5):.2f}, {np.percentile(bs, 97.5):.2f}] | "
                         f"{100 * mu / base:+.1f} | " + ", ".join(f"{x:.2f}" for x in np.nanmean(M, axis=1)) + " |")
    pd.DataFrame(pooled_rows).to_csv(os.path.join(R, "csv", "s6_pooled.csv"), index=False)
    # why seeds diverge: how often the gated reward carries no best-effort signal
    lines.append("\n## Share of 5 s intervals in which some voice/gaming flow-second missed its SLA (reward then carries no best-effort term)\n")
    lines.append("| set | controller | all | feasible | infeasible |\n|---|---|---|---|---|")
    iv_rows = []
    for sp in ("seen", "unseen"):
        for c in [fw] + rl:
            g = d[(d.controller == c) & (d.seen_or_unseen == sp)]
            iv_rows.append(dict(set=sp, controller=c, all=g.intervals_sla_fail.mean(), feasible=g[g.feasibility == "feasible"].intervals_sla_fail.mean(),
                                infeasible=g[g.feasibility == "infeasible"].intervals_sla_fail.mean(), config_hash=h))
            lines.append(f"| {sp} | {c} | {g.intervals_sla_fail.mean():.1f} | {g[g.feasibility == 'feasible'].intervals_sla_fail.mean():.1f} | "
                         f"{g[g.feasibility == 'infeasible'].intervals_sla_fail.mean():.1f} |")
    pd.DataFrame(iv_rows).to_csv(os.path.join(R, "csv", "s6_intervals.csv"), index=False)
    # claim rule per stratum x regime (round 3) + decision-rule winner per stratum
    ctab = claim_table(allc, fw, [c for c in order if c != fw], key)
    ctab["config_hash"] = h
    ctab.to_csv(os.path.join(R, "csv", "s6_claims.csv"), index=False)
    lines.append("\n## Claim rule per stratum and regime (controller vs fixed winner): every IMPROVES verdict\n")
    lines.append("Full table (all verdicts, all metrics): results/csv/s6_claims.csv. IMPROVES = better by >= 5 % relative, 95 % CI "
                 "excluding 0, worst-flow SLA not lower by more than 2 pp; tuning on training traffic only.\n")
    imp = ctab[ctab.verdict == "IMPROVES"]
    lines.append("| set | stratum | regime | n | controller | metric | diff [95 % CI] | relative % | worst-flow SLA diff |\n|---|---|---|---|---|---|---|---|---|")
    for _, r in imp.iterrows():
        lines.append(f"| {r.set} | {r.stratum} | {r.regime} | {r.n} | {r.controller} | {r.metric} | {r['diff']:.2f} [{r.ci_lo:.2f}, {r.ci_hi:.2f}] | "
                     f"{r.rel_pct:+.1f} | {r.sla_worst_diff:+.2f} |")
    # replication (round 4): IMPROVES on BOTH the seen and the unseen set for the same stratum/regime/controller/metric
    piv = ctab.pivot_table(index=["stratum", "regime", "controller", "metric"], columns="set", values="verdict", aggfunc="first")
    rep = piv[(piv.get("seen") == "IMPROVES") & (piv.get("unseen") == "IMPROVES")].reset_index()[["stratum", "regime", "controller", "metric"]]
    u = ctab[ctab.set == "unseen"].merge(rep, on=["stratum", "regime", "controller", "metric"])
    sn = ctab[ctab.set == "seen"].merge(rep, on=["stratum", "regime", "controller", "metric"])[["stratum", "regime", "controller", "metric", "diff", "rel_pct"]]
    rep_t = u.merge(sn, on=["stratum", "regime", "controller", "metric"], suffixes=("", "_seen"))
    rep_t["config_hash"] = h
    rep_t.to_csv(os.path.join(R, "csv", "s6_claims_replicated.csv"), index=False)
    lines.append(f"\n## Replicated claims: IMPROVES vs fixed winner on BOTH seen and unseen ({len(rep_t)} of {len(ctab) // 2} comparisons; results/csv/s6_claims_replicated.csv)\n")
    lines.append("| stratum | regime | controller | metric | unseen diff [95 % CI] (rel) | seen diff (rel) |\n|---|---|---|---|---|---|")
    for _, r in rep_t.iterrows():
        lines.append(f"| {r.stratum} | {r.regime} | {r.controller} | {r.metric} | {r['diff']:.2f} [{r.ci_lo:.2f}, {r.ci_hi:.2f}] ({r.rel_pct:+.1f} %) | "
                     f"{r.diff_seen:.2f} ({r.rel_pct_seen:+.1f} %) |")
    # best FIXED design per stratum (chosen after the fact on the evaluation scenarios by the 6.5 rule over the menu) and
    # every adaptive controller vs it -- does the gain need adaptation?
    from pl_stats import paired as _p
    bf_rows = []
    for sp in ("seen", "unseen"):
        fxs = fxm[fxm.seen_or_unseen == sp]
        for stratum, reg in (("all", None), ("feasible", None), ("infeasible", None), ("infeasible", "overload"), ("feasible", "overload")):
            g = fxs if stratum == "all" else fxs[fxs.feasibility == stratum]
            if reg:
                g = g[g.traffic_model.isin(CFG["regimes"][reg])]
            m = g.groupby("controller")[["sla_worst_flow", "be_delivered", "starvation_rate", "be_delay_p95"]].mean()
            best = decision_pick(m)
            A = g[g.controller == best].set_index(key).sort_index()
            for c in order:
                if c.startswith("oracle"):
                    continue
                B = allc[(allc.controller == c) & (allc.seen_or_unseen == sp)].set_index(key).sort_index().loc[A.index]
                for k in ("sla_worst_flow", "sla_mean_voice", "sla_mean_gaming", "be_delivered", "starvation_rate", "gaming_delay_p95",
                          "sla_worst_flow_p95delay", "sla_mean_gaming_p95delay", "gaming_delivery_ratio", "gaming_inprofile_delivery",
                          "gaming_excess_delivery", "loss_gaming_queue", "gaming_delay_fail_p95", "gaming_delay_fail_p95_only"):
                    mu, lo, hi, rel = _p(A[k].values, B[k].values)
                    bf_rows.append(dict(set=sp, stratum=stratum, regime=reg or "all", n=len(A), best_fixed=best, controller=c, metric=k,
                                        diff=mu, ci_lo=lo, ci_hi=hi, rel_pct=rel, config_hash=h))
    bf = pd.DataFrame(bf_rows)
    bf.to_csv(os.path.join(R, "csv", "s6_vs_best_fixed.csv"), index=False)
    lines.append("\n## Adaptive controllers vs the best FIXED menu design of each stratum (chosen after the fact by the 6.5 rule), key metrics\n")
    lines.append("Full table: results/csv/s6_vs_best_fixed.csv.\n")
    lines.append("| set | stratum | regime | best fixed | controller | worst-flow SLA diff | best-effort diff [95 % CI] | starvation diff [95 % CI] |\n|---|---|---|---|---|---|---|---|")
    for (sp, st_, rg, c), g in bf.groupby(["set", "stratum", "regime", "controller"], sort=False):
        if not (c.startswith("RL") or c.startswith("toggle") or c.startswith("simple") or "Q2/full" in c):
            continue
        gg = g.set_index("metric")
        lines.append(f"| {sp} | {st_} | {rg} | {gg.best_fixed.iloc[0]} | {c} | {gg.loc['sla_worst_flow', 'diff']:+.2f} | "
                     f"{gg.loc['be_delivered', 'diff']:+.2f} [{gg.loc['be_delivered', 'ci_lo']:.2f}, {gg.loc['be_delivered', 'ci_hi']:.2f}] | "
                     f"{gg.loc['starvation_rate', 'diff']:+.2f} [{gg.loc['starvation_rate', 'ci_lo']:.2f}, {gg.loc['starvation_rate', 'ci_hi']:.2f}] |")
    # gaming-traffic cost of the model-selected RL in the infeasible stratum (round 6)
    selc = [c for c in order if c.startswith("RL, model-selected")]
    if selc:
        bi = bf[(bf.stratum == "infeasible") & (bf.regime == "all")].best_fixed.iloc[0]
        gc = gaming_cost(allc, fxm, selc[0], [bi, "ADM-0|Q2/full|O-SP"])      # both baselines are menu designs
        gc["config_hash"] = h
        gc.to_csv(os.path.join(R, "csv", "s6_gaming_cost.csv"), index=False)
    # gaming p95 above the 50 ms budget, infeasible stratum (round 5)
    lines.append("\n## Infeasible scenarios with gaming p95 delay > 50 ms (per controller and the stratum's best fixed design)\n")
    lines.append("| set | controller | scenarios with gaming p95 > 50 ms | of |\n|---|---|---|---|")
    g95 = []
    for sp in ("seen", "unseen"):
        best_inf = bf[(bf.set == sp) & (bf.stratum == "infeasible") & (bf.regime == "all")].best_fixed.iloc[0]
        cand = [(c, allc[(allc.controller == c) & (allc.seen_or_unseen == sp)]) for c in order] + \
               [("best fixed: " + best_inf, fxm[(fxm.controller == best_inf) & (fxm.seen_or_unseen == sp)])]
        for c, g in cand:
            g = g[g.feasibility == "infeasible"]
            n50 = int((g.gaming_delay_p95 > 50.0).sum())
            g95.append(dict(set=sp, controller=c, n_over_50ms=n50, n=len(g), config_hash=h))
            lines.append(f"| {sp} | {c} | {n50} | {len(g)} |")
    pd.DataFrame(g95).to_csv(os.path.join(R, "csv", "s6_gaming_p95_over_budget.csv"), index=False)
    # headline per traffic model: model-selected RL vs the infeasible stratum's best fixed design
    sel = [c for c in order if c.startswith("RL, model-selected")]
    hm = []
    if sel:
        for sp in ("seen", "unseen"):
            best_inf = bf[(bf.set == sp) & (bf.stratum == "infeasible") & (bf.regime == "all")].best_fixed.iloc[0]
            A0 = fxm[(fxm.controller == best_inf) & (fxm.seen_or_unseen == sp) & (fxm.feasibility == "infeasible")].set_index(key).sort_index()
            B0 = allc[(allc.controller == sel[0]) & (allc.seen_or_unseen == sp)].set_index(key).sort_index().loc[A0.index]
            for m, idx in [("ALL", A0.index)] + [(m, A0.index[A0.index.get_level_values("traffic_model") == m])
                                                    for m in sorted(A0.index.get_level_values("traffic_model").unique())]:
                for k in ("sla_worst_flow", "be_delivered", "starvation_rate", "gaming_delay_p95"):
                    mu, lo, hi, rel = paired(A0.loc[idx, k].values, B0.loc[idx, k].values)
                    hm.append(dict(set=sp, traffic_model=m, n=len(idx), best_fixed=best_inf, controller=sel[0], metric=k, diff=mu,
                                   ci_lo=lo, ci_hi=hi, rel_pct=rel, config_hash=h))
        hm = pd.DataFrame(hm); hm.to_csv(os.path.join(R, "csv", "s6_headline_by_model.csv"), index=False)
        lines.append("\n## Headline per traffic model: model-selected RL minus best fixed design, infeasible scenarios (results/csv/s6_headline_by_model.csv)\n")
        lines.append("| set | traffic model | n | worst-flow SLA | best-effort | starvation | gaming p95 |\n|---|---|---|---|---|---|---|")
        for (sp, m), g in hm.groupby(["set", "traffic_model"], sort=False):
            gg = g.set_index("metric")
            f_ = lambda k: f"{gg.loc[k, 'diff']:+.2f} [{gg.loc[k, 'ci_lo']:.2f}, {gg.loc[k, 'ci_hi']:.2f}]"
            lines.append(f"| {sp} | {m} | {gg.n.iloc[0]} | {f_('sla_worst_flow')} | {f_('be_delivered')} | {f_('starvation_rate')} | {f_('gaming_delay_p95')} |")
    lines.append("\n## Spec 6.5 decision rule per stratum (controllers only; oracle excluded)\n")
    lines.append("| set | stratum | winner | its worst-flow SLA % | best-effort % | starvation % | best-effort p95 ms |\n|---|---|---|---|---|---|---|")
    ctrl_only = [c for c in order if not c.startswith("oracle")]
    for sp in ("seen", "unseen"):
        for st_ in ("all", "feasible", "infeasible"):
            w, m = decision_winner(allc, ctrl_only, sp, st_)
            r = m.loc[w]
            lines.append(f"| {sp} | {st_} | {w} | {r.sla_worst_flow:.1f} | {r.be_delivered:.1f} | {r.starvation_rate:.1f} | {r.be_delay_p95:.0f} |")
    # which menu entries each RL agent actually uses
    lines.append("\n## Pipelines chosen by each RL agent (share of runs using each pipeline at least once)\n")
    for c in rl:
        g = d[d.controller == c].pipelines_used.str.split(" > ")
        from collections import Counter
        cnt = Counter(p for L in g for p in set(L))
        lines.append(f"- {c}: " + ", ".join(f"{p} {100 * n / len(g):.0f} %" for p, n in cnt.most_common()))
    # difficulty check (G4)
    lines.append("\n## Difficulty check (G4): seen vs unseen scenario sets\n")
    lines.append("| set | mean rho | BE peak-to-mean | BE coefficient of variation | gaming peak-to-mean | oracle SLA worst flow % | oracle best-effort % | oracle starvation % |\n|---|---|---|---|---|---|---|---|")
    for sp in ("seen", "unseen"):
        g = allc[(allc.controller == order[0]) & (allc.seen_or_unseen == sp)]
        o = orc[orc.seen_or_unseen == sp]
        lines.append(f"| {sp} | {g.rho.mean():.3f} | {g.be_peak_to_mean.mean():.2f} | {g.be_cv.mean():.2f} | {g.gaming_peak_to_mean.mean():.2f} | "
                     f"{fmt(*boot_ci(o.sla_worst_flow.values))} | {fmt(*boot_ci(o.be_delivered.values))} | {fmt(*boot_ci(o.starvation_rate.values))} |")
    open(os.path.join(T, "s6_controllers.md"), "w").write("\n".join(lines) + "\n")
    # per traffic model (backup)
    bl = [f"# S6 per traffic model (backup), mean [95 % CI over {d.seed.nunique()} seeds]\n\nSource: results/csv/controllers_with_oracle.csv, config {h}, script scripts/rl/pl_s6.py report\n"]
    for sp in ("seen", "unseen"):
        for m in sorted(d.traffic_model.unique()):
            bl.append(f"\n## {sp}: {m}\n\n| controller | " + " | ".join(n for _, n in COLS) + " |\n|" + "---|" * (len(COLS) + 1))
            for c in order:
                g = allc[(allc.controller == c) & (allc.seen_or_unseen == sp) & (allc.traffic_model == m)]
                bl.append(f"| {c} | " + " | ".join(fmt(*boot_ci(g[k].values), nd=(2 if k == "switches" else 1)) for k, _ in COLS) + " |")
    open(os.path.join(T, "s6_per_model.md"), "w").write("\n".join(bl) + "\n")
    # Pareto plots
    for sp in ("seen", "unseen"):
        fig, ax = plt.subplots(figsize=(8.5, 6))
        g = allc[allc.seen_or_unseen == sp].groupby("controller")[["sla_worst_flow", "be_delivered", "starvation_rate"]].mean()
        sc = ax.scatter(g.sla_worst_flow, g.be_delivered, c=g.starvation_rate, cmap="viridis_r", s=90, edgecolor="k", vmin=0)
        for c, r in g.iterrows():
            ax.annotate(c.replace(" (best fixed menu design per scenario)", ""), (r.sla_worst_flow, r.be_delivered), fontsize=6.5,
                        xytext=(4, 3), textcoords="offset points")
        plt.colorbar(sc, label="starved seconds (%)")
        ax.set_xlabel("SLA satisfaction of the worst voice/gaming flow (% of flow-seconds meeting rate, delay, loss)")
        ax.set_ylabel("best-effort delivered (% of offered bytes)")
        ax.set_title(f"Adaptive vs fixed controllers, {sp} traffic (simulator, {d.groupby(['traffic_model','seed']).ngroups} scenarios)", fontsize=10)
        ax.grid(alpha=0.3); fig.tight_layout(); fig.savefig(os.path.join(F, f"s6_pareto_{sp}.png"), dpi=140); plt.close(fig)
    # training curves (backup)
    fig, ax = plt.subplots(figsize=(7, 4))
    for p in sorted(glob.glob(os.path.join(AGENT_DIR, "ppo_chooser_s*_curve.csv"))):
        c = pd.read_csv(p)
        ax.plot(c.timesteps, c.episode_reward.rolling(200, min_periods=1).mean(), label=os.path.basename(p).replace("_curve.csv", ""))
    ax.set_xlabel("training steps (5 s decisions)"); ax.set_ylabel("episode reward (rolling mean of 200)")
    ax.set_title("RL training reward (training traffic only; backup, not a result)", fontsize=10); ax.legend(fontsize=8); ax.grid(alpha=0.3)
    fig.tight_layout(); fig.savefig(os.path.join(F, "s6_training_curves.png"), dpi=140); plt.close(fig)
    print(open(os.path.join(T, "s6_controllers.md")).read())


if __name__ == "__main__":
    {"tune": tune, "tune2": tune2, "menu": menu_fixed, "eval": evaluate, "report": report, "confirm": confirm, "extra": extra, "h7": h7}[sys.argv[1]]()
