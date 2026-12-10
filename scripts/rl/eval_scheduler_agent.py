#!/usr/bin/env python3
"""
eval_scheduler_agent.py — the learned pipeline chooser against every non-learned alternative, in the SAME 5 s decision
loop, on FRESH traffic draws (not the grid's) from every traffic model, including the two held out of training.

Controllers: fixed global (the grid's winner), fixed global under the starvation constraint, rr3 (today), lookup per
traffic model (privileged: told the model) for both objectives, the brute-force best FIXED pipeline per episode
(the oracle of a fixed choice: all 54 tried, best reward kept), and every trained agent in --agents.

    python3 scripts/rl/eval_scheduler_agent.py --agents scripts/rl/sched_agents/main_s*.zip --draws 6 --seeds 2
Writes sla_compare_rr3/scheduler_agent/eval.json
"""
import argparse, glob, json, os, sys, time
os.environ.setdefault("OMP_NUM_THREADS", "1")
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.abspath(os.path.join(HERE, "..", ".."))
sys.path.insert(0, HERE)
import numpy as np

OUT = os.path.join(ROOT, "sla_compare_rr3", "scheduler_agent")
QUEUES = os.environ.get("SCHED_CATALOGUE", "") == "queues"     # professor's structure: queue count is part of the choice
GRID = os.path.join(ROOT, "sla_compare_rr3", "scheduler_grid_queues" if QUEUES else "scheduler_grid", "grid_analysis.json")
_MODEL = {}


