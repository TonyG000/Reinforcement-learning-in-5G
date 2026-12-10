#!/usr/bin/env python3
"""Overnight 4 generators: UNIFORM training pool (192 mixes), T-A sampler, T-B heterogeneity wrapper, dedup rule, noisy
states. Mixes live in data/v4_mixes.json (parts: trainU, curr, ta, tw, tb, with their seeds); register_all() puts them into
ps_study3.SCN; install_schedule_wrapper() makes ps_study3.schedule honour the T-B extras (DECISIONS4 4 to 6).
Usage: python3 overnight4/gen4.py build-train | build-ta | build-tb | states <part> [procs]"""
import json
import os
import sys
from multiprocessing import Pool

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
for p in ("scripts/rl", "scripts/rl/ps_agent", "scripts/rl/ps_theory"):
    sys.path.insert(0, os.path.join(ROOT, p))
sys.path.insert(0, ROOT)
import ps_study3 as S                                              # noqa: E402
import overnight.grid as G                                         # noqa: E402

C = 20e6
GFBR = 2.2e6
DATA = os.path.join(ROOT, "data", "v4_mixes.json")
STATES = os.path.join(ROOT, "results", "v4", "states.json")
WINDOWS = [float(w) for w in range(3, 31)]
P = S.P


def regime(vg):
    return "light" if vg < 0.65 else ("near capacity" if vg <= 0.95 else "overload")


def too_close(d, others):
    for o in others:
        if abs(d["rho"] - o["rho"]) <= 0.025 and abs(d["split"][0] - o["split"][0]) <= 1.5 and abs(d["split"][1] - o["split"][1]) <= 1.5:   # DECISIONS4 9
            return True
    return False


def mix_from(rho, vs, gs, rate, ng_hint, heavy_k, rng):
    """one T-A style mix; rates per flow in bit/s; the compliant per-flow rate is clipped to [1.8, 2.6] Mbit/s"""
    v_load, g_load = vs / 100 * rho, gs / 100 * rho
    nv = max(1, int(round(v_load * C / 128e3)))
    ng = int(np.clip(round(g_load * C / rate), 2, 12)) if ng_hint is None else ng_hint
    r = float(np.clip(g_load * C / ng, 1.8e6, 2.6e6))
    rates = [r] * ng
    heavy = None
    if heavy_k:
        rates[0] = heavy_k * GFBR
        heavy = 0
    v_ach = nv * S.VOICE_WIRE / C
    g_ach = sum(rates) / C
    be = rho - v_ach - g_ach
    return dict(rho=rho, split=[vs, gs, 100 - vs - gs], nv=nv, ng=ng, nb=6, rates=rates, heavy=heavy, heavy_k=heavy_k,
                voice_ach=v_ach, gaming_ach=g_ach, vg_ach=v_ach + g_ach, be_ach=be, regime=regime(v_ach + g_ach))


def sample_ta(rng):
    while True:
        rho = float(rng.uniform(0.4, 1.4))
        vs = float(rng.uniform(3, 8))
        gs = float(rng.uniform(40, 90))
        if 100 - vs - gs < 5:
            continue
        rate = float(rng.uniform(1.8e6, 2.6e6))
        heavy_k = float(rng.uniform(2, 4)) if rng.random() < 0.35 else None          # 35 % before rejection gives about 20 % after (DECISIONS4 10)
        d = mix_from(rho, vs, gs, rate, None, heavy_k, rng)
        if d["be_ach"] * C < 0.05 * rho * C or d["be_ach"] <= 0.01:
            continue
        return d


def build_ta(n=150, seed=4401, quota=40, heavy_quota=30, avoid=()):
    rng = np.random.default_rng(seed)
    out, counts = [], {"light": 0, "near capacity": 0, "overload": 0}
    n_heavy = 0
    tries = 0
    while len(out) < n and tries < 400000:
        tries += 1
        d = sample_ta(rng)
        if too_close(d, list(avoid) + out):
            continue
        remaining = n - len(out)
        need = sum(max(0, quota - counts[r]) for r in counts if r != d["regime"]) + (max(0, heavy_quota - n_heavy) if d["heavy"] is None else 0)
        if counts[d["regime"]] >= quota and remaining <= need:
            continue
        out.append(d)
        counts[d["regime"]] += 1
        n_heavy += d["heavy"] is not None
    return {f"ta{i:03d}": d for i, d in enumerate(out)}, dict(seed=seed, tries=tries, counts=counts, heavy=n_heavy)


