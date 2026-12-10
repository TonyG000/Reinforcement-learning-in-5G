#!/usr/bin/env python3
"""SLA scorer for the overnight study (18 Oct 2026). Single source of truth for the score, the profiles, the policy sets.

Profiles (per-class delay budget at the UPF, ms): core20 = 20 / 20 / 300 (voice, gaming, best effort); legacy = 100 / 50 / 300.
Score per (setup, mix, seed), percentage points throughout:
    score = - gaming_late_or_lost_pct
            - lam * max(0, 1 - BE_delivered / (0.05 C))        (BE_delivered: delivered best-effort rate while backlogged)
            - 100 * [voice_late_or_lost_pct > 1]
Legacy score (the 14 Oct reward): -(voice + gaming miss %) - 20 * [gate fails] + 0.4 * (best-effort delivered / offered).

Regression test (T1): `python3 overnight/sla.py regression` reproduces the 14 Oct per-type gaps on the legacy table."""
import os
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
for p in ("scripts/rl", "scripts/rl/ps_agent", "scripts/rl/ps_theory"):
    sys.path.insert(0, os.path.join(ROOT, p))
sys.path.insert(0, HERE)                                           # overnight modules first (scripts/rl has an older sla.py)

C_BPS = 20e6
L_BYTES = 1514
PROFILES = {"core20": {"voice": 20.0, "gaming": 20.0, "be": 300.0}, "legacy": {"voice": 100.0, "gaming": 50.0, "be": 300.0}}
VOICE_MAX_LOL_PCT = 1.0                     # hard target: at most 1 % voice late-or-lost
BE_FLOOR = 0.05                             # best effort: at least 5 % of the link while backlogged
LAMBDA = 20.0                               # default penalty weight; sweep {0, 5, 20, 100}
LAMBDAS = (0.0, 5.0, 20.0, 100.0)
VOICE_PENALTY = 100.0

# regimes by voice + gaming load (fraction of the link), brief section 4
def regime(vg_load):
    if vg_load < 0.65:
        return "light"
    if vg_load <= 0.95:
        return "near capacity"
    return "overload"


REGIMES = ("light", "near capacity", "overload")
HARD = ("near capacity", "overload")


def score(gaming_lol_pct, voice_lol_pct, be_delivered_bps, C=C_BPS, lam=LAMBDA, be_backlogged=True, be_offered_bps=None):
    """the SLA score of one run (higher is better, at most 0). The floor is 5 % of the link, or the offered best-effort
    rate when that is lower (a class offering 2 % of the link cannot deliver 5 %; DECISIONS 18)"""
    s = -float(gaming_lol_pct)
    if be_backlogged and be_delivered_bps is not None and not np.isnan(be_delivered_bps):
        floor = BE_FLOOR * C if be_offered_bps is None else min(BE_FLOOR * C, float(be_offered_bps))
        s -= lam * max(0.0, 1.0 - float(be_delivered_bps) / floor) if floor > 0 else 0.0
    if float(voice_lol_pct) > VOICE_MAX_LOL_PCT:
        s -= VOICE_PENALTY
    return s


def voice_violation(voice_lol_pct):
    return float(voice_lol_pct) > VOICE_MAX_LOL_PCT


def be_starved(be_delivered_bps, C=C_BPS, be_backlogged=True, be_offered_bps=None):
    floor = BE_FLOOR * C if be_offered_bps is None else min(BE_FLOOR * C, float(be_offered_bps))
    return bool(be_backlogged) and (be_delivered_bps is not None) and (not np.isnan(be_delivered_bps)) and float(be_delivered_bps) < floor


def legacy_fail(voice_miss_pct, be_share_median):
    return float(voice_miss_pct) > 1.0 or (be_share_median is not None and not np.isnan(be_share_median) and float(be_share_median) < 0.05)


def legacy_score(voice_miss_pct, gaming_miss_pct, fail, be_delivered_frac):
    return -(float(voice_miss_pct) + float(gaming_miss_pct)) - 20.0 * bool(fail) + 0.4 * float(be_delivered_frac)