def _job(args):
    kind, key, model_name, cell_kw, seed, starve_pen, payload = args
    import torch; torch.set_num_threads(1)
    from admission import Cell
    from scheduler_env import run_controller, FixedPipeline, LookupPipeline, AgentController, PIPE_NAMES, FeedbackPipeline, FEEDBACK_VARIANTS
    kw = dict(cell_kw); kw["mix"] = tuple(kw["mix"])
    cell = Cell(**kw)
    if kind == "fixed":
        r = run_controller(cell, FixedPipeline(payload), seed=seed, model_name=model_name, starve_pen=starve_pen)
    elif kind == "lookup":
        table, default = payload
        r = run_controller(cell, LookupPipeline(table, default), seed=seed, model_name=model_name, starve_pen=starve_pen)
    elif kind == "agent":
        from stable_baselines3 import PPO
        if payload not in _MODEL:
            _MODEL[payload] = PPO.load(payload, device="cpu")
        m = _MODEL[payload]
        r = run_controller(cell, AgentController(m, queues=m.observation_space.shape[0] == 24), seed=seed, model_name=model_name, starve_pen=starve_pen)
    elif kind == "feedback":
        r = run_controller(cell, FeedbackPipeline(**FEEDBACK_VARIANTS[payload], name=payload), seed=seed, model_name=model_name, starve_pen=starve_pen)
    else:
        raise ValueError(kind)
    return key, model_name, seed, r


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--agents", nargs="*", default=sorted(glob.glob(os.path.join(HERE, "sched_agents", "*.zip"))))
    ap.add_argument("--draws", type=int, default=6)
    ap.add_argument("--seeds", type=int, default=2)
    ap.add_argument("--starve-pen", type=float, default=1.0)
    ap.add_argument("--workers", type=int, default=20)
    ap.add_argument("--tag", default="_queues" if QUEUES else "")
    ap.add_argument("--feedback", nargs="*", default=[], help="reacting-rule variants (scheduler_env.FEEDBACK_VARIANTS) to include")
    a = ap.parse_args()
    from traffic_model import MODELS
    from scheduler_env import PIPE_NAMES, HELDOUT
    from scheduler_grid import cell_kw
    A = json.load(open(GRID))
    lookup = {m: v["best_fixed"]["pipeline"] for m, v in A["models"].items()}
    lookup_ns = {m: v["best_fixed_nostarve"]["pipeline"] for m, v in A["models"].items()}
    gfix, gfix_ns = A["global_best_fixed"]["pipeline"], A["global_best_fixed_nostarve"]["pipeline"]
    cells = []
    for mi, (name, m) in enumerate(MODELS.items()):
        rng = np.random.default_rng(5000 + mi)                  # fresh draws, disjoint from the grid's seeds (1000+mi)
        for d in range(a.draws):
            cells.append((f"{name}#{d}", name, cell_kw(m.sample(rng))))
    jobs = []
    for cid, mname, kw in cells:
        for sd in range(a.seeds):
            for p in PIPE_NAMES:                                   # brute force over fixed pipelines (includes the fixed baselines)
                jobs.append(("fixed", f"fixed:{p}", mname, kw, sd, a.starve_pen, p))
            jobs.append(("lookup", "lookup", mname, kw, sd, a.starve_pen, (lookup, gfix)))
            jobs.append(("lookup", "lookup_nostarve", mname, kw, sd, a.starve_pen, (lookup_ns, gfix_ns)))
            for ag in a.agents:
                jobs.append(("agent", "agent:" + os.path.basename(ag)[:-4], mname, kw, sd, a.starve_pen, ag))
            for fb in a.feedback:
                jobs.append(("feedback", fb, mname, kw, sd, a.starve_pen, fb))
    # tag jobs with the cell id so results can be grouped
    jobs = [(k, key, mn, kw, sd, sp, pl) for (k, key, mn, kw, sd, sp, pl) in jobs]
    cell_of = {}
    for cid, mname, kw in cells:
        cell_of[json.dumps(kw, sort_keys=True)] = cid
    print(f"{len(cells)} cells x {a.seeds} seeds; {len(jobs)} episodes; agents: {[os.path.basename(x) for x in a.agents]}", flush=True)
    from concurrent.futures import ProcessPoolExecutor
    import multiprocessing as mp
    res = {}                                                     # (cell, seed) -> {key: result}
    t0 = time.time()
    with ProcessPoolExecutor(max_workers=a.workers, mp_context=mp.get_context("spawn")) as ex:
        futs = {ex.submit(_job, j): j for j in jobs}
        for n, f in enumerate(futs):
            key, mname, sd, r = f.result()
            j = futs[f]
            cid = cell_of[json.dumps(j[3], sort_keys=True)]
            res.setdefault(f"{cid}|{sd}", dict(model=mname, heldout=mname in HELDOUT, cell=j[3]))[key] = r
    print(f"episodes done in {time.time() - t0:.0f}s", flush=True)
    # summaries
    names = ["fixed:" + gfix, "fixed:" + gfix_ns, "fixed:none|wrr1-1-1/wrr", "lookup", "lookup_nostarve", "bestfixed"] + \
            ["agent:" + os.path.basename(x)[:-4] for x in a.agents] + list(a.feedback)
    for k, v in res.items():
        fx = {kk: vv for kk, vv in v.items() if kk.startswith("fixed:")}
        best = max(fx, key=lambda kk: fx[kk]["reward"])
        v["bestfixed"] = dict(fx[best], pipeline=best[6:])
    summ = {}
    for split in ("train", "heldout", "all"):
        sel = [v for v in res.values() if split == "all" or (split == "heldout") == v["heldout"]]
        summ[split] = {}
        for nm in names:
            rs = [v[nm] for v in sel if nm in v]
            if not rs:
                continue
            summ[split][nm] = dict(reward=float(np.mean([r["reward"] for r in rs])), gbr_worst_ue=float(np.mean([r["gbr_worst_ue"] for r in rs])),
                                   be_frac=float(np.mean([r["be_frac"] for r in rs])),
                                   starve_violation=float(np.mean([r["be_starve"] < 0.05 for r in rs])),
                                   regret_vs_bestfixed=float(np.mean([v["bestfixed"]["reward"] - v[nm]["reward"] for v in sel if nm in v])),
                                   n=len(rs))
    os.makedirs(OUT, exist_ok=True)
    with open(os.path.join(OUT, f"eval{a.tag}.json"), "w") as fh:
        json.dump(dict(starve_pen=a.starve_pen, draws=a.draws, seeds=a.seeds, agents=a.agents, lookup=lookup, lookup_nostarve=lookup_ns,
                       global_fixed=gfix, global_fixed_nostarve=gfix_ns, summary=summ, results=res), fh, indent=1, default=float)
    for split, d in summ.items():
        print(f"\n== {split}   reward  worstUE   BE%  starve-viol  regret-vs-best-fixed")
        for nm, v in d.items():
            print(f"  {nm:34s} {v['reward']:.3f}  {v['gbr_worst_ue']:.3f}  {100*v['be_frac']:4.0f}   {100*v['starve_violation']:4.0f}%     {v['regret_vs_bestfixed']:.3f}")
    print("saved", os.path.relpath(os.path.join(OUT, f"eval{a.tag}.json"), ROOT))


if __name__ == "__main__":
    main()
