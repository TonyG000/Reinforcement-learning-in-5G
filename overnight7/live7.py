#!/usr/bin/env python3
"""Testbed harness for the multi-SLA ramp (eight scheduler classes, PS_NCLS 8; overnight7/multi.py defines the classes,
mixes and score7). Copied from scripts/rl/ps_agent/live_cont.py and overnight6/run_live6.py (neither is edited); the
runner's own sender, meter, install and tunnel routines are reused.

A run: the 20 flows of the table on 20 tunnels (class fixed per tunnel for the whole run), one story = the intensity ramp
0.6, 0.8, 1.0, 1.2, 1.4 of one distribution, 4 minutes per segment (20 min + settle). The scheduler sees the flow classes
and guaranteed rates (as the SMF would install them) and measures rates from its own counters over a 30-s sliding window.
Arms: fixed:<setup> (no decisions); rule (threshold on the measured QoS load -> the best training setup per regime);
upf (policy argmax over the safe setups every 10 s, installed after the same proposal twice); pcf (policy argmax over the
8 PCF-reachable setups every 60 s). Policy and rule come from results/v7/policy7.json and dm7.pkl (frozen before any run).

Usage: python3 overnight7/live7.py smoke                       (3-min fixed run, checks the pipeline end to end)
       python3 overnight7/live7.py run <arm> <dist> [rep]      (one run)
       python3 overnight7/live7.py story <dist> [rep]          (the four arms in a seeded random order)
       python3 overnight7/live7.py analyse <run dir>
"""
import base64
import glob
import gzip
import json
import os
import pickle
import struct
import subprocess
import sys
import threading
import time

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
for p_ in ("scripts/rl", "scripts/rl/ps_agent", "scripts/rl/ps_theory"):
    sys.path.insert(0, os.path.join(ROOT, p_))
sys.path.insert(0, ROOT)
import ps_testbed as P                                             # noqa: E402
import live_cont as L                                              # noqa: E402
import testbed2 as T2                                              # noqa: E402
import overnight7.multi as M                                       # noqa: E402
import overnight7.train7 as T7                                     # noqa: E402
from pktsched.outer import float_weights, integer_weights          # noqa: E402

C = M.C
V7 = M.OUT
OUT = os.path.join(V7, "testbed")
RUNS = os.path.join(OUT, "runs")
LOG = os.path.join(OUT, "phase_log.jsonl")
PRE = 3.0
SEG_S = 240.0
SAMPLE_S = 0.5
OBS_S = 30.0
ARM = {"fixed": (10.0, 1), "rule": (10.0, 1), "upf": (10.0, 2), "pcf": (60.0, 1), "upfx": (10.0, 2), "pcf10": (10.0, 2), "fqi": (10.0, 1), "upfb": (10.0, 2), "pcfb": (60.0, 1), "ppo": (10.0, 1), "dqn": (10.0, 1), "ppopcf": (10.0, 1), "dqnpcf": (10.0, 1)}   # ppo/dqn (4 Nov 23:00): deep RL policies (stable-baselines3 zip), installed at once, 10 s for both agents   # upfb/pcfb (4 Nov): bandit-trained policies (partial feedback), same settings as upf/pcf   # fqi (4 Nov): sequential policy, installed at once, no two-in-a-row rule   # pcf10 (4 Nov): the PCF-reach learner at the UPF's interval and confirmation, so only the action set differs
HYST = 3.0                                                        # upfx: switch only when the predicted gain over the running setup is at least this
PORT_HOME = {"ptt": "voice", "voice": "voice", "gaming": "gaming", "cvideo": "gaming", "bvideo": "gaming", "igame": "gaming", "tcp": "be", "be": "be"}
NFLOW = sum(M.COUNTS.values())                                    # per run: len(segs[0][0]["flows"]) (extra distributions differ)
BE_IDX = M.IDX["be"]


def plog(**kw):
    kw.update(t=time.strftime("%Y-%m-%d %H:%M:%S"))
    os.makedirs(OUT, exist_ok=True)
    with open(LOG, "a") as fh:
        fh.write(json.dumps(kw, default=str) + "\n")


# ------------------------------------------------------------------------------------------------ story and traffic
def story(dist, rhos=M.RHOS, seg_s=SEG_S):
    """segments of one distribution's ramp: [(mix, t0, t1)]"""
    segs = []
    for i, rho in enumerate(rhos):
        segs.append((M.mix_named(dist, rho), PRE + i * seg_s, PRE + (i + 1) * seg_s))
    return segs


def _frames_synth(rng, fps, sigma, mean_payload_bps, pay, t0, t1):
    phase = rng.uniform(0, 1.0 / fps)
    per_frame = mean_payload_bps / fps / 8
    out, carry, k = [], 0.0, 0
    while True:
        a = t0 + phase + k / fps
        if a >= t1:
            break
        fr, carry = M._frag(a, per_frame * rng.lognormal(-sigma ** 2 / 2, sigma), pay, carry)
        out += fr
        k += 1
    return out