# ------------------------------------------------------------------------------------------------ policy sets
STRICT_PRIORITY = "1pc|-|SP|FIFO|tail|none"                      # the legacy baseline (vendor default + strict priority)
SHARED_QUEUE = "1q|-|-|FIFO|tail|none"                           # no scheduler: one queue for everything (not in the 528)
V3_ONE_SETTING = "4pc.JSQB-flow|OHOL|WFQ-gbr|FIFO|tail|none"     # the 7 Oct one-setting-for-all
VENDOR_DEFAULT = dict(setup="1pc", inner="-", order="FIFO", drop="tail")
PCF_STRICT = [f"1pc|-|{o}|FIFO|tail|{tb}" for o in ("SP", "WFQ-gbr") for tb in ("none", "flow")]
PCF_GENEROUS = [f"1pc|-|{o}|FIFO|tail|{tb}" for o in ("SP", "WFQ-gbr", "WFQ-prio", "WFQ-pdb") for tb in ("none", "flow")]


def rule_cid(vg_load):
    """closed-form rule: strict priority while voice + gaming fit under 0.95 of the link, else guaranteed-rate WFQ;
    always drop late, 1 queue per class, per-flow bucket"""
    return "1pc|-|SP|FIFO|late|flow" if vg_load <= 0.95 else "1pc|-|WFQ-gbr|FIFO|late|flow"


def all_setups():
    import space as X
    return list(X.all_cids_v4())


# ------------------------------------------------------------------------------------------------ T1 regression
TYPES_LEGACY = [("light", ["p2-v4-g8-0.30", "p2-v4-g8-0.60", "p2-v8-g2-0.25", "p2-v12-g6-0.60", "p2-v14-g4-0.45"]),
                ("near capacity", ["p2-v4-g8-0.80", "p2-v4-g8-0.90", "p2-v4-g8-0.95", "p2-v12-g6-0.80"]),
                ("overload", ["p2-v4-g8-1.05"]),
                ("heavy flow", ["p2-v4-g8-0.80-h2", "p2-v10-g8-0.85-h4"])]
TARGET = {"best single safe": dict(all=0.75, light=0.0, near=2.04, over=0.5, heavy=0.1), "7 Oct one setting": dict(all=13.6), "agent": dict(all=0.20)}


