"""Detailed sections of HANDOFF_14OCT (see handoff2.py). Rewritten 14 Oct for the final 528-configuration space (no EDF),
the table-trained adaptive agent (phase 2c) and the continuous live run."""
import csv
import glob
import json
import os

import numpy as np

import handoff2 as H

FN, SHORT, J, pm, missing = H.FN, H.SHORT, H.J, H.pm, H.missing


def sec_method(md, D):
    md.append("## 2. Common method\n")
    md += ["- **Pipeline.** Six stages, applied to each packet in this order: classify, token bucket, dispatch to a queue, arrival order inside the queue; when the link is free: outer rule (which class), inner rule (which queue of it), drop-late check on the head. A configuration sets every stage; every configuration is named in full.",
           "- **Action space (final, 14 Oct): 528 configurations** = 8 queue/dispatch setups × 3 inner rules (round robin, largest queue first, oldest head of line; none for 1 queue per class) × 4 outer rules (strict priority; WFQ with weights from guaranteed rates, 3GPP priority levels, or delay budgets) × 2 drop policies (drop when full, drop packets already late) × 3 token buckets (none, per flow, per class).",
           "- **Removed on the user's decisions:** order-by-deadline inside a queue, virtual clock, RED, CoDel (13 Oct); the whole-link bucket (13 Oct); earliest deadline first across classes and the voice-first-then-EDF hybrid (14 Oct, 'remove edf for outer and inner rule'). The inner rules never had EDF. The hybrid was built, verified and measured (section 7) before it was removed.",
           "- **Gate and score** (fixed 7 Oct). A run fails if voice misses more than 1 % (lost or later than its budget) or best-effort gets under 5 % of the link while backlogged (median of 0.5 s windows). Passing runs ranked by voice + gaming miss %, best-effort delivered rate as tie-break; two configurations differ only if the 95 % interval of the paired difference excludes 0 and the gap is ≥ 0.5 pp. Delay budgets 100 / 50 / 300 ms and the 1 % voice limit are 3GPP (TS 23.501 Table 5.7.4-1, 5QI 1, 3, 9); the 5 % best-effort floor is our choice.",
           "- **Note on 3GPP's delay split** (TS 23.501 Table 5.7.4-1 NOTE 13): the core network (UPF to gNB, where our scheduler sits) gets a static 20 ms of each budget for 5QI 1, 3 and 9. Our 'late' threshold at N3 is the full budget, so absolute late counts are generous; comparisons between configurations are unaffected. A re-scoring at 20 ms is proposed, not done.",
           "- **Seeds.** Test seeds 1–10 (testbed: 1–3); training seeds 11–15 (score table) and 11–40 (earlier phases). Every comparison is paired on identical traffic. Simulator = `scripts/rl/pktsched`, corrected on 13 Oct (section 7).\n"]


def sec_space(md, D):
    md.append("## 3. The action space exists identically in the simulator and on the UPF\n")
    va, vl = J("agent2", "verify_actions_v3.json"), J("agent2", "verify_live_v3.json")
    if va and vl:
        md.append(f"- Verified on the 792-configuration space of 13 Oct, of which the final 528 are a subset. Simulator: {va['simulator']['ran']} of {va['n']} run, none refused. Testbed scheduler: every stage value is one the BPF code handles ({len(va['testbed_translation']['unsupported'])} unsupported). Live: all {vl['n']} written to the real scheduler on the UPF and read back, {vl['matching']} of {vl['read_back']} identical (`agent2/verify_actions_v3.json`, `verify_live_v3.json`).")
        md.append(f"- Order of the stages when a packet leaves: outer rule before inner rule in both: {va['dequeue_order']}.")
    md.append("- The agent picks the whole configuration at once (one action, five parts); the stage order is fixed in the scheduler.\n")


def sec_fixed(md, D):
    md.append("## 4. Fixed traffic (professor's step 1), final space\n")
    A = D.get("v3")
    if not A:
        return missing(md, "theory/v4_analysis.json")
    md.append("For each of the 8 phase-1 traffic models: exhaustive optimum over the 528 configurations (seeds 1–10), the best configuration the shield allows, the baseline, the v3 recommendation, and the picks of the adaptive agents (section 5) when shown this traffic. Misses = voice + gaming miss %; best-effort = Mbit/s delivered of offered.\n")
    md.append("| traffic | role | configuration | misses % | gate | best-effort | − optimum, pp | same as optimum? |")
    md.append("|---|---|---|---|---|---|---|---|")
    for m, r in A["per_model"].items():
        for role, x in r["rows"].items():
            md.append(f"| {SHORT.get(m, m)} | {role} | {FN(x['cfg'])} | {x['score']:.2f} | {'fail' if x['fail'] else 'pass'} | {x['be']:.2f} / {x['be_off']:.2f} | {pm(x['regret'], x['hw'])} | {'yes' if x['equivalent'] else 'no'} |")
    t4 = A["t4"]
    md.append(f"\n**T4 on this space:** configurations best at all 8 models: {t4['best_everywhere']}; pairs of models with disjoint best sets: {len(t4['disjoint_pairs'])} (`theory/v4_analysis.json`).\n")


