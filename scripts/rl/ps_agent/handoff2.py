#!/usr/bin/env python3
"""Handoff 11-14 Oct 2026 (second edition): professor summary first, then each work item with method, result, evidence;
corrections; decisions; files. Every number is read from a result file named next to it.
Output results/pktsched/handoff/HANDOFF_14OCT.{md,pdf} (+ vault copy)."""
import json
import os
import shutil
import sys
import time

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.dirname(HERE))
import ps_study3 as S                                              # noqa: E402

R = os.path.join(S.P.ROOT, "results", "pktsched")
OUT = os.path.join(R, "handoff")
VAULT = os.path.join(S.P.ROOT, "waterloo 5g thesis", "Packet scheduler study")
FN = S.full_name
SHORT = {"g0.70": "gaming 0.7", "g0.90": "gaming 0.9", "g1.10": "gaming 1.1", "m2x": "one flow at 2×", "m4x": "one flow at 4×",
         "mix-gaming-heavy-1.1": "gaming-heavy mix", "mix-be-heavy-1.1": "best-effort-heavy mix", "mix-voice-heavy-1.1": "voice-heavy mix"}


def J(*p):
    f = os.path.join(R, *p)
    return json.load(open(f)) if os.path.exists(f) else None


def pm(m, hw):
    return f"{m:+.2f} ± {hw:.2f}" if hw == hw else f"{m:+.2f}"


def missing(md, what):
    md.append(f"*Not available yet: {what}.*\n")


# ------------------------------------------------------------------------------------------------ professor summary
def sec_summary(md, D):
    md.append("## 1. Summary for the professor\n")
    md.append("What was asked on 9 October and where it stands. Final action space: 528 configurations (no EDF, user's decision of 14 Oct). Numbers are from the simulator (checked against the testbed) unless marked testbed.\n")
    rows = ["| question | answer | evidence |", "|---|---|---|"]
    A = D.get("v3")
    if A:
        pm_ = A["per_model"]
        fails = sum(1 for m in pm_ if pm_[m]["rows"]["baseline"]["fail"])
        rows.append(f"| For a fixed traffic model, does the configuration matter? | Yes: no single configuration is best at all 8 models (T4: {len(A['t4']['disjoint_pairs'])} pair(s) of models with disjoint best sets); the baseline fails the gate at {fails} of 8 | `theory/v4_analysis.json` |")
    P = D.get("p2b")
    if P:
        a = P["aggregate"]
        ag = [v for k, v in a.items() if k.startswith("agent+shield")]
        orc = a.get("best configuration per epoch (oracle, exhaustive)")
        bf = a.get("best single safe configuration in hindsight")
        if ag and orc and bf:
            rows.append(f"| Trained offline on shifting traffic, does the agent adapt, and how good is it? (simulator, 12 unseen mixes × 10 seeds) | Shielded agent seed 0 (chosen in advance for the live run): {a.get('agent+shield s0', ag[0])['mean_misses']:.2f} %; all 5 shielded seeds: {np.mean([x['mean_misses'] for x in ag]):.2f} % voice + gaming misses (range {min(x['mean_misses'] for x in ag):.2f}–{max(x['mean_misses'] for x in ag):.2f}), {np.mean([x['distinct_configs'] for x in ag]):.1f} distinct configurations over the 12 mixes, {sum(x['gate_failures'] for x in ag)} gate failures in {sum(x['runs'] for x in ag)} runs; per-mix best {orc['mean_misses']:.2f} %; best single safe configuration {bf['mean_misses']:.2f} %; baseline {a['baseline']['mean_misses']:.2f} % with {a['baseline']['gate_failures']} gate failures | `phase2c/phase2c_results.json` |")
    L = D.get("live_cont")
    if L and L.get("policies"):
        cells = []
        for p in L["policies"]:
            t = L["totals"][p]
            nm = "agent + shield" if p.startswith("agent") else ("baseline" if p.endswith("1pc|-|SP|FIFO|tail|none") else "best single safe configuration")
            nf = sum(1 for x in L["per_period"] if x[p]["whole"]["fail"])
            sc = float(np.mean([x[p]["whole"]["score"] for x in L["per_period"]]))
            cells.append(f"{nm}: voice {t['voice']:.2f} %, gaming {t['gaming']:.2f} %, best-effort {t['be_mbps']:.2f} Mbit/s, gate failed in {nf} of {len(L['per_period'])} periods, mean score {sc:.2f}")
        rows.append(f"| Left running on real traffic, how does it do? (testbed, one continuous hour per policy, identical traffic) | " + "; ".join(cells) + " | `live_cont/live_report.json` |")
    C = D.get("cov")
    if C:
        rows.append(f"| Can the simulator be trusted for the agent? (testbed) | Every scheduler setting run on real traffic: misses within {C['nonedf_gap']:.2f} pp outside plain EDF (EDF now removed); configurations ranked the same (rank correlation {min(C['rank']):.2f}–{max(C['rank']):.2f}). Caveat found on 14 Oct: with drop late the testbed is 0.5–2 pp worse, because the simulator scores delay before the packet's own transmission (about 0.6 ms); drop-when-full configurations agree within 0.2 pp | `testbed2/coverage_summary.json`, `confirm_summary.json`, `live_cont/gap_investigation.md` |")
    T5 = D.get("t5")
    if T5:
        tr = sum(x["safe_runs"] for x in T5.values()); tf = sum(x["safe_runs_failing_gate"] for x in T5.values())
        rows.append(f"| Can the agent be kept safe? | A shield derived from the delay bounds: {tf} of {tr} runs under allowed configurations break voice or starve best-effort | `theory/t5_v4_validation.json` |")
    K = D.get("cost2")
    if K:
        rows.append(f"| What does a complex pipeline cost? (testbed) | Baseline {K['baseline_ns']:.0f} ns of scheduler CPU per packet; every stage within {min(r['ratio'] for r in K['rows']):.2f}–{max(r['ratio'] for r in K['rows']):.2f}× of it, inside the run-to-run spread (median {K['median_spread_pct']:.1f} %): no stage measurably adds cost | `testbed2/cost2_summary.json` |")
    md += rows
    md.append("")


