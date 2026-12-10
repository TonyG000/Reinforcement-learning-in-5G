#!/usr/bin/env python3
"""report for workstream C phase 1: tables + figures + PDF (results/pktsched/agent1/REPORT_AGENT1.{md,pdf})"""
import csv
import glob
import json
import os
import re
import sys

import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt                                   # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.dirname(HERE))
import space as X                                                  # noqa: E402
import ps_study3 as S                                              # noqa: E402
import evalc as E                                                  # noqa: E402

FIG = os.path.join(X.OUT, "figures")
MODEL_NAME = {
    "g0.70": "gaming 0.7 of the link (4 calls, 8 equal gaming flows, best-effort tops up to 1.1)",
    "g0.90": "gaming 0.9 of the link (4 calls, 8 equal gaming flows, best-effort tops up to 1.1)",
    "g1.10": "gaming 1.1 of the link (4 calls, 8 equal gaming flows, best-effort 0.1)",
    "m2x": "one gaming flow at 2 × its guaranteed rate, 7 at 0.8 ×, 4 calls, best-effort tops up",
    "m4x": "one gaming flow at 4 × its guaranteed rate, 7 at 0.8 ×, 4 calls, best-effort tops up",
    "mix-gaming-heavy-1.1": "gaming-heavy mix at total 1.1 (4 calls, 8 gaming flows at 0.75 of the link together)",
    "mix-be-heavy-1.1": "best-effort-heavy mix at total 1.1 (4 calls, 4 gaming flows at 0.2 of the link together)",
    "mix-voice-heavy-1.1": "voice-heavy mix at total 1.1 on a 6 Mbit/s link (24 calls, 1 gaming flow at 0.25)",
}
SHORT = {"g0.70": "gaming 0.7", "g0.90": "gaming 0.9", "g1.10": "gaming 1.1", "m2x": "one flow at 2×", "m4x": "one flow at 4×",
         "mix-gaming-heavy-1.1": "gaming-heavy mix", "mix-be-heavy-1.1": "best-effort-heavy mix",
         "mix-voice-heavy-1.1": "voice-heavy mix"}
PALETTE = ["#3b6ea5", "#d1713b", "#4e9a5b", "#9b59b6", "#b8352f"]


def fmt_pm(m, hw):
    return f"{m:+.2f} ± {hw:.2f}"


def learning_curves(model, D, ranked_best_score):
    """true score (seeds 1-10) of the greedy configuration after every update, per training seed"""
    files = [f for f in sorted(glob.glob(os.path.join(X.OUT, f"train_{model}_s*.csv"))) if re.search(r"_s\d+\.csv$", f)]
    if not files:
        return None
    fig, ax = plt.subplots(1, 2, figsize=(9, 3.2))
    for i, f in enumerate(files):
        rows = list(csv.DictReader(open(f)))
        if not rows:
            continue
        upd = [int(r["update"]) for r in rows]
        sc, fl = [], []
        for r in rows:
            s = E.summ(D, r["greedy_cid"])
            sc.append(s["score"] if s else np.nan)
            fl.append(1.0 if (s and s["fail"]) else 0.0)
        seed = re.search(r"_s(\d+)\.csv$", f).group(1)
        ax[0].plot(upd, sc, color=PALETTE[i % 5], lw=1.2, label=f"training seed {seed}")
        ax[0].scatter([u for u, x in zip(upd, fl) if x], [s for s, x in zip(sc, fl) if x], color=PALETTE[i % 5], s=10, marker="x")
        ax[1].plot(upd, [float(r["entropy"]) for r in rows], color=PALETTE[i % 5], lw=1.2)
    ax[0].axhline(ranked_best_score, color="k", ls="--", lw=1, label="exhaustive optimum")
    ax[0].set_xlabel("PPO update (64 simulator runs each)")
    ax[0].set_ylabel("voice + gaming misses of the greedy pick, % (seeds 1–10)")
    ax[0].set_title(SHORT[model] + ": what the agent would pick", fontsize=10)
    ax[0].legend(fontsize=7, frameon=False)
    ax[1].set_xlabel("PPO update")
    ax[1].set_ylabel("policy entropy (nats)")
    ax[1].set_title("how sure the policy is", fontsize=10)
    for a in ax:
        a.spines[["top", "right"]].set_visible(False)
    fig.tight_layout()
    os.makedirs(FIG, exist_ok=True)
    p = os.path.join(FIG, f"lc_{model}.png")
    fig.savefig(p, dpi=150)
    plt.close(fig)
    return p