def seg_schedule(f, t0, t1, rep, seg):
    """[(send time, payload)] of flow f (with its segment rate) over [t0, t1)"""
    ct = M.BY[f["cls"]]
    rng = np.random.default_rng([rep, seg, M.IDX[f["cls"]], f["j"], 31])
    target = f["rate"]
    if ct["model"] == "voice":
        ph = rng.uniform(0, 1.0 / P.VOICE_PPS)
        n = int((t1 - t0 - ph) * P.VOICE_PPS)
        return [(t0 + ph + i / P.VOICE_PPS, P.VOICE_PAY) for i in range(n)]
    if ct["model"] == "frames60":
        return L.gaming_period(target, t0, t1, seed=100000 * rep + 1000 * seg + 10 * M.IDX[f["cls"]] + f["j"])
    if ct["model"] in ("frames30", "frames25"):
        m = target * P.FRAG_PAY / P.wire(P.FRAG_PAY)
        for _ in range(6):
            g = _frames_synth(np.random.default_rng([rep, seg, M.IDX[f["cls"]], f["j"], 9]), M.FPS[ct["model"]], M.SIGMA[ct["model"]], m, ct["pay"], t0, t1)
            got = sum(P.wire(p) for _, p in g) * 8 / (t1 - t0)
            if abs(got / target - 1) < 0.003:
                break
            m *= target / got
        return g
    lam = target / (P.wire(ct["pay"]) * 8)
    out, tt = [], t0 + rng.exponential(1.0 / lam)
    while tt < t1:
        out.append((tt, ct["pay"]))
        tt += rng.exponential(1.0 / lam)
    return out


def schedule(segs, rep):
    """-> {fid: [(t, pay)]}, plan [{seg, t0, t1, dist, rho, rho_ach, rates {fid: wire bit/s}}]"""
    pk = {f["fid"]: [] for f in segs[0][0]["flows"]}
    plan = []
    for i, (mx, t0, t1) in enumerate(segs):
        for f in mx["flows"]:
            pk[f["fid"]] += seg_schedule(f, t0, t1, rep, i)
        plan.append(dict(seg=i, t0=t0, t1=t1, dist=mx["dist"], rho=mx["rho"], rho_ach=mx["rho_ach"], label=f"rho{mx['rho']:.1f}",
                         rates={f["fid"]: f["rate"] for f in mx["flows"]}, be=mx["be"]))
    for f in pk:
        pk[f].sort()
    return pk, plan