# ------------------------------------------------------------------------------------------------ the rest is filled below
def build():
    os.makedirs(OUT, exist_ok=True)
    D = dict(v3=J("theory", "v4_analysis.json"), p2b=J("phase2c", "phase2c_results.json"), t5=J("theory", "t5_v4_validation.json"),
             cost2=J("testbed2", "cost2_summary.json"), live=J("testbed2", "live_summary.json"), audit=J("testbed2", "audit", "audit_replay_after_fix.json"),
             cov_raw=J("testbed2", "coverage_summary.json"), cov_edfv=J("testbed2", "coverage_edfv_summary.json"),
             confirm=J("testbed2", "confirm_summary.json"), knn=J("phase2c", "knn_results.json"), live_cont=J("live_cont", "live_report.json"))
    if D["cov_raw"]:
        rows = D["cov_raw"]["rows"]
        ne = [abs(r["miss_tb"] - r["miss_sim"]) for r in rows if "|EDF|" not in r["cfg"]]
        D["cov"] = dict(nonedf_gap=float(np.mean(ne)), rank=[r["spearman"] for r in D["cov_raw"]["rank_agreement"]])
    md = ["# Handoff: the N3 scheduling pipeline and its agent, 11–14 October 2026\n",
          f"Tony Gerges and Ali Elaswad (supervisor Noura Limam). Built {time.strftime('%d %B %Y %H:%M')} from the result files; repo `open5gs-k8s-pcf`, branch `pipeline-freeze-2026-09`.\n"]
    sec_summary(md, D)
    import handoff2_sections as HS
    HS.all_sections(md, D)
    text = "\n".join(md)
    open(os.path.join(OUT, "HANDOFF_14OCT.md"), "w").write(text)
    import markdown
    try:
        from pl_explained import CSS
    except Exception:
        CSS = "body{font-family:Helvetica,Arial,sans-serif}"
    html = markdown.markdown(text, extensions=["tables"])
    css = CSS + " @page{size:A4 landscape;margin:13mm} body{font-size:8.6pt;line-height:1.35} h1{font-size:15pt} h2{font-size:11.5pt;margin-top:14pt} h3{font-size:10pt} table{font-size:6.9pt;border-collapse:collapse;width:100%} td,th{border:1px solid #d5d9e0;padding:2px 3px;vertical-align:top;text-align:left} th{background:#f2f4f7} img{max-width:100%}"
    from weasyprint import HTML
    pdf = os.path.join(OUT, "HANDOFF_14OCT.pdf")
    HTML(string=f"<html><head><meta charset='utf-8'><style>{css}</style></head><body>{html}</body></html>", base_url=OUT).write_pdf(pdf)
    shutil.copy(pdf, os.path.join(VAULT, "HANDOFF_14OCT.pdf"))
    print("handoff written:", pdf)


if __name__ == "__main__":
    build()