def sec_confirm(md, D):
    md.append("### 4b. The final ranking on real traffic (testbed, seeds 1–3)\n")
    C = D.get("confirm")
    if not C:
        return missing(md, "testbed2/confirm_summary.json")
    md.append("| traffic | role | configuration | testbed misses % | simulator, same seeds | gate failures (runs) | best-effort Mbit/s | testbed − baseline, pp (95 %) |")
    md.append("|---|---|---|---|---|---|---|---|")
    for r in C["rows"]:
        vb = "–" if r["vs_base"][2] == 0 else pm(r["vs_base"][0], r["vs_base"][1])
        md.append(f"| {SHORT.get(r['point'], r['point'])} | {r['role']} | {FN(r['cfg'])} | {r['score']:.2f} | {r['sim']:.2f} | {r['fails']} ({r['n']}) | {r['be']:.2f} | {vb} |")
    md.append("\n(`testbed2/confirm_summary.json`, `confirm_plan.json`)\n")
    md += ["- **Reading.** Configurations that drop when full match the simulator within 0.1 pp. Configurations that drop late are 0.5–1.8 pp worse on the testbed. This is the delay-measurement offset of section 6: the simulator does not count the packet's own transmission time, so packets sent right at the deadline arrive just after it.",
           "- **So two close calls flip on real traffic.** In the simulator, the drop-late configurations beat the v3 recommendation (which drops when full) by 0.09 pp at gaming 0.9 and by 0.33 pp at gaming 1.1. On the testbed the v3 recommendation is ahead, by 0.81 pp at gaming 0.9 and by 0.17 pp at gaming 1.1, the latter within the noise of 3 seeds. The baseline's misses are the lowest, but it fails the gate (best-effort starved), as in the simulator.\n"]


def _train_curves():
    out = {}
    for f in sorted(glob.glob(os.path.join(H.R, "phase2c", "train_s*.csv"))):
        rr = list(csv.DictReader(open(f)))
        if rr:
            out[os.path.basename(f)[6:-4]] = rr
    return out


def sec_shift(md, D):
    md.append("## 5. Adaptive agent trained offline (professor's step 2, first half), simulator\n")
    md += ["- **Why it was rebuilt (14 Oct).** The phase-2b agents learned from single noisy simulator runs. The run-to-run noise (about 1 pp) was as large as the gain from switching configuration, and they settled on one configuration family for every mix, which contradicted the earlier finding that the best configuration depends on the mix. The user rejected that result.",
           "- **Score table.** Every one of the 528 configurations on each of the 48 training mixes, training seeds 11–15, in the corrected simulator (126 720 runs, `phase2c/train_table.csv.gz`). The test seeds 1–10 and the 12 test mixes are not in it.",
           "- **Training.** PPO (stable-baselines3, network 128 × 128), observation = the mix's 8-number traffic descriptor (voice, gaming and best-effort load, flow counts, largest gaming flow, heavy-flow flag), action = one of the 528 configurations. Reward = the configuration's mean score on that mix minus the best mean score on that mix (regret ≤ 0), score = −(voice + gaming miss %) − 20 per gate failure + 0.4 × best-effort delivered fraction. Because the reward is exact and relative to the best for that mix, the only way to score well is to choose per mix. 3000 updates; 5 training seeds × {without, with the shield}.",
           "- **Test.** The 12 test mixes, seeds 1–10, scored with the exhaustive evaluation of all 528 configurations (`phase2b/eval_exhaustive.csv.gz`); per-mix best = exhaustive.\n"]
    P = D.get("p2b")
    if not P:
        return missing(md, "phase2c/phase2c_results.json")
    a = P["aggregate"]
    md.append("| policy | mean misses % over the 12 test mixes | − per-mix best, pp (95 %, 120 paired mix-seeds) | gate failures / 120 | distinct configurations used | best-effort Mbit/s |")
    md.append("|---|---|---|---|---|---|")
    for n, x in a.items():
        md.append(f"| {n} | {x['mean_misses']:.2f} | {pm(x['regret'], x['regret_hw'])} | {x['gate_failures']} | {x['distinct_configs']} | {x['be']:.2f} |")
    K = D.get("knn")
    if K:
        md.append("\n**Reference without learning (nearest-neighbour lookup in the score table, `phase2c/knn_results.json`):** for a test mix, the configuration with the best mean training score over the K training mixes with the closest descriptor, then the shield.\n")
        md.append("| lookup | mean misses % | − per-mix best, pp | gate failures / 120 | distinct configurations |")
        md.append("|---|---|---|---|---|")
        for n, x in K.items():
            if isinstance(x, dict):
                md.append(f"| {n} | {x['mean_misses']:.2f} | {pm(x['regret'], x['regret_hw'])} | {x['gate_failures']} | {x['distinct_configs']} |")
    cur = _train_curves()
    if cur:
        md.append("\n**Convergence** (`phase2c/train_s*.csv`; greedy picks on the 48 training mixes every 25 updates):\n")
        md.append("| agent | mean regret after 250 updates | after 1500 | final (3000) | distinct picks over the 48 training mixes, final | training mixes whose pick fails the gate in any seed |")
        md.append("|---|---|---|---|---|---|")
        for t, rr in cur.items():
            g = lambda u: next((float(r["pool_mean_regret"]) for r in rr if int(r["update"]) == u), float("nan"))
            md.append(f"| {t} | {g(250):.3f} | {g(1500):.3f} | {float(rr[-1]['pool_mean_regret']):.3f} | {rr[-1]['pool_distinct_picks']} | {rr[-1]['pool_picks_failing']} |")
    md.append("")
    md.append("**Per test mix** (configuration and misses % of each policy; `phase2c/phase2c_results.json`):\n")
    pols = [n for n in P["policies"] if n in ("baseline", "best single safe configuration in hindsight", "best configuration per epoch (oracle, exhaustive)") or n.startswith("agent+shield")]
    md.append("| test mix | " + " | ".join(pols) + " |")
    md.append("|---|" + "---|" * len(pols))
    for i, k in enumerate(P["epochs"]):
        cells = []
        for n in pols:
            r = P["policies"][n][i]
            cells.append("–" if r is None else f"{FN(r['cfg'])}: {r['score']:.2f}{' FAIL' if r['fail'] else ''}")
        md.append(f"| {k} | " + " | ".join(cells) + " |")
    md.append("")


