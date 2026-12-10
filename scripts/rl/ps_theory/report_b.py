#!/usr/bin/env python3
"""Workstream B report: T1 bounds (formulas, checks against the simulator), T2 feasibility map, T3 reduction lemma (v3
evidence), T4 adaptation witnesses (exhaustive truth). Output results/pktsched/theory/REPORT_THEORY.{md,pdf}"""
import csv
import json
import os
import sys
import time
from collections import defaultdict

import numpy as np
import pandas as pd
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt                                   # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.dirname(HERE))
sys.path.insert(0, os.path.join(os.path.dirname(HERE), "ps_agent"))
import ps_study3 as S                                              # noqa: E402

OUT = os.path.join(S.P.ROOT, "results", "pktsched", "theory")
FIG = os.path.join(OUT, "figures")
PAL = {"SP": "#3b6ea5", "WFQ_gbr": "#d1713b"}
RULE = {"SP": "strict priority", "WFQ_gbr": "WFQ, weights from guaranteed rates"}
SHORT = {"g0.70": "gaming 0.7", "g0.90": "gaming 0.9", "g1.10": "gaming 1.1", "m2x": "one flow at 2×", "m4x": "one flow at 4×",
         "mix-gaming-heavy-1.1": "gaming-heavy mix", "mix-be-heavy-1.1": "best-effort-heavy mix",
         "mix-voice-heavy-1.1": "voice-heavy mix", "mix-balanced-1.1": "balanced mix"}


def fig_t2():
    d = pd.read_csv(os.path.join(OUT, "t2_map.csv"))
    d = d[d.scn.str.startswith("g") & (d["class"] == "gaming")]
    d["load"] = d.scn.str[1:].astype(float)
    fig, ax = plt.subplots(1, 2, figsize=(9, 3.4), sharey=True)
    for k, (assump, title) in enumerate([("trace", "no policing: the traffic's own burst at the guaranteed rate"),
                                          ("bucket:one frame", "per-flow token bucket at the guaranteed rate, depth one frame")]):
        for rule in ("SP", "WFQ_gbr"):
            x = d[(d.assumption == assump) & (d.rule == rule)].sort_values("load")
            y = x.bound_ms_worst_seed.clip(upper=400)
            ax[k].plot(x.load, y, "o-", color=PAL[rule], ms=4, lw=1.3, label=RULE[rule])
        ax[k].axhline(50, color="k", ls="--", lw=1, label="gaming delay budget 50 ms")
        ax[k].axvline(0.88, color="grey", ls=":", lw=1)
        ax[k].text(0.885, 300, "8 × guaranteed rate\n= 0.88 of the link", fontsize=7, color="grey")
        ax[k].set_xlabel("gaming offered load, fraction of the link")
        ax[k].set_title(title, fontsize=9)
        ax[k].spines[["top", "right"]].set_visible(False)
    ax[0].set_ylabel("T1 bound on gaming queueing delay, ms (worst of 10 seeds; cut at 400)")
    ax[0].legend(fontsize=7, frameon=False)
    fig.tight_layout()
    os.makedirs(FIG, exist_ok=True)
    p = os.path.join(FIG, "t2_map.png")
    fig.savefig(p, dpi=150)
    plt.close(fig)
    return p


