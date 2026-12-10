#!/usr/bin/env python3
"""Overnight 6 live harness (Phase 2): the four arms on the testbed through the existing controller (live_cont.run with a
policy object injected; nothing in live_cont.py is edited). Session-change rules LIVE_SESSION_RESET=1 LIVE_SESSION_PICK=1,
observation since the last session change (LIVE_OBS_MODE=session). Runs are written under results/v6/testbed/runs/.
Arms (all start from the best single safe setup):
  1 fixed        best single safe setup
  2 deadband     1pc|-|SP|FIFO|late|none below lo, 1pc|-|WFQ-gbr|FIFO|late|none above hi, hold in between (decide every 10 s, install at once)
  3 upf          dm_v6 argmax inside the family F, decide every 10 s, install after the same proposal twice in a row
  4 pcf          dm_v6 argmax inside the 8 PCF-reach generous drop-late setups, decide every 60 s (ASSUMED), install at once
  fixed:<cid>    a fixed setup (Phase 1 validation); cycle6:<A>,<B> alternate every 45 s (Phase 1 switching cost)
Usage: python3 overnight6/run_live6.py smoke | phase1-validate | phase1-switch | phase3 <story_A|story_B> | run <arm> <story> [--epoch 240]
Gate: a file RUN_APPROVED in the repo root; budget 5 h from its creation."""
import argparse
import json
import os
import pickle
import subprocess
import sys
import time

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
os.environ.setdefault("LIVE_OBS_MODE", "session")
os.environ.setdefault("LIVE_SESSION_RESET", "1")
os.environ.setdefault("LIVE_SESSION_PICK", "1")
for p in ("scripts/rl", "scripts/rl/ps_agent", "scripts/rl/ps_theory"):
    sys.path.insert(0, os.path.join(ROOT, p))
sys.path.insert(0, ROOT)
import live_cont as L                                              # noqa: E402
import ps_study3 as S                                              # noqa: E402
import overnight6.analyse6 as A6                                   # noqa: E402

V6 = os.path.join(ROOT, "results", "v6")
TB = os.path.join(V6, "testbed")
L.OUT = TB                                                         # live_cont.run writes OUT/runs/<run_id>
C = L.C
GATE = os.path.join(ROOT, "RUN_APPROVED")
BUDGET_S = 5 * 3600
LOG = os.path.join(TB, "phase_log.jsonl")


# ------------------------------------------------------------------------------------------------ 5-tuple epochs (nv, ng, g, heavy, be_frac)
def slot_classes5(ep):
    nv, ng = ep[0], ep[1]
    out = {s: "gaming" for s in range(ng)}
    vs = list(range(8, 18)) + list(range(7, -1, -1))
    for s in vs[:nv]:
        assert s not in out
        out[s] = "voice"
    return out


def gaming_rates5(ep):
    nv, ng, g, heavy = ep[:4]
    if heavy:
        hv = heavy * L.GFBR["gaming"]
        rest = max(g * C - hv, 0.1 * C) / (ng - 1)
        return [hv] + [rest] * (ng - 1)
    return [g * C / ng] * ng


def be_rate5(ep):
    if len(ep) > 4 and ep[4] is not None:
        return max(0.01, float(ep[4])) * C
    nv, ng, g, heavy = ep[:4]
    return max(S.BE_MIN, S.TOTAL - nv * S.VOICE_WIRE / C - sum(gaming_rates5(ep)) / C) * C


L.slot_classes, L.gaming_rates, L.be_rate = slot_classes5, gaming_rates5, be_rate5


# ------------------------------------------------------------------------------------------------ policies
def load_pickle(path):
    import __main__
    import overnight4.route4 as RT4
    import overnight4.train4 as T4
    __main__.LogPolicy = RT4.LogPolicy
    __main__.Policy = T4.Policy
    return pickle.load(open(path, "rb"))


def frozen():
    fam = json.load(open(os.path.join(V6, "family_v6.json")))
    db = json.load(open(os.path.join(V6, "deadband.json")))
    st0 = json.load(open(os.path.join(V6, "step0.json")))
    import overnight2.rules as RU
    return dict(F=fam["F"], bss=st0["best_single_safe"], lo=db["lo"], hi=db["hi"], sp=db["arm_below"], wfq=db["arm_above"], sp_everywhere=db["strict_priority_wins_everywhere"],
                pcf=list(RU.PCF_VARIANTS["PCF-reach generous, drop-late default"]), dm=os.path.join(V6, "route4", "dm_v6.pkl"))


