#!/usr/bin/env python3
"""
eval_admission_agent.py — the agent against the oracle, the best fixed policy, the calculus point, an EyeQ-style
feedback rate limiter and no admission, all through the SAME decision loop (5 s decisions, 12 per episode, first
window unscored), on the grid's cells (synthetic and trace-driven), several seeds each.

Held-out: the agent never trained on Pareto-ON or Amazon-trace best-effort, and no grid cell appears exactly in the
continuous training distribution.

    python3 scripts/rl/eval_admission_agent.py --model scripts/rl/ppo_admission.zip --seeds 4
Writes sla_compare_rr3/admission_agent/eval.json
"""
import argparse, json, os, sys
from collections import defaultdict
os.environ.setdefault("OMP_NUM_THREADS", "1")            # torch in worker processes: single-threaded, spawned (fork + OpenMP deadlocks)
os.environ.setdefault("MKL_NUM_THREADS", "1")

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, "..", ".."))
sys.path.insert(0, HERE)
import numpy as np
from admission import Cell, AdmissionConfig, calculus_admission
from admission_env import FixedPolicy, FeedbackPolicy, AgentPolicy, run_policy

GRIDS = {"synthetic": os.path.join(ROOT, "sla_compare_rr3", "admission_grid", "grid_analysis.json"),
         "traces": os.path.join(ROOT, "sla_compare_rr3", "admission_grid_traces", "grid_analysis.json")}
EPS = 0.02


class KnobPolicy(FixedPolicy):
    """A fixed policy from grid knobs (including gates) or a calculus config."""

    def __init__(self, knobs=None, adm=None):
        self.knobs, self.adm = knobs, adm

    def act(self, cell, row):
        if self.adm is not None:
            return self.adm
        k = self.knobs
        if k is None or k.get("rate_frac") is None:
            return AdmissionConfig(rate_mbps=None)
        per_ue = cell.residual_mbps() / max(1, cell.mix[2]) * float(k["rate_frac"])
        gate = k.get("gate", "none")
        theta = 0.1 if gate == "protected10" else 0.5
        return AdmissionConfig(rate_mbps=per_ue, depth_s=float(k["depth_s"]), gate=gate.replace("10", ""), excess=k["excess"], theta=theta)


def cell_from_label(v, loss_floor=0.0):
    return Cell(mix=tuple(v["mix"]), rho=v["rho"], be_source=v["be_source"], gaming_source=v["gaming_source"], loss_floor=loss_floor)


