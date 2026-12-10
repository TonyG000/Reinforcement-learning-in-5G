#!/usr/bin/env python3
"""27 Nov 2026 (Prof. Limam fairness check, steps 3-5): same-start + traffic-shift runs in the window-chained simulator.
Protocol: every arm starts at B*(pre) (results/shift_exp/sweep/best.json); 60 windows of 10 s at the pre-shift condition, then an
abrupt switch to the post-shift traffic (new traffic schedule, installed configuration carried over, queued packets of the old
schedule counted lost as on the ramps), 60 more windows. Agents are greedy; a configuration change flushes the queues (misses).
Arms: static (B*(pre) throughout), oracle (B*(post) installed at the shift), upf (RL-UPF), pcf_default (RL-PCF, paper base),
pcf_base (RL-PCF retrained on B*(pre)'s queues / inner rule / drop rule). RL checkpoints: per training seed the checkpoint with the
lowest mean ramp penalty in results/rev_nov5/conv/eval_cache.json (the paper's rule), variants '' (upf, pcf) and 'pcfbase-<L.I.D>'.
Outputs: results/shift_exp/runs/<arm>_<scenario>_t<trainseed>_s<trafficseed>/{windows.csv, flows.csv, run.json}.
Usage: OMP_NUM_THREADS=1 python3 overnight7/rev_shift_run7.py all <workers> [arms,comma,separated]
       python3 overnight7/rev_shift_run7.py one <arm> <scenario> <train seed|-> <traffic seed>"""
import csv
import json
import os
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE)
sys.path.insert(0, ROOT); sys.path.insert(0, HERE)
import overnight7.fqi_env as E                                     # noqa: E402
import overnight7.multi as M                                       # noqa: E402
import overnight7.rev_shift_sweep7 as SW                           # noqa: E402

OUT = os.path.join(ROOT, "results", "shift_exp", "runs")
CACHE = os.path.join(ROOT, "results", "rev_nov5", "conv", "eval_cache.json")
SCENARIOS = SW.SCENARIOS; SEEDS = SW.SEEDS; PHASE_S = 600.0; NW = int(PHASE_S / E.DECIDE_S)
# 29 Nov 2026 (eval-only fairness fix): T-scenarios start BOTH agents on the paper's default pipeline (one queue per class, drop when
# full, WFQ-pdb) at voice-video 0.8, where it scores 0.12 vs the global best 0.04 (44 configurations tie within 0.5), and is one of
# the published RL-PCF's own 8 actions, so no transfer and no retraining. Then shift to an overload. SHIFT_SCEN_SET=T selects them.
T_PRE = "1pc|-|WFQ-pdb|FIFO|tail|none"
T_SCEN = {"T1": (("voice-video", 0.8), ("balanced", 1.2)), "T2": (("voice-video", 0.8), ("gaming-heavy", 1.2)), "T3": (("voice-video", 0.8), ("video-heavy", 1.2))}
# 2 Dec 2026 (Prof. Limam TODO l.451, separate composition from load): C0 = load-only (voice-video 0.8 -> 1.2), C1-C3 = composition-only
# at constant load 0.8 (voice-video -> balanced / gaming-heavy / video-heavy). Same start configuration as T. SHIFT_SCEN_SET=C selects them.
C_SCEN = {"C0": (("voice-video", 0.8), ("voice-video", 1.2)), "C1": (("voice-video", 0.8), ("balanced", 0.8)),
          "C2": (("voice-video", 0.8), ("gaming-heavy", 0.8)), "C3": (("voice-video", 0.8), ("video-heavy", 0.8))}
M_SCEN = {"M1": (("balanced", 1.2), ("gaming-heavy", 1.2)), "M2": (("gaming-heavy", 1.2), ("video-heavy", 1.2)), "M3": (("video-heavy", 1.2), ("balanced", 1.2))}
if os.environ.get("SHIFT_SCEN_SET") == "T":
    SCENARIOS = T_SCEN
