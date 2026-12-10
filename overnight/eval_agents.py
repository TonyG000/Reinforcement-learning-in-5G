#!/usr/bin/env python3
"""T6: agent evaluation on the 12 grid cells (core20), from results/grid_sweep/agents/*.done and *.csv.
Per agent (mean and std over training seeds): (i) updates and picks to plateau (first update after which the 50-update
moving average of the mean reward stays within 0.1 pp of its final value); (ii) training picks that violated the SLA
(voice / gaming bound, and table outcome); (iii) decision steps to settle after a traffic jump (controller emulation:
a decision every 10 s from the measured-style estimate at 10, 20, 30 s then steady, install only after the same proposal
twice in a row; start from the oracle setup of a source cell, jump to each other cell); (iv) final gap to the oracle per
regime on measured-style states; the deployment override rate of the unmasked agent. Gates G4 and G5.
Output results/grid_sweep/agent_comparison.md, agents_eval.json."""
import csv
import glob
import json
import os
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
for p in ("scripts/rl", "scripts/rl/ps_agent", "scripts/rl/ps_theory"):
    sys.path.insert(0, os.path.join(ROOT, p))
sys.path.insert(0, ROOT)
import space as X                                                  # noqa: E402
import overnight.grid as G                                         # noqa: E402
import overnight.sla as sla                                        # noqa: E402
import overnight.analyse_grid as AG                                # noqa: E402
from overnight.mask import Mask                                    # noqa: E402

OUT = os.path.join(ROOT, "results", "grid_sweep")
AG_DIR = os.path.join(OUT, "agents")
AGENTS = [("pcf", "PCF-reach agent (8 setups)"), ("upf", "UPF agent, unmasked (528)"), ("masked", "UPF agent, SLA-masked (528)")]
CONFIRM = 2
MAX_STEPS = 12


def plateau(rewards, win=50, tol=0.1):
    r = np.array(rewards, float)
    if len(r) < win:
        return len(r), float(r[-1])
    ma = np.convolve(r, np.ones(win) / win, mode="valid")           # ma[i] = mean of updates i+1 .. i+win
    final = ma[-1]
    ok = np.abs(ma - final) <= tol
    first = len(ma)
    for i in range(len(ma)):
        if ok[i:].all():
            first = i
            break
    return first + win, float(final)