def per_cell_best(agg_cell: dict, pool) -> dict:
    """The oracle rule on one cell restricted to `pool`: among configs within EPS of the best GBR, the highest BE."""
    best_g = max(agg_cell[c]["gbr_score"] for c in pool)
    near = [c for c in pool if agg_cell[c]["gbr_score"] >= best_g - EPS]
    return max(near, key=lambda c: agg_cell[c]["be_frac"])


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--model", default=os.path.join(HERE, "ppo_admission.zip"), help="the agent (policy 'agent')")
    ap.add_argument("--model2", default=None, help="a second agent (policy 'agent2'), e.g. the loss-floor-randomised one")
    ap.add_argument("--colour-mode", choices=["learned", "2colour", "3colour"], default="learned",
                    help="the action-space mode --model was trained with (item 4's ablation)")
    ap.add_argument("--colour-mode2", choices=["learned", "2colour", "3colour"], default=None,
                    help="same, for --model2; defaults to --colour-mode")
    ap.add_argument("--loss-floor", type=float, default=0.0, help="residual GBR loss outside the queue on EVERY eval cell (sim-to-real check)")
    ap.add_argument("--seeds", type=int, default=4)
    ap.add_argument("--out", default=os.path.join(ROOT, "sla_compare_rr3", "admission_agent"))
    ap.add_argument("--tag", default="", help="suffix for the output file name")
    ap.add_argument("--workers", type=int, default=16)
    a = ap.parse_args()
    colour_mode2 = a.colour_mode2 or a.colour_mode
    from stable_baselines3 import PPO
    model = PPO.load(a.model, device="cpu")
    grids = {k: json.load(open(p)) for k, p in GRIDS.items() if os.path.exists(p)}
    jobs = []
    for gname, A in grids.items():
        agg = A["agg"]
        cfgs = list(next(iter(agg.values())))                       # every config incl. "none" and the calculus points
        two = [c for c in cfgs if "lowprio" not in c]               # what a 2/3-colour bucket (the agent's space) can express
        # best fixed 2/3-colour config = highest mean J over the grid (the agent's own action space has no yellow queue)
        meanJ = {c: np.mean([agg[l][c]["J"] for l in agg]) for c in two if c != "none" and not c.startswith("calculus")}
        bf2 = max(meanJ, key=meanJ.get)
        for lbl, v in A["cells"].items():
            knobs = dict(best_fixed=agg[lbl][bf2]["knobs"],
                         oracle=agg[lbl][per_cell_best(agg[lbl], two)]["knobs"],                 # 2/3-colour oracle
                         oracle_any=agg[lbl][per_cell_best(agg[lbl], cfgs)]["knobs"],            # oracle incl. the yellow queue
                         yellow_fixed=dict(rate_frac=0.5, depth_s=0.01, gate="lowprio", excess="shape"))
            jobs.append((gname, lbl, v, knobs))
    print(f"{len(jobs)} cells x {a.seeds} seeds; loss floor {a.loss_floor}; models {a.model} ({a.colour_mode}) {a.model2 or ''} ({colour_mode2 if a.model2 else ''})")

    from concurrent.futures import ProcessPoolExecutor
    import multiprocessing as mp
    results = defaultdict(dict)
    with ProcessPoolExecutor(max_workers=a.workers, mp_context=mp.get_context("spawn")) as ex:
        futs = {ex.submit(_eval_cell, a.model, a.model2, a.loss_floor, gname, lbl, v, knobs, a.seeds, a.colour_mode, colour_mode2): (gname, lbl) for gname, lbl, v, knobs in jobs}
        for f in futs:
            gname, lbl = futs[f]
            results[gname][lbl] = f.result()
    # summaries
    summary = {}
    for gname, cells in results.items():
        pol = list(next(iter(cells.values()))["policies"])
        summ = {}
        for p in pol:
            g = [c["policies"][p]["gbr_score"] for c in cells.values()]
            b = [c["policies"][p]["be_frac"] for c in cells.values()]
            j = [c["policies"][p]["J"] for c in cells.values()]
            summ[p] = dict(meanG=float(np.mean(g)), meanB=float(np.mean(b)), meanJ=float(np.mean(j)),
                           sla_ok_rate=float(np.mean([x >= 0.98 for x in g])))
        # value recovered: (agent - bestfixed) / (oracle - bestfixed) on BE, among cells where the agent keeps GBR within EPS of oracle
        rec = []
        for c in cells.values():
            o, bfx, ag = c["policies"]["oracle"], c["policies"]["best_fixed"], c["policies"]["agent"]
            if o["be_frac"] - bfx["be_frac"] > 0.05 and ag["gbr_score"] >= o["gbr_score"] - EPS:
                rec.append((ag["be_frac"] - bfx["be_frac"]) / (o["be_frac"] - bfx["be_frac"]))
        summ["_value_recovered_frac"] = float(np.mean(rec)) if rec else float("nan")
        summ["_n_cells_with_gap"] = len(rec)
        summ["_agent_gbr_within_eps_of_oracle"] = float(np.mean([c["policies"]["agent"]["gbr_score"] >= c["policies"]["oracle"]["gbr_score"] - EPS for c in cells.values()]))
        summary[gname] = summ
    os.makedirs(a.out, exist_ok=True)
    with open(os.path.join(a.out, f"eval{a.tag}.json"), "w") as f:
        json.dump(dict(model=a.model, model2=a.model2, loss_floor=a.loss_floor, seeds=a.seeds, results=results, summary=summary), f,
                  indent=1, default=float)
    for gname, summ in summary.items():
        print(f"\n== {gname} ({len(results[gname])} cells)   GBR   SLA-ok  BE%    J")
        for p, v in summ.items():
            if p.startswith("_"):
                continue
            print(f"  {p:16s} {v['meanG']:.3f}  {v['sla_ok_rate']:.2f}  {v['meanB']*100:4.0f}  {v['meanJ']:.3f}")
        print(f"  value recovered (BE, cells with a gap >5pp, agent within {EPS} GBR of oracle): {summ['_value_recovered_frac']*100:.0f}% "
              f"over {summ['_n_cells_with_gap']} cells; agent within eps of oracle GBR in {summ['_agent_gbr_within_eps_of_oracle']*100:.0f}% of cells")
    print("saved", os.path.relpath(os.path.join(a.out, f"eval{a.tag}.json"), ROOT))


_MODEL = {}


def _eval_cell(model_path, model2_path, loss_floor, gname, lbl, v, knobs, seeds, colour_mode="learned", colour_mode2="learned"):
    import torch
    torch.set_num_threads(1)
    from stable_baselines3 import PPO
    for mp_ in (model_path, model2_path):
        if mp_ and mp_ not in _MODEL:
            _MODEL[mp_] = PPO.load(mp_, device="cpu")
    model = _MODEL[model_path]
    cell = cell_from_label(v, loss_floor)
    policies = {
        "none": lambda: KnobPolicy(None),
        "calculus": lambda: KnobPolicy(adm=calculus_admission(cell)),
        "calculus_safe": lambda: KnobPolicy(adm=calculus_admission(cell, safe=True)),
        "best_fixed": lambda: KnobPolicy(knobs["best_fixed"]),
        "feedback": lambda: FeedbackPolicy(),
        "feedback_shape": lambda: FeedbackPolicy(excess="shape"),
        "oracle": lambda: KnobPolicy(knobs["oracle"]),
        "agent": lambda: AgentPolicy(model, colour_mode=colour_mode),
        "yellow_fixed": lambda: KnobPolicy(knobs["yellow_fixed"]),
        "oracle_any": lambda: KnobPolicy(knobs["oracle_any"]),
    }
    if model2_path:
        policies["agent2"] = lambda: AgentPolicy(_MODEL[model2_path], colour_mode=colour_mode2)
    out = {}
    for name, mk in policies.items():
        rs = [run_policy(cell, mk(), seed=s) for s in range(seeds)]
        out[name] = {k: float(np.mean([r[k] for r in rs])) for k in ("gbr_score", "be_frac", "J")}
        out[name]["gbr_min"] = float(min(r["gbr_score"] for r in rs))
    return dict(cell=lbl, grid=gname, be_source=v["be_source"], gaming_source=v["gaming_source"], mix=v["mix"], rho=v["rho"],
                policies=out)


if __name__ == "__main__":
    main()