def sec_live(md, D):
    md.append("## 6. Agent left on real traffic (professor's step 2, second half), testbed, continuous\n")
    md += ["- **Design, following the published evaluations.** AuTO (SIGCOMM 2018) runs one long experiment on a real testbed while load and flow sizes change every hour; Fawaz et al. (NetSys 2021) let a DQN observe per-class measurements 'at every set time interval' while the offered rate varies. We do the same: **one uninterrupted traffic stream** of 12 periods × 5 minutes (the 12 test mixes, never seen in training), the mix changes at each boundary, flows start and stop, nothing is restarted.",
           "- **The controller on the UPF** reads the scheduler's own counters every 0.5 s; every 10 s it builds the agent's observation (flow counts from the session table, which the UPF has from the SMF; offered rates measured over the last 30 s; the heavy-flow test over 60 s), asks the agent, passes the pick through the shield, and switches when the same choice comes up twice in a row. At a session change (a QoS flow set up or released) the running configuration's rate-dependent settings follow at once for every policy, as the SMF would update the UPF.",
           "- **Switching.** A different configuration re-installs the scheduler (delete, reset, configure, add, about 0.13 s); the packets queued at that moment are lost and counted as the switching cost. Safe in-place changes (weights, buckets, limits, more queues) are applied without re-install; fewer queues in place would strand packets.",
           "- **Comparison.** The identical packet stream (same seed) is replayed for: the agent with the shield (seed 0, chosen in advance), the best single safe configuration in hindsight (simulator), and the baseline. Real cloud-gaming traces vary over minutes, so the measured gaming load moves around the period's nominal value (offline check: mean error 3–16 % per period); this is real traffic and is kept.",
           "- **Smoke tests (60 s periods) found and fixed two faults** before the real runs: idle flows lost their NAT mapping after 30 s (fix: the UE sends a keep-alive every 5 s); voice was policed at the old call count for 20 s after calls rose (fix: counts from the session table, settings re-applied at once). After the fixes: voice misses 0.01–0.18 % per period including switches, no hidden socket drops.\n"]
    L = D.get("live_cont")
    if not L or not L.get("policies"):
        return missing(md, "live_cont/live_report.json")
    pols = L["policies"]
    short = {p: ("agent + shield (seed 0)" if p.startswith("agent") else ("baseline" if p.endswith("1pc|-|SP|FIFO|tail|none") else "best single safe configuration: " + FN(p[6:]))) for p in pols}
    md.append("**Whole run (about 60 minutes of identical traffic):**\n")
    md.append("| policy | voice miss % | gaming miss % (well-behaved flows) | heavy flow miss % | best-effort Mbit/s | periods failing the gate | mean score per period | configuration switches | packets lost at switches |")
    md.append("|---|---|---|---|---|---|---|---|---|")
    for p in pols:
        t, v = L["totals"][p], L["validity"][p]
        fails = [x["period"] + 1 for x in L["per_period"] if x[p]["whole"]["fail"]]
        sc = float(np.mean([x[p]["whole"]["score"] for x in L["per_period"]]))
        lost = sum(x[p]["lost_at_switch"] for x in L["per_period"])
        md.append(f"| {short[p]} | {t['voice']:.3f} | {t['gaming']:.2f} | {t['gaming_heavy']:.1f} | {t['be_mbps']:.2f} | {len(fails)} of {len(L['per_period'])}{' (' + ', '.join(map(str, fails)) + ')' if fails else ''} | {sc:.2f} | {v['switches']} | {lost} |")
    md.append("\nThe gate is judged per 5-minute period (voice misses > 1 %, or best-effort under 5 % of the link while waiting); the score is the training score per period. Gaming misses count the well-behaved flows (the heavy flow is not in the training score, as in the 7 Oct study).\n")
    # same-traffic simulator predictions (fixed policies saved before their testbed runs; agent replayed afterwards)
    sims = {}
    for p in pols:
        f_ = (os.path.join(H.R, "live_cont", "sim_same_traffic_" + p[6:].replace("|", "_") + ".json") if p.startswith("fixed:") else
              next(iter(glob.glob(os.path.join(H.R, "live_cont", "runs", "live_agent__*", "sim_same_traffic.json"))), None))
        if f_ and os.path.exists(f_):
            sims[p] = json.load(open(f_))
    if sims:
        md.append("**Testbed against the simulator on the identical packets** (gaming miss %, well-behaved flows; the fixed policies' predictions were saved before their testbed runs, the agent was replayed with the configurations it ran, switching losses not simulated):\n")
        md.append("| period | " + " | ".join(f"{short[p]}: testbed (simulator)" for p in pols if p in sims) + " |")
        md.append("|---|" + "---|" * len(sims))
        gaps = {p: [] for p in sims}
        for i, row in enumerate(L["per_period"]):
            cells = []
            for p in pols:
                if p not in sims:
                    continue
                tb, sm = row[p]["whole"]["gaming"], sims[p]["periods"][i]["gaming"]
                gaps[p].append(abs(tb - sm))
                cells.append(f"{tb:.2f} ({sm:.2f})")
            md.append(f"| {row['period'] + 1} | " + " | ".join(cells) + " |")
        md.append("| mean gap, pp | " + " | ".join(f"{np.mean(gaps[p]):.2f}" for p in pols if p in sims) + " |\n")
    md.append("\n**Per period** (misses % voice / gaming, gate; settled = without the first 60 s after the mix changes):\n")
    md.append("| period | mix (calls, gaming flows, gaming load, heavy) | " + " | ".join(short[p] for p in pols) + " | agent's configurations in the period |")
    md.append("|---|---|" + "---|" * len(pols) + "---|")
    for row in L["per_period"]:
        cells = []
        for p in pols:
            x = row[p]
            w, s = x["whole"], x["settled"]
            cells.append(f"{w['voice']:.2f} / {w['gaming']:.2f}{' FAIL' if w['fail'] else ''} (settled {s['voice']:.2f} / {s['gaming']:.2f})")
        ag = next((p for p in pols if p.startswith("agent")), None)
        cf = "; ".join(FN(c) for c in row[ag]["configs"]) + f" ({row[ag]['switches']} switches, {row[ag]['lost_at_switch']} packets lost at switches)" if ag else ""
        md.append(f"| {row['period'] + 1} | {row['mix']} | " + " | ".join(cells) + f" | {cf} |")
    md.append("\n**Validity:**\n")
    md.append("| policy | hidden socket drops | meter finished | clock baseline drift, ms | packets sent > 2 ms late | UE receive-buffer errors |")
    md.append("|---|---|---|---|---|---|")
    for p in pols:
        v = L["validity"][p]
        md.append(f"| {short[p]} | {v['hidden_socket_drops']} | {v['meter_done']} | {v['baseline_spread_ms']:.2f} | {100 * v['sender_late_frac']:.3f} % | {v['ue_rcvbuf_errors']} |")
    ag = next((p for p in pols if p.startswith("agent")), None)
    if ag:
        lp = [x for x in L["per_period"] if x[ag]["switches"] >= 3 and x[ag]["whole"]["gaming"] <= 0.5]
        md += ["\n**Findings from the live run (testbed):**\n",
               f"- **The agent flaps between tied configurations.** {L['validity'][ag]['switches']} switches in the hour; in light periods ({', '.join(str(x['period'] + 1) for x in lp)}) it switches 3–7 times while every candidate gives ≈ 0 misses: the training score gives no reason to stay. Each re-install loses the queued packets ({sum(x[ag]['lost_at_switch'] for x in L['per_period'])} in total, counted as misses). Reported, not tuned after the fact; a switching penalty in the score would be the fix.",
               "- **Period 11 (8 calls, 2 gaming flows at 0.25): the agent's 1.35 % gaming misses are switching losses**; after the first 60 s its gaming misses are " + f"{L['per_period'][10][ag]['settled']['gaming']:.2f} %.",
               f"- **The heavy flow is sacrificed by the agent** ({L['totals'][ag]['gaming_heavy']:.1f} % misses over the run, {L['per_period'][9][ag]['whole']['gaming_heavy']:.1f} % in period 10); the simulator predicted the same for the configurations it ran, so this follows from the score (heavy flow excluded), not from the testbed.",
               "- **The baseline's low gaming misses come from starving best-effort** in the overloaded periods (the gate fails there); with more gaming than the link can carry someone must lose (forced).",
               "- **The simulator predicted the baseline within 0.18 pp but the drop-late configurations 1–2 pp too optimistic.** Drops agree within 0.3 pp; the gap is packets delivered 50–52 ms after entering the queue: drop late lets a packet leave up to exactly the deadline, the simulator scores delay at the start of transmission, the testbed at the phone (plus 0.55 ms transmission and a little jitter). One fixed offset of 0.60–0.68 ms reproduces the testbed's late share in all six overloaded periods; the 13 Oct coverage rows show the same pattern. The simulator is therefore slightly lenient towards drop late; not corrected after the fact (`live_cont/gap_investigation.md`). Unexplained: 2.7 pp extra loss on one gaming flow in period 10 (probably the in-place rise from 6 to 8 gaming queues keeping old flow-to-queue assignments; the real map is not recorded).",
               "- **The live periods on the queueing-theory map** (section 9b): the theory's sufficient condition held in every policy-period."]
    md.append("\n![timeline](../live_cont/live_timeline.png)\n")
    md.append("(`live_cont/live_report.json`, runs in `live_cont/runs/`, plan in the vault note *Plan 14 Oct 2026 — continuous live run*)\n")