def build_tb(n=60, seed=4402, avoid=()):
    rng = np.random.default_rng(seed)
    out = []
    tries = 0
    while len(out) < n and tries < 400000:
        tries += 1
        d = sample_ta(rng)
        if too_close(d, list(avoid) + out):
            continue
        ng = d["ng"]
        base = np.array(d["rates"])
        ln = np.exp(rng.normal(0.0, 0.3, size=ng))
        comp = [i for i in range(ng) if i != d["heavy"]]
        if comp:
            tot = base[comp].sum()
            base[comp] = base[comp] * ln[comp] * (tot / (base[comp] * ln[comp]).sum())      # renormalised to the mix's load
        d["rates"] = [float(x) for x in base]
        d["x4"] = dict(voice_pay=int(rng.choice([160, 200, 286])), voice_onoff=True, frame_scale=float(rng.uniform(0.5, 2.0)))
        out.append(d)
    return {f"tb{i:03d}": d for i, d in enumerate(out)}, dict(seed=seed, tries=tries)


def to_scn(d):
    gaming = [float(r) for r in d["rates"]] if "rates" in d else [d.get("flow_rate", GFBR)] * d["ng"]
    scn = S._scn(C=d.get("C", C), nv=d["nv"], gaming=gaming, nb=d["nb"], be=d["be_ach"], heavy=d.get("heavy"))
    if d.get("x4"):
        scn["x4"] = d["x4"]
    return scn


def register_all(path=DATA):
    J = json.load(open(path)) if os.path.exists(path) else {}
    for part, mixes in J.items():
        if part.endswith("_meta") or not isinstance(mixes, dict):
            continue
        for k, d in mixes.items():
            if k not in S.SCN and isinstance(d, dict) and "nv" in d:
                S.SCN[k] = to_scn(d)
    G.register_all()                                                   # run 1 / 2 mixes too (grid, train, train144, ...)
    return J


# ------------------------------------------------------------------------------------------------ T-B schedule wrapper
_orig_schedule = S.schedule


def _wrapped_schedule(scn, rep):
    out = _orig_schedule(scn, rep)
    x = S.SCN.get(scn, {}).get("x4")
    if not x:
        return out
    rng = np.random.default_rng([rep, 4404, abs(hash(scn)) % 100000])
    for s in out:
        if s["cls"] == "voice":
            pk = [(t, x["voice_pay"]) for t, _ in s["pkts"]]
            if x.get("voice_onoff"):
                keep, t_edge, on = [], 0.0, True
                lengths = []
                while t_edge < P.DUR_S + 1:
                    L = rng.exponential(1.0 if on else 1.35)
                    lengths.append((t_edge, t_edge + L, on))
                    t_edge += L
                    on = not on
                li = 0
                for t, pay in pk:
                    while li < len(lengths) and t >= lengths[li][1]:
                        li += 1
                    if li < len(lengths) and lengths[li][2]:
                        keep.append((t, pay))
                pk = keep
            s["pkts"] = pk
        elif s["cls"] == "gaming" and x.get("frame_scale", 1.0) != 1.0:
            sc = float(x["frame_scale"])
            pk = s["pkts"]
            pre = [(t, p) for t, p in pk if t < P.PRE_S]
            body = [(t, p) for t, p in pk if t >= P.PRE_S]
            if body:
                times = sorted({t for t, _ in body})
                interval = 1.0 / P.GAMING_FPS if hasattr(P, "GAMING_FPS") else 1.0 / 60
                if sc > 1.0:
                    binw = sc * interval
                    body = [(P.PRE_S + np.floor((t - P.PRE_S) / binw) * binw, p) for t, p in body]
                else:
                    frames = {}
                    for t, p in body:
                        frames.setdefault(t, []).append(p)
                    body = []
                    for t, ps in frames.items():
                        span = (1.0 - sc) * interval
                        for i, p in enumerate(ps):
                            body.append((t + span * i / max(1, len(ps)), p))
            s["pkts"] = sorted(pre + body)
    return out


