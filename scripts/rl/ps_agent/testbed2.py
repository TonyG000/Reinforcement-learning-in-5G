#!/usr/bin/env python3
"""Testbed campaigns of 13 Oct 2026 (results/pktsched/testbed2/), both through the v3 runner ps_study3.tb_run:

  confirm : the agent's picks against the sweep winner, the exhaustive optimum and the baseline, at the two traffic models
            where the configuration matters (gaming 0.9 and 1.1 of the link), test seeds 1-3. Adds the one agent pick that
            failed the gate in the simulator (gaming 1.1). 11 configurations x 3 seeds = 33 runs.
  cost    : processing cost per configuration. One factor at a time from the baseline (strict priority, 1 queue per class,
            arrival order, drop when full, no bucket) plus the v3 recommended configuration and the agent's plateau, gaming 0.7
            of the link (not overloaded: every packet is enqueued and dequeued), seeds 1-2. Before and after each run
            `psctl progstats` reads the run count and total run time of the qdisc's enqueue and dequeue programs
            (kernel.bpf_stats_enabled=1); cost = delta run time / delta run count, per program and per enqueued packet.
Usage: testbed2.py coverage | coverage_edfv | confirm | cost | live"""
import csv
import json
import os
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.dirname(HERE))
import ps_study3 as S                                              # noqa: E402

P = S.P
OUT = os.path.join(P.ROOT, "results", "pktsched", "testbed2")
S.OUT = OUT

CONFIRM = {
    "g0.90": ["1pc|-|SP|FIFO|tail|none",                       # baseline
              "1pc|-|WFQ-gbr|EDFSEND|late|none",               # v3 sweep winner at this point
              "4pc.RR-pkt|OHOL|WFQ-gbr|EDFSEND|late|class",    # agent, training seed 0
              "4pc.JSQB-flow|OHOL|SP|EDFSEND|late|class",      # agent, training seed 1 (strict-priority variant of the plateau)
              "4pc.RR-pkt|OHOL|EDF|FIFO|CODEL|none"],          # exhaustive optimum (EDF niche)
    "g1.10": ["1pc|-|SP|FIFO|tail|none",
              "4pc.JSQB-flow|RR|WFQ-gbr|EDFSEND|late|none",    # v3 sweep winner
              "4pc.RR-flow|OHOL|WFQ-gbr|FIFO|tail|class",      # agent, training seed 0
              "1pc|-|WFQ-gbr|FIFO|late|class",                 # agent, training seed 2
              "1pf|RR|EDF|FIFO|late|none",                     # exhaustive optimum
              "1pc|-|WFQ-pdb|FIFO|late|link"],                 # agent seed 4: failed the voice gate on 1 of 10 sim seeds
}
BASE = dict(setup="1pc", inner="-", outer="SP", wfq=None, order="FIFO", drop="tail", tb="none")
ONE_AT_A_TIME = [dict(outer="WFQ", wfq="gbr"), dict(outer="EDF"), dict(setup="4pc.RR-pkt", inner="OHOL"),
                 dict(setup="4pc.JSQB-flow", inner="OHOL"), dict(setup="1pf", inner="RR"), dict(setup="4pc.RR-pkt", inner="LQF"),
                 dict(order="EDFSEND"), dict(order="EDFVC"), dict(drop="late"), dict(drop="RED"), dict(drop="CODEL"),
                 dict(tb="flow"), dict(tb="class"), dict(tb="link")]
EXTRA = ["4pc.JSQB-flow|OHOL|WFQ-gbr|FIFO|tail|none",          # v3 recommended one-setting-for-all
         "4pc.RR-pkt|OHOL|WFQ-gbr|EDFSEND|late|class"]         # agent plateau (gaming 0.9, seed 0)


# coverage (13 Oct, the user's request): every value of every stage of the reduced 660-configuration space on real traffic
# at least once, compared with the simulator on the same seeds (the exhaustive truth already has these configurations)
COVERAGE = ["1pc|-|SP|FIFO|tail|none",
            "1pf|RR|WFQ-gbr|FIFO|late|flow",
            "4pc.RR-pkt|OHOL|WFQ-prio|FIFO|tail|class",
            "4pc.RR-flow|LQF|WFQ-pdb|FIFO|late|none",
            "4pc.JSQP-pkt|RR|EDF|FIFO|late|class",
            "4pc.JSQP-flow|OHOL|SP|FIFO|late|flow",
            "4pc.JSQB-pkt|LQF|WFQ-gbr|FIFO|tail|class",
            "4pc.JSQB-flow|OHOL|EDF|FIFO|tail|flow"]