def sec_fidelity(md, D):
    md.append("## 7. Simulator against testbed, and the EDF finding\n")
    C = D.get("cov_raw")
    if C:
        md.append(f"**Coverage (32 runs, every setting of every stage at least once, gaming 0.9 and one flow at 2×, seeds 1–2).** Mean |testbed − simulator| misses {C['miss_gap_mean_abs']:.2f} pp over {C['n_class_runs']} class measurements; outside plain EDF {D['cov']['nonedf_gap']:.2f} pp; 95th-percentile delay {C['p95_gap_mean_abs_ms']:.2f} ms; delivered rate {C['thr_gap_mean_abs_mbps']:.3f} Mbit/s; ranking of the 8 configurations: rank correlation {min(D['cov']['rank']):.2f}–{max(D['cov']['rank']):.2f} (`testbed2/coverage_summary.json`, simulator side with the corrected simulator).\n")
    md += ["**Why plain EDF across classes lost far more voice on the testbed (35–47 %) than in the simulator (21–28 %).** EDF is no longer in the action space (user, 14 Oct); the investigation stays because it found and fixed a simulator error that affected other configurations.",
           "1. *The knife edge* (both systems): under overload EDF sends voice only when its deadline is the earliest, so 36–69 % of delivered voice sits in the last 10 ms before the 100 ms deadline; tiny differences decide many packets.",
           "2. *The loss is inside the scheduler*: on the testbed voice loss equals the scheduler's own count of late drops.",
           "3. *Audit replay* (the scheduler logs every arrival and decision; the exact logged arrivals are fed to the simulator):"]
    au = D.get("audit")
    if au:
        md.append("\n| configuration | voice dropped late: testbed / simulator on the same arrivals | voice decisions agreeing | real scheduler vs independent checker |")
        md.append("|---|---|---|---|")
        for x in au:
            md.append(f"| {FN(x['cfg'])} | {x['voice_drop_late_testbed']} / {x['voice_drop_late_sim_same_arrivals']} | {x['voice_decisions_agreeing']} of {x['voice_arrivals']} | {x['checker_mismatches']} mismatches in {x['checker_events']} events |")
    md += ["",
           "4. *Cause:* the simulator's drop-late differed from the real scheduler: after dropping a late packet the real scheduler re-runs the outer and inner rule (round robin moves on); the simulator kept draining the same queue. Before the fix only 68 % of voice decisions agreed for 4 queues per class with round robin (testbed 863 vs simulator 617 drops). The simulator was corrected; every affected result was recomputed (section 12). The drop-late policy is in the final space, so this fix matters for it.",
           "5. *Residual:* plain EDF with drop-when-full still differs between seeds on the testbed (6 % vs 19 % voice); no implementation difference was found (the audited window precedes the backlog). Not proven; moot for the final space.",
           "6. *Voice-first EDF hybrid* (built 13 Oct, removed 14 Oct by decision): added to the real scheduler and the simulator, accepted by the BPF verifier, 0 mismatches against the checker, and on real traffic voice misses 0 % in all 16 coverage runs.\n"]
    CE = D.get("cov_edfv")
    if CE:
        md.append(f"Hybrid coverage on real traffic ({CE['n_runs']} runs): mean |testbed − simulator| misses {CE['miss_gap_mean_abs']:.2f} pp, rank correlation {min(r['spearman'] for r in CE['rank_agreement']):.2f}–{max(r['spearman'] for r in CE['rank_agreement']):.2f} (`testbed2/coverage_edfv_summary.json`).\n")