elif os.environ.get("SHIFT_SCEN_SET") == "C":
    SCENARIOS = C_SCEN
elif os.environ.get("SHIFT_SCEN_SET") == "M":                      # 2 Dec 2026 (Tony): composition-only shifts IN OVERLOAD, load 1.2 before and after, default start
    SCENARIOS = M_SCEN
elif os.environ.get("SHIFT_SCEN_SET") == "Z":                      # 2 Dec 2026 stationary check: no shift, both agents start on the cell's B*
    SCENARIOS = {"Z1": (("gaming-heavy", 1.2), ("gaming-heavy", 1.2))}
if os.environ.get("SHIFT_SEEDS"):
    SEEDS = tuple(int(x) for x in os.environ["SHIFT_SEEDS"].split(","))
CLS = SW.CLS; TRAIN_SEEDS = (0, 1, 2); OUTERS = ("SP", "WFQ-gbr", "WFQ-prio", "WFQ-pdb")
ARMS = ("static", "oracle", "upf", "pcf_default", "pcf_xfer", "pcf_base", "static_late", "lookup", "upf_lag")


def best_cfgs():
    b = json.load(open(os.path.join(ROOT, "results", "shift_exp", "sweep", "best.json")))
    return {tuple(k.split("|")): v["cid"] for k, v in b.items()}


def base_of(cid):
    p = cid.split("|"); return p[0], p[1], p[4]


def pcf_cids(base):
    L, I, D = base
    return [f"{L}|{I}|{o}|FIFO|{D}|{tb}" for o in OUTERS for tb in ("none", "flow")]


def selected_ckpt(agent, seed, variant=""):
    cache = json.load(open(CACHE))
    if variant == "pcfbase-1pc.-.tail":                              # B*(pre) sits on the paper's default base: the existing RL-PCF is the B*-base agent
        variant = ""
    ck = [i for i in cache.values() if i["agent"] == agent and i["algo"] == "dqn" and i["beta"] == 0.2 and i.get("variant", "") == variant and i["seed"] == seed]
    if not ck:
        raise SystemExit(f"no ramp-scored checkpoint for {agent} seed {seed} variant {variant!r}")
    b = min(ck, key=lambda i: i["mean_penalty"])
    return b["path"], b["steps"]


def flow_metrics(env, t_lo, t_hi):
    """per flow (sent, on time, late, lost) and per class queueing delays (ms, delivered packets) for arrivals in [t_lo, t_hi)"""
    sim = env.sim; tarr = np.asarray(sim.t)
    lo = int(np.searchsorted(tarr, t_lo)); hi = int(np.searchsorted(tarr, t_hi))
    cls = np.asarray(sim.cls[lo:hi]); flow = np.asarray(sim.flow[lo:hi]); size = np.asarray(sim.size[lo:hi], float)
    deq = np.asarray(sim.deq[lo:hi], float); cause = np.asarray(sim.cause[lo:hi]); arr = tarr[lo:hi]
    qd = (deq - arr) * 1e3; delivered = ~np.isnan(deq)
    heavy = {f["fid"] for f in env.mx["flows"] if f["heavy"]}
    rows, qds, offered = [], {}, {}
    for f in np.unique(flow):
        m = flow == f; c = int(cls[m][0]); name = M.NAMES[c]
        bud = E.BUDGET["gaming" if (name == "gaming" or int(f) in heavy) else name]
        late = int((delivered[m] & (qd[m] > bud)).sum()); lost = int((cause[m] > 0).sum()) + int((~delivered[m] & (cause[m] == 0)).sum())
        n = int(m.sum()); rows.append(dict(fid=int(f), cls=name, heavy=int(int(f) in heavy), sent=n, ontime=n - late - lost, late=late, lost=lost))
        qds.setdefault(name, []).append(qd[m][delivered[m]]); offered[name] = offered.get(name, 0.0) + size[m].sum() * 8 / (t_hi - t_lo) / 1e6
    return rows, {k: np.concatenate(v) for k, v in qds.items()}, offered