COVERAGE_POINTS = ["g0.90", "m2x"]
# hybrid outer rule EDFV (new qdisc code, 13 Oct evening): every dispatch family and both drop policies at least once,
# with and without a bucket, on real traffic vs the simulator; plus the plain-EDF twins already run in COVERAGE
COVERAGE_EDFV = ["4pc.JSQP-pkt|RR|EDFV|FIFO|late|class",        # twin of the coverage EDF configuration that lost 42 % voice
                 "4pc.JSQB-flow|OHOL|EDFV|FIFO|tail|flow",       # twin of the other coverage EDF configuration
                 "1pf|RR|EDFV|FIFO|late|none",                   # the gaming-1.1 winner family (simulator)
                 "4pc.RR-flow|RR|EDFV|FIFO|late|none"]           # the gaming-0.9 EDF family (simulator)


# cost, second pass (13 Oct night): drop-free light load so every packet is enqueued and dequeued exactly once (the first
# pass at gaming 0.7 + best-effort topping up to 1.1 dropped packets, which confounds cost per packet), 4 repetitions,
# the stages of the final 792-configuration space only, on the final qdisc object (with EDFV)
COST2_SCN = "cost-0.82"                                           # 4 calls, 8 gaming flows at 0.5 of the link, best-effort 0.3
COST2_CFGS = ["1pc|-|SP|FIFO|tail|none",                          # baseline
              "1pc|-|WFQ-gbr|FIFO|tail|none", "1pc|-|EDF|FIFO|tail|none", "1pc|-|EDFV|FIFO|tail|none",          # outer rule
              "4pc.RR-pkt|OHOL|SP|FIFO|tail|none", "4pc.JSQB-flow|OHOL|SP|FIFO|tail|none", "1pf|RR|SP|FIFO|tail|none",  # queues + dispatch
              "4pc.RR-pkt|RR|SP|FIFO|tail|none", "4pc.RR-pkt|LQF|SP|FIFO|tail|none",                           # inner rule
              "1pc|-|SP|FIFO|late|none",                                                                          # drop policy
              "1pc|-|SP|FIFO|tail|flow", "1pc|-|SP|FIFO|tail|class",                                              # token bucket
              "4pc.JSQB-flow|OHOL|WFQ-gbr|FIFO|tail|none"]                                                        # v3 recommended


def register_cost2():
    if COST2_SCN not in S.SCN:
        S.SCN[COST2_SCN] = S._scn(gaming=[0.5 * 20e6 / 8] * 8, be=0.3)


def cost_cfgs():
    out = [S.cid(**BASE)]
    for ch in ONE_AT_A_TIME:
        d = dict(BASE, **ch)
        out.append(S.cid(d["setup"], d["inner"], d["outer"], d["wfq"], d["order"], d["drop"], d["tb"]))
    return out + EXTRA