def sec_t5(md, D):
    md.append("## 8. The safety shield (T5), final space\n")
    md += ["A filter between the agent and the scheduler: a configuration is allowed only if the delay bounds prove both gate conditions (voice within its budget with no policing loss; best-effort at least 5 % of the link in every 0.5 s window). Otherwise the nearest allowed configuration runs instead.",
           "- Rules on the final space: (1) voice's T1 bound ≤ 100 ms (strict priority: (σ_v + L) / C; WFQ: σ_v / R_v + L / R_v + 2 L / C with ρ_v ≤ R_v); (2) best-effort: WFQ weight ≥ 5 % (all three weight mappings give it), or under strict priority voice and gaming policed per flow or per class with burst σ_H ≤ 0.5 s × (0.95 C − ρ_H). Shield: strict priority without a bucket gets a per-class bucket; if still unsafe, WFQ with guaranteed-rate, delay-budget, then priority weights.",
           "- Errors the validation caught before use (13 Oct): missing burst term (deep per-flow buckets starved best-effort); an unchecked fallback; a hybrid-EDF case (now removed).\n"]
    T = D.get("t5")
    if not T:
        return missing(md, "theory/t5_v4_validation.json")
    md.append("| traffic | allowed configurations | runs under allowed configurations failing the gate | exhaustive optimum allowed? | best allowed − optimum, pp |")
    md.append("|---|---|---|---|---|")
    for m, x in T.items():
        md.append(f"| {SHORT.get(m, m)} | {x['n_safe']} of {x['n_configs']} | {x['safe_runs_failing_gate']} of {x['safe_runs']} | {'yes' if x['optimum_safe'] else 'no'} | {pm(x['price_of_safety_pp'], x['price_hw'])}{' (same)' if x['price_equivalent'] else ''} |")
    md.append("\n(`theory/t5_v4_validation.json`)\n")


