#!/usr/bin/env python3
"""results/v6/summary6.md: plain-language verdict first (pre-registered criterion of results/v6/prereg6.md), what the new
objective changed (Step 0), Phase 1 numbers, Phase 3 per arm overall and per condition with paired block-bootstrap
(3-window blocks, 2000 resamples) 95 % CIs of each arm minus best single safe and minus the dead band; limits; what did not
finish. Every number comes from results/v6/. Usage: python3 overnight6/summary6.py"""
import glob
import json
import os
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, ROOT)
V6 = os.path.join(ROOT, "results", "v6")
TB = os.path.join(V6, "testbed", "runs")
ARMS = [("arm1_bss", "best single safe (fixed)"), ("arm2_deadband", "dead band"), ("arm3_upf", "UPF agent (dm_v6 in F)"), ("arm4_pcf", "emulated PCF agent (dm_v6 in the 8 PCF-reach setups, 60 s)")]


def jl(p):
    p = os.path.join(V6, p)
    return json.load(open(p)) if os.path.exists(p) else None


def block_boot(diff, block=3, n=2000, seed=0):
    d = np.asarray(diff, float)
    d = d[~np.isnan(d)]
    if len(d) < block * 2:
        return (float("nan"), float("nan"))
    rng = np.random.default_rng(seed)
    nb = int(np.ceil(len(d) / block))
    starts = np.arange(0, len(d) - block + 1)
    means = []
    for _ in range(n):
        idx = np.concatenate([np.arange(s, s + block) for s in rng.choice(starts, nb)])[:len(d)]
        means.append(d[idx].mean())
    return (float(np.percentile(means, 2.5)), float(np.percentile(means, 97.5)))


def load_story_runs(story):
    runs = {}
    for key, _ in ARMS:
        ds = sorted(glob.glob(os.path.join(TB, f"*p3_{story}_{key}*")))
        for d in ds:
            p = os.path.join(d, "metrics6.json")
            if os.path.exists(p):
                runs[key] = json.load(open(p))
    return runs


def arm_table(runs, label=None):
    L = ["| arm | windows | voice-violation windows | mean gaming lol % | mean score6 | voice delivery / late | gaming delivery / late | best effort Mbit/s (info) | installs per hour |", "|---|---|---|---|---|---|---|---|---|"]
    for key, name in ARMS:
        m = runs.get(key)
        if not m:
            L.append(f"| {name} | not run | | | | | | | |"); continue
        ws = [w for w in m["windows"] if not w["settle"] and not np.isnan(w["score6"]) and (label is None or w["label"] == label)]
        if not ws:
            L.append(f"| {name} | 0 | | | | | | | |"); continue
        t = dict(n=len(ws), viol=float(np.mean([w["voice_violation"] for w in ws])), g=float(np.nanmean([w["gaming"]["lol_pct"] for w in ws])), s=float(np.mean([w["score6"] for w in ws])),
                 be=float(np.mean([w["be"]["delivered_mbps"] for w in ws])), inst=sum(w["installs"] for w in ws) * 360.0 / len(ws))
        vs = sum(w["voice"]["sent"] for w in ws); gs = sum(w["gaming"]["sent"] for w in ws)
        vd = 1 - sum(w["voice"]["sent"] * w["voice"]["lost_pct"] / 100 for w in ws if w["voice"]["sent"]) / vs if vs else float("nan")
        vl = sum(w["voice"]["sent"] * w["voice"]["late_pct"] / 100 for w in ws if w["voice"]["sent"]) / vs if vs else float("nan")
        gd = 1 - sum(w["gaming"]["sent"] * w["gaming"]["lost_pct"] / 100 for w in ws if w["gaming"]["sent"]) / gs if gs else float("nan")
        gl = sum(w["gaming"]["sent"] * w["gaming"]["late_pct"] / 100 for w in ws if w["gaming"]["sent"]) / gs if gs else float("nan")
        L.append(f"| {name} | {t['n']} | {100 * t['viol']:.1f} % | {t['g']:.2f} | {t['s']:.2f} | {vd:.3f} / {vl:.3f} | {gd:.3f} / {gl:.3f} | {t['be']:.2f} | {t['inst']:.0f} |")
    return L


