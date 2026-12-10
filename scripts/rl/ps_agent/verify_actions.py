#!/usr/bin/env python3
"""Check that every configuration of the reduced action space (660) exists in BOTH the simulator and the testbed scheduler,
built from the same configuration id, so the agent's action means the same thing in both.
  1. simulator: run every configuration once (gaming 0.9, seed 1); none may be refused.
  2. testbed: translate every configuration with the testbed runner's own function (ps_study3.settings) into the psctl
     key=values written to the UPF qdisc, and check each stage value is one the qdisc code handles (pktsched_shared.h).
  3. the stage order at dequeue in both: outer rule (pick the class) before inner rule (pick the queue).
  4. which value of each stage has already run on the real testbed (v3 testbed CSVs, valid runs).
Output results/pktsched/agent2/verify_actions.json"""
import csv
import json
import os
import re
import sys
from collections import Counter, defaultdict
from multiprocessing import Pool

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.dirname(HERE))
import space as X                                                  # noqa: E402
import ps_study3 as S                                              # noqa: E402

P = S.P
OUT = os.path.join(P.ROOT, "results", "pktsched", "agent2")
BPF = os.path.join(os.path.dirname(HERE), "bpfsched")


def sim_check(c):
    try:
        g, lf = S.sim_one("g0.90", 1, c)
        return c, True, ""
    except Exception as e:
        return c, False, repr(e)[:120]


def handled_values():
    """stage -> set of values the qdisc code branches on (from the enums actually referenced in pktsched.bpf.c)"""
    hdr = open(os.path.join(BPF, "pktsched_shared.h")).read()
    code = open(os.path.join(BPF, "pktsched.bpf.c")).read()
    enums = {}
    for name, val in re.findall(r"\b([A-Z]+_[A-Z]+)\s*=\s*(\d+)", hdr):
        enums[name] = int(val)
    used = set(re.findall(r"\b(DISP|GRAN|ORD|ADD|INNER|OUTER|TB)_[A-Z]+\b", code))
    names = set(re.findall(r"\b((?:DISP|GRAN|ORD|ADD|INNER|OUTER|TB)_[A-Z]+)\b", code))
    out = defaultdict(set)
    for n in names:
        if n in enums:
            out[n.split("_")[0]].add(enums[n])
    # values reached through an 'else' branch (no enum named in a comparison): OHOL (inner 2), EDF across classes (outer 2),
    # FIFO (order 0, key = arrival), tail drop (addons 0), dispatch handled per enum
    out["INNER"].add(enums["INNER_OHOL"])
    out["OUTER"].add(enums["OUTER_EDF"])
    out["ORD"].add(enums["ORD_FIFO"])
    out["GRAN"].add(enums["GRAN_PKT"])                              # per packet = the else of 'if (cfg->gran == GRAN_FLOW ...)'
    return out, enums


def main():
    os.makedirs(OUT, exist_ok=True)
    cids = X.all_cids_v3() if os.environ.get("SPACE", "v3") == "v3" else X.all_cids_v2()
    res = dict(n=len(cids))
    # 1. simulator
    S.bucket_depths()
    S.MAXFRAME["g0.90"] = S.max_frame_pkts("g0.90", range(1, 11))
    with Pool(16) as p:
        sim = p.map(sim_check, cids)
    bad = [(c, e) for c, ok, e in sim if not ok]
    res["simulator"] = dict(ran=len(sim) - len(bad), refused=bad)
    # 2. testbed translation
    hv, enums = handled_values()
    flows = S.flows_of("g0.90")
    unsupported, kvs = [], {}
    stage_vals = defaultdict(Counter)
    for c in cids:
        kv, bk, gf, ex = S.settings(c, "g0.90", flows)
        checks = {"DISP": kv["dispatch"], "GRAN": kv["gran"], "INNER": kv["inner"], "OUTER": kv["outer"], "ORD": kv["order"],
                  "TB": kv["tb"]}
        for st, v in checks.items():
            stage_vals[st][v] += 1
            if v not in hv[st]:
                unsupported.append((c, st, v))
        if kv["addons"] not in (0, enums["ADD_EDFDROP"]):
            unsupported.append((c, "ADD", kv["addons"]))
        stage_vals["ADD"][kv["addons"]] += 1
        kvs[c] = {k: kv[k] for k in ("dispatch", "gran", "inner", "outer", "order", "addons", "tb", "nq", "wfq_w")}
    res["testbed_translation"] = dict(unsupported=unsupported, values_used={k: dict(v) for k, v in stage_vals.items()},
                                      handled={k: sorted(v) for k, v in hv.items()})
    # 3. stage order at dequeue
    code = open(os.path.join(BPF, "pktsched.bpf.c")).read()
    i_out, i_in = code.find("c = outer_pick(cfg, rt);"), code.find("gq = inner_pick(cfg, rt, c, true);")
    simsrc = open(os.path.join(os.path.dirname(HERE), "pktsched", "sim.py")).read()
    j_out, j_in = simsrc.find("self.outer.select("), simsrc.find("k = inn.select()")
    res["dequeue_order"] = dict(qdisc_outer_before_inner=0 < i_out < i_in, simulator_outer_before_inner=0 < j_out < j_in)
    # 4. testbed coverage in v3 (valid runs)
    cov = defaultdict(Counter)
    for f in ("tb_grid1.csv", "tb_fast.csv", "tb_mix.csv"):
        pth = os.path.join(P.ROOT, "results", "pktsched", "v3", f)
        if not os.path.exists(pth):
            continue
        seen = set()
        for r in csv.DictReader(open(pth)):
            if r.get("valid") != "1" or (r["run"] in seen):
                continue
            seen.add(r["run"])
            d = S.parse_cid(r["cfg"])
            for st in ("setup", "inner", "outer", "wfq", "order", "drop", "tb"):
                cov[st][str(d[st])] += 1
    res["v3_testbed_runs_per_value"] = {k: dict(v) for k, v in cov.items()}
    exact = set()
    for f in ("tb_grid1.csv", "tb_fast.csv", "tb_mix.csv"):
        pth = os.path.join(P.ROOT, "results", "pktsched", "v3", f)
        if os.path.exists(pth):
            exact |= {r["cfg"] for r in csv.DictReader(open(pth)) if r.get("valid") == "1"}
    res["v3_testbed_exact_configs_in_reduced_space"] = len(exact & set(cids))
    json.dump(res, open(os.path.join(OUT, f"verify_actions_{os.environ.get('SPACE', 'v3')}.json"), "w"), indent=1, default=str)
    json.dump(kvs, open(os.path.join(OUT, f"testbed_settings_{len(cids)}.json"), "w"), indent=0)
    print(json.dumps({k: v for k, v in res.items() if k != "testbed_translation"}, indent=1, default=str))
    print("testbed: unsupported", len(unsupported), "| values used", {k: dict(v) for k, v in stage_vals.items()})


if __name__ == "__main__":
    main()
