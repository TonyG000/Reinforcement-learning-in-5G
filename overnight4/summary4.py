#!/usr/bin/env python3
"""Assemble results/v4/summary.md (full) and the verdict block for overnight4/SUMMARY4.md from the json outputs that
exist: eval/criteria.json (H1-H4, W1, W1-W, W2, H-G, surrogate), validation.json (V1-V5), online/breakeven.json (H-R1),
route3a/map.json (H-R2), route4/curves.json (H-R4), surrogate.json, rstar.json. Missing pieces are written as "not run".
Usage: python3 overnight4/summary4.py"""
import json
import os

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
V4 = os.path.join(ROOT, "results", "v4")


def jl(p):
    p = os.path.join(V4, p)
    return json.load(open(p)) if os.path.exists(p) else None


def main():
    crit = (jl("eval/criteria.json") or {}).get("criteria", {})
    val = jl("validation.json") or {}
    be = jl("online/breakeven.json") or {}
    r3 = jl("route3a/map.json") or {}
    r4 = jl("route4/curves.json") or {}
    sur = jl("surrogate.json") or {}
    rs = jl("rstar.json") or {}
    V = []
    v5 = val.get("V5")
    V.append(f"V5 oracle validation: {('PASS' if v5['passed'] else 'FLAG: ' + '; '.join(v5['flags']))}" if v5 else "V5: not run")
    for part in ("ta", "tb"):
        h = crit.get(f"hardness_{part}")
        if h:
            V.append(f"{part.upper()} hardness: H1 {h['H1']:.2f} ({'pass' if h['H1_pass'] else 'fail'}), H2 {h['H2']:.2f} ({'pass' if h['H2_pass'] else 'fail'}), H3 {h['H3']:.2f} ({'pass' if h['H3_pass'] else 'fail'}), H4 {h['H4']} structures with >= 10 % ({'pass' if h['H4_pass'] else 'fail'}) -> {'HARD' if h['HARD'] else 'EASY'} ({h['n_hard']} hard-regime mixes)")
        else:
            V.append(f"{part.upper()} hardness: not run")
    w1 = crit.get("W1")
    V.append(f"W1: best learned {w1['best_learned']} {w1['ln_gap']:.2f} vs best non-learned {w1['best_nonlearned']} {w1['nl_gap']:.2f} on T-A hard; difference {w1['diff']:+.2f} [CI {w1['ci'][0]:+.2f}, {w1['ci'][1]:+.2f}]; T-A {'HARD' if w1['hard_set'] else 'EASY'} -> {'PASS' if w1['passed'] else 'FAIL'}" if w1 else "W1: not run")
    ww = crit.get("W1W"); wsz = crit.get("W", {})
    V.append(f"W1-W (slice W, {ww['n']} mixes; prevalence among T-A {100 * (wsz.get('prevalence_TA') or 0):.0f} %): learned {ww['ln_gap']:.2f} vs non-learned {ww['nl_gap']:.2f}, difference {ww['diff']:+.2f} [CI {ww['ci'][0]:+.2f}, {ww['ci'][1]:+.2f}] -> {'PASS' if ww['passed'] else 'FAIL'} (slice result)" if ww else "W1-W: not run")
    w2 = crit.get("W2")
    V.append(f"W2 distillation of {w2['policy']} (hard gap {w2['policy_hard_gap']:.2f}): depth 3 / 4 / 5 trees hard gap {w2['trees']['3']['hard_gap']:.2f} / {w2['trees']['4']['hard_gap']:.2f} / {w2['trees']['5']['hard_gap']:.2f} with {w2['trees']['3']['leaves']} / {w2['trees']['4']['leaves']} / {w2['trees']['5']['leaves']} leaves -> {'PASS' if w2['passed'] else 'FAIL'} (depth 4 within 0.3)" if w2 else "W2: not run")
    hg = crit.get("HG")
    if hg:
        V.append("H-G (curriculum vs uniform; W gap uniform -> curr, T-A hard uniform -> curr): " + "; ".join(f"{n}: {v['W_uniform']:.2f} -> {v['W_curr']:.2f}, {v['TA_hard_uniform']:.2f} -> {v['TA_hard_curr']:.2f} ({'pass' if v['passed'] else 'fail'})" for n, v in hg.items()) + f" -> {'PASS' if any(v['passed'] for v in hg.values()) else 'FAIL'}")
    else:
        V.append("H-G: not run")
    hr1 = be.get("HR1")
    if hr1:
        for src in ("S1", "S2"):
            v = hr1.get(src)
            if v:
                V.append(f"H-R1 ({src}): gaps with >= 30 % regret reduction vs the frozen rule {v['gaps_with_30pct'] or 'none'}; harm gaps {v['harm_gaps'] or 'none'}; g* = {v['g_star']} -> {'PASS' if v['passed'] else 'FAIL'}")
    else:
        V.append("H-R1: not run")
    V.append(f"H-R2 (route 3a): cells where PPO beats the best non-learned policy by >= 0.1 per decision with CI > 0: {r3.get('HR2_passed_cells') or 'none'} -> {'PASS' if r3.get('HR2_passed_cells') else 'FAIL'}" if r3 else "H-R2: not run")
    V.append("H-R3 (route 3b, multi-class): not run; the simulator has three fixed class slots (DECISIONS4 7)")
    h4 = r4.get("HR4")
    V.append(f"H-R4 (route 4, eps 0.05, N 10k, DR): {h4['within']:+.2f} vs the full-table selector on T-A hard (<= 0.3 needed); {h4['better_on_W']:+.2f} better than R* on W (>= 0.3 needed, CI {h4['ci_W']}) -> {'PASS' if h4['passed'] else 'FAIL'}" if h4 else "H-R4: not run")
    # outcome
    w1p = bool(w1 and w1["passed"]); any_route = any([bool(hr1 and any(v["passed"] for v in hr1.values())), bool(r3.get("HR2_passed_cells")), bool(h4 and h4["passed"]), bool(ww and ww["passed"])])
    outcome = ("learned-policy paper (W1 holds on a HARD T-A)" if w1p else ("RL-on-top-of-the-rule paper, restricted to the conditions where a route holds" if any_route else "RL-as-discovery plus measured negative results"))
    V.append(f"OUTCOME TABLE -> {outcome}")
    V.append(f"Surrogate: held-out Spearman {sur.get('spearman_heldout', float('nan')):.2f} on {sur.get('n_mixes', 0)} training mixes; on T-W predicted vs actual rule gap Spearman {crit.get('surrogate_tw', {}).get('spearman', float('nan')):.2f}; R* = {rs.get('rstar')}")
    open(os.path.join(V4, "verdicts.md"), "w").write("\n".join(f"{i + 1}. {v}" for i, v in enumerate(V)) + "\n")
    print("\n".join(f"{i + 1}. {v}" for i, v in enumerate(V)))
    # full results/v4/summary.md: verdicts + every table that exists
    parts = ["# results/v4/summary.md (overnight 4): every number below comes from a results file in results/v4/", "", "## Verdicts", ""]
    parts += [f"{i + 1}. {v}" for i, v in enumerate(V)]
    for title, rel in (("T-A master table", "eval/ta_table.md"), ("T-B master table", "eval/tb_table.md"), ("T-W table", "eval/tw_table.md"), ("Oracle validation (T6)", "validation.md"),
                       ("Route 1 break-even map", "online/breakeven.md"), ("Route 3a (kappa, p) map", "route3a/map.md"), ("Route 4 data-efficiency curves", "route4/curves.md")):
        pth = os.path.join(V4, rel)
        if os.path.exists(pth):
            body = open(pth).read()
            parts += ["", f"## {title} ({rel})", "", body]
        else:
            parts += ["", f"## {title}: not produced ({rel} missing)"]
    open(os.path.join(V4, "summary.md"), "w").write("\n".join(parts) + "\n")


if __name__ == "__main__":
    main()