# ------------------------------------------------------------------------------------------------ scheduler settings
def kv7(cid, mx, sched_list, rep):
    """-> (kv for psctl cfg, {bucket index: (cir, cbs)}) of setup cid for the flows of mx (guaranteed rates fixed)"""
    cfg, ex = M.settings(cid, mx, sched_list, rep)
    d = M.S.parse_cid(cid)
    gsum = {}
    for f in mx["flows"]:
        if f["gfbr"]:
            gsum[M.IDX[f["cls"]]] = gsum.get(M.IDX[f["cls"]], 0.0) + f["gfbr"]
    w = integer_weights(cfg, float_weights(cfg, gsum)) if cfg.outer == "wfq" else [1] * 8
    if d["setup"] in ("1pc", "1q"):
        disp, gran, inner = "RR", "pkt", "RR"
    elif d["setup"] == "1pf":
        disp, gran, inner = "JSQP", "flow", d["inner"]
    else:
        disp, gran = d["setup"].split(".")[1].split("-")
        inner = d["inner"]
    N = M.NAMES
    kv = dict(rate_bps=int(C), credit_ns=2 * (1514 * 8 * 1_000_000_000 // int(C)), pdb_ns=",".join(str(int(M.BY[n]["budget"] * 1_000_000)) for n in N),
              wfq_w=",".join(map(str, w)), codel_target_ns=5_000_000, codel_interval_ns=100_000_000, lew_tau_ns=100_000_000, lew_floor_Bps=int(C) // 8 // 100,
              send_base_ns=0, nq=",".join(str(ex["nq"][n]) for n in N), qlimit=",".join(str(ex["qlim"][n]) for n in N),
              climit=",".join(str(ex["climit"][n]) for n in N), sp_order=",".join(str(i) for i in range(8)), wrr_quantum=",".join(["1514"] * 64),
              dispatch=P.ENUM["dispatch"][disp], gran=P.ENUM["gran"][gran], order=0, addons=(1 if d["drop"] == "late" else 0),
              inner=P.ENUM["inner"][inner], outer=P.ENUM["outer"][d["outer"]], tb=P.ENUM["tb"][d["tb"]], latency_mask=sum(1 << i for i in M.LATENCY),
              red_minth_pct=25, red_maxth_pct=75, red_maxp_milli=100, red_wq_shift=9, audit=0)
    bk = {}
    for k, (cir, cbs) in ex["bk"].items():
        bk[int(k) if d["tb"] == "flow" else 64 + int(k)] = (int(cir), int(cbs))
    return kv, bk


def flow_lines(flows):
    Ls = [f"/tmp/psctl {P.PIN} flow 0 {BE_IDX} 0"]
    for f in flows:
        Ls.append(f"/tmp/psctl {P.PIN} flow {f['fid']} {M.IDX[f['cls']]} {int(f['gfbr'])}")
    return Ls


def reinstall_script(kv, bk, flows):
    Ls = [f"echo PRE $(/tmp/psctl {P.PIN} stats | tr -d '\\n')", "tc qdisc del dev n3 root 2>/dev/null",
          f"/tmp/psctl {P.PIN} reset", f"/tmp/psctl {P.PIN} cfg " + " ".join(f"{k}={v}" for k, v in kv.items())]
    Ls += flow_lines(flows)
    Ls += [f"/tmp/psctl {P.PIN} bucket {i} {int(cir)} {int(cbs)}" for i, (cir, cbs) in sorted(bk.items())]
    Ls += ["tc qdisc add dev n3 root handle 1: pktsched", "tc qdisc show dev n3 | grep -c pktsched"]
    return "\n".join(Ls) + "\n"


# ------------------------------------------------------------------------------------------------ policies
def frozen():
    J = json.load(open(os.path.join(V7, "policy7.json")))
    return J


class Policy7:
    def __init__(self, spec):
        self.spec = spec
        self.kind = spec.split(":")[0]
        self.model = None
        if self.kind == "fixed":
            self.cid = spec[6:]
            return
        if self.kind in ("upfb", "pcfb"):                           # upfb:<path>, pcfb:<path>: a policy pickle in dm7's layout (model, setups, safe)
            pk = pickle.load(open(spec.split(":", 1)[1], "rb"))
            self.model = T7.DM7(pk["model"], pk["setups"], pk["safe"])
            self.cands = T7.PCF8 if self.kind == "pcfb" else pk["safe"]
            self.cid = frozen()["bss"]
            return
        if self.kind in ("ppo", "dqn", "ppopcf", "dqnpcf"):         # ppo:<zip>, dqn:<zip> (RL-UPF), ppopcf:/dqnpcf: (RL-PCF) from overnight7/ppo7.py / dqn7.py
            self.kind = self.kind[:3]
            import overnight7.rl_env7 as R
            import overnight7.dqn7 as D7
            from stable_baselines3 import PPO, DQN
            path = spec.split(":", 1)[1]
            self.model = (PPO if self.kind == "ppo" else DQN).load(path.replace(".zip", ""), device="cpu")
            sp = self.model.action_space
            self.pcf = (len(sp.nvec) == 2) if hasattr(sp, "nvec") else (sp.n == len(D7.PCF_CIDS))
            assert self.pcf == spec.split(":")[0].endswith("pcf"), f"{spec}: the checkpoint's action space does not match the arm"
            self.R, self.D7 = R, D7
            self.cid = "1pc|-|SP|FIFO|tail|none" if self.pcf else frozen()["bss"]
            return
        if self.kind == "fqi":                                      # fqi:<path to q_*.pkl from overnight7/fqi7.py>
            import overnight7.fqi_env as E
            q = pickle.load(open(spec.split(":", 1)[1], "rb"))
            self.model, self.actions = q["model"], list(q["actions"])
            self.SF = np.array([T7.setup_feats(c) for c in self.actions], float)
            self.E = E
            self.cid = frozen()["bss"]
            return
        J = frozen()
        self.cid = J["bss"]
        self.rule = J["rule"]
        if self.kind in ("upf", "pcf", "upfx", "pcf10"):
            pk = pickle.load(open(os.path.join(V7, "dm7.pkl"), "rb"))
            self.model = T7.DM7(pk["model"], pk["setups"], pk["safe"])
            self.cands = T7.PCF8 if self.kind in ("pcf", "pcf10") else pk["safe"]

    def pick(self, x, qos_load, running=None):
        if self.kind == "fixed":
            return self.cid, "fixed"
        if self.kind in ("ppo", "dqn"):                             # x is the 48-number observation of rl_env7
            a, _ = self.model.predict(np.asarray(x, np.float32), deterministic=True)
            if self.kind == "ppo":
                cid = self.R.cid_of_pcf(a) if self.pcf else self.R.cid_of(a)
            else:
                cid = (self.D7.PCF_CIDS if self.pcf else self.D7.UPF_CIDS)[int(a)]
            return cid, f"{self.kind} action {np.asarray(a).tolist()}"
        if self.kind == "fqi":                                      # x is the 32-number sequential state
            X = np.hstack([np.repeat([np.asarray(x, float)], len(self.actions), 0), self.SF])
            qv = self.model.predict(X)
            return self.actions[int(np.argmax(qv))], f"q {qv.max():.3f}"
        if self.kind == "rule":
            return self.rule[M.regime(qos_load)], "rule"
        c, pred = self.model.pick(x, self.cands)
        if self.kind == "upfx" and running is not None and c != running:
            pr = float(self.model.predict(x, [running])[0])
            if pred - pr < HYST:                                   # not worth a switch
                return running, f"hold: pred {pred:.2f} vs running {pr:.2f}"
            return c, f"pred {pred:.2f} vs running {pr:.2f}"
        return c, f"pred {pred:.2f}"


# ------------------------------------------------------------------------------------------------ the run
def run(arm_spec, dist, rep=1, segs=None, tag=None):
    decide_s, confirm = ARM[arm_spec.split(":")[0]]
    segs = segs or story(dist)
    R = T2.check_tunnels()
    ips, ok, rest = R["ips"], list(R["ok"]), list(R["rest"])
    tun = ok + rest
    mx0 = segs[0][0]
    nflow = len(mx0["flows"])
    if len(tun) < nflow:
        raise SystemExit(f"need {nflow} tunnels; have {len(tun)}")
    flows = []
    for f in mx0["flows"]:
        t = tun[f["fid"] - 1]
        flows.append(dict(fid=f["fid"], cls=f["cls"], j=f["j"], gfbr=f["gfbr"], heavy=f["heavy"], ip=ips[t], port=P.PORT0[PORT_HOME[f["cls"]]] + f["fid"], tunnel=t))
    sched, plan = schedule(segs, rep)
    dur = PRE + len(segs) * SEG_S
    sched_list = [sched[f["fid"]] for f in mx0["flows"]]            # for the largest-frame rule of the shared class limit
    pol = Policy7(arm_spec)
    name = tag or f"{arm_spec.split(':')[0]}_{dist}" + ("" if ":" not in arm_spec else "_" + os.path.basename(arm_spec.split(":")[1]).replace("|", "_").replace(".pkl", "").replace(".zip", ""))
    run_id = f"live7_{name}__r{rep}__{time.strftime('%Y%m%d_%H%M%S')}"
    d = os.path.join(RUNS, run_id)
    os.makedirs(d, exist_ok=True)
    if arm_spec.split(":")[0] in ("ppo", "dqn", "ppopcf", "dqnpcf") and os.path.exists(arm_spec.split(":", 1)[1]):   # 5 Nov 12:05: keep the deployed weights with the run (the trainers overwrite *_best.zip)
        import shutil
        shutil.copy2(arm_spec.split(":", 1)[1], os.path.join(d, "policy.zip"))
    ok_, msg = P.node_ok()
    while not ok_ and not os.environ.get("LIVE_IGNORE_LOAD"):
        print("node busy:", msg, flush=True)
        time.sleep(30)
        ok_, msg = P.node_ok()
    upf, ue = P.pod("open5gs-upf2"), P.pod("ueransim-ue1")
    print(P.install(upf), flush=True)
    P.ssh("pkill -f \"[p]s_send.py\"; rm -f /tmp/ps_send_*.out; true")
    subprocess.run(["kubectl", "exec", "-n", P.NS, ue, "-c", "ue", "--", "sh", "-c", "pkill -f \"[p]s_meter\"; rm -f /tmp/psm_*.bin /tmp/ps_meter.out; true"], capture_output=True)
    KV = {}

    def kv_of(cid):
        if cid not in KV:
            KV[cid] = kv7(cid, mx0, sched_list, rep)
        return KV[cid]

    init_cid = pol.cid
    kv, bk = kv_of(init_cid)
    state = dict(cid=init_cid, kv=kv, bk=bk)
    att = ["tc qdisc del dev n3 root 2>/dev/null", "tc qdisc del dev n3 clsact 2>/dev/null", "tc qdisc add dev n3 clsact"]
    for f in flows:
        att.append(f"tc filter add dev n3 egress prio 1 protocol ip u32 match u32 {P.t._ip_hex(f['ip'])} 0xffffffff at 60 action skbedit mark {f['fid']}")
    out = P.upf_sh(upf, "\n".join(att) + "\n" + reinstall_script(kv, bk, flows))
    if not out.strip().endswith("1"):
        raise RuntimeError("attach failed:\n" + out[-2000:])
    snmp0 = P.upf_snmp(upf)
    from pl_testbed import ue_radio_stats
    rcv0 = ue_radio_stats(ue)
    l0 = time.time()
    pc2_now = float(P.ssh("date +%s.%N").stdout)
    l1 = time.time()
    t_start = pc2_now + 10.0
    clock_off = (l0 + l1) / 2 - pc2_now
    loc = lambda tau: t_start + clock_off + tau
    P.ssh("cat > /tmp/ps_send.py", input=P.SENDER, check=True)
    subprocess.run(["kubectl", "exec", "-i", "-n", P.NS, ue, "-c", "ue", "--", "sh", "-c", "cat > /tmp/ps_meter.py"], input=L.LIVE_METER, text=True, check=True)
    for fid, pk in sched.items():
        blob = b"".join(struct.pack("<dH", ts, p) for ts, p in pk)
        subprocess.run(P.SSH + [f"cat > /tmp/ps_sched_{fid}.bin"], input=blob, check=True)
    mcfg = dict(t_start=t_start, dur=dur, tail=P.TAIL_S, srv=P.PC2, flows=[dict(fid=f["fid"], ip=f["ip"], port=f["port"]) for f in flows])
    subprocess.run(["kubectl", "exec", "-n", P.NS, ue, "-c", "ue", "--", "sh", "-c", f"nohup python3 /tmp/ps_meter.py '{json.dumps(mcfg)}' > /tmp/ps_meter.out 2>&1 &"], check=True)
    for f in flows:
        P.ssh(f"nohup python3 /tmp/ps_send.py {f['fid']} {f['port']} {t_start} /tmp/ps_sched_{f['fid']}.bin > /tmp/ps_send_{f['fid']}.out 2>&1 &", cp=f["fid"] // 8, check=True)
    meta = dict(run=run_id, policy=arm_spec, arm=arm_spec.split(":")[0], dist=dist, rep=rep, periods=plan, epoch_s=SEG_S, decide_s=decide_s, confirm=confirm, obs_s=OBS_S,
                flows=flows, t_start=t_start, clock_offset_local_minus_pc2=clock_off, dur=dur, initial_cfg=init_cid, upf=upf, ue=ue, obj_sha=P.obj_sha(),
                classes=M.CT, started=time.strftime("%Y-%m-%d %H:%M:%S"))
    json.dump(meta, open(os.path.join(d, "meta.json"), "w"), indent=1, default=str)
    mon_f = gzip.open(os.path.join(d, "monitor.txt.gz"), "wt")
    samples = []
    n_samp = int((dur + 3) / SAMPLE_S) + 20
    mon = subprocess.Popen(["kubectl", "exec", "-i", "-n", P.NS, upf, "-c", "upf", "--", "sh", "-c",
                            f"i=0; while [ $i -lt {n_samp} ]; do echo T $(date +%s.%N) $(/tmp/psctl {P.PIN} stats | tr -d '\\n'); sleep {SAMPLE_S}; i=$((i+1)); done"],
                           stdout=subprocess.PIPE, text=True)
    lock = threading.Lock()

    def reader():
        for ln in mon.stdout:
            mon_f.write(ln)
            if not ln.startswith("T "):
                continue
            try:
                _, ts, js = ln.split(" ", 2)
                with lock:
                    samples.append((float(ts), json.loads(js)))
            except Exception:
                pass
    threading.Thread(target=reader, daemon=True).start()
    dec_f = open(os.path.join(d, "decisions.jsonl"), "w")
    events, seg_drops = [], []

    def log(kind, **kw):
        kw.update(kind=kind, local=time.time(), tau=time.time() - clock_off - t_start)
        events.append(kw)
        dec_f.write(json.dumps(kw, default=str) + "\n")
        dec_f.flush()

    def apply(cid, why):
        kv_n, bk_n = kv_of(cid)
        if cid == state["cid"] and kv_n == state["kv"] and bk_n == state["bk"]:
            return "keep", {}
        inplace_ok = pol.kind == "upfx" and not any(int(y) < int(x) for x, y in zip(str(state["kv"]["nq"]).split(","), str(kv_n["nq"]).split(",")))
        if L.needs_reinstall(state["cid"], state["kv"], cid, kv_n) and not inplace_ok:
            a0 = time.time()
            o = P.upf_sh(upf, reinstall_script(kv_n, bk_n, flows))
            a1 = time.time()
            lost, drops = None, None
            for ln in o.splitlines():
                if ln.startswith("PRE "):
                    try:
                        x = json.loads(ln[4:])
                        lost = sum(x["qlen_p"])
                        drops = sum(c_[k_] for c_ in x["class"] for k_ in ("drop_tb", "drop_buf", "drop_red"))
                    except Exception:
                        pass
            seg_drops.append(drops)
            action, info = "reinstall", dict(queued_lost=lost, enq_drops_segment=drops, seconds=a1 - a0, ok=o.strip().endswith("1"), out="" if o.strip().endswith("1") else o[-300:])
        else:
            sc, ch = L.inplace_script(state["kv"], kv_n, state["bk"], bk_n)
            o = P.upf_sh(upf, sc) if sc else ""
            action, info = "inplace", dict(changed=ch, buckets=bk_n != state["bk"], out=o[-200:])
        state.update(cid=cid, kv=kv_n, bk=bk_n)
        info["why"] = why
        return action, info

    mx_live = dict(flows=[dict(fid=f["fid"], cls=f["cls"], rate=0.0) for f in flows])
    pending = [None, 0]
    k = 1
    while True:
        tau = PRE + k * decide_s
        if tau > dur - 1:
            break
        time.sleep(max(0.0, loc(tau) - time.time()))
        k += 1
        now = time.time()
        with lock:
            smp = [x for x in samples if x[0] > now - OBS_S - 0.25]
        rates, T = L.window_rates(smp, now - OBS_S - 0.25, now)
        if T < min(decide_s, OBS_S) / 2:                           # (the 60-s PCF arm sees a 30-s window: compare with the window, not the interval)
            log("skip", reason="window too short", seconds=T)
            continue
        x = T7.state_feats(mx_live, rates)
        qos = x[0]
        if pol.kind in ("fqi", "ppo", "dqn"):                       # add the installed configuration and queued bytes per class
            with lock:
                last = samples[-1][1] if samples else {}
            qb = [0.0] * 8
            for gq, b in enumerate(last.get("qlen_b", [])[:64]):
                qb[gq // 8] += float(b)
            if pol.kind == "fqi":
                x = list(x) + [float(i) for i in pol.E.cfg_idx(state["cid"])] + [v / 1e5 for v in qb]
            else:                                                  # rl_env7 observation: 19 features + 21 one-hot setup features + 8 queued bytes (1e5 B)
                x = list(x) + T7.setup_feats(state["cid"]) + [v / 1e5 for v in qb]
        exe, status = pol.pick(x, qos, state["cid"])
        action, info = "keep", {}
        if exe != state["cid"]:
            pending = [exe, pending[1] + 1] if pending[0] == exe else [exe, 1]
            if pending[1] >= confirm:
                action, info = apply(exe, "policy")
                pending = [None, 0]
            else:
                action = "pending"
        else:
            pending = [None, 0]
        loads = {n: round(sum(rates.get(f["fid"], 0.0) for f in flows if f["cls"] == n) / C, 4) for n in M.NAMES}
        log("decide", qos_load=round(qos, 4), loads=loads, regime=M.regime(qos), cfg=exe, status=status, action=action, info=info, running=state["cid"], load=os.getloadavg()[0])
    time.sleep(max(0.0, loc(dur + P.TAIL_S + 3) - time.time()))
    o = ""
    for _ in range(120):
        o = subprocess.run(["kubectl", "exec", "-n", P.NS, ue, "-c", "ue", "--", "cat", "/tmp/ps_meter.out"], capture_output=True, text=True).stdout
        if "METER_DONE" in o:
            break
        time.sleep(5)
    meter_done = "METER_DONE" in o
    mon.terminate()
    time.sleep(1)
    mon_f.close()
    dec_f.close()
    st1 = P.psstats(upf)
    snmp1 = P.upf_snmp(upf)
    rcv1 = ue_radio_stats(ue)
    recs = {}
    for f in flows:
        o = subprocess.run(["kubectl", "exec", "-n", P.NS, ue, "-c", "ue", "--", "sh", "-c", f"base64 /tmp/psm_{f['fid']}.bin"], capture_output=True, text=True).stdout
        recs[f["fid"]] = base64.b64decode(o)
    P.save_meter(d, recs)
    sent = {}
    for f in flows:
        o = P.ssh(f"cat /tmp/ps_send_{f['fid']}.out").stdout
        ln = [x for x in o.splitlines() if x.startswith("DONE")]
        sent[f["fid"]] = [int(v) for v in ln[0].split()[1:]] if ln else None
    detach = P.restore(upf)
    final_drops = sum(c_[k_] for c_ in st1["class"] for k_ in ("drop_tb", "drop_buf", "drop_red"))
    sched_drops = (sum(seg_drops) + final_drops) if None not in seg_drops else None
    meta.update(sent=sent, stats_after=st1, scheduler_enqueue_drops=sched_drops,
                upf_sndbuf_errors=snmp1 - snmp0 if min(snmp0, snmp1) >= 0 else None, ue_rcvbuf_errors=rcv1 - rcv0 if min(rcv0, rcv1) >= 0 else None,
                meter_done=meter_done, detach=detach[-300:], n_samples=len(samples), ended=time.strftime("%Y-%m-%d %H:%M:%S"),
                n_reinstall=sum(1 for e in events if e.get("action") == "reinstall"), n_inplace=sum(1 for e in events if e.get("action") == "inplace"),
                n_policy_switches=sum(1 for e in events if e.get("kind") == "decide" and e.get("action") in ("reinstall", "inplace")))
    json.dump(meta, open(os.path.join(d, "meta.json"), "w"), indent=1, default=str)
    np.savez_compressed(os.path.join(d, "schedule.npz"), **{str(f): np.array(v, dtype=float) for f, v in sched.items()})
    print(f"{run_id}: done, {meta['n_reinstall']} re-installs, {meta['n_inplace']} in-place changes", flush=True)
    return d


# ------------------------------------------------------------------------------------------------ analysis
def analyse7(d, win_s=10.0, settle_s=20.0):
    """per window: per class sent, lost, late (own budget), delivered bytes; score7; voice violation; running setup"""
    meta = json.load(open(os.path.join(d, "meta.json")))
    recs = P.load_meter(d)
    sz = np.load(os.path.join(d, "schedule.npz"))
    plan, dur, epoch_s = meta["periods"], meta["dur"], meta["epoch_s"]
    cls_of = {f["fid"]: ("gaming_heavy" if f["heavy"] else f["cls"]) for f in meta["flows"]}
    CLS = M.NAMES + ["gaming_heavy"]
    fids = sorted(int(f) for f in sz.files)
    allp = {}
    for f in fids:
        st = sz[str(f)]
        a = P.parse_meter(recs[f], len(st)) if f in recs else None
        if a is None or not len(a) or not len(st):
            allp[f] = (st, None); continue
        _, first = np.unique(a["seq"], return_index=True)
        u = a[first]; u = u[u["seq"] < len(st)]
        allp[f] = (st, u)
    BIN = 10.0
    binmin = {}
    for f, (st, u) in allp.items():
        if u is None:
            continue
        owd = (u["rx"] - u["ns"]) / 1e6
        bi = (u["ns"] / 1e9 // BIN).astype(int)
        order = np.argsort(bi, kind="stable")
        bs, idx = np.unique(bi[order], return_index=True)
        mins_ = np.minimum.reduceat(owd[order], idx)
        for m, v in zip(bs, mins_):
            binmin[m] = min(binmin.get(m, v), float(v))
    ms = np.array(sorted(binmin)); base = np.array([binmin[m] for m in ms])
    sm = np.array([np.median(base[max(0, i - 1):i + 2]) for i in range(len(base))])
    basef = lambda t: np.interp(t / BIN, ms + 0.5, sm)
    period_of = lambda t: int(min(len(plan) - 1, max(0, (t - PRE) // epoch_s)))
    nwin = int(np.ceil((dur - PRE) / win_s))
    W = {c: np.zeros((nwin, 5)) for c in CLS}
    for f, (st, u) in allp.items():
        tsend, pay = st[:, 0], st[:, 1]
        if not len(tsend):
            continue
        c = cls_of[f]
        bud = M.BY["gaming"]["budget"] if c == "gaming_heavy" else M.BY[c]["budget"]
        recv = np.zeros(len(st), bool); late = np.zeros(len(st), bool)
        if u is not None:
            owd = (u["rx"] - u["ns"]) / 1e6
            qd = owd - basef(u["ns"] / 1e9)
            okk = qd <= P.LOSS_TIMEOUT_MS
            recv[u["seq"][okk]] = True
            late[u["seq"][okk]] = qd[okk] > bud
        wi = np.clip(((tsend - PRE) // win_s).astype(int), 0, nwin - 1)
        wb = np.array([P.wire(int(p)) for p in pay])
        np.add.at(W[c][:, 0], wi, 1)
        np.add.at(W[c][:, 1], wi, (~recv).astype(float))
        np.add.at(W[c][:, 2], wi, (recv & late).astype(float))
        np.add.at(W[c][:, 3], wi, recv * wb)
        np.add.at(W[c][:, 4], wi, wb)
    dec = [json.loads(x) for x in open(os.path.join(d, "decisions.jsonl"))] if os.path.exists(os.path.join(d, "decisions.jsonl")) else []
    windows = []
    for i in range(nwin):
        lo = PRE + i * win_s
        p = period_of(lo)
        r = dict(t=lo, period=p, label=plan[p]["label"], rho=plan[p]["rho"], settle=bool(lo < PRE + settle_s or lo < plan[p]["t0"] + settle_s))
        for c in CLS:
            s, lost, late_, dl, off = W[c][i]
            r[c] = dict(sent=int(s), lost_pct=(100 * lost / s if s else float("nan")), late_pct=(100 * late_ / s if s else float("nan")),
                        lol_pct=(100 * (lost + late_) / s if s else float("nan")), delivered_mbps=dl * 8 / win_s / 1e6, offered_mbps=off * 8 / win_s / 1e6)
        g = {c: r[c] for c in CLS if r[c]["sent"]}
        r["score7"] = M.score7(g) if all(n in g for n in M.SCORED) else float("nan")
        r["sla"] = M.score_sla(g) if all(n in g for n in M.SCORED) else float("nan")
        r["score"] = r[M.OBJ if M.OBJ == "sla" else "score7"]
        r["voice_violation"] = M.voice_violation(g)
        dd = [e for e in dec if e["kind"] == "decide" and lo <= e["tau"] < lo + win_s]
        r["running"] = dd[-1]["running"] if dd else None
        r["installs"] = sum(1 for e in dd if e["action"] in ("reinstall", "inplace"))
        windows.append(r)
    scored = [w for w in windows if not w["settle"] and not np.isnan(w["score"])]

    def agg(ws):
        if not ws:
            return {}
        out = dict(n_windows=len(ws), mean_score=float(np.mean([w["score"] for w in ws])), mean_score7=float(np.mean([w["score7"] for w in ws])), mean_sla=float(np.mean([w["sla"] for w in ws])),
                   voice_violation_share=float(np.mean([w["voice_violation"] for w in ws])), installs=int(sum(w["installs"] for w in ws)))
        for c in CLS:
            sent = sum(w[c]["sent"] for w in ws)
            if sent:
                lost = sum(w[c]["sent"] * w[c]["lost_pct"] / 100 for w in ws if w[c]["sent"]); late = sum(w[c]["sent"] * w[c]["late_pct"] / 100 for w in ws if w[c]["sent"])
                out[f"{c}_lol_pct"] = float(100 * (lost + late) / sent)
                out[f"{c}_delivery_ratio"] = float((sent - lost) / sent)
        return out
    res = dict(run=meta["run"], policy=meta["policy"], arm=meta["arm"], dist=meta["dist"], rep=meta["rep"], win_s=win_s, settle_s=settle_s, objective=M.OBJ,
               total=agg(scored), per_label={lab: agg([w for w in scored if w["label"] == lab]) for lab in sorted({w["label"] for w in scored})},
               windows=windows, baseline_ms=dict(min=float(sm.min()) if len(sm) else float("nan"), max=float(sm.max()) if len(sm) else float("nan")),
               n_reinstall=meta.get("n_reinstall"), n_inplace=meta.get("n_inplace"), n_policy_switches=meta.get("n_policy_switches"), meter_done=meta.get("meter_done"),
               sent=meta.get("sent"))
    json.dump(res, open(os.path.join(d, "metrics7.json"), "w"), indent=1, default=float)
    return res


# ------------------------------------------------------------------------------------------------ driver
def load_ok():
    return os.getloadavg()[0] < 19.0


def tunnels():
    R = T2.check_tunnels()
    return len(R["ok"]) + len(R["rest"])


def memlogger():
    if subprocess.run(["pgrep", "-f", "upf_mem_logg[e]r"], capture_output=True).returncode != 0:
        subprocess.Popen(["nohup", os.path.join(ROOT, "scripts", "rl", "ps_agent", "upf_mem_logger.sh")], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, start_new_session=True)
        plog(event="memlogger started")


def run_one(arm_spec, dist, rep, segs=None, tag=None, retry=True):
    if not load_ok():
        plog(event="wait load", load=os.getloadavg()[0])
        while not load_ok():
            time.sleep(30)
    n = tunnels()
    need = len((segs or story(dist))[0][0]["flows"])
    if n < need:
        plog(event="skip", tag=tag or arm_spec, why=f"tunnels {n} < {need}")
        return None
    plog(event="start", arm=arm_spec, dist=dist, rep=rep, tag=tag)
    try:
        d = run(arm_spec, dist, rep=rep, segs=segs, tag=tag)
        r = analyse7(d)
        plog(event="done", arm=arm_spec, dist=dist, dir=d, total=r["total"])
        return d
    except SystemExit as e:
        plog(event="FAILED", arm=arm_spec, dist=dist, error=str(e))
    except Exception as e:                                          # noqa: BLE001
        plog(event="FAILED", arm=arm_spec, dist=dist, error=repr(e)[:500])
    if retry:
        plog(event="retry", arm=arm_spec, dist=dist)
        time.sleep(30)
        return run_one(arm_spec, dist, rep, segs, tag, retry=False)
    return None


def story_arms():
    J = frozen()
    return [f"fixed:{J['bss']}", "rule", "upf", "pcf"]


def main():
    cmd = sys.argv[1] if len(sys.argv) > 1 else "smoke"
    memlogger()
    if cmd == "smoke":
        segs = [(M.mix("gaming-heavy", 1.0, M.COUNTS, None), PRE, PRE + 90.0), (M.mix("gaming-heavy", 1.2, M.COUNTS, None), PRE + 90.0, PRE + 180.0)]
        global SEG_S
        SEG_S = 90.0
        d = run_one("fixed:1pc|-|SP|FIFO|late|none", "gaming-heavy", 1, segs=segs, tag="smoke7")
        if d:
            r = json.load(open(os.path.join(d, "metrics7.json")))
            print(json.dumps(r["total"], indent=1))
    elif cmd == "run":
        run_one(sys.argv[2], sys.argv[3], int(sys.argv[4]) if len(sys.argv) > 4 else 1)
    elif cmd == "story":
        dist, rep = sys.argv[2], int(sys.argv[3]) if len(sys.argv) > 3 else 1
        arms = story_arms()
        order = np.random.default_rng(20261021 + rep + len(dist)).permutation(len(arms))
        plog(event="story", dist=dist, rep=rep, order=[arms[i] for i in order])
        for i in order:
            run_one(arms[i], dist, rep)
    elif cmd == "analyse":
        r = analyse7(sys.argv[2])
        print(json.dumps(r["total"], indent=1))


if __name__ == "__main__":
    main()
