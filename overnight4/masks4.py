#!/usr/bin/env python3
"""Corrected (v2) SLA masks for the overnight 4 mix sets: results/v4/mask_<part>.json (allowed set per mix, bounds).
Usage: python3 overnight4/masks4.py <part> [<part> ...]"""
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
for p in ("scripts/rl", "scripts/rl/ps_agent", "scripts/rl/ps_theory"):
    sys.path.insert(0, os.path.join(ROOT, p))
sys.path.insert(0, ROOT)
import overnight.sla as sla                                        # noqa: E402
import overnight2.bounds as B                                      # noqa: E402
import overnight4.gen4 as G4                                       # noqa: E402

V4 = os.path.join(ROOT, "results", "v4")
SEEDS = {"trainU": [11, 12, 13], "curr": [11, 12, 13], "ta": [1, 2, 3], "tb": [1, 2, 3], "tw": [1, 2, 3]}


def main(parts):
    J = G4.register_all()
    G4.install_schedule_wrapper()
    cids = sla.all_setups()
    for part in parts:
        path = os.path.join(V4, f"mask_{part}.json")
        done = json.load(open(path))["masks"] if os.path.exists(path) else {}
        mixes = [k for k in J[part] if k not in done]
        if not mixes:
            print(part, "complete")
            continue
        seeds = SEEDS.get(part, [1, 2, 3])
        lm = {k: B.max_pkt_bits(k, seeds) for k in mixes}
        new = B.build(mixes, seeds, cids, path + ".part", lm)
        done.update(new)
        json.dump(dict(method="corrected bounds v2 (overnight2/bounds.py) on overnight 4 mixes", budget_ms=20.0, masks=done), open(path, "w"))
        os.remove(path + ".part")
        print(part, len(done), "mixes; allowed sizes", sorted({v["n_allowed"] for v in done.values()}))


if __name__ == "__main__":
    main(sys.argv[1:])