def make_policy(arm, scen, tseed, best):
    pre, post = SCENARIOS[scen]; b_pre, b_post = best.get((pre[0], str(pre[1]))), best.get((post[0], str(post[1])))   # 2 Dec: None until the cell is swept (only oracle needs it)
    if scen in T_SCEN or scen in C_SCEN or scen in M_SCEN:
        b_pre = T_PRE
    info = dict(b_pre=b_pre, b_post=b_post)
    if arm == "static":
        return (lambda s, cid, mx, w: b_pre), info
    if arm == "oracle":
        if b_post is None: raise SystemExit(f"oracle needs the sweep cell for {post}")
        return (lambda s, cid, mx, w: b_post if w >= NW else b_pre), info
    if arm == "static_late":                                       # 30 Nov 2026 ablation: the start configuration with only its drop rule changed tail -> late, held throughout
        f = b_pre.split("|"); f[4] = "late"; info["b_pre"] = "|".join(f)
        return (lambda s, cid, mx, w: info["b_pre"]), info
    if arm == "lookup":                                            # 2 Dec 2026 (TODO l.420): state-aware non-learning baseline. Every window, match the measured
        import overnight7.train7 as T7                             # per-class offered load (state[1:9]) to the nearest swept (mix, load) cell and install that cell's B*.
        cells = {k: np.array(T7.state_feats(M.mix_named(k[0], float(k[1])))[1:9]) for k in best}
        def lookup(s, cid, mx, w):
            if s is None: return cid
            v = np.array(s[1:9]); k = min(cells, key=lambda k: float(np.sum((cells[k] - v) ** 2)))
            return best[k]
        info["cells"] = len(cells)
        return lookup, info
    import overnight7.fqi_eval7 as FE
    if arm == "upf":
        path, steps = selected_ckpt("upf", tseed); pol = FE.PPOPol(path, False, "dqn")
    elif arm == "upf_lag":                                         # 2 Dec 2026: the Lagrangian-trained RL-UPF (results/rev_nov5/train/beta0.2_lag), plain DQN at run time, same selection rule
        path, steps = selected_ckpt("upf", tseed, "lag"); pol = FE.PPOPol(path, False, "dqn")
    elif arm == "pcf_default":
        path, steps = selected_ckpt("pcf", tseed); pol = FE.PPOPol(path, True, "dqn")
    elif arm == "pcf_xfer":                                        # 29 Nov 2026: the published RL-PCF network, its 8 actions remapped onto B*(pre)'s queue layout (no retraining)
        L, I, D = base_of(b_pre); path, steps = selected_ckpt("pcf", tseed); pol = FE.PPOPol(path, True, "dqn", cids=pcf_cids((L, I, D)))
        info["reach_has_b_pre"] = b_pre in pcf_cids((L, I, D))
    elif arm == "pcf_base":
        L, I, D = base_of(b_pre); path, steps = selected_ckpt("pcf", tseed, f"pcfbase-{L}.{I}.{D}"); pol = FE.PPOPol(path, True, "dqn", cids=pcf_cids((L, I, D)))
        info["reach_has_b_pre"] = b_pre in pcf_cids((L, I, D))
    else:
        raise SystemExit(arm)
    info.update(ckpt=path, ckpt_steps=steps)
    return (lambda s, cid, mx, w: pol(s, cid, mx)), info