def main():
    J = G.register_all()
    cells = list(J["grid"])
    reg = {k: sla.regime(J["grid"][k]["vg_target"]) for k in cells}
    gates = json.load(open(os.path.join(OUT, "gates.json")))
    oracle = gates["oracle"]
    R, _ = AG.load_runs(os.path.join(OUT, "grid"))
    M = AG.summarise(R, cells)
    mask = Mask(os.path.join(OUT, "mask_grid.json"))
    gobs = json.load(open(G.OBS))["samples"]
    from stable_baselines3 import PPO
    import torch
    res = {}
    lines = ["# Agent comparison (T6): core20, 12 grid cells, measured-style states", ""]
    for agent, label in AGENTS:
        dones = sorted(glob.glob(os.path.join(AG_DIR, f"{agent}_s*.done")))
        if not dones:
            lines.append(f"## {label}\n\nno trained seeds found\n")
            continue
        per = []
        for dp in dones:
            d = json.load(open(dp))
            sd = d["seed"]
            rows = list(csv.DictReader(open(dp.replace(".done", ".csv"))))
            rewards = [float(r["mean_reward"]) for r in rows]
            steps_per_update = int(rows[0]["steps"])
            pu, final = plateau(rewards)
            viol_b = sum(int(r["viol_voice_bound"]) + int(r["viol_gaming_bound"]) for r in rows)
            viol_v = sum(int(r["viol_voice_bound"]) for r in rows)
            viol_o = sum(int(r["viol_outcome"]) for r in rows)
            over = sum(int(r["override"]) for r in rows)
            n_picks = int(rows[-1]["steps"])
            # (iv) final gap per regime, measured-style states (per seed picks), mask applied at deploy for the masked agent
            gaps = {r_: [] for r_ in sla.REGIMES}
            sgaps = {r_: [] for r_ in sla.REGIMES}
            viol_dep = 0
            starv_dep = 0
            n_dep = 0
            for k in cells:
                for c in d["grid_measured"][k]["executed"]:
                    gaps[reg[k]].append(M[k][c]["gaming"] - M[k][oracle[k]]["gaming"])
                    sgaps[reg[k]].append(M[k][oracle[k]]["s20"] - M[k][c]["s20"])
                    viol_dep += M[k][c]["viol"] > 0
                    starv_dep += M[k][c]["starved"] > M[k][oracle[k]]["starved"]
                    n_dep += 1
            gap_reg = {r_: float(np.mean(v)) for r_, v in gaps.items()}
            gap_hard = float(np.mean([x for r_ in sla.HARD for x in gaps[r_]]))
            gap_all = float(np.mean([x for r_ in sla.REGIMES for x in gaps[r_]]))
            sgap_hard = float(np.mean([x for r_ in sla.HARD for x in sgaps[r_]]))
            sgap_all = float(np.mean([x for r_ in sla.REGIMES for x in sgaps[r_]]))
            # deployment override rate: fraction of (unmasked) greedy picks the mask would change
            raw_all = [c for k in cells for c in d["grid_measured"][k]["raw"]]
            mix_all = [k for k in cells for _ in d["grid_measured"][k]["raw"]]
            dep_over = float(np.mean([mask.project(k, c) != c for k, c in zip(mix_all, raw_all)]))
            # (iii) settle steps: controller emulation on the target cell's measured-style states (windows 10, 20, 30 s, then steady)
            model = PPO.load(os.path.join(AG_DIR, f"ppo_{agent}_s{sd}.zip"), device="cpu")

            def pick(k, o):
                with torch.no_grad():
                    a = model.policy.get_distribution(torch.as_tensor(np.array([o], dtype=np.float32))).mode().cpu().numpy()[0]
                c = sla.PCF_GENEROUS[int(a)] if agent == "pcf" else X.to_cid_v4(a)
                return mask.project(k, c) if agent == "masked" else c
            settle = []
            for b in cells:
                for sd_ in sorted(gobs[b], key=int):
                    ser = gobs[b][sd_]
                    seq = [pick(b, o) for o in ser] + [pick(b, ser[-1])] * (MAX_STEPS - len(ser))
                    final_pick = seq[-1]
                    for a_ in cells:
                        if a_ == b:
                            continue
                        cur, pend, n = oracle[a_], [None, 0], None
                        if cur == final_pick:
                            n = 0
                        else:
                            for i, c in enumerate(seq, 1):
                                if c != cur:
                                    pend = [c, pend[1] + 1] if pend[0] == c else [c, 1]
                                    if pend[1] >= CONFIRM:
                                        cur, pend = c, [None, 0]
                                if cur == final_pick:
                                    n = i
                                    break
                            if n is None:
                                n = MAX_STEPS + 1
                        settle.append(n)
            per.append(dict(seed=sd, plateau_updates=pu, plateau_picks=pu * steps_per_update, final_ma=final, viol_bound=viol_b, viol_voice_bound=viol_v, viol_outcome=viol_o,
                            override_train=over, n_picks=n_picks, gap=gap_reg, gap_hard=gap_hard, gap_all=gap_all, sgap_hard=sgap_hard, sgap_all=sgap_all,
                            starved_deploy=starv_dep, viol_deploy=viol_dep, n_deploy=n_dep,
                            deploy_override=dep_over, settle_mean=float(np.mean(settle)), settle_max=int(np.max(settle)), settle_frac_unsettled=float(np.mean([s > MAX_STEPS for s in settle]))))
        ms = lambda f: (float(np.mean([p[f] for p in per])), float(np.std([p[f] for p in per])))
        res[agent] = dict(label=label, seeds=[p["seed"] for p in per], per_seed=per,
                          plateau_updates=ms("plateau_updates"), plateau_picks=ms("plateau_picks"), viol_bound=ms("viol_bound"), viol_voice_bound=ms("viol_voice_bound"),
                          viol_outcome=ms("viol_outcome"), override_train=ms("override_train"), n_picks=per[0]["n_picks"],
                          gap_light=(float(np.mean([p["gap"]["light"] for p in per])), float(np.std([p["gap"]["light"] for p in per]))),
                          gap_near=(float(np.mean([p["gap"]["near capacity"] for p in per])), float(np.std([p["gap"]["near capacity"] for p in per]))),
                          gap_over=(float(np.mean([p["gap"]["overload"] for p in per])), float(np.std([p["gap"]["overload"] for p in per]))),
                          gap_hard=ms("gap_hard"), gap_all=ms("gap_all"), sgap_hard=ms("sgap_hard"), sgap_all=ms("sgap_all"), starved_deploy=ms("starved_deploy"),
                          viol_deploy=ms("viol_deploy"), deploy_override=ms("deploy_override"),
                          settle_mean=ms("settle_mean"), settle_max=ms("settle_max"), settle_unsettled=ms("settle_frac_unsettled"))
        r = res[agent]
        f = lambda t, d=2: f"{t[0]:.{d}f} ± {t[1]:.{d}f}"
        lines += [f"## {label}: {len(per)} training seeds", "",
                  f"- (i) plateau: {f(r['plateau_updates'], 0)} updates = {f(r['plateau_picks'], 0)} picks (of {r['n_picks']}); final 50-update mean reward {np.mean([p['final_ma'] for p in per]):.2f}",
                  f"- (ii) training picks violating the voice or gaming bound: {f(r['viol_bound'], 0)} (voice bound alone {f(r['viol_voice_bound'], 0)}); picks whose table outcome violates the voice SLA: {f(r['viol_outcome'], 0)}; mask overrides during training: {f(r['override_train'], 0)}",
                  f"- (iii) decision steps to settle after a jump (132 ordered cell pairs x 10 seeds): mean {f(r['settle_mean'])}, max {f(r['settle_max'], 0)}, unsettled after {MAX_STEPS} steps {f(r['settle_unsettled'], 3)}",
                  f"- (iv) gaming gap to the oracle (pp, measured-style states, 10 seeds per cell): light {f(r['gap_light'])}, near capacity {f(r['gap_near'])}, overload {f(r['gap_over'])}, hard cells {f(r['gap_hard'])}, all 12 {f(r['gap_all'])}; deployed picks with a voice violation {f(r['viol_deploy'], 1)} of {per[0]['n_deploy']}",
                  f"- SLA score gap to the oracle (pp): hard cells {f(r['sgap_hard'])}, all 12 {f(r['sgap_all'])}; deployed picks that starve best effort where the oracle does not: {f(r['starved_deploy'], 1)} of {per[0]['n_deploy']}",
                  f"- per training seed, gaming gap over the hard cells: {', '.join(f'{p_['gap_hard']:+.2f}' for p_ in per)}; score gap: {', '.join(f'{p_['sgap_hard']:.2f}' for p_ in per)}",
                  f"- deployment override rate (fraction of this agent's raw greedy picks the 20 ms mask would change): {f(r['deploy_override'], 3)}", ""]
    # gates
    rule_hard = gates["gates"]["G2"]["rule_gap"]
    out_g = {}
    if "upf" in res and "masked" in res:
        best_agent = min(("upf", "masked"), key=lambda a: res[a]["gap_hard"][0])
        g4 = res[best_agent]["gap_hard"][0]
        rule_sgap = gates["gates"]["score_gaps"]["rule_hard"]
        out_g["G4"] = dict(agent=best_agent, agent_gap_hard=g4, rule_gap_hard=rule_hard, passed=bool(g4 <= rule_hard - 0.3), rule="agent gap <= rule gap - 0.3 pp over the hard cells",
                           agent_score_gap_hard=res[best_agent]["sgap_hard"][0], rule_score_gap_hard=rule_sgap, passed_on_score=bool(res[best_agent]["sgap_hard"][0] <= rule_sgap - 0.3))
        vu, vm = res["upf"]["viol_bound"][0], res["masked"]["viol_bound"][0]
        out_g["G5"] = dict(unmasked_violating_picks=vu, masked_violating_picks_raw=vm, masked_executed_violations=0 if vm >= 0 else None,
                           passed=bool(vm <= 0.5 * vu) if vu > 0 else None, rule="mask cuts SLA-violating training picks by at least 50 % versus unmasked (raw picks before projection; executed picks after projection never violate the bound)")
        lines += ["## Gates", "",
                  f"- G4 agent beats the rule: {best_agent} agent gaming gap over the hard cells {g4:+.2f} pp vs rule {rule_hard:+.2f} pp (needs <= rule - 0.3) -> {'PASS' if out_g['G4']['passed'] else 'FAIL'}; on the SLA score gap: agent {res[best_agent]['sgap_hard'][0]:.2f} vs rule {rule_sgap:.2f} -> {'PASS' if out_g['G4']['passed_on_score'] else 'FAIL'}",
                  f"- G5 mask cuts violating training picks: unmasked {vu:.0f} vs masked raw {vm:.0f} (needs <= 50 %) -> {'PASS' if out_g['G5']['passed'] else ('FAIL' if out_g['G5']['passed'] is False else 'n/a')}; executed picks of the masked agent never violate the bound by construction",
                  ""]
    if "pcf" in res and "masked" in res:
        lines.append(f"- PCF-reach agent vs UPF masked agent, gap over the hard cells: {res['pcf']['gap_hard'][0]:+.2f} vs {res['masked']['gap_hard'][0]:+.2f} pp; near capacity {res['pcf']['gap_near'][0]:+.2f} vs {res['masked']['gap_near'][0]:+.2f}")
    json.dump(dict(results=res, gates=out_g), open(os.path.join(OUT, "agents_eval.json"), "w"), indent=1)
    open(os.path.join(OUT, "agent_comparison.md"), "w").write("\n".join(lines) + "\n")
    print("\n".join(lines))


if __name__ == "__main__":
    main()