def install_schedule_wrapper():
    if S.schedule is not _wrapped_schedule:
        S.schedule = _wrapped_schedule


# ------------------------------------------------------------------------------------------------ noisy states
def obs_states(scn, rep, windows=WINDOWS):
    import live_cont as L
    install_schedule_wrapper()
    flows = S.flows_of(scn)
    sched = S.schedule(scn, rep)
    t0 = P.PRE_S + P.WARM_S
    cls = {f["fid"]: f["cls"] for f in flows}
    out = []
    for w in windows:
        rates = {}
        for f, s in zip(flows, sched):
            bits = sum(P.wire(pay) * 8 for tt, pay in s["pkts"] if t0 <= tt < t0 + w)
            rates[f["fid"]] = bits / w
        est = L.estimate(rates, cls, rates, sessions=True)
        out.append([float(v) for v in est["obs"]])
    return out


def _st_job(a):
    scn, rep = a
    return scn, rep, obs_states(scn, rep)


def build_states(part, seeds, procs=24):
    J = register_all()
    st = json.load(open(STATES)) if os.path.exists(STATES) else {}
    jobs = [(k, r) for k in J[part] for r in seeds if k not in st or str(r) not in st[k]]
    if jobs:
        with Pool(procs) as pool:
            for scn, rep, o in pool.map(_st_job, jobs, chunksize=4):
                st.setdefault(scn, {})[str(rep)] = o
        os.makedirs(os.path.dirname(STATES), exist_ok=True)
        json.dump(st, open(STATES, "w"))
    return st


def build_train(path=DATA):
    """UNIFORM = 192 mixes from run 2's sampler (the first 144 have tables in results/grid_sweep/train144)"""
    J = json.load(open(path)) if os.path.exists(path) else {}
    tm = G.train_mixes(n=192, seed=2026)
    for k, d in tm.items():
        d["rates"] = [G.GAMING_RATE] * d["ng"]
        d["heavy"] = None
        d["regime"] = regime(d["vg_ach"])
    J["trainU"] = tm
    J["trainU_meta"] = dict(sampler="overnight.grid.train_mixes(n=192, seed=2026)", seeds=[11, 12, 13, 14, 15], note="first 144 keys = run 2 train144 (tables reused)")
    json.dump(J, open(path, "w"), indent=1)
    return J


if __name__ == "__main__":
    cmd = sys.argv[1]
    if cmd == "build-train":
        J = build_train()
        print("trainU", len(J["trainU"]))
    elif cmd == "build-ta":
        J = json.load(open(DATA))
        avoid = list(J["trainU"].values()) + list(J.get("curr", {}).values())
        ta, meta = build_ta(avoid=avoid)
        J["ta"], J["ta_meta"] = ta, meta
        json.dump(J, open(DATA, "w"), indent=1)
        print("T-A", len(ta), meta)
    elif cmd == "build-tb":
        J = json.load(open(DATA))
        avoid = list(J["trainU"].values()) + list(J.get("curr", {}).values()) + list(J["ta"].values()) + list(J.get("tw", {}).values())
        tb, meta = build_tb(avoid=avoid)
        J["tb"], J["tb_meta"] = tb, meta
        json.dump(J, open(DATA, "w"), indent=1)
        print("T-B", len(tb), meta)
    elif cmd == "states":
        part = sys.argv[2]
        seeds = [11, 12, 13, 14, 15] if part in ("trainU", "curr") else [6, 7, 8, 9, 10]
        st = build_states(part, seeds, int(sys.argv[3]) if len(sys.argv) > 3 else 24)
        print("states", part, sum(1 for k in json.load(open(DATA))[part] if k in st))
