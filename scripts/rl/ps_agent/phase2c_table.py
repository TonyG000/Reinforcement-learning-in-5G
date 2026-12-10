#!/usr/bin/env python3
"""Phase 2c, step 1 (14 Oct 2026): exact scores for training. Every one of the 528 configurations (no EDF-based outer rule, user 14 Oct) on each of the 48 training
mixes of phase 2b, training seeds 11-15 (the test seeds 1-10 stay unseen). The agent then learns from the average score of
each configuration on each mix instead of from single noisy runs (the single-run noise, ~1 pp, was as large as the gain from
switching configurations, and the phase-2b agents settled on one configuration for every mix).
Output results/pktsched/phase2c/train_table.csv.gz (resumable). Usage: phase2c_table.py [procs]"""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.dirname(HERE))
import space as X                                                  # noqa: E402
import ps_study3 as S                                              # noqa: E402
import phase2 as P2                                                # noqa: E402
import phase2b as B                                                # noqa: E402
import phase2_eval as PE                                           # noqa: E402

OUT = os.environ.get("PHASE2C_OUT", os.path.join(S.P.ROOT, "results", "pktsched", "phase2c"))
SEEDS = list(range(11, 16))

if __name__ == "__main__":
    os.makedirs(OUT, exist_ok=True)
    pool = [P2.register(*m) for m in B.train_pool()]
    PE.REPS = SEEDS
    PE.run(os.path.join(OUT, "train_table.csv.gz"), pool, X.all_cids_v4(), procs=int(sys.argv[1]) if len(sys.argv) > 1 else 16, chunk=66)
    print("table done", flush=True)