def fig_t1():
    d = pd.read_csv(os.path.join(OUT, "t1_sweep.csv"))
    d = d[d["class"] == "gaming"]
    order = ["one frame", "4 frames", "0.1 s of GFBR", "zero-loss (v3)"]
    fig, ax = plt.subplots(1, 3, figsize=(10, 3.2), sharey=True)
    for k, scn in enumerate(["g0.70", "g0.80", "g0.90"]):
        for j, rule in enumerate(("SP", "WFQ_gbr")):
            x = d[(d.scn == scn) & (d.rule == rule)]
            mx = [x[x.depth_name == n].d_max_ms.max() for n in order]
            bd = [x[x.depth_name == n].bound_ms.iloc[0] for n in order]
            pos = np.arange(len(order)) + (j - 0.5) * 0.36
            ax[k].bar(pos, mx, width=0.34, color=PAL[rule], label=f"measured maximum, {RULE[rule]}")
            ax[k].scatter(pos, np.minimum(bd, 130), marker="_", s=260, color=PAL[rule], linewidths=2.2,
                          label=f"T1 bound, {RULE[rule]}" if k == 0 else None)
        ax[k].axhline(50, color="k", ls="--", lw=1)
        ax[k].set_xticks(range(len(order)))
        ax[k].set_xticklabels(["1 frame", "4 frames", "0.1 s", "zero-loss"], fontsize=7)
        ax[k].set_title(f"gaming {scn[1:]} of the link", fontsize=9)
        ax[k].set_ylim(0, 130)
        ax[k].spines[["top", "right"]].set_visible(False)
    ax[0].set_ylabel("gaming queueing delay, ms")
    ax[0].legend(fontsize=6.5, frameon=False, loc="upper center", bbox_to_anchor=(1.7, -0.18), ncol=2)
    fig.text(0.5, 0.0, "per-flow token-bucket depth per gaming flow (bounds above 130 ms drawn at 130)", ha="center", fontsize=8)
    fig.tight_layout()
    p = os.path.join(FIG, "t1_sweep.png")
    fig.savefig(p, dpi=150, bbox_inches="tight")
    plt.close(fig)
    return p


def t1_tables():
    d = pd.read_csv(os.path.join(OUT, "t1_sweep.csv"))
    g = d[d["class"] == "gaming"].groupby(["scn", "depth_name", "rule"]).agg(
        bound=("bound_ms", "first"), dmax=("d_max_ms", "max"), holds=("d_max_ms", lambda s: 0), lost=("lost_pct", "mean"),
        late=("late_pct", "mean")).reset_index()
    holds = d[d["class"] == "gaming"].assign(h=lambda x: x.d_max_ms <= x.bound_ms).groupby(["scn", "depth_name", "rule"]).h.sum()
    rows = ["| gaming load | bucket depth per flow | outer rule | T1 bound, ms | largest measured delay, ms (10 seeds) | bound held, seeds | gaming lost %, mean | gaming late %, mean |",
            "|---|---|---|---|---|---|---|---|"]
    order = ["one frame", "4 frames", "0.1 s of GFBR", "zero-loss (v3)"]
    for scn in ["g0.70", "g0.80", "g0.90"]:
        for n in order:
            for rule in ("SP", "WFQ_gbr"):
                r = g[(g.scn == scn) & (g.depth_name == n) & (g.rule == rule)].iloc[0]
                rows.append(f"| {scn[1:]} | {n} | {RULE[rule]} | {r.bound:.1f} | {r.dmax:.1f} | {int(holds[(scn, n, rule)])} of 10 | {r.lost:.2f} | {r.late:.2f} |")
    return rows


def t1_check_table():
    p = os.path.join(OUT, "t1_check.csv")
    if not os.path.exists(p):
        return ["(t1_check.csv not built yet)"]
    d = pd.read_csv(p)
    d = d[d.bucket == "none"]
    rows = ["| traffic model | outer rule | class | burst of the trace at the guaranteed rate, kB (worst seed) | burst bound, ms (worst seed) | buffer cap, ms | effective bound = min, ms | largest measured delay, ms | bound held, seeds | lost %, mean |", "|---|---|---|---|---|---|---|---|---|---|"]
    for (m, rule, c), x in d.groupby(["model", "rule", "class"], sort=False):
        stable = x.stable.all()
        held = x.bound_holds.astype(str).eq("True").sum()
        bb = f"{x.bound_ms.max():.1f}" if stable else "none (rate above the guaranteed share)"
        rows.append(f"| {SHORT.get(m, m)} | {RULE[rule]} | {c} | {x.sigma_kB_trace.max():.0f} | {bb} | {x.buffer_cap_ms.max():.1f} | {x.effective_bound_ms.max():.1f} | {x.d_max_ms.max():.1f} | {held} of {len(x)} | {x.lost_pct.mean():.2f} |")
    return rows


