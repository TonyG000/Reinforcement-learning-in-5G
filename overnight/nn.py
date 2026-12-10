#!/usr/bin/env python3
"""Nearest-neighbour lookup baseline (brief section 4): for a grid cell, take the K = 3 training mixes whose 8-number
state is closest (Euclidean) and pick the setup with the best mean core20 score over them (training table, T4).
Two variants: nominal state (space.descriptor of the cell; used in the gap table) and measured-style state (the 30-s
window estimate of each grid seed; per-seed picks, majority reported). Output results/grid_sweep/nn_picks.json."""
import json
import os
import sys
from collections import Counter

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

K = 3
OUT = os.path.join(ROOT, "results", "grid_sweep")


def main():
    J = G.register_all()
    train = list(J["train"])
    R, _ = AG.load_runs(os.path.join(OUT, "train"))
    M = AG.summarise(R, train)
    cids = sorted(set.intersection(*[set(M[k]) for k in train if M[k]]) - {sla.SHARED_QUEUE})
    train = [k for k in train if len(M[k]) >= len(cids)]
    D = {k: np.array(X.descriptor(k)) for k in train}
    obs = json.load(open(G.OBS))["samples"]

    def pick_for(state):
        d = sorted(train, key=lambda k: float(np.linalg.norm(D[k] - state)))[:K]
        return max(cids, key=lambda c: float(np.mean([M[k][c]["s20"] for k in d]))), d

    picks, neigh, per_seed = {}, {}, {}
    for cell in J["grid"]:
        picks[cell], neigh[cell] = pick_for(np.array(X.descriptor(cell)))
        ps = {}
        for sd, ser in obs[cell].items():
            ps[sd] = pick_for(np.array(ser[-1]))[0]
        per_seed[cell] = ps
    maj = {cell: Counter(v.values()).most_common(1)[0][0] for cell, v in per_seed.items()}
    json.dump(dict(method=__doc__, K=K, picks=picks, neighbours=neigh, measured_style_per_seed=per_seed, measured_style_majority=maj),
              open(os.path.join(OUT, "nn_picks.json"), "w"), indent=1)
    for cell in J["grid"]:
        print(cell, picks[cell], "| measured-style majority", maj[cell], "| neighbours", neigh[cell])


if __name__ == "__main__":
    main()
