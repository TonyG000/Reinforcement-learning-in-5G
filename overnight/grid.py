#!/usr/bin/env python3
"""T2: the 12-point grid and the 48 training mixes (brief section 4), registered as simulator scenarios; measured-style
states for every (mix, seed). Usage: python3 overnight/grid.py build [procs]  -> data/grid_core20.json, data/grid_obs_core20.json
Other modules call grid.register_all() to put the mixes into ps_study3.SCN (workers inherit them through fork)."""
import json
import os
import sys
from multiprocessing import Pool

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
for p in ("scripts/rl", "scripts/rl/ps_agent", "scripts/rl/ps_theory"):
    sys.path.insert(0, os.path.join(ROOT, p))
sys.path.insert(0, HERE)
sys.path.insert(0, ROOT)
import ps_study3 as S                                              # noqa: E402

C = 20e6
VOICE_GFBR = 128e3                                                 # per call, used for the call count as the brief says
GAMING_RATE = 2.2e6                                                # per gaming flow
RHOS = (0.6, 0.8, 1.0, 1.2)
SPLITS = ((5, 55, 40), (5, 75, 20), (5, 85, 10))                   # voice / gaming / best effort, % of the offered bytes
N_BE = 6
GRID_SEEDS = list(range(1, 11))
TRAIN_SEEDS = list(range(11, 16))
DATA = os.path.join(ROOT, "data", "grid_core20.json")
OBS = os.path.join(ROOT, "data", "grid_obs_core20.json")
OBS_WINDOWS_S = (10.0, 20.0, 30.0)


def derive(rho, vs, gs):
    """counts from the loads (brief: derive, do not set); -> dict with target and achieved loads"""
    v_load, g_load = vs / 100 * rho, gs / 100 * rho
    nv = int(round(v_load * C / VOICE_GFBR))
    ng = int(round(g_load * C / GAMING_RATE))
    v_ach = nv * S.VOICE_WIRE / C
    g_ach = ng * GAMING_RATE / C
    be = rho - v_ach - g_ach                                       # best effort gets the rest of rho (no floor, see DECISIONS 8)
    return dict(rho=rho, split=[vs, gs, 100 - vs - gs], nv=nv, ng=ng, nb=N_BE, voice_target=v_load, gaming_target=g_load,
                vg_target=v_load + g_load, voice_ach=v_ach, gaming_ach=g_ach, vg_ach=v_ach + g_ach, be_ach=be, be_target=rho - v_load - g_load)


def grid_cells():
    out = {}
    for rho in RHOS:
        for vs, gs, bs in SPLITS:
            k = f"grid-r{rho:.1f}-g{gs}"
            out[k] = derive(rho, vs, gs)
    return out


def near_grid(rho, vs, gs):
    for r in RHOS:
        for v2, g2, _ in SPLITS:
            if abs(rho - r) <= 0.05 and abs(gs - g2) <= 3 and abs(vs - v2) <= 3:
                return True
    return False


def train_mixes(n=48, seed=2026):
    rng = np.random.default_rng(seed)
    out = {}
    while len(out) < n:
        rho = float(rng.uniform(0.4, 1.4))
        vs = float(rng.uniform(3, 8))
        gs = float(rng.uniform(40, 90))
        if 100 - vs - gs < 5 or near_grid(rho, vs, gs):
            continue
        d = derive(rho, vs, gs)
        if d["be_ach"] <= 0.01 or d["ng"] < 1 or d["nv"] < 1:
            continue
        key = f"tr{len(out):02d}-r{rho:.2f}-v{vs:.1f}-g{gs:.1f}"
        out[key] = d
    return out


def to_scn(d):
    heavy = d.get("heavy")
    gaming = [d.get("flow_rate", GAMING_RATE)] * d["ng"]
    if heavy:
        gaming[0] = heavy * GAMING_RATE
    return S._scn(C=d.get("C", C), nv=d["nv"], gaming=gaming, nb=d["nb"], be=d["be_ach"], heavy=(0 if heavy else None))


def side_mixes(base="grid-r1.0-g75"):
    """side test outside the grid (brief section 4): the near-capacity cell rho 1.0, split 5/75/20 with its first gaming
    flow at 2x and at 4x its guaranteed rate, the other flows and best effort unchanged; scored on the compliant flows"""
    b = grid_cells()[base]
    out = {}
    for k in (2, 4):
        d = dict(b)
        d.update(heavy=k, base=base, gaming_ach=b["gaming_ach"] + (k - 1) * GAMING_RATE / C)
        d["vg_ach"] = d["voice_ach"] + d["gaming_ach"]
        out[f"side-{base}-h{k}"] = d
    return out