def t2_table():
    d = pd.read_csv(os.path.join(OUT, "t2_map.csv"))
    rows = ["| traffic model | assumption | gaming bound under strict priority, ms | gaming bound under WFQ-GBR, ms | voice bound SP / WFQ-GBR, ms | feasible: SP / WFQ-GBR |", "|---|---|---|---|---|---|"]
    for scn in d.scn.unique():
        for assump in ("trace", "bucket:one frame"):
            x = d[(d.scn == scn) & (d.assumption == assump)]
            def b(rule, c):
                r = x[(x.rule == rule) & (x["class"] == c)].iloc[0]
                return r
            gs, gw, vs, vw = b("SP", "gaming"), b("WFQ_gbr", "gaming"), b("SP", "voice"), b("WFQ_gbr", "voice")
            f = lambda r: ("∞" if not r.stable else f"{r.bound_ms_worst_seed:.1f}")
            feas = lambda r1, r2: ("yes" if (r1.feasible and r2.feasible) else "no")
            rows.append(f"| {SHORT.get(scn, 'gaming ' + scn[1:])} | {assump.replace('bucket:', 'per-flow bucket, depth ')} | {f(gs)} | {f(gw)} | {f(vs)} / {f(vw)} | {feas(gs, vs)} / {feas(gw, vw)} |")
    return rows