def main():
    cmp_ = json.load(open(os.path.join(X.OUT, "compare.json")))
    md = []
    md.append("# RL agent over the whole pipeline, phase 1 (fixed traffic): agent versus exhaustive optimum versus the v3 sweep\n")
    md.append(f"Built {__import__('time').strftime('%d %B %Y %H:%M')}. Simulator study; no testbed runs. Workstream C of the plan of 9 October 2026.\n")
    md.append("## Answer\n")
    ans = ["| traffic model | exhaustive optimum (seeds 1–10) | agent's pick (training seeds) | agent − optimum, misses pp (95 %) | agent equivalent to optimum? / to the sweep's winner? | v3 sweep's winner equivalent to optimum? |",
           "|---|---|---|---|---|---|"]
    for m in X.MODELS:
        if m not in cmp_:
            continue
        o = cmp_[m]
        best = o["optimum"]
        ag = o["agents"]
        picks = {}
        for a in ag:
            picks.setdefault(a["cid"], []).append(a)
        if ag:
            sc = sorted({round(a['summary']['score'], 2) for a in ag})
            a0 = ag[0]
            pick_txt = (f"{len(ag)} training seeds, {len(picks)} distinct configurations, misses {' / '.join(f'{x:.2f}' for x in sc)} %. "
                        f"Seed {a0['seed']}: {S.full_name(a0['cid'])}. Every pick is in the per-model table below.")
        else:
            pick_txt = "not trained yet"
        reg = "; ".join(fmt_pm(a["regret_pp"], a["regret_hw"]) for a in ag) or "–"
        eq = f"{sum(a['equivalent_to_optimum'] for a in ag)} of {len(ag)} / {sum(bool(a['equivalent_to_sweep']) for a in ag)} of {len(ag)}" if ag else "–"
        sw = o["sweep"]
        sw_txt = ("yes" if sw["equivalent_to_optimum"] else f"no ({fmt_pm(sw['regret_pp'], sw['regret_hw'])})") if sw else "not swept"
        ans.append(f"| {MODEL_NAME[m]} | {S.full_name(best['cid'])}; misses {best['summary']['score']:.2f} %, best-effort {best['summary']['be_mbps']:.2f} of {best['summary']['be_off']:.2f} Mbit/s | {pick_txt} | {reg} | {eq} | {sw_txt} |")
    md += ans
    md.append("")
    md.append("## Method\n")
    md.append(f"- **Action space.** Every stage of the pipeline, factorised as the v3 configuration id: queues per class and dispatch rule (8 choices), inner rule (3), outer rule and weights (5), order inside a queue (3), drop policy (4), token bucket (4). {len(X.all_cids())} distinct configurations (1 queue per class has no inner rule). The same set the v3 study drew its sweeps from.")
    md.append("- **Environment.** One step = one run of the v3 simulator (`scripts/rl/pktsched`) with the chosen configuration on one traffic pattern of the fixed traffic model; the pattern (seed) is drawn from seeds 11–40, which the v3 study never used. One-step episodes: the traffic model is fixed, so there is no state to carry.")
    md.append(f"- **Reward.** The v3 ranking rule as a number: −(voice miss % + gaming miss %), minus {E.__dict__.get('FAIL_PENALTY', 20)} if the run fails the gate (voice misses > 1 % or best-effort below 5 % of the link while backlogged), plus {0.4} × the fraction of offered best-effort delivered (the v3 tie-break). The penalty and the tie-break weight are our choices.")
    md.append("- **Agent.** PPO (stable-baselines3 2.9), multi-discrete policy, two hidden layers of 64, learning rate 1e-3, entropy bonus 0.005, 64 runs per update (8 parallel simulators, 8 runs each). Five training seeds per traffic model, a fixed budget of 100 updates (6 400 simulator runs) each. **Convergence** is judged afterwards by quality, not by identity: after every update the policy's greedy configuration is scored on the truth seeds 1–10. A run has *converged* when every pick of its last 25 updates has the same gate outcome and a score within 0.5 pp of its final pick (the identity may still flip among equals); it is *optimal* when those picks are all equivalent to the exhaustive optimum by the v3 rule. The update after which the picks stay on the plateau is the settling point.")
    md.append("- **Ground truth.** Every configuration was run on seeds 1–10 (the v3 test seeds) in the simulator: the exhaustive optimum is the top of the v3 ranking rule over all configurations. Agent, optimum and sweep winner are compared on these same ten patterns, paired, with the 95 % interval of the mean difference; two configurations are the same if they do not differ by the v3 rule (gap < 0.5 pp or interval covering 0, same gate outcome, best-effort within 0.1 Mbit/s).")
    md.append("- **The sweep's winner** is the top of the v3 rule over the configurations the v3 study simulated at that point (grid 1, grid 2, token-bucket and mix stages).")
    md.append("")
    md.append("## Per traffic model\n")
    for m in X.MODELS:
        if m not in cmp_:
            continue
        o = cmp_[m]
        D = E.load_truth(m)
        best = o["optimum"]
        md.append(f"### {SHORT[m]}: {MODEL_NAME[m]}\n")
        md.append(f"Configurations passing the gate on all ten seeds: {o['n_pass']} of {o['n_cfgs']}" +
                  (f" ({o['n_error']} the simulator refused)" if o["n_error"] else "") +
                  f". Configurations the v3 rule cannot tell from the optimum: {o['n_equivalent_to_optimum']} (of the top 400).")
        bl = o["baseline"]
        md.append(f"Baseline (strict priority, 1 queue per class, arrival order, drop when full, no bucket): rank {bl['rank']} of {o['n_cfgs']}, misses {bl['summary']['score']:.2f} %, {'fails the gate' if bl['summary']['fail'] else 'passes'}, best-effort {bl['summary']['be_mbps']:.2f} Mbit/s.\n")
        t = ["| who | configuration | gate | voice + gaming misses % | best-effort Mbit/s | rank of all | − optimum, pp (95 %) | settled at update |", "|---|---|---|---|---|---|---|---|"]
        t.append(f"| exhaustive optimum | {S.full_name(best['cid'])} | pass | {best['summary']['score']:.2f} | {best['summary']['be_mbps']:.2f} | 1 | – | – |")
        if o["sweep"]:
            sw = o["sweep"]
            t.append(f"| v3 sweep winner ({sw['n_sweep_cfgs']} configurations swept) | {S.full_name(sw['cid'])} | {'fail' if sw['summary']['fail'] else 'pass'} | {sw['summary']['score']:.2f} | {sw['summary']['be_mbps']:.2f} | {sw['rank']} | {fmt_pm(sw['regret_pp'], sw['regret_hw'])}{' (same)' if sw['equivalent_to_optimum'] else ''} | – |")
        for a in o["agents"]:
            s = a["summary"]
            t.append(f"| agent, training seed {a['seed']} ({'converged' if a['converged'] else 'not converged'}{', optimal' if a['optimal'] else ''}; {a['last25_equivalent']} of the last 25 picks equivalent to the optimum; {a['runs']} runs) | {S.full_name(a['cid'])} | {'fail' if s['fail'] else 'pass'} | {s['score']:.2f} | {s['be_mbps']:.2f} | {a['rank']} | {fmt_pm(a['regret_pp'], a['regret_hw'])}{' (same)' if a['equivalent_to_optimum'] else ''} | {a['plateau_update'] if a['plateau_update'] else 'never'} |")
        for a in o.get("variants", []):
            s = a["summary"]
            t.append(f"| sensitivity variant{a['variant'].replace('_ent03', ': entropy bonus 0.03')}, training seed {a['seed']} ({'converged' if a['converged'] else 'not converged'}{', optimal' if a['optimal'] else ''}; {a['runs']} runs) | {S.full_name(a['cid'])} | {'fail' if s['fail'] else 'pass'} | {s['score']:.2f} | {s['be_mbps']:.2f} | {a['rank']} | {fmt_pm(a['regret_pp'], a['regret_hw'])}{' (same)' if a['equivalent_to_optimum'] else ''} | {a['plateau_update'] if a['plateau_update'] else 'never'} |")
        md += t
        md.append("")
        pol = [a for a in o["agents"] if a.get("policy")]
        if pol:
            md.append("Where the trained policies ended up (probability the policy gives each choice, mean over training seeds; the optimum's choice in bold):")
            md.append("")
            bo = S.parse_cid(best["cid"])
            bchoice = {"queues+dispatch": bo["setup"], "inner rule": bo["inner"], "outer rule": bo["outer"] + ("-" + bo["wfq"] if bo["wfq"] else ""),
                       "order in queue": bo["order"], "drop policy": bo["drop"], "token bucket": bo["tb"]}
            for stage in X.STAGES:
                keys = list(pol[0]["policy"][stage])
                mean = {k: np.mean([a["policy"][stage][k] for a in pol]) for k in keys}
                cells = ", ".join((f"**{k} {v:.2f}**" if k == bchoice[stage] else f"{k} {v:.2f}") for k, v in mean.items())
                md.append(f"- {stage}: {cells}")
            md.append("")
        p = learning_curves(m, D, best["summary"]["score"])
        if p:
            md.append(f"![learning curve]({os.path.relpath(p, X.OUT)})\n")
            md.append(f"Figure: left, the true misses (seeds 1–10) of the configuration the policy would pick after each update, one line per training seed, crosses where that pick fails the gate; right, the policy's entropy (ln {len(X.all_cids())} ≈ {np.log(len(X.all_cids())):.2f} nats = uniform).\n")
        md.append("Top of the exhaustive ranking:\n")
        md.append("| rank | configuration | misses % | best-effort Mbit/s |")
        md.append("|---|---|---|---|")
        for i, (c, sc, fl, be) in enumerate(o["top10"][:6]):
            md.append(f"| {i + 1} | {S.full_name(c)} | {sc:.2f} | {be:.2f} |")
        md.append("")
    md.append("## What the comparison says\n")
    forced = [m for m in X.MODELS if m in cmp_ and cmp_[m]["optimum"]["summary"]["score"] < 0.005]
    sharp = [m for m in X.MODELS if m in cmp_ and cmp_[m]["optimum"]["summary"]["score"] >= 0.005]
    md.append(f"- **Where the configuration does not matter** ({', '.join(SHORT[m] for m in forced)}: the optimum has 0.00 % misses and hundreds to thousands of configurations tie with it), the agent lands on a configuration equivalent to the optimum and to the v3 sweep's winner in every training seed that has finished. That is the professor's question answered in the affirmative for the forced points: agent, sweep and exhaustive search agree.")
    md.append(f"- **Where the configuration matters** ({', '.join(SHORT[m] for m in sharp)}), the agent agrees with the **sweep**, not with the exhaustive optimum. At gaming 0.9 all five seeds, and at 1.1 four of five, converge to the same plateau: a **token bucket per class at the sum of its guaranteed rates**, under either strict priority or WFQ-GBR. The class bucket drops exactly the gaming traffic above the class's guarantee, so the misses are the same number in every seed (6.17 % at 0.9, 18.21 % at 1.1: the share above the guarantee) and the gate is always passed; the agent found a configuration whose reward is deterministic. The v3 sweep's winner at these points is not distinguishable from the agent's plateau by the v3 rule. The fifth seed at 1.1 settled late (update 76) on a whole-link bucket under WFQ with delay-budget weights, which **fails the voice gate on one of the ten test seeds** (voice 1.13 % missed): 1 of the 40 picks fails the v3 gate, and it is the one trained at the hardest point. Settling was slowest there (5 to 92 updates against at most 11 at 0.9 and at most 6 everywhere else).")
    md.append("- **The exhaustive optimum at those points is a narrow niche that neither the sweep nor the agent reached**: earliest deadline first across classes, kept from collapsing voice by an early-drop policy (CoDel at gaming 0.9, drop-late at 1.1), with per-packet dispatch and oldest head of line. Only 4 of 5 280 configurations are equivalent to it at gaming 0.9 and 2 at 1.1. It needs three or four stages set jointly; one-factor-at-a-time sweeps cannot find it because EDF across classes without the right drop policy fails the voice gate (v3 excluded it for that reason), and the agent cannot find it because EDF without CoDel earns the fail penalty on most of its early samples, so the policy's probability of EDF falls to 0.000 before the combination is ever tried (the end-state probabilities above). A higher entropy bonus (0.03, the sensitivity variant) did not change this.")
    md.append("- **Convergence.** 39 of the 40 runs converged by the quality criterion (the fortieth, gaming 1.1 seed 3, was still moving between two equally good plateaus at update 100). Pick quality reached its plateau within the first 1–6 updates at the forced points and 1–11 at gaming 0.9, and stayed there for the rest of the 100 updates; the identity of the pick keeps flipping among configurations that tie, which is why the pilot's early-stopping rule on pick identity was dropped (its two pilot runs are kept in `pilot/`). Policy entropy fell from 8.6 nats (uniform) to about 1–3.")
    md.append("- **For the paper.** The agent reproduces the human sweep from scratch in 6 400 simulator runs per traffic model and finds the same load-dependent rule (strict priority below the guarantee, protect best-effort above it); the exhaustive search shows that a better configuration exists at the knife-edge points and that it is an interaction effect. Phase 2 (changing traffic) should start from the plateau configurations, not from the niche: the niche's voice safety depends on one drop policy.")
    md.append("")
    md.append("## Choices nobody asked for (flagged)\n")
    md.append("- The simulator, not the testbed, is the environment (the v3 report documents its agreement with the testbed: 0.44 pp mean miss-rate gap, the five check configurations matched). Testbed confirmation of the picks needs a short plan first.")
    md.append("- The WFQ weights are the three v3 mappings, not free numbers, so the agent's action set equals the sweep's.")
    md.append("- Fail penalty 20 pp and best-effort tie-break weight 0.4 pp in the reward.")
    md.append("- Convergence judged by quality over the last 25 of 100 updates (picks equivalent to the optimum by the v3 rule); five training seeds per model.")
    md.append("- The eight traffic models: the four v3 grid points where the configuration mattered (gaming 0.7, 0.9, 1.1 of the link; one flow at 2× and 4×) and three v3 mixes at total 1.1, which the v3 study found forced (every configuration alike); for those the agent only has to find a passing configuration.")
    open(os.path.join(X.OUT, "REPORT_AGENT1.md"), "w").write("\n".join(md))
    # pdf
    import markdown
    try:
        from pl_explained import CSS
    except Exception:
        CSS = "body{font-family:Helvetica,Arial,sans-serif;font-size:9.5pt;line-height:1.35}"
    html = markdown.markdown("\n".join(md), extensions=["tables"])
    css = CSS + " @page{size:A4 landscape;margin:14mm} body{font-size:8.5pt} h1{font-size:14pt} h2{font-size:11pt} h3{font-size:10pt} table{font-size:6.8pt;border-collapse:collapse;width:100%} td,th{border:1px solid #d5d9e0;padding:2px 3px;vertical-align:top;text-align:left} th{background:#f2f4f7} img{max-width:100%}"
    from weasyprint import HTML
    HTML(string=f"<html><head><meta charset='utf-8'><style>{css}</style></head><body>{html}</body></html>", base_url=X.OUT).write_pdf(
        os.path.join(X.OUT, "REPORT_AGENT1.pdf"))
    print("report written")


if __name__ == "__main__":
    main()