KNEE_LOADS = (0.70, 0.76, 0.82, 0.88, 0.92, 0.96, 1.00)


def knee_cells():
    """backlog B1: cells at voice+gaming target load L with split 5/85/10 (rho = L / 0.90). Counts are derived as for the
    grid, but the gaming flows are scaled so that the achieved voice+gaming load equals the target exactly (whole flows at
    2.2 Mbit/s would collapse the seven loads onto four; DECISIONS2 14); the per-flow guarantee stays 2.2 Mbit/s"""
    out = {}
    for L in KNEE_LOADS:
        d = derive(L / 0.90, 5, 85)
        d["flow_rate"] = (L - d["voice_ach"]) * C / d["ng"]
        d["gaming_ach"] = d["ng"] * d["flow_rate"] / C
        d["vg_ach"] = d["voice_ach"] + d["gaming_ach"]
        d["be_ach"] = d["rho"] - d["vg_ach"]
        out[f"knee-vg{L:.2f}"] = d
    return out


def add_knee(path=DATA):
    J = json.load(open(path))
    J["knee"] = knee_cells()
    J["knee_seeds"] = GRID_SEEDS
    json.dump(J, open(path, "w"), indent=1)
    return J


def add_big_train(path=DATA):
    """B3: 96 and 144 training mixes (same sampler, more draws; the first 48 are the run 1 mixes)"""
    J = json.load(open(path))
    for n in (96, 144):
        tm = train_mixes(n=n, seed=2026)
        J[f"train{n}"] = tm                                            # the first 48 keys equal the run 1 training mixes (shards reused)
        J[f"train{n}_seeds"] = TRAIN_SEEDS
    json.dump(J, open(path, "w"), indent=1)
    return J


def add_robust(path=DATA):
    """B4: the 12 cells with the per-flow gaming rate scaled by -20 % and +20 % (burst scaling needs a generator knob the
    trace rescaler does not expose; not done, DECISIONS2 16)"""
    J = json.load(open(path))
    out = {}
    for k, d in J["grid"].items():
        for f in (0.8, 1.2):
            e = dict(d)
            e["flow_rate"] = GAMING_RATE * f
            e["gaming_ach"] = e["ng"] * e["flow_rate"] / C
            e["vg_ach"] = e["voice_ach"] + e["gaming_ach"]
            e["be_ach"] = d["be_ach"]
            out[f"{k}-rate{f:.1f}"] = e
    J["robust"] = out
    J["robust_seeds"] = GRID_SEEDS
    json.dump(J, open(path, "w"), indent=1)
    return J


def add_link(path=DATA):
    """B5: C = 10 and 40 Mbit/s with proportional flows on the 6 hard cells (calls and flows scaled with the link, rates
    unchanged, best effort the same fraction)"""
    J = json.load(open(path))
    out = {}
    for k, d in J["grid"].items():
        if sla_regime(d["vg_ach"]) == "light":
            continue
        for Cx in (10e6, 40e6):
            e = dict(d)
            e["C"] = Cx
            e["nv"] = max(1, int(round(d["nv"] * Cx / C)))
            e["ng"] = max(1, int(round(d["ng"] * Cx / C)))
            e["voice_ach"] = e["nv"] * S.VOICE_WIRE / Cx
            e["gaming_ach"] = e["ng"] * GAMING_RATE / Cx
            e["vg_ach"] = e["voice_ach"] + e["gaming_ach"]
            out[f"{k}-C{int(Cx / 1e6)}"] = e
    J["link"] = out
    J["link_seeds"] = GRID_SEEDS[:5]
    json.dump(J, open(path, "w"), indent=1)
    return J


def sla_regime(vg):
    return "light" if vg < 0.65 else ("near capacity" if vg <= 0.95 else "overload")


def add_side(path=DATA):
    J = json.load(open(path))
    J["side"] = side_mixes()
    J["side_seeds"] = GRID_SEEDS
    json.dump(J, open(path, "w"), indent=1)
    return J


def register_all(path=DATA):
    J = json.load(open(path))
    for part in ("grid", "train", "side", "knee", "train96", "train144", "robust", "link"):
        for k, d in J.get(part, {}).items():
            if k not in S.SCN:
                S.SCN[k] = to_scn(d)
    return J