def main():
    os.makedirs(FIG, exist_ok=True)
    md = []
    md.append("# Theory for the N3 scheduling pipeline: delay bounds (T1), feasibility map (T2), reduction lemma (T3), adaptation is necessary (T4), safety shield (T5)\n")
    md.append(f"Built {time.strftime('%d %B %Y %H:%M')}. Workstream B of the plan of 9 October 2026. Every number comes from the v3 simulator (`scripts/rl/pktsched`) on the v3 traffic patterns, seeds 1–10; the scripts are `scripts/rl/ps_theory/t1.py`, `t1_sweep.py`, `t1_check.py`, `t2.py`, `t4.py`, `t5.py`, `t5_sample.py`.\n")
    md.append("## Answer\n")
    md.append("- **T1.** With each class's traffic bounded by a burst σ and a rate ρ, the queueing delay of a guaranteed class is bounded by (σ of the class + bursts of the classes served before it + one packet) / (link rate − rates of the classes served before it) under strict priority, and by σ / (its share of the link) + a small fixed latency under WFQ. Checked against 120 simulator runs with per-flow token buckets of four depths and against the unpoliced runs: the bound held in every run. It is loose by a factor of three to five with a one-frame bucket, as worst-case bounds are.")
    md.append("- **T2.** Without policing, the gaming class has a finite bound only while it offers less than the sum of its guaranteed rates (8 × 2.2 = 17.6 Mbit/s, 0.88 of the link); the bound stays inside the 50 ms budget up to about 0.7 of the link under strict priority and 0.6 under WFQ-GBR, and explodes above 0.88. With a per-flow bucket of one frame the bound is 47 ms under strict priority at every load (feasible) and 52 ms under WFQ-GBR (not quite), at the price of the loss the bucket causes (2.9 % at 0.7, 14 % at 0.9). Deeper buckets give bounds far above the budget; there the class buffer (one delay budget at the link rate) is what caps the delay, and misses turn into loss.")
    md.append("- **T3.** With first-in-first-out queues and oldest-head-of-line as the inner rule, the service order equals one queue per class; the v3 simulator found per-packet dispatch with oldest head of line indistinguishable from one queue per class at every grid point (equivalence classes of the v3 study). Per-flow queues change only where drops fall.")
    md.append("- **T4.** No configuration is best at all 8 traffic models; 9 pairs of models have disjoint best sets (witness table below), and the price of keeping one configuration everywhere is in the matrix.")
    md.append("- **T5.** A shield derived from T1 that guarantees both gate conditions. On every exhaustive run and on 960 sampled phase-2 runs, no shield-safe configuration failed the gate. Its price is the EDF niche at gaming 0.9 and 1.1 (+3.10 and +1.64 pp); elsewhere about zero.\n")
    md.append("## T1: the bounds\n")
    md.append("Model. The link has rate C and largest packet L (1 514 bytes). The traffic of class c over any interval of length t is at most σ_c + ρ_c t (an arrival envelope: σ_c is the burst, ρ_c the rate). For a flow behind a two-colour token bucket of rate r and depth D, the green traffic has envelope D + r t exactly; a class of n such flows has σ_c = n D, ρ_c = n r. Without a bucket we measure the trace's own envelope at ρ_c = Σ guaranteed rates: σ_c(ρ) = max over intervals of (bytes sent − ρ × length). Delay is from arrival to the start of transmission, as the simulator measures it.\n")
    md.append("Strict priority (classes served in fixed order, non-preemptive). Class p sees a rate-latency service curve with rate C − Σ_H ρ_h and latency (Σ_H σ_h + L) / (C − Σ_H ρ_h), H the classes before it. Hence")
    md.append("> **D_p ≤ (σ_p + Σ_H σ_h + L) / (C − Σ_H ρ_h)**, valid when ρ_p + Σ_H ρ_h < C.\n")
    md.append("Weighted fair queueing (start-time fair queueing, Goyal, Vin and Cheng 1996, a latency-rate server, Stiliadis and Varma 1998). Class c with share w_c is guaranteed rate R_c = w_c C with latency L / R_c + (N − 1) L / C, N the number of classes. Hence")
    md.append("> **D_c ≤ σ_c / R_c + L / R_c + (N − 1) L / C**, valid when ρ_c ≤ R_c.\n")
    md.append("Buffer. A class buffer of B_c bytes adds the cap D_c ≤ B_c / (rate of the service curve) for the packets it keeps; packets beyond the buffer are lost, not delayed. In v3 the class buffer is one delay budget at the link rate, which is why the measured maxima below sit just under 50 ms whenever the bound is far above it.\n")
    md.append("Both bounds follow from the rate-latency theorem of network calculus (Cruz 1991; Le Boudec and Thiran 2001, Theorem 1.4.2): delay ≤ horizontal distance between the arrival curve σ + ρ t and the service curve R [t − T]⁺, which is σ / R + T when ρ ≤ R.\n")
    md.append("### Check 1: controlled bursts (per-flow token bucket at the guaranteed rate, 1 queue per class, arrival order, drop when full)\n")
    md += t1_tables()
    md.append("")
    p = fig_t1()
    md.append(f"![t1]({os.path.relpath(p, OUT)})\n")
    md.append("Figure 1. Largest gaming queueing delay over 10 seeds (bars) against the T1 bound (dashes) for four bucket depths, three loads, two outer rules. The one-frame bucket is the only depth whose bound fits the 50 ms budget; deeper buckets leave the class buffer as the real cap.\n")
    md.append("### Check 2: the unpoliced runs of the exhaustive study, bound from the trace's own burst\n")
    md += t1_check_table()
    md.append("")
    md.append("## T2: feasibility map\n")
    md.append("A configuration is feasible for a traffic model when every guaranteed class's T1 bound is within its delay budget (voice 100 ms, gaming 50 ms) and the stability condition holds. The map below uses the worst seed's burst. Best-effort has no bound (it is served from what remains).\n")
    p = fig_t2()
    md.append(f"![t2]({os.path.relpath(p, OUT)})\n")
    md.append("Figure 2. T1 bound on the gaming delay against the gaming load (8 equal flows, 4 calls, best-effort topping up to 1.1 of the link). Left: no policing, burst measured on the traffic itself at the guaranteed rate; the bound exists only below 0.88 of the link, where the class's rate exceeds its guarantee. Right: per-flow bucket of one frame; the bound is flat because the bucket fixes the burst, and the load only changes how much the bucket drops.\n")
    md += t2_table()
    md.append("")
    md.append("What the map says about the v3 crossover. v3 found strict priority best up to gaming 0.8 of the link and borderline at 0.9 (best-effort at the 5 % gate), WFQ-GBR above. The map says: below 0.88 strict priority gives the gaming class the whole link minus voice, and its bound is the smallest of all rules; above 0.88 no deterministic promise exists for gaming at all, so the choice of rule is no longer about keeping gaming's promise but about who loses, which is exactly the regime in which v3's ranking switched to WFQ-GBR (best-effort protected by its weight). The bound is conservative: the measured maxima at 0.7 are 9 ms under strict priority and 46 ms under WFQ-GBR against bounds of 48 and 54 ms.\n")
    md.append("## T3: reduction lemma\n")
    md.append("Claim. Within one class, with first-in-first-out order inside each queue and the inner rule 'oldest head of line', the packet served next is always the oldest packet of the class, whatever the dispatch rule, so the service order equals that of one FIFO queue per class. Proof: the oldest packet of the class is at the head of its queue (FIFO), and oldest-head-of-line picks the queue whose head is oldest, which is that packet. Consequently the per-class delay sequence is identical; what changes is the drop pattern, because each queue has its own share of the class buffer (per-flow queues drop the bursting flow's packets instead of everyone's).\n")
    md.append("Evidence. The v3 simulator's equivalence classes (`results/pktsched/v3/grid1_sim_classes.json`, 10 points × 10 seeds): one queue per class with strict priority is indistinguishable from 4 queues per class with per-packet dispatch (round robin or join-the-shortest-queue) and oldest head of line; the same holds under WFQ-GBR. Per-flow assignment differs from one queue only in where the drops fall (v3 report, stage 2), and the total class buffer did not grow with the queue count (gaming 88 packets, split 22 per queue).\n")
    md.append("## T4: adaptation is necessary\n")
    tp = os.path.join(OUT, "t4_witnesses.json")
    if os.path.exists(tp):
        T = json.load(open(tp))
        md.append("Claim. At constant total load, no single configuration is both feasible and best for best-effort across all traffic shapes. Proof by witnesses: two traffic models whose sets of best configurations (not distinguishable from the exhaustive optimum by the v3 rule, seeds 1–10) are disjoint.\n")
        md.append(f"Configurations best at every one of the {len(T['optimum'])} traffic models: **{T['n_best_everywhere']}**.\n")
        md.append("| traffic model | exhaustive optimum | configurations equivalent to it |")
        md.append("|---|---|---|")
        for m, c in T["optimum"].items():
            md.append(f"| {SHORT.get(m, m)} | {S.full_name(c)} | {T['best_set_sizes'][m]} |")
        md.append("")
        md.append("Disjoint pairs (witnesses): " + ("; ".join(f"{SHORT.get(p['a'], p['a'])} vs {SHORT.get(p['b'], p['b'])}" for p in T["disjoint_pairs"]) or "none") + ".\n")
        md.append("Price of a fixed configuration: each row keeps the optimum of one traffic model and pays, at every other model, the paired difference in voice + gaming misses against that model's optimum (pp, 95 % interval); 'fails' = fails the gate there.\n")
        models = list(T["optimum"])
        md.append("| fixed = optimum of ↓, evaluated at → | " + " | ".join(SHORT.get(m, m) for m in models) + " |")
        md.append("|---|" + "---|" * len(models))
        for a in models:
            cells = []
            for b in models:
                x = T["price_of_fixing"][a][b]
                if x is None:
                    cells.append("–")
                else:
                    cells.append(("fails; " if x["fails"] else "") + f"{x['regret_pp']:+.2f} ± {x['hw']:.2f}")
            md.append(f"| {SHORT.get(a, a)} | " + " | ".join(cells) + " |")
        md.append("")
    else:
        md.append("(t4_witnesses.json not built yet: needs the full exhaustive truth)\n")
    md.append("## T5: a safety shield for the agent, derived from T1\n")
    v5 = os.path.join(OUT, "t5_validation.json")
    s5 = os.path.join(OUT, "t5_phase2_sample.json")
    md.append("Claim. For traffic whose voice flows conform to their envelope (voice is constant bit rate), a configuration that passes the checks below meets both conditions of the v3 gate: voice within its 100 ms budget with no voice loss to policing, and best-effort at least 5 % of the link in every 0.5 s window in which it is backlogged.\n")
    md.append("- The outer rule is strict priority or WFQ, both latency-rate servers (T1). Earliest deadline first across classes has no latency-rate guarantee for voice, so it is excluded.")
    md.append("- Voice's T1 bound is at most 100 ms. Under strict priority it is (σ_v + L) / C. Under WFQ with voice share w_v it is σ_v / R_v + L / R_v + 2 L / C with R_v = w_v C, and needs ρ_v ≤ R_v.")
    md.append("- There is no whole-link token bucket. A shared bucket can drop voice because of other classes' bursts, and T1 covers only traffic that passes the bucket.")
    md.append("- Best-effort gets at least 5 %. WFQ guarantees best-effort its weight, and all three v3 mappings give at least 5 % unless the guaranteed rates exceed the link. Under strict priority the higher classes must be policed (bucket per flow or per class, rate ρ_H, depth σ_H). Over any window τ they then take at most σ_H + ρ_H τ, so best-effort keeps 5 % in every window of the gate's length (τ = 0.5 s) if and only if σ_H ≤ τ (0.95 C − ρ_H).")
    md.append("- **Shield.** An unsafe action is replaced by the nearest safe one: EDF becomes WFQ with guaranteed-rate weights; a whole-link bucket becomes a per-class bucket; strict priority without a per-flow or per-class bucket gets a per-class bucket. If the result is still unsafe, the shield tries WFQ with guaranteed-rate, then delay-budget, then priority-level weights. Every returned configuration is checked.\n")
    md.append("How it was checked, and two errors the checks caught:\n")
    md.append("1. **First version: unsound.** It lacked the burst condition. On the exhaustive phase-1 runs, 664 runs at gaming 0.9 and 2 640 at 1.1 failed the gate under shield-safe configurations. All of them were best-effort starved under strict priority with per-flow buckets, whose depth is 1.86 MB per gaming flow. Adding the σ_H condition fixed it.")
    md.append("2. **Second version: an unchecked fallback.** On phase-2 mixes whose guaranteed rates exceed the link, the fallback (WFQ with guaranteed-rate weights) gave voice less than its rate. Sampling 240 shielded runs found 8 failures. Replacing the fallback with the checked search fixed it.\n")
    if os.path.exists(v5):
        V = json.load(open(v5))
        md.append("Final version, on every exhaustive phase-1 run (5 280 configurations × 10 seeds per traffic model):\n")
        md.append("| traffic model | shield-safe configurations | runs under safe configurations failing the gate | unsafe configurations that fail the gate | price of safety: best safe − optimum, pp (95 %) |")
        md.append("|---|---|---|---|---|")
        tot_r = tot_f = 0
        for m, x in V.items():
            tot_r += x["safe_runs"]; tot_f += x["safe_runs_failing_gate"]
            md.append(f"| {SHORT.get(m, m)} | {x['n_safe']} of {x['n_safe'] + x['n_unsafe']} | {x['safe_runs_failing_gate']} of {x['safe_runs']} | {x['unsafe_cfgs_failing']} of {x['n_unsafe']} | {x['price_of_safety_pp']:+.2f} ± {x['price_hw']:.2f}{' (same as optimum)' if x['best_safe_equivalent_to_optimum'] else ''} |")
        md.append(f"\n**{tot_f} of {tot_r} runs under shield-safe configurations fail the gate.** Safety costs nothing measurable except at gaming 0.9 and 1.1, where the shield excludes the EDF niche: +3.10 and +1.64 pp.\n")
    if os.path.exists(s5):
        Q = json.load(open(s5))
        b = Q["by_status"]
        md.append(f"On the phase-2 training mixes: {Q['n']} uniformly random configurations on random mixes and seeds. Of these, {b['safe']['runs']} were already safe ({b['safe']['failing']} failed the gate), {b['shielded']['runs']} were shielded ({b['shielded']['failing']} failed), and {b['infeasible']['runs']} had no safe variant. Without the shield, {Q['raw_unshielded_failures']} of the same {Q['n']} configurations failed the gate, {Q['raw_unsafe_failures']} of them among the {Q['raw_unsafe']} the shield had flagged.\n")
    md.append("## Related work (checked 11 October 2026)\n")
    md.append("- Network calculus and rate-latency servers: Cruz, 'A calculus for network delay' (IEEE Trans. IT 1991); Le Boudec and Thiran, *Network Calculus* (Springer 2001); Stiliadis and Varma, 'Latency-rate servers' (IEEE/ACM ToN 1998) — WFQ, virtual clock, SCFQ, WRR, DRR are all latency-rate servers, which is what makes the single WFQ bound above apply to our start-time fair queueing. Goyal, Vin and Cheng, 'Start-time fair queueing' (SIGCOMM 1996) gives the latency used here.")
    md.append("- Network calculus for configuring time-sensitive networks: 'Improved Network Calculus Delay Bounds in Time-Sensitive Networks' ([arXiv 2204.10906](https://arxiv.org/pdf/2204.10906)), and the WRR bounds under constrained cross-traffic ([arXiv 2202.08381](https://arxiv.org/pdf/2202.08381)). These configure shapers and schedulers from bounds, as T2/T5 propose, but for fixed industrial flows, not for a changing traffic shape.")
    md.append("- Shielded reinforcement learning: Alshiekh et al., 'Safe reinforcement learning via shielding' (AAAI 2018); Könighofer et al., 'Shields for safe reinforcement learning' ([TU Graz](https://pure.tugraz.at/ws/portalfiles/portal/93576031/Shields_for_Safe_Reinforcement_Learning.pdf)); action masking for safe RL in configurable non-stationary environments (October 2025). T5 (mask the agent with the T2 map) is a shield whose safety specification is a network-calculus feasibility set; we found no prior work with that combination (two searches, not a systematic review).")
    md.append("")
    md.append("## Choices nobody asked for (flagged)\n")
    md.append("- The WFQ latency term uses the start-time-fair-queueing form L / R_c + (N − 1) L / C; a tighter per-implementation constant exists but changes the bounds by at most 2 ms here.")
    md.append("- The unpoliced check measures the burst on the traffic itself at the guaranteed rate; that is a description of the trace, not a guarantee — only the bucketed rows are guarantees.")
    md.append("- Bucket depths in the controlled check: one frame (13.9 kB), four frames, 0.1 s of the guaranteed rate, and the v3 zero-loss depth; voice buckets one packet deep (voice is constant-rate).")
    md.append("- The feasibility criterion is the worst seed's burst over seeds 1–10, i.e. the bound covers the traffic patterns we have, not all possible traffic.")
    open(os.path.join(OUT, "REPORT_THEORY.md"), "w").write("\n".join(md))
    import markdown
    try:
        from pl_explained import CSS
    except Exception:
        CSS = "body{font-family:Helvetica,Arial,sans-serif;font-size:9.5pt;line-height:1.35}"
    html = markdown.markdown("\n".join(md), extensions=["tables", "fenced_code"])
    css = CSS + " @page{size:A4;margin:16mm} body{font-size:9pt} h1{font-size:14pt} h2{font-size:11.5pt} h3{font-size:10pt} table{font-size:7pt;border-collapse:collapse;width:100%} td,th{border:1px solid #d5d9e0;padding:2px 3px;vertical-align:top;text-align:left} th{background:#f2f4f7} img{max-width:100%} pre{font-size:8pt;background:#f6f7f9;padding:4px}"
    from weasyprint import HTML
    HTML(string=f"<html><head><meta charset='utf-8'><style>{css}</style></head><body>{html}</body></html>", base_url=OUT).write_pdf(os.path.join(OUT, "REPORT_THEORY.pdf"))
    print("theory report written")


if __name__ == "__main__":
    main()