class Policy6:
    """replaces live_cont.Policy: .cid (start setup), .model (None so that run() starts from .cid), .pick(est)"""

    def __init__(self, spec):
        self.spec, self.model, self.n = spec, None, 0
        fz = frozen() if not spec.startswith(("fixed:", "cycle6:")) else None
        if spec.startswith("fixed:"):
            self.cid = spec[6:]; self.kind = "fixed"
        elif spec.startswith("cycle6:"):
            self.pair = spec[7:].split(","); self.cid = self.pair[0]; self.kind = "cycle"
        elif spec == "deadband":
            self.kind, self.cid, self.lo, self.hi, self.sp, self.wfq, self.sp_only = "deadband", fz["bss"], fz["lo"], fz["hi"], fz["sp"], fz["wfq"], fz["sp_everywhere"]
            self.cur = self.cid
        elif spec in ("upf", "pcf"):
            self.kind, self.cid = spec, fz["bss"]
            self.dm = load_pickle(fz["dm"])
            self.allowed = fz["F"] if spec == "upf" else fz["pcf"]
        else:
            raise ValueError(spec)

    def pick(self, est):
        key = L.count_key(est["nv"], est["ng"], est["nb"])
        self.n += 1
        if self.kind == "fixed":
            return self.cid, self.cid, "none", key
        if self.kind == "cycle":
            c = self.pair[self.n % 2]
            return c, c, "none", key
        if self.kind == "deadband":
            vg = float(est["obs"][0]) + float(est["obs"][1])
            if self.sp_only:
                self.cur = self.sp
            elif vg < self.lo:
                self.cur = self.sp
            elif vg > self.hi:
                self.cur = self.wfq
            return self.cur, self.cur, "none", key
        sc = self.dm.predict_scores([est["obs"]])[0]
        import overnight.sla as sla
        idx = {c: i for i, c in enumerate(sla.all_setups())}
        c = max(self.allowed, key=lambda x: sc[idx[x]])
        return c, c, "none", key


L.Policy = Policy6
ARM_SETTINGS = {"fixed": (10.0, 1), "deadband": (10.0, 1), "upf": (10.0, 2), "pcf": (60.0, 1), "cycle6": (45.0, 1)}


# ------------------------------------------------------------------------------------------------ testbed helpers
def plog(**kw):
    kw.update(t=time.strftime("%Y-%m-%d %H:%M:%S"))
    os.makedirs(TB, exist_ok=True)
    with open(LOG, "a") as fh:
        fh.write(json.dumps(kw, default=str) + "\n")


def gate_ok():
    return os.path.exists(GATE)


def budget_left():
    return BUDGET_S - (time.time() - os.path.getmtime(GATE)) if gate_ok() else -1


def load_ok():
    return os.getloadavg()[0] < 19.0


def pod_age_h(name="open5gs-upf2"):
    try:
        pod = L.P.pod(name)
        o = subprocess.run(["kubectl", "get", "pod", "-n", L.P.NS, pod, "-o", "jsonpath={.status.startTime}"], capture_output=True, text=True, timeout=30).stdout.strip()
        import datetime
        t = datetime.datetime.fromisoformat(o.replace("Z", "+00:00")).timestamp()
        return (time.time() - t) / 3600, pod
    except Exception as e:
        return float("nan"), repr(e)


def tunnels():
    import testbed2 as T2
    R = T2.check_tunnels()
    return len(R["ok"]) + len(R["rest"]), len(R["ok"])


def memlogger():
    if subprocess.run(["pgrep", "-f", "upf_mem_logg[e]r"], capture_output=True).returncode != 0:
        subprocess.Popen(["nohup", os.path.join(ROOT, "scripts", "rl", "ps_agent", "upf_mem_logger.sh")], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, start_new_session=True)
        plog(event="memlogger started")


def maybe_restart_upf():
    age, pod = pod_age_h()
    if age == age and age > 6.0:
        plog(event="upf restart", age_h=age, pod=pod)
        subprocess.run(["kubectl", "delete", "pod", "-n", L.P.NS, pod], capture_output=True, text=True, timeout=300)
        time.sleep(60)
        for _ in range(20):
            p2 = L.P.pod("open5gs-upf2")
            o = subprocess.run(["kubectl", "get", "pod", "-n", L.P.NS, p2, "-o", "jsonpath={.status.phase}"], capture_output=True, text=True).stdout
            if o.strip() == "Running":
                break
            time.sleep(15)
        o = subprocess.run(["python3", os.path.join(ROOT, "scripts", "rl", "ps_agent", "live_cont.py"), "smoke"], capture_output=True, text=True, timeout=900)
        ok = "done" in o.stdout
        plog(event="smoke after restart", ok=ok, tail=o.stdout[-300:])
        return ok
    return True


def preflight(need_s):
    if not gate_ok():
        return False, "RUN_APPROVED missing"
    if budget_left() < need_s:
        return False, f"budget: {budget_left() / 60:.0f} min left, need {need_s / 60:.0f}"
    if not load_ok():
        return False, f"load {os.getloadavg()[0]:.1f}"
    n, nq = tunnels()
    if n < 24:
        return False, f"tunnels {n} (< 24)"
    return True, f"tunnels {n}, budget {budget_left() / 60:.0f} min"