def live_plan():
    """the live run: for each of the 12 test epochs (phase2b.TEST_EPOCHS, all testbed-feasible) the configuration each
    policy runs. 'agent+shield sK' = greedy pick of the trained shielded policy K for the epoch's traffic descriptor, passed
    through the shield; fixed references: baseline and the v3 one-setting-for-all. Written to OUT/live_plan.json."""
    import numpy as np
    import torch
    from stable_baselines3 import PPO
    sys.path.insert(0, os.path.join(os.path.dirname(HERE), "ps_theory"))
    import space as X
    import phase2b as B
    import t5
    keys = B.test_keys()
    plan = {"baseline": {k: S.BASELINE for k in keys}, "v3 one-setting-for-all": {k: "4pc.JSQB-flow|OHOL|WFQ-gbr|FIFO|tail|none" for k in keys}}
    pr = os.path.join(P.ROOT, "results", "pktsched", "phase2c", "phase2c_results.json")
    if os.path.exists(pr):                                         # the strongest fixed reference: best single safe configuration in hindsight
        P2R = json.load(open(pr))
        bf = P2R["policies"].get("best single safe configuration in hindsight")
        if bf and bf[0]:
            plan["best single safe configuration (simulator, in hindsight)"] = {k: bf[0]["cfg"] for k in keys}
    AG = os.path.join(P.ROOT, "results", "pktsched", "phase2c")       # 14 Oct: the adaptive agents (table-trained)
    for f in sorted(os.listdir(AG)):
        if f.startswith("ppo_s") and "_shield" in f:
            tag = "agent+shield " + f[4:].split("_")[0]
            m = PPO.load(os.path.join(AG, f), device="cpu")
            obs = torch.as_tensor(np.array([X.descriptor(k) for k in keys], dtype=np.float32))
            with torch.no_grad():
                acts = m.policy.get_distribution(obs).mode().cpu().numpy()
            plan[tag] = {k: t5.shield_or_flag(X.to_cid_v4(a), k)[0] for k, a in zip(keys, acts)}
    json.dump(plan, open(os.path.join(OUT, "live_plan.json"), "w"), indent=1)
    return plan, keys


def live(target_runs=216):
    """the user asked for a ~3 h live run (13 Oct): ~216 runs of ~50 s. Seeds are added (3 at least, at most 6) until
    the number of distinct (epoch, configuration, seed) runs reaches the target; identical configurations of different
    policies share their runs."""
    plan, keys = live_plan()
    distinct = {(k, c) for name, P_ in plan.items() for k, c in P_.items()}
    n_seeds = max(3, min(6, round(target_runs / max(1, len(distinct)))))
    reps = tuple(range(1, n_seeds + 1))
    json.dump(dict(plan=plan, seeds=list(reps), distinct_epoch_configs=len(distinct)), open(os.path.join(OUT, "live_plan_meta.json"), "w"), indent=1)
    jobs = sorted({(k, c, r) for (k, c) in distinct for r in reps})
    print(f"live run: {len(keys)} epochs, policies {list(plan)}, {len(jobs)} distinct (epoch, configuration, seed) runs", flush=True)
    S.tb_run(jobs, "live")


def progstats(upf):
    txt = P.upf_sh(upf, f"/tmp/psctl {P.PIN} progstats\n")
    d = {}
    for line in txt.splitlines():
        f = line.split()
        if len(f) == 4 and f[1].startswith("ps_"):
            d[f[1]] = (int(f[2]), int(f[3]))
    return d


def enable_stats(upf):
    out = P.upf_sh(upf, "sysctl -w kernel.bpf_stats_enabled=1 2>&1; cat /proc/sys/kernel/bpf_stats_enabled\n")
    return out.strip().splitlines()[-1] == "1", out


def check_tunnels():
    """ping PC2 through every UE tunnel; drop tunnels that carry no traffic from roles.json (13 Oct: tunnels 10 and 19 were
    up but dead and made runs invalid). If roles.json is missing or older than the runner's 6 h limit, the runner
    re-detects roles first (its own QFI probe), then this check prunes the result."""
    import subprocess
    rp = os.path.join(OUT, "roles.json")
    if not os.path.exists(rp) or time.time() - os.path.getmtime(rp) > 5.5 * 3600:
        ue, gnb = P.pod("ueransim-ue1"), P.pod("ueransim-gnb")
        ips, ok, rest, qm = S.assign_roles(ue, gnb)
        json.dump(dict(ips=ips, ok=ok, rest=rest, qfi=qm, t=time.time()), open(rp, "w"), indent=1)
    R = json.load(open(rp))
    ue = P.pod("ueransim-ue1")
    out = subprocess.run(["kubectl", "exec", "-n", P.NS, ue, "-c", "ue", "--", "sh", "-c",
                          'for i in $(ip -o -4 addr | grep -o "uesimtun[0-9]*" | sort -u); do '
                          'ping -c 1 -W 2 -I $i 192.168.100.2 >/dev/null 2>&1 && echo "$i ok" || echo "$i dead"; done'],
                         capture_output=True, text=True, timeout=300).stdout
    dead = {int(l.split()[0][8:]) for l in out.splitlines() if l.endswith("dead")}
    R["ok"] = [t for t in R["ok"] if t not in dead]
    R["rest"] = [t for t in R["rest"] if t not in dead]
    R["dead_at_check"] = sorted(dead)
    R["checked"] = time.strftime("%Y-%m-%d %H:%M:%S")
    json.dump(R, open(rp, "w"), indent=1)
    print(f"tunnels: {len(R['ok'])} with both QoS flows, {len(R['rest'])} others usable, dead {sorted(dead)}", flush=True)
    return R