def sec_theory(md, D):
    md.append("## 9. Theory T1–T4\n")
    md += ["- **T1 delay bounds** (network calculus, latency-rate servers): strict priority D_p ≤ (σ_p + Σ_H σ_h + L) / (C − Σ_H ρ_h); WFQ D_c ≤ σ_c / R_c + L / R_c + 2 L / C; class buffer caps the delay at B_c / rate. Held in every one of 120 controlled runs and every unpoliced exhaustive run (`theory/t1_sweep.csv`, `t1_check.csv`).",
           "- **T2 feasibility map:** without policing gaming has no bound above 0.88 of the link (the sum of its guarantees); within 50 ms up to about 0.7 under strict priority. A one-frame per-flow bucket gives 46.6 ms under strict priority at any load, at the cost of its drops (`theory/t2_map.csv`).",
           "- **T3 reduction lemma:** FIFO queues + oldest head of line serve in the order of one FIFO per class; per-flow queues only move where drops fall. Consequence seen in section 5: splitting a class's buffer over 4 queues makes each flow's quarter overflow when there are few gaming flows.",
           "- **T4 adaptation is necessary:** see section 4 for the final space.",
           "Full text: `theory/REPORT_THEORY.pdf` (12–13 Oct, old space; T1–T3 do not depend on the simulator fix; T4 recomputed in section 4).\n"]