# ------------------------------------------------------------------------------------------------ runs
def run_one(arm_spec, eps, epoch_s, tag, rep, labels=None, win_s=10.0, retry=True):
    kind = arm_spec.split(":")[0] if ":" in arm_spec else arm_spec
    L.DECIDE_S, L.CONFIRM = ARM_SETTINGS[kind]
    need = L.PRE + len(eps) * epoch_s + L.P.TAIL_S + 90
    ok, why = preflight(need)
    if not ok:
        plog(event="skip", tag=tag, why=why)
        return None
    plog(event="start", tag=tag, arm=arm_spec, eps=eps, epoch_s=epoch_s, decide_s=L.DECIDE_S, confirm=L.CONFIRM)
    try:
        d = L.run(arm_spec, rep=rep, eps=eps, epoch_s=epoch_s, tag=tag)
        meta = json.load(open(os.path.join(d, "meta.json")))
        meta["tag6"], meta["arm6"], meta["labels6"] = tag, arm_spec, labels
        json.dump(meta, open(os.path.join(d, "meta.json"), "w"), indent=1, default=str)
        r = A6.analyse6(d, win_s=10.0, labels=labels)
        if win_s != 10.0:
            A6.analyse6(d, win_s=win_s, labels=labels)
        plog(event="done", tag=tag, dir=d, total=r["total"])
        return d
    except SystemExit as e:
        plog(event="FAILED", tag=tag, error=str(e))
    except Exception as e:
        plog(event="FAILED", tag=tag, error=repr(e)[:500])
    if retry:
        plog(event="retry", tag=tag)
        time.sleep(30)
        return run_one(arm_spec, eps, epoch_s, tag, rep, labels, win_s, retry=False)
    return None


def story_eps(name):
    st = json.load(open(os.path.join(V6, f"{name}.json")))
    return [tuple(s["ep"]) for s in st["segments"]], [s["label"] for s in st["segments"]], st


def phase3(story, order_seed):
    maybe_restart_upf()                                            # between runs only; the pod leaks about 0.6 GiB per live hour
    eps, labels, st = story_eps(story)
    arms = ["fixed:" + frozen()["bss"], "deadband", "upf", "pcf"]
    order = list(np.random.default_rng(order_seed).permutation(4))
    plog(event="phase3 order", story=story, arms=[arms[i] for i in order])
    for i in order:
        a = arms[i]
        name = {0: "arm1_bss", 1: "arm2_deadband", 2: "arm3_upf", 3: "arm4_pcf"}[i]
        run_one(a, eps, 240.0, f"p3_{story}_{name}", st["seed"], labels)
        time.sleep(60)


def phase1_validate(cells, setups_per_cell):
    maybe_restart_upf()                                            # between runs only; the pod leaks about 0.6 GiB per live hour
    rng = np.random.default_rng(20261020)
    for cname, ep in cells.items():
        order = rng.permutation(len(setups_per_cell[cname]))
        for i in order:
            c = setups_per_cell[cname][i]
            run_one("fixed:" + c, [tuple(ep)], 180.0, f"p1v_{cname}_{c.replace('|', '_')}", 61, [cname])
            time.sleep(20)


def phase1_switch(pairs, ep):
    maybe_restart_upf()                                            # between runs only; the pod leaks about 0.6 GiB per live hour
    for i, (a, b) in enumerate(pairs):
        run_one(f"cycle6:{a},{b}", [tuple(ep)], 225.0, f"p1s_pair{i}", 62, ["near capacity"], win_s=1.0)
        time.sleep(20)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("cmd"); ap.add_argument("arg", nargs="?"); ap.add_argument("--epoch", type=float, default=240.0)
    a = ap.parse_args()
    os.makedirs(os.path.join(TB, "runs"), exist_ok=True)
    memlogger()
    if a.cmd == "smoke":
        eps, labels, st = story_eps("story_A")
        run_one("upf", [eps[0]], 180.0, "smoke6", 99, [labels[0]], retry=False)
    elif a.cmd == "phase3":
        phase3(a.arg or "story_A", 20261020 if (a.arg or "story_A") == "story_A" else 20261021)
    elif a.cmd == "phase1-validate":
        spec = json.load(open(os.path.join(V6, "phase1_validation.json")))
        phase1_validate({k: v["ep"] for k, v in spec["cells"].items()}, {k: v["setups"] for k, v in spec["cells"].items()})
    elif a.cmd == "phase1-switch":
        spec = json.load(open(os.path.join(V6, "phase1_switch.json")))
        phase1_switch(spec["pairs"], spec["ep"])
    elif a.cmd == "run":
        eps, labels, st = story_eps(a.arg.split(",")[1])
        run_one(a.arg.split(",")[0], eps, a.epoch, f"run_{a.arg.replace(',', '_').replace(':', '_').replace('|', '_')}", st["seed"], labels)


if __name__ == "__main__":
    main()