def run(arm, scen, tseed, rep):
    os.environ["OMP_NUM_THREADS"] = "1"
    tag = f"{arm}_{scen}_t{tseed if tseed is not None else '-'}_s{rep}"; d = os.path.join(OUT, tag)
    if os.path.exists(os.path.join(d, "run.json")):
        return tag, "cached"
    os.makedirs(d, exist_ok=True)
    pol, info = make_policy(arm, scen, tseed, best_cfgs())
    pre, post = SCENARIOS[scen]
    wrows, frows, qd_phase = [], [], {"pre": {}, "post": {}}
    cid = info["b_pre"]; w = 0; n_switch = 0; n_flushed = 0
    for phase, (dist, rho), seg0 in (("pre", pre, 0), ("post", post, 10)):
        mx = M.mix_named(dist, rho); sched = SW.long_schedule(mx, rep, PHASE_S, seg0=seg0)
        env = E.Env(mx, sched, rep, rows=E.rows_of(mx, sched, 0.0, PHASE_S))
        s = env.reset(cid)
        for k in range(NW):
            a = pol(s, cid, mx, w)
            t0 = env.t; sw = int(a != cid)                             # a change with an empty queue flushes nothing but is still a switch
            _, s, _, inf = env.step(a)
            cid = env.cid; n_flushed += inf["flushed"]; n_switch += sw
            fr, qds, offered = flow_metrics(env, t0, env.t)
            g = inf["groups"]
            wrows.append(dict(w=w + 1, phase=phase, t=(0 if phase == "pre" else PHASE_S) + env.t, dist=dist, rho=rho, penalty=inf["penalty"], switched=sw, flushed=inf["flushed"], cid=cid,
                              **{f"lol_{c}": (g[c]["lol_pct"] if c in g else "") for c in CLS}, **{f"off_{c}": round(offered.get(c, 0.0), 4) for c in CLS}))
            for r in fr:
                frows.append(dict(w=w + 1, phase=phase, **r))
            for c, v in qds.items():
                qd_phase[phase].setdefault(c, []).append(v)
            w += 1
    with open(os.path.join(d, "windows.csv"), "w", newline="") as f:
        wr = csv.DictWriter(f, fieldnames=list(wrows[0])); wr.writeheader(); wr.writerows(wrows)
    with open(os.path.join(d, "flows.csv"), "w", newline="") as f:
        wr = csv.DictWriter(f, fieldnames=list(frows[0])); wr.writeheader(); wr.writerows(frows)
    cat = {ph: {c: np.concatenate(v) for c, v in qd_phase[ph].items()} for ph in qd_phase}
    p99 = {ph: {c: float(np.percentile(a, 99)) for c, a in cat[ph].items() if a.size} for ph in cat}   # 29 Nov: a class with no delivered packet in a phase (PCF default flushes) has no p99
    info.update(arm=arm, scenario=scen, train_seed=tseed, traffic_seed=rep, pre=pre, post=post, switches=n_switch, flushed_pkts=n_flushed, p99_qd_ms=p99,
                mean_pre=float(np.mean([r["penalty"] for r in wrows[:NW]])), mean_post=float(np.mean([r["penalty"] for r in wrows[NW:]])))
    json.dump(info, open(os.path.join(d, "run.json"), "w"), indent=1)
    return tag, f"pre {info['mean_pre']:.1f} post {info['mean_post']:.1f} switches {n_switch}"


def _job(t):
    return run(*t)


def tasks(arms):
    out = []
    for arm in arms:
        for scen in SCENARIOS:
            for rep in SEEDS:
                for ts in ((None,) if arm in ("static", "oracle", "static_late", "lookup") else TRAIN_SEEDS):
                    out.append((arm, scen, ts, rep))
    return out


if __name__ == "__main__":
    if sys.argv[1] == "one":
        print(run(sys.argv[2], sys.argv[3], None if sys.argv[4] == "-" else int(sys.argv[4]), int(sys.argv[5])))
    elif sys.argv[1] == "all":
        import multiprocessing as mp
        arms = sys.argv[3].split(",") if len(sys.argv) > 3 else ARMS
        T = tasks(arms); print(len(T), "runs", flush=True)
        with mp.get_context("spawn").Pool(int(sys.argv[2])) as pool:
            for tag, msg in pool.imap_unordered(_job, T):
                print(tag, msg, flush=True)
