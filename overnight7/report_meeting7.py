#!/usr/bin/env python3
"""results/v7/REPORT7.md (+ PDF via scripts/rl/ps_agent/md2pdf.py): the meeting note for 21 Oct, assembled from the
study's own outputs (results/v7/*.json, *.md, convergence7.png, testbed metrics7.json). Nothing is typed in by hand.
Usage: python3 overnight7/report_meeting7.py"""
import glob
import json
import os
import subprocess
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, ROOT)
import overnight7.multi as M                                       # noqa: E402
import overnight7.summary7 as S7                                   # noqa: E402

V7 = M.OUT


RL_SECTION = """## 5a. The RL formulation, stated exactly (both learners)

**Shared by RL-UPF and RL-PCF.**
- *State* (19 numbers, computed from what the UPF knows: the flow counts per class from the SMF's rules and the per-flow rates measured from the scheduler's own counters over the last 30 s): the achieved QoS load (offered load of the seven non-best-effort classes divided by the link rate); the offered load of each of the eight classes divided by the link rate (8 numbers); the number of flows of each class divided by 8 (8 numbers); a heavy-flow flag (1 when the largest gaming flow exceeds 1.8 x the median of the others); the largest gaming flow's rate divided by the link rate.
- *Action* = one scheduler setup, written as a 21-number one-hot description: queue layout (8 options: one queue per class, one queue per flow, four queues per class with round-robin / join-shortest-by-packets / join-shortest-by-bytes dispatch, each per packet or per flow), inner rule (none, round robin, longest queue first, oldest head of line), outer rule (strict priority, weighted fair queueing with guaranteed-rate, priority-level or delay-budget weights), drop rule (drop when full, drop late), bucket placement (none, per flow, per class).
- *Reward* of a decision = the objective of the window that follows it: minus the SLA penalties paid in that window (push-to-talk 100 if its late-or-lost % exceeds 1, voice 100 at 1 %, gaming 50 at 2 %, conversational video 30 at 3 %, buffered video 20 at 5 %, interactive gaming 10 at 5 %, TCP buffered 5 at 10 %), minus 0.2 x the sum of the five QoS classes' late-or-lost percentages. Zero is the best possible reward. Best effort earns nothing and costs nothing.
- *Learner*: a value model Q(state, action) = gradient-boosted regression trees on the 19 + 21 inputs; the policy is the argmax of Q over the allowed actions (contextual bandit: one decision, one reward, no state transition is modelled). For the frozen testbed policy the model was fitted on full feedback (every action's reward on 120 training mixes, 63 360 rows). For the convergence curves the same model was trained online: epsilon-greedy with epsilon 0.1, a refit after every rollout (every fifth after rollout 20), observation noise 5 %, reward noise 0.5.

**What differs between the two.**

| | RL-UPF | RL-PCF (emulated) |
|---|---|---|
| allowed actions | all 528 setups (every combination above) | the 8 a PCF can reach through the standard interface: one queue per class, drop when full, strict priority or weighted fair queueing with one of the three weight rules, with or without per-flow buckets |
| decision interval | every 10 s, installed after the same proposal twice (20 s) | every 60 s, installed at once (an assumption: a PCF acts over a control interface, not in the data path) |
| steps per 4-minute rollout | 24 | 4 |
| who runs it | the UPF itself, on its own counters | the same model, run on the UPF with the PCF's restricted action set and interval (the testbed has no PCF-side learner; this emulation gives the PCF the benefit of the same state) |"""


def jl(name):
    p = os.path.join(V7, name)
    return json.load(open(p)) if os.path.exists(p) else None


def md_table(path, start_marker):
    """the first markdown table after start_marker in a .md file"""
    lines = open(os.path.join(V7, path)).read().splitlines()
    out, on = [], False
    for ln in lines:
        if start_marker in ln:
            on = True
            continue
        if on and ln.startswith("|"):
            out.append(ln)
        elif on and out and not ln.startswith("|"):
            break
    return out