def sec_qtheory(md, D):
    md.append("## 9b. Queueing theory against the simulator and the testbed (E1–E7, 14 Oct)\n")
    md += ["Every prediction was computed from the traffic alone and saved, with a timestamp and a SHA-256 fingerprint, before any run (`qtheory/predictions.json`; testbed: `qtheory/testbed/predictions_testbed.json`). No prediction was changed afterwards; no scheduler logic was changed. Full report: vault note *Queueing theory vs simulator — experiments E1–E7* and *Queueing theory — simulator and testbed*.",
           "- **Simulator: 9 of 17 checks pass.** Delay bounds hold (0 violations in 160 runs, tightness 0.91–0.99 where under 50 ms); deadline order = arrival order and oldest head of line = one arrival-order queue exactly; voice follows Cobham's priority formula (ratio 0.96–0.99), gaming needs the batch correction (0.69–1.12). Fails: the fluid rate model misses the knees by 0.6–1.0 Mbit/s (traces swing ±2.5 Mbit/s per second; a per-1-s model fits within 0.14, post hoc); misses cross 1 % at 4.8–6.1 × the burst limit, not at it; the shared queue hurts 0.5–3.5 compliant flows, not 7; M/M/1/K underestimates loss about 800× at load 0.92.",
           "- **Against the claim 'no fixed configuration is best':** on the task's own requirements strict priority is never worse than WFQ on the load × burst map (points: both 9, strict priority only 8, WFQ only 0, neither 23). The case for adapting rests on the 'neither' region (the configuration decides who loses) and on isolating a misbehaving flow (queue setup), and on the gate's best-effort condition, which the map does not contain."]
    T = H.J("qtheory", "testbed", "testbed_theory_results.json")
    if not T:
        return missing(md, "qtheory/testbed/testbed_theory_results.json")
    e3 = [x for x in T.get("E3", []) if x["valid"]]
    e1 = T.get("E1", [])
    e7 = [x for x in T.get("E7", []) if "cobham_voice_ms" in x]
    e7l = [x for x in T.get("E7", []) if "mm1k_loss_pct" in x]
    e6 = T.get("E6", [])
    md.append("- **On the testbed** (88 runs, same scenarios and seeds 1–2; predictions and criteria frozen at 03:04, before the first run; E2, E4, E5 not runnable there):")
    md.append(f"  - testbed against simulator: delivered gaming rate within {max(abs(x['s_g_tb'] - x['s_g_sim']) for x in e1):.3f} Mbit/s at all {len(e1)} E1 points; gaming misses within {max(abs(x['tb_gaming_miss'] - x['sim_gaming_miss']) for x in T['E3']):.2f} pp in all {len(T['E3'])} E3 runs; compliant flows hurt equal in {sum(x['tb_hurt'] == x['sim_hurt'] for x in e6)} of {len(e6)} E6 runs. **The theory verdicts are the same as in the simulator.**")
    md.append(f"  - E3 delay bound: {sum(x['violation'] for x in e3)} violations in {len(e3)} runs, by " + ", ".join(f"{x['tb_max_ms'] - x['bound_ms']:.2f} ms" for x in e3 if x['violation']) + "; where the bound is under 50 ms the measured maximum is " + f"{min(x['tb_tight'] for x in e3 if x['bound_ms'] <= 50):.2f}–{max(x['tb_tight'] for x in e3 if x['bound_ms'] <= 50):.2f} of it.")
    md.append(f"  - E7: voice mean wait / Cobham {min(x['ratio_voice_cobham_tb'] for x in e7):.1f}–{max(x['ratio_voice_cobham_tb'] for x in e7):.1f} (fail); testbed voice is {min(x['tb_voice_mean_ms'] - x['sim_voice_ms'] for x in e7):.2f}–{max(x['tb_voice_mean_ms'] - x['sim_voice_ms'] for x in e7):.2f} ms above the simulator at every load (a constant floor: radio-simulator jitter and transmission, measured at the phone). Gaming / batch-corrected {min(x['ratio_gaming_batch_tb'] for x in e7):.2f}–{max(x['ratio_gaming_batch_tb'] for x in e7):.2f} (pass). M/M/1/K loss within ×2 at {sum(0.5 <= x['ratio_tb_over_mm1k'] <= 2 for x in e7l)} of {len(e7l)} loads.")
    md.append("  - E1: the fluid model within 0.2 Mbit/s at " + f"{sum(abs(x['s_g_tb'] - x['s_g_A2']) <= 0.2 for x in e1)} of {len(e1)} points; the 1-second model (frozen before the testbed, a true prediction there) at {sum(abs(x['s_g_tb'] - x['s_g_1s']) <= 0.2 for x in e1)} of {len(e1)}. Conservation fails by the frozen criterion at {sum(not x['sum_ok'] for x in e1)} points by ≤ 0.09 Mbit/s: the testbed counts packets by send time (an accounting effect).")
    md.append("  - **The same ≈ 0.6–0.7 ms offset explains the E3 excesses, the voice floor and the live run's drop-late gap** (section 6): the real link adds it to every packet, the simulator does not. Not corrected after the fact. Full note: vault *Queueing theory — simulator and testbed*.")
    md.append("")


def sec_cost(md, D):
    md.append("## 10. Processing cost per configuration (testbed)\n")
    md.append("- **Method.** The kernel times the scheduler's two BPF programs (`kernel.bpf_stats_enabled=1`, read-only `psctl progstats`): run count and total run time before and after each run. Drop-free light load (4 calls, gaming 0.5, best-effort 0.3 of the link), 4 repetitions, baseline plus each stage changed alone. A first pass at gaming 0.7 was discarded: its drops confounded cost per packet and its spread (median 18.5 %) exceeded the differences. Rows with EDF outer rules were measured before EDF was removed; they are kept as reference.\n")
    K = D.get("cost2")
    if not K:
        return missing(md, "testbed2/cost2_summary.json")
    md.append("| configuration | scheduler CPU per packet, ns (95 %) | enqueue ns per call | dequeue ns per call | vs baseline | runs | drops per run |")
    md.append("|---|---|---|---|---|---|---|")
    for r in K["rows"]:
        md.append(f"| {FN(r['cfg'])} | {r['per_pkt']:.0f} ± {r['per_pkt_hw']:.0f} | {r['enq']:.0f} | {r['deq']:.0f} | {r['ratio']:.2f}× | {r['n']} | {r['drops_per_run']:.0f} |")
    md.append(f"\nMedian run-to-run spread {K['median_spread_pct']:.1f} % (`testbed2/cost2_summary.json`).\n")


def sec_pcf(md, D):
    md.append("## 11. PCF action list (for the meeting)\n")
    md.append("From TS 23.503 Table 6.3.1: MBR (per flow) and Session-AMBR reach the UPF and are wired to the current PCF agent; GBR and 5QI reach the UPF but not our scheduler (weights and classes are typed in); ARP is admission only (3GPP: no effect on scheduling) and nothing enforces it in our testbed; gate status is all-or-nothing. Vault note *PCF action list — what the PCF can change and where it lands*.\n")


