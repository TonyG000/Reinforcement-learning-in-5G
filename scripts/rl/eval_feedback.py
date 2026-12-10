#!/usr/bin/env python3
"""eval_feedback.py — add the hand-written reacting rules (scheduler_env.FEEDBACK_VARIANTS) to an existing
eval_scheduler_agent.py result: same cells, same seeds, same decision loop; recompute the summary.

    python3 scripts/rl/eval_feedback.py            # both eval.json (penalised) and eval_nopen.json
The variant used as "the" reacting rule is chosen on the TRAINING split only (highest penalised reward), as the agent was."""
import json, os, sys, time
os.environ.setdefault("OMP_NUM_THREADS", "1")
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.abspath(os.path.join(HERE, "..", ".."))
sys.path.insert(0, HERE)
import numpy as np


def _job(args):
    key, name, kw, sd, sp, model = args
    from admission import Cell
    from scheduler_env import run_controller, FeedbackPipeline, FEEDBACK_VARIANTS
    kw = dict(kw); kw["mix"] = tuple(kw["mix"])
    return key, name, run_controller(Cell(**kw), FeedbackPipeline(**FEEDBACK_VARIANTS[name], name=name), seed=sd, model_name=model, starve_pen=sp)


def summarise(res, names):
    summ = {}
    for split in ("train", "heldout", "all"):
        sel = [v for v in res.values() if split == "all" or (split == "heldout") == v["heldout"]]
        summ[split] = {}
        for nm in names:
            rs = [v[nm] for v in sel if nm in v]
            if rs:
                summ[split][nm] = dict(reward=float(np.mean([r["reward"] for r in rs])), gbr_worst_ue=float(np.mean([r["gbr_worst_ue"] for r in rs])),
                                       be_frac=float(np.mean([r["be_frac"] for r in rs])), starve_violation=float(np.mean([r["be_starve"] < 0.05 for r in rs])),
                                       regret_vs_bestfixed=float(np.mean([v["bestfixed"]["reward"] - v[nm]["reward"] for v in sel if nm in v])),
                                       switches=float(np.mean([sum(1 for a, b in zip(r["used"], r["used"][1:]) if a != b) for r in rs])), n=len(rs))
    return summ


def main():
    from scheduler_env import FEEDBACK_VARIANTS
    from concurrent.futures import ProcessPoolExecutor
    import multiprocessing as mp
    for tag in ("", "_nopen"):
        path = os.path.join(ROOT, "sla_compare_rr3", "scheduler_agent", f"eval{tag}.json")
        E = json.load(open(path)); res = E["results"]; sp = E["starve_pen"]
        jobs = [(k, n, v["cell"], int(k.rsplit("|", 1)[1]), sp, v["model"]) for k, v in res.items() for n in FEEDBACK_VARIANTS]
        t0 = time.time()
        with ProcessPoolExecutor(max_workers=24, mp_context=mp.get_context("spawn")) as ex:
            for key, name, r in ex.map(_job, jobs, chunksize=4):
                res[key][name] = r
        names = [n for n in E["summary"]["all"]] + list(FEEDBACK_VARIANTS)
        E["summary"] = summarise(res, names)
        # the reacting rule, chosen on the training split with the PENALISED objective (same selection for both files)
        if tag == "":
            best = max(FEEDBACK_VARIANTS, key=lambda n: E["summary"]["train"][n]["reward"])
            json.dump(dict(chosen=best), open(os.path.join(ROOT, "sla_compare_rr3", "scheduler_agent", "feedback_choice.json"), "w"))
        best = json.load(open(os.path.join(ROOT, "sla_compare_rr3", "scheduler_agent", "feedback_choice.json")))["chosen"]
        E["feedback_chosen"] = best
        json.dump(E, open(path, "w"), indent=1, default=float)
        print(f"\n### eval{tag}.json ({time.time()-t0:.0f}s); reacting rule chosen on training traffic: {best}")
        for split in ("train", "heldout"):
            d = E["summary"][split]
            print(f"  {split}")
            for n in ["bestfixed", "lookup_nostarve", "fixed:" + E["global_fixed"]] + list(FEEDBACK_VARIANTS) + sorted(k for k in d if k.startswith("agent:main")):
                v = d[n]; print(f"    {n:28s} reward {v['reward']:.3f} worstUE {v['gbr_worst_ue']:.3f} BE {100*v['be_frac']:3.0f}% starve {100*v['starve_violation']:3.0f}% switches {v['switches']:.1f}")


if __name__ == "__main__":
    main()