def regression(out_md=os.path.join(HERE, "t1_regression.md")):
    """legacy profile + legacy score on the OLD 12 test mixes (results/pktsched/phase2b/eval_exhaustive.csv.gz)"""
    import json
    import space as X
    import ps_study3 as S
    import phase2b as B
    import phase2_eval as PE
    import t5
    R = os.path.join(ROOT, "results", "pktsched")
    keys = B.test_keys()
    PE.REPS = list(range(1, 11))
    D = PE.load(os.path.join(R, "phase2b", "eval_exhaustive.csv.gz"))
    allc = [c for c in X.all_cids_v4() if all(c in D[k] and len(D[k][c]) == 10 for k in keys)]
    # per-run legacy score recomputed with THIS module's formula, then checked against the loader's (v + g) ranking
    for k in keys:
        for c in allc:
            for r, x in D[k][c].items():
                x["lscore"] = legacy_score(x["voice"], x["gaming"], x["fail"], (x["be"] / x["be_off"]) if x["be_off"] > 0 else 0.0)
    orc = {k: sorted(((c, PE.summ(D[k][c])) for c in allc), key=lambda x: PE.key(x[1]))[0][0] for k in keys}
    fixed_key = lambda c: (sum(PE.summ(D[k][c])["fail"] for k in keys), float(np.mean([PE.summ(D[k][c])["score"] for k in keys])))
    bss = min([c for c in allc if all(t5.check(c, k)[0] for k in keys)], key=fixed_key)
    j = json.load(open(os.path.join(R, "phase2d", "train_s0_shield.csv.done")))
    agent = {k: t5.shield_or_flag(c, k)[0] for k, c in j["test_picks"].items()}
    pol = {"best single safe": {k: bss for k in keys}, "7 Oct one setting": {k: V3_ONE_SETTING for k in keys}, "agent": agent}
    gap = lambda P_, ks: float(np.mean([PE.summ(D[k][P_[k]])["score"] - PE.summ(D[k][orc[k]])["score"] for k in ks]))
    # the brief's "stored agent picks +0.20": the 14 Oct number is the mean over the 5 shielded phase-2d training seeds of the
    # live-style evaluation (picks every 10 s on the sampled live-style state, two-in-a-row rule), recomputed here with the
    # legacy evaluation code (phase2d_eval.run_policy) on the same table
    import phase2d_eval as PD
    live = []
    for sd in range(5):
        m = PD.load_model(os.path.join(R, "phase2d", f"ppo_s{sd}_shield.zip"))
        regs = []
        for k in keys:
            ser = PD.OBS["samples"][k]
            flat = PD.act(m, [o for se in ser for o in se])
            n = len(ser[0])
            raw = [flat[i * n:(i + 1) * n] for i in range(len(ser))]
            ps = [[t5.shield_or_flag(c, k)[0] for c in se] for se in raw]
            regs += [x["regret"] for x in PD.run_policy(ps, D, k, orc[k])]
        live.append(float(np.mean(regs)))
    live_mean = float(np.mean(live))
    lines = ["# T1 regression: legacy profile, legacy score, old 12 test mixes, seeds 1-10", "",
             f"Table `results/pktsched/phase2b/eval_exhaustive.csv.gz`; {len(allc)} setups; oracle = best (gate, misses, best-effort) per mix.",
             f"Best single safe configuration found: `{bss}`.", "",
             "| policy | all 12 mixes | light | near capacity | overload | heavy flow | target (brief) |", "|---|---|---|---|---|---|---|"]
    ok = True
    res = {}
    for name, P_ in pol.items():
        g_all = gap(P_, keys)
        per = {t: gap(P_, ks) for t, ks in TYPES_LEGACY}
        res[name] = dict(all=g_all, **per)
        tgt = TARGET[name]
        if name == "agent":
            g_all = live_mean                                      # the brief's number is the 5-seed live-style mean (see above)
        bad = abs(g_all - tgt["all"]) > 0.1 or any(abs(per[t] - tgt[s]) > 0.1 for t, s in (("light", "light"), ("near capacity", "near"), ("overload", "over"), ("heavy flow", "heavy")) if s in tgt)
        ok = ok and not bad
        label = name if name != "agent" else "agent (5 shielded seeds, live-style mean; per-type columns = seed 0 exact picks)"
        lines.append(f"| {label} | {g_all:.2f} | {per['light']:.2f} | {per['near capacity']:.2f} | {per['overload']:.2f} | {per['heavy flow']:.2f} | {tgt} {'MATCH' if not bad else 'MISMATCH'} |")
    lines.append(f"| agent seed 0, exact picks, all 12 mixes | {gap(agent, keys):.2f} | | | | | (14 Oct phase2d_eval 'exact descriptor' 0.09) |")
    lines.append(f"| agent live-style per seed | {', '.join(f'{x:.2f}' for x in live)} | | | | | (14 Oct phase2d_eval live-style 0.14, 0.15, 0.38, 0.14, 0.19) |")
    # the module's legacy score must rank runs exactly as the loader's score did (mean over seeds, per mix)
    mism = 0
    for k in keys:
        for c in allc:
            a = float(np.mean([x["lscore"] for x in D[k][c].values()]))
            b = float(np.mean([-x["score"] - 20 * x["fail"] + 0.4 * ((x["be"] / x["be_off"]) if x["be_off"] > 0 else 0.0) for x in D[k][c].values()]))
            mism += abs(a - b) > 1e-9
    lines += ["", f"Legacy-score identity check: {mism} of {len(keys) * len(allc)} (mix, setup) means differ from the 14 Oct formula.",
              "", f"**Verdict: {'PASS' if ok and mism == 0 else 'FAIL'}** (every number within 0.1 pp of the brief's targets)."]
    open(out_md, "w").write("\n".join(lines) + "\n")
    print("\n".join(lines))
    return ok and mism == 0, res


if __name__ == "__main__":
    if len(sys.argv) > 1 and sys.argv[1] == "regression":
        ok, _ = regression()
        sys.exit(0 if ok else 1)
    print(__doc__)