def sec_superseded(md, D):
    md.append("## 12. Earlier results that are superseded, and why\n")
    md += ["- **Phase 1 (12 Oct)**, agents per fixed traffic model on the old 5 280-configuration space: superseded by section 4.",
           "- **Phase 2 (13 Oct afternoon)** and **phase 2b (13 Oct night)**, agents trained on single noisy simulator runs (792-configuration space with EDF): they settled on one configuration family for every mix. Superseded by the table-trained agent of section 5 on the 528 space.",
           "- **Results on the 792 space with EDF** (13 Oct): the earlier 'optimum beats the shield at gaming 1.1' came from plain EDF trading gaming against best-effort; EDF is removed and on the final space the optimum is allowed by the shield at gaming 0.9 and 1.1 (section 8).",
           "- **The per-period live run planned on 13 Oct** (each period a separate run, configuration chosen from the period's description): replaced by the continuous run of section 6, which measures the traffic and the switching.",
           "- **First processing-cost pass**: discarded (section 10).",
           "- **'Timing noise explains the EDF gap'**: wrong for the drop-late case; the cause was the simulator's drop-late (section 7).\n"]


def sec_problems(md, D):
    md.append("## 13. Problems, decisions taken alone, what is not done\n")
    md += ["**Problems (fixed):** machine reboot on 12 Oct (cluster address lost, another Wi-Fi device took it; alias moved to loopback; disk at the eviction line, 51 GB cache deleted with the user's OK; kubelet restart; PCF image rebuilt; two dead UE tunnels excluded automatically); `setdefault` recomputing a frame table on every simulator step; three shield errors caught by validation; the simulator's drop-late semantics; in the live-run smoke tests, NAT mappings expiring for idle flows and voice policed at a stale call count.",
           "**Decisions taken alone (flagged):** simulator for training, testbed for checking and the live run; reward penalty 20 and best-effort weight 0.4; training from a score table on seeds 11–15 instead of single runs; 3000 updates, network 128 × 128; testbed-sized mixes (≤ 18 voice + gaming flows); the shield's rules; the 5 % best-effort floor kept from v3. Live run: 5-minute periods, decisions every 10 s, 30 s / 60 s measurement windows, switch after two identical choices, flow counts from the session table, re-install for a configuration change, agent seed 0 chosen in advance, three policies of about 1 hour each. 'Remove EDF' read as removing plain EDF and the voice-first hybrid (a one-line change if the hybrid should stay).",
           "**Decisions taken alone on 14 Oct (flagged):** the training score leaves out the heavy flow (as on 7 Oct); the agent's flapping was reported, not fixed by a switching penalty, so that the live run tests the agent frozen before it; the queueing-theory runs used 10 seeds in the simulator and 2 on the testbed, voice at its wire rate 0.457 Mbit/s, and the 'recommended setup' as the task defined it (round robin per flow plus a per-flow bucket), not the 7 Oct report's (join the shortest queue, no bucket); the testbed analysis was fixed twice after the runs (scenario registration; maximum delay from the packet records), with no prediction or criterion changed.",
           "**Not done:** a theoretical bound on switching cost (measured instead, section 6); a switching penalty in the training score; correcting the simulator for the ≈ 0.6–0.7 ms the real link adds to every packet (found after the predictions were frozen; a decision for the user); E2, E4 and E5 on the testbed; re-scoring with 3GPP's 20 ms core delay share; the PCF agent (set aside by the user); the NOMS paper.\n"]


def sec_files(md, D):
    md.append("## 14. Where everything is\n")
    md.append("| what | where |")
    md.append("|---|---|")
    for a, b in [("Action space, score table, training, evaluation", "`scripts/rl/ps_agent/` (space, phase2c_table, phase2c_train, phase2c_knn, phase2b_eval, verify_actions, verify_live, testbed2, testbed2_summary, audit_replay)"),
                 ("Continuous live run (controller, traffic, analysis)", "`scripts/rl/ps_agent/live_cont.py`; results `results/pktsched/live_cont/`"),
                 ("Theory and shield", "`scripts/rl/ps_theory/` (t1, t1_sweep, t1_check, t2, t4, t5, t5_v3, v3_analysis)"),
                 ("Simulator (with the 13 Oct fix)", "`scripts/rl/pktsched/` (16 tests: `python3 test_pktsched.py`)"),
                 ("Real scheduler (BPF) and its change log", "`scripts/rl/bpfsched/`, `results/pktsched/SPEC.md` §11"),
                 ("Exhaustive results", "`results/pktsched/agent1/truth_v3_*.csv.gz` (8 models), `phase2b/eval_exhaustive.csv.gz` (12 test mixes)"),
                 ("Adaptive agents and their evaluation", "`results/pktsched/phase2c/`"),
                 ("Testbed campaigns", "`results/pktsched/testbed2/` (coverage, coverage_edfv, cost2, confirm, audit)"),
                 ("This document", "`results/pktsched/handoff/HANDOFF_14OCT.pdf` (+ vault copy)")]:
        md.append(f"| {a} | {b} |")
    md.append("")


def all_sections(md, D):
    for f in (sec_method, sec_space, sec_fixed, sec_confirm, sec_shift, sec_live, sec_fidelity, sec_t5, sec_theory, sec_qtheory, sec_cost, sec_pcf, sec_superseded,
              sec_problems, sec_files):
        f(md, D)