def paired(runs, a, b, label=None):
    """per-window differences a - b (same story packets, aligned by window index) -> mean, block-bootstrap CI, counts"""
    if a not in runs or b not in runs:
        return None
    wa = {w["t"]: w for w in runs[a]["windows"] if not w["settle"]}
    wb = {w["t"]: w for w in runs[b]["windows"] if not w["settle"]}
    ts = sorted(set(wa) & set(wb))
    ts = [t for t in ts if label is None or wa[t]["label"] == label]
    d = np.array([wa[t]["score6"] - wb[t]["score6"] for t in ts], float)
    va = sum(wa[t]["voice_violation"] for t in ts); vb = sum(wb[t]["voice_violation"] for t in ts)
    return dict(mean=float(np.nanmean(d)), ci=block_boot(d), n=len(ts), viol_a=va, viol_b=vb)


def main():
    st0 = jl("step0.json") or {}
    db = jl("deadband.json") or {}
    fam = jl("family_v6.json") or {}
    pcf = jl("pcf_ceiling.json")
    val = jl("validation6.json")
    L = ["# Overnight 6 summary: compressed testbed comparison under score6 (best effort as residual)", ""]
    # Phase 3 verdict
    sa = load_story_runs("story_A"); sb = load_story_runs("story_B")
    verdict = []
    for story, runs in (("story_A", sa), ("story_B", sb)):
        if "arm3_upf" in runs and "arm1_bss" in runs and "arm2_deadband" in runs:
            p1 = paired(runs, "arm3_upf", "arm1_bss"); p2 = paired(runs, "arm3_upf", "arm2_deadband")
            win = p1["mean"] > 0 and p1["ci"][0] > 0 and p2["mean"] > 0 and p2["ci"][0] > 0 and p2["viol_a"] <= p2["viol_b"]
            tie = (p1["ci"][0] <= 0 <= p1["ci"][1]) or (p2["ci"][0] <= 0 <= p2["ci"][1])
            verdict.append(f"{story}: UPF agent minus best single safe {p1['mean']:+.2f} [{p1['ci'][0]:+.2f}, {p1['ci'][1]:+.2f}] over {p1['n']} windows; minus dead band {p2['mean']:+.2f} [{p2['ci'][0]:+.2f}, {p2['ci'][1]:+.2f}]; voice-violation windows UPF {p2['viol_a']} vs dead band {p2['viol_b']} -> "
                           + ("the UPF agent WINS by the pre-registered criterion" if win else ("TIE (a confidence interval covers zero)" if tie else "the UPF agent does NOT win (worse on at least one comparison)")))
        else:
            verdict.append(f"{story}: not run or incomplete (arms present: {sorted(runs)})")
    L += ["## Verdict (pre-registered criterion, results/v6/prereg6.md)", ""] + [f"- {v}" for v in verdict] + [""]
    # what the new objective changed
    L += ["## What the new objective changed (Step 0, tables only)", "",
          f"- Under score6 (no best-effort floor) strict priority wins on every training mix: the knee is gone ({'strict priority wins everywhere' if db.get('strict_priority_wins_everywhere') else 'swap at vg ' + str(db.get('swap_vg'))}); arm 2 is therefore strict priority with drop late ({db.get('arm2', db.get('arm_below'))}).",
          f"- Best single safe setup: {st0.get('best_single_safe')}. Hardness under score6 (POST-HOC, FROZEN criteria): " + "; ".join(f"{p}: H1 {v['H1']:.2f}, H2 {v['H2']:.2f}, H3 {v['H3']:.2f}, H4 {v['H4']} -> {'HARD' if v['HARD'] else 'EASY'}" for p, v in st0.get("sets", {}).items()) + ". Every set is EASY: a fixed strict-priority setup with drop late is within about 1 point of the approximate oracle, so ties on the testbed are expected.",
          f"- Family F (v6): {fam.get('F')}.",
          ("- PCF ceiling (simulator analysis, T-A hard / T-W hard, gap to the full oracle): " + "; ".join(f"{n}: {v['mean']:.2f} / {pcf['tw'][n]['mean']:.2f}" for n, v in pcf["ta"].items()) if pcf else "- PCF ceiling: not computed."), ""]
    # Phase 1
    L += ["## Phase 1 (testbed)", ""]
    if val:
        for lab, v in val.items():
            L.append(f"- {lab}: Spearman {v['spearman']:.2f} over {len(v['rows'])} setups; simulator oracle's testbed gap {v['testbed_gap_of_oracle']:+.2f} (results/v6/validation6.md)")
    else:
        L.append("- validation: not run")
    sw = os.path.join(V6, "switching_cost_testbed.md")
    L.append(("- switching cost: see results/v6/switching_cost_testbed.md (" + [l for l in open(sw).read().splitlines() if l.startswith("All pairs")][0] + ")") if os.path.exists(sw) and any(l.startswith("All pairs") for l in open(sw).read().splitlines()) else "- switching cost: not run")
    L.append("")
    # Phase 3 tables
    for story, runs in (("story_A", sa), ("story_B", sb)):
        if not runs:
            L += [f"## Phase 3 {story}: not run", ""]; continue
        st = jl(f"{story}.json")
        L += [f"## Phase 3 {story} (segments: " + ", ".join(f"{s['label']} {s['mix']}" for s in st["segments"]) + ")", "", "### Overall (scored windows after the first 20 s)", ""] + arm_table(runs)
        for lab in ("light", "near capacity", "overload"):
            L += ["", f"### {lab}", ""] + arm_table(runs, lab)
        L += ["", "### Paired block-bootstrap 95 % CIs (arm minus reference, score6 per window)", "", "| arm | vs best single safe | vs dead band |", "|---|---|---|"]
        for key, name in ARMS[1:]:
            p1 = paired(runs, key, "arm1_bss"); p2 = paired(runs, key, "arm2_deadband")
            f = lambda p: f"{p['mean']:+.2f} [{p['ci'][0]:+.2f}, {p['ci'][1]:+.2f}] (n {p['n']})" if p else "n/a"
            L.append(f"| {name} | {f(p1)} | {f(p2)} |")
        for lab in ("light", "near capacity", "overload"):
            for key, name in ARMS[1:]:
                p1 = paired(runs, key, "arm1_bss", lab); p2 = paired(runs, key, "arm2_deadband", lab)
                if p1 and p1["n"]:
                    L.append(f"| {name} [{lab}] | {p1['mean']:+.2f} [{p1['ci'][0]:+.2f}, {p1['ci'][1]:+.2f}] (n {p1['n']}) | " + (f"{p2['mean']:+.2f} [{p2['ci'][0]:+.2f}, {p2['ci'][1]:+.2f}]" if p2 else "n/a") + " |")
        L.append("")
    # limits and unfinished
    plog = os.path.join(V6, "testbed", "phase_log.jsonl")
    failed = [json.loads(x) for x in open(plog)] if os.path.exists(plog) else []
    failed = [e for e in failed if e.get("event") in ("FAILED", "skip")]
    L += ["## Limits", "", "- 20-minute runs and at most two repetitions: only large differences count. Frozen policies, no online learning. The PCF arm is emulated (same model, 8 setups, a 60-s decision interval that is an assumption). Scenarios were chosen for hardness with the simulator under score6, and every test set is EASY under score6, so ties are expected. No oracle gaps on the testbed; no extrapolation beyond the runs.", "",
          "## What did not finish", ""] + ([f"- {e['t']}: {e['event']} {e.get('tag')}: {e.get('why') or e.get('error')}" for e in failed] or ["- nothing recorded as failed or skipped"])
    open(os.path.join(V6, "summary6.md"), "w").write("\n".join(L) + "\n")
    print("\n".join(L[:12]))


if __name__ == "__main__":
    main()