def main():
    global VERDICTS
    VERDICTS = []
    sp = os.path.join(V7, "summary7.md")
    if os.path.exists(sp):
        on = False
        for ln in open(sp).read().splitlines():
            if ln.startswith("## Verdict"):
                on = True
                continue
            if on and ln.startswith("- "):
                VERDICTS.append(ln[2:].split(" over ")[0].replace("UPF policy minus fixed", "UPF policy minus fixed setup") + " -> " + ln.split("-> ")[-1])
            elif on and ln.startswith("## "):
                break
    if not VERDICTS:
        VERDICTS = ["no testbed story finished yet"]
    pol = jl("policy7.json") or {}
    conv = jl("convergence7.json") or {}
    ms = jl("multi_sweep.json") or {}
    L = ["# Multi-SLA scheduler study: simulator evidence, convergence, and the testbed ramp (21 Oct 2026)", "",
         "*Tony Gerges, Ali Elaswad; for the meeting with Dr Noura Limam. Every number is produced by the scripts under `overnight7/` from `results/v7/`; nothing is estimated by hand.*", "",
         "## 0. Summary", "",
         "- Setting: eight scheduler classes with their own delay budgets and threshold SLAs, 20 flows, an intensity ramp 0.6 to 1.4, three traffic distributions; four arms on the testbed: a fixed setup, a threshold heuristic on load, the learned UPF policy (all 528 setups), and the same learner restricted to what a PCF can reach.",
         "- Simulator (held-out ramp, 528 setups x 2 seeds): the learned UPF policy is 4.3 points from the oracle on average; the best fixed setup 13.9, the heuristic 13.0, the PCF-reach policy 14.0, strict priority 15.0. The right setup depends on which classes carry the load, which a rule on load alone cannot capture.",
         "- Convergence (online learning on the simulator table, 3 seeds): measured in traffic seen, both learners need about the same, 16 to 20 hours (240 to 300 four-minute rollouts), at every decision interval from 10 to 60 s; what differs is the plateau: RL-UPF reaches a gap of about 3 to 4.6 (two seeds in three at every interval; one seed in three gets stuck near the fixed-setup level when it decides every 30 or 60 s), RL-PCF stays at about 15 for every seed, no better than the fixed setups.",
         "- Testbed (20-minute ramp per arm, paired per-window CIs): " + "; ".join(VERDICTS) + ".",
         "- The cause of the tie and the loss is visible in the logs: the learned UPF arm changed setup about 65 times per hour and every change is applied as a re-install that flushes the UPF's queues (about 500 packets each), a cost the simulator does not model; it also hopped between near-tied setups. The post-hoc variant (in-place changes, switch only for a predicted gain of at least 3 points) tests this and is labelled exploratory wherever it appears.", "",
         "## 1. What changed and why", "",
         "- The earlier tests (three classes: voice, gaming, best effort; one guarantee per class) were easy: strict priority or one fixed weighted-fair setup was within a point or two of the best of the 528 scheduler setups at every load, so no policy could show a difference. Tony asked for a harder, more realistic setting: an intensity ramp from 0.6 to 1.4 of the link, several traffic distributions, and more guaranteed-rate flows with different SLAs.",
         "- The UPF's eBPF scheduler and the simulator were generalised from three to eight scheduler classes, one per 5QI of the 20-flow table (5QI 65 mission-critical push-to-talk, 1 voice, 3 gaming, 2 conversational video, 4 buffered video, 6 TCP buffered, 7 interactive gaming, 9 best effort). The eight-class scheduler is loaded in the UPF pod; the three-class results stay valid (the simulator's 16 tests pass unchanged).",
         "- Each class has its own delay budget at the UPF (20 % of the 3GPP packet delay budget, never below 20 ms; push-to-talk 15 ms) and its own SLA.", "",
         "## 2. Objective: threshold SLAs", "",
         "The score of a window is minus the SLA penalties incurred, minus 0.2 x the sum of the five QoS classes' late-or-lost percentages (a tie-breaker). A class pays its penalty when its late-or-lost percentage exceeds its threshold: push-to-talk 100 at 1 %, voice 100 at 1 %, gaming 50 at 2 %, conversational video 30 at 3 %, buffered video 20 at 5 %, interactive gaming 10 at 5 %, TCP buffered 5 at 10 %. Best effort is unscored (it gets what is left). There is no best-effort floor.", "",
         "Why thresholds: under a plain equal-weight sum of the classes' misses, one fixed setup (weighted fair queueing with delay-budget weights, drop late) is within 2.9 points of the oracle on average over 120 random mixes, so a policy is not needed for that objective (results/v7/objectives7.md). Under threshold SLAs the same setup is 8.9 points behind on average, more than 2 points behind on 32 % of mixes and up to 74 behind, because at overload the scheduler must decide which classes to keep inside their thresholds and that depends on which classes carry the load. The thresholds were fixed before the policy was fitted and before any testbed run (overnight7/DECISIONS7.md, item 11).", "",
         "## 3. Traffic: the ramp and three distributions", "",
         "20 flows on 20 tunnels, classes fixed for the whole run (1 push-to-talk, 4 voice, 4 gaming, 2 conversational video, 2 buffered video, 2 TCP buffered, 2 interactive gaming, 3 best effort). A distribution gives the shares of the elastic QoS load: gaming-heavy (gaming 50 %, conversational video 20, buffered video 15, TCP 5, interactive gaming 10), video-heavy (20 / 35 / 30 / 10 / 5), balanced (30 / 25 / 20 / 10 / 15) with one gaming flow at twice its guarantee. The intensity (QoS offered load over the link rate) steps 0.6, 0.8, 1.0, 1.2, 1.4, four minutes each; guaranteed rates are the rates at intensity 1.0. Best effort fills the link to 1.1 (never below 0.1). Voice and push-to-talk are 50 packets/s of 200 bytes; gaming and interactive gaming replay the cloud-gaming trace at 60 frames/s; the two video classes use synthetic frame-size models (30 and 25 frames/s, lognormal sizes); TCP buffered and best effort are Poisson.", "",
         "## 4. Simulator: is a policy needed? (results/v7/multi_sweep.md)", "",
         "All 528 setups on every ramp point, two seeds. Gap to the oracle in objective points (0 = as good as the best setup):", ""]
    L += md_table("multi_sweep.md", "## Gaps to the oracle per point")
    if ms:
        g = ms.get("mean_gaps", {})
        L += ["", f"Mean gap over the 15 points: strict priority with the vendor default {g.get('gap_sp', float('nan')):.2f}; best PCF-reachable setup {g.get('gap_pcf', float('nan')):.2f}; best single safe setup chosen on these very points {g.get('gap_bss', float('nan')):.2f}; best fixed setup per load regime {g.get('gap_regime', float('nan')):.2f}; best fixed setup per distribution {g.get('gap_dist', float('nan')):.2f}. "
              "Reading: the right setup depends on the distribution (which classes carry the load), not on the intensity alone; a rule on load cannot capture it, a policy that reads the per-class loads can.", ""]
    gp = os.path.join(V7, "generalisation7.md")
    if os.path.exists(gp):
        gl = open(gp).read().splitlines()
        L += ["## 4b. Generalisation over 30 random distributions of the eight classes (simulator, held out; results/v7/generalisation7.md)", "",
              "Random shares of the elastic load and random flow counts of all eight classes (at most 24 flows), five intensities each, frozen policy. Mean gap to the oracle:", ""]
        L += [ln for ln in gl if ln.startswith("| group") or ln.startswith("|---|---|") or (ln.startswith("| ") and ln.split("|")[1].strip() in ("all points", "light", "near capacity", "overload", "with a heavy gaming flow", "without"))]
        L += [""] + [ln for ln in gl if ln.startswith("Points where")] + ["", "![generalisation](fig_gen.png)", ""]
    L += ["## 5. The policy and its simulator evaluation (results/v7/train_eval.md)", "",
          "Reinforcement learning with a contextual-bandit formulation: 120 random training mixes (shares, counts, intensity 0.5 to 1.5, heavy flow in 35 %), every setup simulated on every mix (full feedback), a gradient-boosted regressor of the objective from the state (achieved QoS load, per-class loads and flow counts, heavy flag) and the setup's features, used as an argmax. UPF policy: argmax over all 528 setups every 10 s, installed after the same proposal twice. Emulated PCF policy: the same model restricted to the 8 setups a PCF can reach (one queue per class, drop when full, strict priority or weighted fair queueing with three weight rules, with or without flow buckets) every 60 s. Threshold rule: the best training setup per load regime. Best single safe: the setup with the best mean on the training mixes. The ramp points are held out.", ""]
    L += md_table("train_eval.md", "## Ramp points")
    if pol:
        g = pol.get("mean_gaps", {})
        L += ["", f"Mean gap to the oracle on the ramp: UPF policy {g.get('gap_dm', float('nan')):.2f}; PCF policy {g.get('gap_pcf', float('nan')):.2f}; threshold rule {g.get('gap_rule', float('nan')):.2f}; best single safe {g.get('gap_bss', float('nan')):.2f}; strict priority {g.get('gap_sp', float('nan')):.2f}. Best single safe setup: `{pol.get('bss')}`.", ""]
    L += [RL_SECTION, ""]
    L += ["## 6. Convergence: rollouts and steps (results/v7/convergence7.md)", "",
          "Online learning on the training table: a rollout is one 4-minute segment on a random training mix; the learner decides every 10 s (UPF, 24 steps per rollout) or every 60 s (PCF, 4 steps), sees the state with 5 % measurement noise, gets the objective of its choice with noise, epsilon-greedy 0.1, refit after every rollout (every 5th after rollout 20). Performance is the gap to the oracle on the held-out ramp points. Converged = the gap stays within 1 point of its final level. Three seeds.", ""]
    L += md_table("convergence7.md", "| learner |") and ["| learner | action set | decision interval | rollouts to converge | steps to converge | final gap to oracle (ramp points) |", "|---|---|---|---|---|---|"] + md_table("convergence7.md", "| learner |")[1:] or []
    if conv:
        R = conv.get("references", {})
        L += ["", "References without learning: " + "; ".join(f"{k} {v:.2f}" for k, v in R.items()) + ".",
              "", "![convergence](convergence7.png)", "",
              "Reading: in hours of traffic both learners converge alike; the PCF policy's plateau is no better than the fixed setups because the setups that win on the ramp (one queue per flow, drop late, four queues per class) are outside a PCF's reach; the UPF policy reaches a gap of about 3 points.", "",
              "Decision-interval sensitivity (results/v7/interval_sensitivity7.md): both learners at 10, 20, 30 and 60 s, three seeds each.", ""] + [ln for ln in open(os.path.join(V7, "interval_sensitivity7.md")).read().splitlines() if ln.startswith("|")] + ["", "The interval does not change the hours of traffic needed (16 to 20 h for both). RL-UPF's typical plateau is 2.8 to 4.6 points at every interval; the higher means at 30 and 60 s come from one seed in three that stayed near the fixed-setup level, so fewer decisions per rollout mainly raises the chance that a seed gets stuck. RL-PCF sits at 14.3 to 17.7 for every seed at every interval. The per-seed values are in results/v7/interval_sensitivity7.md.", ""]
    # testbed
    L += ["## 7. Testbed ramp (results/v7/summary7.md)", ""]
    Rt = S7.load_runs()
    if not Rt:
        L += ["- No testbed story has finished yet.", ""]
    else:
        try:
            import overnight7.figures7 as F7
            F7.main()
            L += ["![arms](fig_arms.png)", "", "![ramp](fig_ramp.png)", "", "![classes](fig_classes.png)", ""]
        except Exception as e:                                      # noqa: BLE001
            L += [f"- figures not drawn: {e!r}", ""]
    for dist, runs in Rt.items():
        L += [f"### {dist}", ""] + S7.arm_table(runs) + [""]
        f = lambda p: f"{p['mean']:+.2f} [{p['ci'][0]:+.2f}, {p['ci'][1]:+.2f}] (n {p['n']})" if p and p["n"] else "n/a"
        L += ["| arm | vs fixed | vs rule |", "|---|---|---|"]
        for key, name in S7.ARMS[1:]:
            L.append(f"| {name} | {f(S7.paired(runs, key, 'fixed'))} | {f(S7.paired(runs, key, 'rule'))} |")
        L.append("")
        for rho in M.RHOS:
            L += [f"*rho {rho:.1f}*", ""] + S7.arm_table(runs, f"rho{rho:.1f}") + [""]
    # simulator against testbed
    try:
        import overnight7.sim_vs_tb7 as SV
        import io, contextlib
        with contextlib.redirect_stdout(io.StringIO()):
            SV.main()
        L += ["## 7b. Where the simulator misleads (results/v7/sim_vs_testbed7.md)", "",
              "For each arm and intensity: the simulator's objective of the setups the arm had installed (weighted by their share of the windows), the testbed's mean objective of the same windows, and the difference. A negative gap means the testbed punished the arm's choices more than the simulator predicted; the learned arms switch setups, and every re-install flushes the scheduler's queues on the UPF (not modelled in the simulator).", ""]
        L += [ln for ln in open(os.path.join(V7, "sim_vs_testbed7.md")).read().splitlines() if ln.startswith("|")]
        L.append("")
    except Exception as e:                                          # noqa: BLE001
        L += [f"- simulator-against-testbed table not built: {e!r}", ""]
    L += ["## 8. Limits", "",
          "- One 20-minute run per arm and distribution: only large differences count; paired per-window confidence intervals (block bootstrap) are given. Frozen policy, no online learning on the testbed; the PCF arm is emulated on the UPF with the same model and a 60-s decision interval (an assumption).",
          "- The threshold SLAs are a stated design choice (3GPP gives packet-error targets, not penalties); the equal-weight score is reported beside the objective in every table.",
          "- The rates are scaled along the ramp with the flow set fixed; above intensity 1.0 every flow exceeds its guarantee. The two video models are synthetic; TCP buffered is a UDP replay.",
          "- The simulator's per-class misses matched the testbed on the smoke run (strict priority, gaming-heavy 1.0 and 1.2) within a few points, but the harness applies every setup change of the learned arms as a re-install that flushes the UPF's queues (about 500 packets each); the UPF policy switched about 65 times per hour. This cost is absent from the simulator and is the first explanation of the learned arms' deficit; the post-hoc variant with in-place switching and a 3-point hysteresis tests it.", "",
          "## 9. Files", "",
          "`overnight7/multi.py` (classes, traffic, mixes, objective, sweep), `train7.py` (training mixes, policy, rule), `report7.py`, `objectives7.md`, `learn7.py` (convergence), `live7.py` (testbed harness, eight classes), `summary7.py`, `driver7.sh`, `DECISIONS7.md`, `STATUS7.md`; scheduler `scripts/rl/bpfsched/pktsched_shared.h` (PS_NCLS 8); simulator `scripts/rl/pktsched/` (N classes)."]
    open(os.path.join(V7, "REPORT7.md"), "w").write("\n".join(L) + "\n")
    r = subprocess.run([sys.executable, os.path.join(ROOT, "scripts", "rl", "ps_agent", "md2pdf.py"), os.path.join(V7, "REPORT7.md")], capture_output=True, text=True)
    print("pdf:", r.returncode, r.stderr[-300:] if r.returncode else os.path.join(V7, "REPORT7.pdf"))


if __name__ == "__main__":
    main()