def main(cmd):
    os.makedirs(OUT, exist_ok=True)
    check_tunnels()
    if cmd == "coverage_edfv":
        jobs = [(scn, c, r) for scn in COVERAGE_POINTS for c in COVERAGE_EDFV for r in (1, 2)]
        S.tb_run(jobs, "coverage_edfv")
        return
    if cmd == "live":
        live()
        return
    if cmd == "coverage":
        jobs = [(scn, c, r) for scn in COVERAGE_POINTS for c in COVERAGE for r in (1, 2)]
        S.tb_run(jobs, "coverage")
        return
    if cmd == "confirm_1q":                                         # 14 Oct: the stock-UPF baseline (one shared queue)
        jobs = [(scn, "1q|-|-|FIFO|tail|none", r) for scn in ("g0.90", "g1.10") for r in (1, 2, 3)]
        S.tb_run(jobs, "confirm_1q")
        return
    if cmd == "confirm":
        # redefined 13 Oct night: the final ranking on real traffic at the two traffic models where the configuration
        # matters, roles taken from theory/v3_analysis.json (final space, corrected simulator); seeds 1-3
        V = json.load(open(os.path.join(P.ROOT, "results", "pktsched", "theory", "v4_analysis.json")))
        plan = {}
        for scn in ("g0.90", "g1.10"):
            rows = V["per_model"][scn]["rows"]
            roles = {role: x["cfg"] for role, x in rows.items() if role in ("baseline", "v3 recommendation", "exhaustive optimum", "best shield-safe")
                     or role.startswith("agent+shield s0")}
            plan[scn] = roles
        json.dump(plan, open(os.path.join(OUT, "confirm_plan.json"), "w"), indent=1)
        jobs = sorted({(scn, c, r) for scn, roles in plan.items() for c in roles.values() for r in (1, 2, 3)})
        print("confirm:", len(jobs), "runs", json.dumps(plan), flush=True)
        S.tb_run(jobs, "confirm2")
        return
    upf = P.pod("open5gs-upf2")
    ok, msg = enable_stats(upf)
    if not ok:
        raise SystemExit("kernel.bpf_stats_enabled could not be set from the UPF pod; run on the host:\n"
                         "  sudo sysctl -w kernel.bpf_stats_enabled=1\n" + msg)
    cost_csv = os.path.join(OUT, "cost_progstats.csv")
    new = not os.path.exists(cost_csv)
    fh = open(cost_csv, "a", newline="")
    w = csv.writer(fh)
    if new:
        w.writerow(["run_id", "time", "prog", "d_run_cnt", "d_run_time_ns", "ns_per_call"])
    orig = P.run_once

    def wrapped(upf_, ue, flows, cfg, sched, run_id, **kw):
        before = progstats(upf_)
        r = orig(upf_, ue, flows, cfg, sched, run_id, **kw)
        after = progstats(upf_)
        for name in after:
            c0, t0 = before.get(name, (0, 0))
            c1, t1 = after[name]
            dc, dt = c1 - c0, t1 - t0
            w.writerow([run_id, time.strftime("%H:%M:%S"), name, dc, dt, f"{dt / dc:.1f}" if dc > 0 else ""])
        fh.flush()
        return r

    P.run_once = wrapped
    if cmd == "cost2":
        register_cost2()
        extra = json.load(open(os.path.join(OUT, "cost2_extra.json"))) if os.path.exists(os.path.join(OUT, "cost2_extra.json")) else []
        jobs = [(COST2_SCN, c, r) for c in COST2_CFGS + extra for r in (1, 2, 3, 4)]
        S.tb_run(jobs, "cost2")
    else:
        jobs = [("g0.70", c, r) for c in cost_cfgs() for r in (1, 2)]
        S.tb_run(jobs, "cost")
    fh.close()


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else "confirm")