def obs_samples(scn, rep, windows=OBS_WINDOWS_S):
    """measured-style 8-number states from the run's own schedule: offered rates since the start of the measured period
    over windows of 10, 20, 30 s through the controller's estimate() (DECISIONS 9)"""
    import live_cont as L
    flows = S.flows_of(scn)
    sched = S.schedule(scn, rep)
    t0 = S.P.PRE_S + S.P.WARM_S
    cls = {f["fid"]: f["cls"] for f in flows}
    out = []
    for w in windows:
        rates = {}
        for f, s in zip(flows, sched):
            bits = sum(S.P.wire(pay) * 8 for tt, pay in s["pkts"] if t0 <= tt < t0 + w)
            rates[f["fid"]] = bits / w
        est = L.estimate(rates, cls, rates, sessions=True)
        out.append([float(x) for x in est["obs"]])
    return out


def _obs_job(a):
    scn, rep = a
    return scn, rep, obs_samples(scn, rep)


def build(procs=16):
    os.makedirs(os.path.dirname(DATA), exist_ok=True)
    grid = grid_cells()
    train = train_mixes()
    J = dict(method=__doc__, C=C, voice_gfbr=VOICE_GFBR, gaming_rate=GAMING_RATE, rhos=RHOS, splits=SPLITS, grid_seeds=GRID_SEEDS,
             train_seeds=TRAIN_SEEDS, grid=grid, train=train)
    json.dump(J, open(DATA, "w"), indent=1)
    register_all()
    # checks
    lines = ["# Grid (core20): derived counts and achieved loads", "",
             "| cell | rho | split v/g/be | calls | gaming flows | voice+gaming target | achieved | dev % | best effort achieved | regime (achieved) |", "|---|---|---|---|---|---|---|---|---|---|"]
    import overnight.sla as sla
    bad = []
    for k, d in grid.items():
        dev = 100 * (d["vg_ach"] / d["vg_target"] - 1)
        if abs(dev) > 3:
            bad.append(k)
        lines.append(f"| {k} | {d['rho']:.1f} | {'/'.join(map(str, d['split']))} | {d['nv']} | {d['ng']} | {d['vg_target']:.3f} | {d['vg_ach']:.3f} | {dev:+.1f} | {d['be_ach']:.3f} | {sla.regime(d['vg_ach'])} |")
    lines += ["", f"Cells whose achieved voice+gaming load deviates by more than 3 % from the target: {bad if bad else 'none'} (counts are rounded to whole calls / flows as the brief asks; kept, achieved loads are what is reported).",
              "", f"Training mixes: {len(train)}; none within 0.05 of a grid rho and 3 pp of its split (sampler rejects them); keys in data/grid_core20.json.", "",
              "| training mix | rho | voice % | gaming % | calls | flows | voice+gaming achieved | best effort achieved |", "|---|---|---|---|---|---|---|---|"]
    for k, d in train.items():
        lines.append(f"| {k} | {d['rho']:.2f} | {d['split'][0]:.1f} | {d['split'][1]:.1f} | {d['nv']} | {d['ng']} | {d['vg_ach']:.3f} | {d['be_ach']:.3f} |")
    jobs = [(k, r) for k in grid for r in GRID_SEEDS] + [(k, r) for k in train for r in TRAIN_SEEDS]
    with Pool(procs) as pool:
        rr = pool.map(_obs_job, jobs, chunksize=4)
    obs = {}
    for scn, rep, o in rr:
        obs.setdefault(scn, {})[str(rep)] = o
    json.dump(dict(method=obs_samples.__doc__, windows_s=OBS_WINDOWS_S, samples=obs), open(OBS, "w"))
    # achieved load check from the generated traffic itself (seed 1), measured window
    lines += ["", "## Offered load measured from the generated packets (seed 1, 30-s measured window)", "", "| cell | voice Mbit/s | gaming Mbit/s | best effort Mbit/s | total / C |", "|---|---|---|---|---|"]
    for k in grid:
        sched = S.schedule(k, 1)
        t0, t1 = S.P.PRE_S + S.P.WARM_S, S.P.DUR_S
        tot = {"voice": 0.0, "gaming": 0.0, "be": 0.0}
        for s in sched:
            tot[s["cls"]] += sum(S.P.wire(p) * 8 for tt, p in s["pkts"] if t0 <= tt < t1) / (t1 - t0)
        lines.append(f"| {k} | {tot['voice'] / 1e6:.3f} | {tot['gaming'] / 1e6:.3f} | {tot['be'] / 1e6:.3f} | {sum(tot.values()) / C:.3f} |")
    md = os.path.join(HERE, "t2_grid.md")
    open(md, "w").write("\n".join(lines) + "\n")
    print("\n".join(lines))
    return J


if __name__ == "__main__":
    if len(sys.argv) > 1 and sys.argv[1] == "build":
        build(int(sys.argv[2]) if len(sys.argv) > 2 else 16)
    else:
        print(__doc__)
