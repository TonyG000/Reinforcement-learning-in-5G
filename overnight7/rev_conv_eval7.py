#!/usr/bin/env python3
"""Revision task 2 (5 Nov 18:10): evaluate every saved training checkpoint on the checkpoint-selection ramps (the four
testbed distributions, continuous 0.6..1.4 ramp, flush on a switch; the same call as fqi_eval7/pick_deeprl7). Results are
cached per checkpoint file in results/rev_nov5/conv/eval_cache.json: per distribution the per-window penalty (beta 0.2)
and per-class late-or-lost %, so any beta can be re-scored later. Re-run at any time; only new checkpoints are evaluated.
Usage: OMP_NUM_THREADS=1 python3 overnight7/rev_conv_eval7.py <workers> <ckpt dir>..."""
import glob
import json
import os
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, ROOT); sys.path.insert(0, HERE)
import overnight7.fqi_env as E                                     # noqa: E402
import overnight7.fqi_eval7 as FE                                  # noqa: E402
import overnight7.multi as M                                       # noqa: E402

OUT = os.path.join(ROOT, "results", "rev_nov5", "conv")
CACHE = os.path.join(OUT, "eval_cache.json")
DISTS = ["balanced", "gaming-heavy", "video-heavy", "voice-video"]
CLS = ["ptt", "voice", "gaming", "cvideo", "bvideo", "tcp", "igame", "be"]


def parse(path):
    b = os.path.basename(path)[:-4]                                 # dqn_upf_seed0_12288
    algo, agent, seed, steps = b.split("_")
    folder = os.path.basename(os.path.dirname(os.path.dirname(path))).replace("beta", "")   # beta0.2 or beta0.2_pcflate
    beta, _, variant = folder.partition("_")
    return dict(file=b, key=f"beta{float(beta):g}{'_' + variant if variant else ''}_{b}", path=path, algo=algo, agent=agent, seed=int(seed[4:]), steps=int(steps), beta=float(beta), variant=variant)   # 6 Nov 04:55: key includes beta (stems collide across betas)


def job(path):
    os.environ["OMP_NUM_THREADS"] = "1"
    import torch
    torch.set_num_threads(1)
    info = parse(path)
    pol7 = json.load(open(os.path.join(M.OUT, "policy7.json")))
    cids = None
    if info["variant"] == "pcflate":                                 # 6 Nov 16:00: RL-PCF with a drop-late reach (same order as dqn7.PCF_CIDS under PCF_DROP=late)
        import overnight7.dqn7 as D7
        cids = [c.replace("|tail|", "|late|") for c in D7.PCF_CIDS]
    if info["variant"].startswith("pcfbase-"):                        # 27 Nov 2026: RL-PCF retrained on another base pipeline (layout.inner.drop in the folder name, see rev_shift_train7.sh)
        L, I, D = info["variant"][8:].rsplit(".", 2)                 # 29 Nov: layout itself contains a dot (4pc.JSQB-flow)
        cids = [f"{L}|{I}|{o}|FIFO|{D}|{tb}" for o in ("SP", "WFQ-gbr", "WFQ-prio", "WFQ-pdb") for tb in ("none", "flow")]
    cls = None
    if info["variant"] == "mask":                                    # 27 Nov 2026: shielded DQN must predict through its action mask (lag variant is a plain DQN at run time)
        import overnight7.safe_dqn7 as S
        cls = S.make_classes()[0]
    pol = FE.PPOPol(path, info["agent"] == "pcf", info["algo"], cids=cids, cls=cls); pol.start = pol7["bss"]
    FE.gen_dists()
    res = {}
    for d in DISTS:
        pol.pending = [None, 0]
        recs = E.ramp_episode(d, pol, rep=1, cid0=pol.start)
        res[d] = dict(penalty=[float(r["penalty"]) for r in recs], switches=int(sum(1 for r in recs if r["flushed"])),
                      lol=[[float(r["groups"][c]["lol_pct"]) if c in r["groups"] else None for c in CLS] for r in recs])
    info["dists"] = res
    info["mean_penalty"] = float(np.mean([np.mean(res[d]["penalty"]) for d in DISTS]))
    return info


def main(workers, dirs):
    import multiprocessing as mp
    os.makedirs(OUT, exist_ok=True)
    cache = json.load(open(CACHE)) if os.path.exists(CACHE) else {}
    todo = sorted({p for d in dirs for p in glob.glob(os.path.join(d, "*.zip"))} - {v["path"] for v in cache.values()}, key=lambda p: parse(p)["steps"])
    todo = [p for p in todo if parse(p)["key"] not in cache]
    print(len(cache), "cached,", len(todo), "to evaluate", flush=True)
    if not todo:
        return
    with mp.get_context("spawn").Pool(workers) as pool:
        for info in pool.imap_unordered(job, todo):
            cache[info["key"]] = info
            json.dump(cache, open(CACHE + ".tmp", "w")); os.replace(CACHE + ".tmp", CACHE)
            print(f"{info['file']}: beta {info['beta']} mean ramp penalty {info['mean_penalty']:.1f} " + " ".join(f"{d[:3]} {np.mean(info['dists'][d]['penalty']):.1f}" for d in DISTS), flush=True)


if __name__ == "__main__":
    main(int(sys.argv[1]), sys.argv[2:] or [os.path.join(ROOT, "results", "rev_nov5", "train", "beta0.2", "ckpt"), os.path.join(ROOT, "results", "rev_nov5", "pc2", "train", "beta0.2", "ckpt")])
