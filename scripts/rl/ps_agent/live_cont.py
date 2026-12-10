#!/usr/bin/env python3
"""Continuous live run on the testbed (14 Oct 2026). Design follows the published evaluations of learned schedulers
(AuTO, SIGCOMM 2018: one long run, traffic changes every hour, agent keeps deciding; Fawaz et al., NetSys 2021: the agent
observes per-class measurements "at every set time interval" while the offered traffic varies).

One run = ONE uninterrupted traffic stream of len(EPOCHS) periods of EPOCH_S seconds; the mix (calls, gaming flows, gaming
load, one heavy gaming flow or not) changes at every period boundary, flows start and stop, nothing is restarted.
A controller on the UPF host:
  - samples the scheduler's own counters every 0.5 s (psctl stats);
  - every DECIDE_S seconds turns the last DECIDE_S seconds of counters into the agent's 8-number observation (per-flow
    offered rates measured at the scheduler's enqueue; which flow is voice / gaming / best-effort comes from the session
    table, as the SMF gives the UPF; nothing else about the mix is given to it);
  - asks the policy (the trained agent + T5 shield, or a fixed configuration), computes the configuration's settings for
    the measured flow counts, and applies a change only when the same target was chosen in CONFIRM consecutive decisions;
  - applies a change in place when it is safe (weights, buckets, limits, more queues) and otherwise re-installs the
    scheduler (delete, reset, configure, add): the packets queued at that moment are lost and counted as the switching
    cost. In-place change of the queue count downward is NOT safe (flows mapped to a removed queue would be stranded).
The same traffic (same seed) is replayed for every policy, so the policies are compared on identical packets.
Usage: live_cont.py smoke | run <policy> [rep] | analyse <run dir> | report"""
import base64
import gzip
import json
import os
import struct
import subprocess
import sys
import threading
import time

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.dirname(HERE))
sys.path.insert(0, os.path.join(os.path.dirname(HERE), "ps_theory"))
import ps_study3 as S                                              # noqa: E402

P = S.P
OUT = os.path.join(P.ROOT, "results", "pktsched", "live_cont")
C = 20e6
PRE = 3.0
EPOCH_S = 300.0
DECIDE_S = 10.0
CONFIRM = 2
SAMPLE_S = 0.5
N_QOS, N_BE = 18, 6                                                # 24 working tunnels: 18 voice/gaming slots + 6 best-effort
BE_W = [3, 1, 1, 1, 1, 1]
GFBR = S.GFBR
CLS = P.CLS
ACTIVE_BPS = {"voice": 20e3, "gaming": 50e3, "be": 20e3}           # a flow is active if it offered more than this in the window
OBS_S, HEAVY_S = 30.0, 60.0                                         # observation window; heavy-flow test window (offline check 14 Oct)
OBS_MODE = os.environ.get("LIVE_OBS_MODE", "window")               # "session": window = since the last session change (phase2d)
SESSION_RESET = os.environ.get("LIVE_SESSION_RESET") == "1"       # phase 2d fix 2: at a session change drop the token bucket
SESSION_PICK = os.environ.get("LIVE_SESSION_PICK") == "1"         # fix 3: at a session change pick at once from what the
                                                                     # core knows (counts, guaranteed rates), before any measurement
                                                                     # (its evidence is gone) and apply the first pick without confirmation
HEAVY_RATIO = 1.8                                                  # max gaming rate > 1.8 x median of the others -> heavy flow


def epochs():
    import phase2b as B
    return list(B.TEST_EPOCHS)


# ------------------------------------------------------------------------------------------------ traffic
def slot_classes(ep):
    """period (nv, ng, g, heavy) -> {slot: class} for the 18 voice/gaming slots (fid = slot + 1). Gaming fills slots 0..,
    voice fills slots 8..17 then 7, 6, ... (calls + gaming flows <= 18, so they never collide); a slot keeps its class
    between periods whenever possible."""
    nv, ng, _, _ = ep
    out = {s: "gaming" for s in range(ng)}
    vs = list(range(8, 18)) + list(range(7, -1, -1))
    for s in vs[:nv]:
        assert s not in out
        out[s] = "voice"
    return out


def gaming_rates(ep):
    nv, ng, g, heavy = ep
    if heavy:
        hv = heavy * GFBR["gaming"]
        rest = max(g * C - hv, 0.1 * C) / (ng - 1)
        return [hv] + [rest] * (ng - 1)
    return [g * C / ng] * ng


def be_rate(ep):
    nv, ng, g, heavy = ep
    return max(S.BE_MIN, S.TOTAL - nv * S.VOICE_WIRE / C - sum(gaming_rates(ep)) / C) * C


def _gaming_frames(seed, mean_mbps, t0, t1):
    from test_admission_police import gaming_schedule
    ser, dt = gaming_schedule("trace", mean_mbps=mean_mbps, seconds=int(t1 - t0 + 6), seed=seed)
    cum = np.concatenate([[0.0], np.cumsum(np.asarray(ser) * 1e6 / 8 * dt)])
    xs = np.arange(len(cum))
    rng = np.random.default_rng([seed, 3])
    phase = rng.uniform(0, 1.0 / P.GAMING_FPS)
    out, k, carry = [], 0, 0.0
    while True:
        a = t0 + phase + k / P.GAMING_FPS
        if a >= t1:
            break
        x0, x1 = (a - t0) / dt, (a - t0 + 1.0 / P.GAMING_FPS) / dt
        b = float(np.interp(x1, xs, cum) - np.interp(x0, xs, cum)) + carry
        nb = int(b)
        carry = b - nb
        while nb > 0:
            p = min(P.FRAG_PAY, nb)
            if p < P.HDR + 48:
                carry += p
                break
            out.append((a, p))
            nb -= p
        k += 1
    return out


def gaming_period(target, t0, t1, seed):
    m = target / 1e6 * P.FRAG_PAY / P.wire(P.FRAG_PAY)
    for _ in range(6):
        g = _gaming_frames(seed, m, t0, t1)
        got = sum(P.wire(p) for _, p in g) * 8 / (t1 - t0)
        if abs(got / target - 1) < 0.003:
            break
        m *= target / got
    return g


def schedule(rep, eps=None, epoch_s=EPOCH_S):
    """-> {fid: [(send time s since t_start, payload)]}, plan [{period, t0, t1, classes {fid: cls}, ...}] (cached)"""
    eps = eps or epochs()
    tagk = f"r{rep}_{epoch_s:.0f}_" + "_".join(f"{a}-{b}-{c:.2f}-{h or 0}" for a, b, c, h in eps)
    import hashlib
    cache = os.path.join(OUT, "sched_cache", hashlib.sha1(tagk.encode()).hexdigest()[:16] + ".npz")
    if os.path.exists(cache):
        z = np.load(cache, allow_pickle=False)
        plan = json.loads(str(z["plan"]))
        return {int(k[1:]): [(float(t), int(p)) for t, p in z[k]] for k in z.files if k.startswith("f")}, plan
    pk, plan = _schedule(rep, eps, epoch_s)
    os.makedirs(os.path.dirname(cache), exist_ok=True)
    np.savez_compressed(cache, plan=json.dumps(plan), **{f"f{f}": np.array(v, dtype=float).reshape(-1, 2) for f, v in pk.items()})
    return pk, plan


def _schedule(rep, eps, epoch_s):
    pk = {f: [] for f in range(1, N_QOS + N_BE + 1)}
    plan = []
    for e, ep in enumerate(eps):
        t0, t1 = PRE + e * epoch_s, PRE + (e + 1) * epoch_s
        sc = slot_classes(ep)
        gr = gaming_rates(ep)
        gi = 0
        cls = {}
        for s in range(N_QOS):
            fid = s + 1
            c = sc.get(s)
            if c == "voice":
                rng = np.random.default_rng([rep, e, s, 11])
                ph = rng.uniform(0, 1.0 / P.VOICE_PPS)
                n = int((t1 - t0 - ph) * P.VOICE_PPS)
                pk[fid] += [(t0 + ph + i / P.VOICE_PPS, P.VOICE_PAY) for i in range(n)]
            elif c == "gaming":
                pk[fid] += gaming_period(gr[gi], t0, t1, seed=100000 * rep + 1000 * e + s)
                gi += 1
            if c:
                cls[fid] = c
        lam_tot = be_rate(ep) / (P.wire(P.BE_PAY) * 8)
        for b in range(N_BE):
            fid = N_QOS + 1 + b
            rng = np.random.default_rng([rep, e, b, 22])
            lam = lam_tot * BE_W[b] / sum(BE_W)
            t = t0 + rng.exponential(1.0 / lam)
            while t < t1:
                pk[fid].append((t, P.BE_PAY))
                t += rng.exponential(1.0 / lam)
            cls[fid] = "be"
        plan.append(dict(period=e, mix=list(ep), t0=t0, t1=t1, classes=cls, gaming_rates=gr, be_rate=be_rate(ep)))
    for f in pk:
        pk[f].sort()
    return pk, plan


# the runner's meter, with one change: the UE keeps sending its NAT punch every 5 s for the whole run (the smoke test of
# 14 Oct lost every flow that was idle for a 60 s period: the UDP NAT mapping expires after 30 s without traffic)
LIVE_METER = P.METER.replace("""        while not got[0] and time.time() < t_start + 3:
            try: s.sendto(b"hello", (cfg["srv"], f["port"]))
            except Exception: pass
            time.sleep(0.2)""", """        while time.time() < end:
            try: s.sendto(b"hello", (cfg["srv"], f["port"]))
            except Exception: pass
            time.sleep(0.2 if time.time() < t_start + 3 else 5.0)""")
assert LIVE_METER != P.METER


# ------------------------------------------------------------------------------------------------ policy side
_MAXFRAME = None


def maxframe():
    """largest gaming frame (packets) over the training and test mixes; the live controller does not see frames, so it
    uses this fixed value for the shared-limit rule of settings() (cached)"""
    global _MAXFRAME
    if _MAXFRAME is None:
        path = os.path.join(OUT, "maxframe.json")
        if os.path.exists(path):
            _MAXFRAME = json.load(open(path))["maxframe"]
        else:
            import phase2 as P2
            import phase2b as B
            ks = [P2.register(*m) for m in B.train_pool()] + B.test_keys()
            _MAXFRAME = max(S.max_frame_pkts(k, range(1, 11)) for k in ks)
            os.makedirs(OUT, exist_ok=True)
            json.dump(dict(maxframe=_MAXFRAME, mixes=len(ks)), open(path, "w"))
    return _MAXFRAME


def count_key(nv, ng, nb):
    k = f"live-v{nv}-g{ng}-b{nb}"
    if k not in S.SCN:
        S.SCN[k] = S._scn(C=C, nv=nv, gaming=[GFBR["gaming"]] * ng, nb=nb, be=0.1)
        S.MAXFRAME[k] = maxframe()
    return k


def window_rates(samples, t_lo, t_hi):
    """per-flow offered rate (wire bit/s) over (t_lo, t_hi] from consecutive counter samples; a pair whose counters went
    down (a re-install reset them) is skipped, so a window can span a switch"""
    acc, T = {}, 0.0
    pts = [(t, s) for t, s in samples if t_lo < t <= t_hi]
    for (ta, a), (tb, b) in zip(pts, pts[1:]):
        dt = tb - ta
        if dt <= 0 or b["seq"] < a["seq"]:
            continue
        T += dt
        for fid, x in b["flow"].items():
            d = x.get("enq_b", 0) - a["flow"].get(fid, {}).get("enq_b", 0)
            acc[int(fid)] = acc.get(int(fid), 0) + max(0, d)
    return {f: v * 8 / T for f, v in acc.items()} if T > 0 else {}, T


def estimate(rates, classes, rates_long=None, sessions=False):
    """per-flow offered rates (wire bit/s, last OBS_S) + session classes -> measured mix + the agent's observation (same
    formula as space.descriptor). Two rules make the observation comparable with training, where flows of one class were
    equal unless one was heavy: the heavy test uses the longer window (rates_long, HEAVY_S), and without a heavy flow the
    'largest gaming flow' input is the mean gaming rate."""
    act = {c: [] for c in CLS}
    if sessions:                                                   # classes = the established QoS flows: counts are known
        for fid, c in classes.items():
            act[c].append((fid, rates.get(fid, 0.0)))
    else:
        for fid, r in rates.items():
            c = classes.get(fid, "be")
            if r > ACTIVE_BPS[c]:
                act[c].append((fid, r))
    nv, nb = len(act["voice"]), len(act["be"])
    g = sorted((r for _, r in act["gaming"]), reverse=True)
    rl = rates_long if rates_long else rates
    gl = sorted((rl.get(f, 0.0) for f, _ in act["gaming"]), reverse=True)
    heavy = 1.0 if (len(gl) >= 2 and gl[0] > HEAVY_RATIO * float(np.median(gl[1:]))) else 0.0
    be = sum(r for _, r in act["be"])
    top = (g[0] if heavy else (sum(g) / len(g))) if g else 0.0
    obs = [nv * S.VOICE_WIRE / C, sum(g) / C, be / C, nv / 30.0, len(g) / 8.0, nb / 6.0, top / C, heavy]
    return dict(nv=nv, ng=len(g), nb=nb, gaming=g, be=be, heavy=heavy, obs=obs,
                active=sorted(f for c in CLS for f, _ in act[c]))


class Policy:
    def __init__(self, spec):
        self.spec = spec
        self.cycle, self.n = None, 0
        if spec.startswith("fixed:"):
            self.cid, self.model = spec[6:], None
        elif spec.startswith("cycle:"):                            # mechanics test only: alternate between configurations
            self.cycle = spec[6:].split(",")
            self.cid, self.model = self.cycle[0], None
        else:                                                      # agent:<path to ppo zip>
            from stable_baselines3 import PPO
            self.model = PPO.load(spec.split(":", 1)[1], device="cpu")
            self.cid = None

    def pick(self, est):
        import t5
        key = count_key(est["nv"], est["ng"], est["nb"])
        if self.cycle:
            self.n += 1
            c = self.cycle[(self.n // 3) % len(self.cycle)]
            return c, c, "cycle", key
        if self.model is None:
            return self.cid, self.cid, "fixed", key
        import torch
        import space as X
        with torch.no_grad():
            a = self.model.policy.get_distribution(torch.as_tensor(np.array([est["obs"]], dtype=np.float32))).mode().cpu().numpy()[0]
        raw = X.to_cid_v4(a)
        exe, status = t5.shield_or_flag(raw, key)
        return raw, exe, status, key


def settings_for(cid, key, classes, active):
    flows = [dict(fid=f, cls=classes[f]) for f in active if f in classes]
    kv, bk, gf, ex = S.settings(cid, key, flows)
    return kv, {int(k): v for k, v in bk.items()}, ex


ONEQ = {"on": False}                                               # fixed policy "1q": every flow in class slot 0 (one shared queue)


def flow_lines(classes):
    L = [f"/tmp/psctl {P.PIN} flow 0 {0 if ONEQ['on'] else 2} 0"]
    for f, c in sorted(classes.items()):
        L.append(f"/tmp/psctl {P.PIN} flow {f} {0 if ONEQ['on'] else CLS.index(c)} {GFBR.get(c, 0)}")
    return L


def reinstall_script(kv, bk, classes):
    L = [f"echo PRE $(/tmp/psctl {P.PIN} stats | tr -d '\\n')", "tc qdisc del dev n3 root 2>/dev/null",
         f"/tmp/psctl {P.PIN} reset", f"/tmp/psctl {P.PIN} cfg " + " ".join(f"{k}={v}" for k, v in kv.items())]
    L += flow_lines(classes)
    L += [f"/tmp/psctl {P.PIN} bucket {i} {int(cir)} {int(cbs)}" for i, (cir, cbs) in sorted(bk.items())]
    L += ["tc qdisc add dev n3 root handle 1: pktsched", "tc qdisc show dev n3 | grep -c pktsched"]
    return "\n".join(L) + "\n"


def inplace_script(kv_old, kv, bk_old, bk):
    ch = {k: v for k, v in kv.items() if kv_old.get(k) != v}
    L = []
    if ch:
        L.append(f"/tmp/psctl {P.PIN} cfg " + " ".join(f"{k}={v}" for k, v in ch.items()))
    for i in sorted(set(bk_old) | set(bk)):
        if bk_old.get(i) != bk.get(i):
            cir, cbs = bk.get(i, (0, 0))
            L.append(f"/tmp/psctl {P.PIN} bucket {i} {int(cir)} {int(cbs)}")
    return ("\n".join(L) + "\n") if L else "", ch


def needs_reinstall(cid_old, kv_old, cid, kv):
    if cid_old != cid:
        return True
    a = [int(x) for x in str(kv_old["nq"]).split(",")]
    b = [int(x) for x in str(kv["nq"]).split(",")]
    return any(y < x for x, y in zip(a, b))                        # fewer queues: in-place would strand packets


# ------------------------------------------------------------------------------------------------ the run
def run(policy_spec, rep=1, eps=None, epoch_s=EPOCH_S, tag=None):
    import testbed2 as T2
    eps = eps or epochs()
    R = T2.check_tunnels()
    ips, ok, rest = R["ips"], list(R["ok"]), list(R["rest"])
    if len(ok) + len(rest) < N_QOS + N_BE or len(ok) < N_QOS:
        raise SystemExit(f"need {N_QOS} QoS tunnels and {N_QOS + N_BE} in all; have {len(ok)} + {len(rest)}")
    q_t = ok[:N_QOS]
    b_t = (rest + ok[N_QOS:])[:N_BE]
    sched, plan = schedule(rep, eps, epoch_s)
    flows = []
    for s in range(N_QOS):
        home = "gaming" if s < 8 else "voice"
        flows.append(dict(fid=s + 1, ip=ips[q_t[s]], port=P.PORT0[home] + s, tunnel=q_t[s], slot=s))
    for b in range(N_BE):
        flows.append(dict(fid=N_QOS + 1 + b, ip=ips[b_t[b]], port=P.PORT0["be"] + b, tunnel=b_t[b], slot=f"be{b}"))
    dur = PRE + len(eps) * epoch_s
    pol = Policy(policy_spec)
    ONEQ["on"] = policy_spec.startswith("fixed:1q|")
    name = tag or (policy_spec.split(":")[0] if policy_spec.startswith("agent") else "fixed_" + policy_spec[6:].replace("|", "_"))
    run_id = f"live_{name}__r{rep}__{time.strftime('%Y%m%d_%H%M%S')}"
    d = os.path.join(OUT, "runs", run_id)
    os.makedirs(d, exist_ok=True)
    ok_, msg = P.node_ok()
    while not ok_ and not os.environ.get("LIVE_IGNORE_LOAD"):          # same machine-load gate as every testbed campaign
        print("node busy:", msg, flush=True)
        time.sleep(30)
        ok_, msg = P.node_ok()
    upf, ue = P.pod("open5gs-upf2"), P.pod("ueransim-ue1")
    print(P.install(upf), flush=True)
    P.ssh("pkill -f \"[p]s_send.py\"; rm -f /tmp/ps_send_*.out; true")
    subprocess.run(["kubectl", "exec", "-n", P.NS, ue, "-c", "ue", "--", "sh", "-c",
                    "pkill -f \"[p]s_meter\"; rm -f /tmp/psm_*.bin /tmp/ps_meter.out; true"], capture_output=True)
    # sessions = the flows with an established QoS flow in the current period (fid -> class): the UPF knows them from the
    # SMF (PFCP rules), so flow COUNTS come from here; only rates are measured. flowcls keeps every mark mapped to a class
    # (an idle slot keeps its last class; it carries no traffic).
    flowcls = {}
    for p_ in plan:
        for f, c in p_["classes"].items():
            flowcls.setdefault(int(f), c)
    for f in range(1, N_QOS + N_BE + 1):
        flowcls.setdefault(f, "voice")
    sessions = {int(f): c for f, c in plan[0]["classes"].items()}
    flowcls.update(sessions)
    lock, apply_lock = threading.Lock(), threading.Lock()
    skey = lambda ss: count_key(sum(1 for c in ss.values() if c == "voice"), sum(1 for c in ss.values() if c == "gaming"),
                                sum(1 for c in ss.values() if c == "be"))
    # initial configuration: fixed policies their own; the agent starts on the baseline and decides after DECIDE_S
    init_cid = pol.cid if pol.model is None else S.BASELINE
    key0 = skey(sessions)
    kv, bk, ex = settings_for(init_cid, key0, flowcls, sorted(sessions))
    state = dict(cid=init_cid, kv=kv, bk=bk, key=key0)
    att = ["tc qdisc del dev n3 root 2>/dev/null", "tc qdisc del dev n3 clsact 2>/dev/null", "tc qdisc add dev n3 clsact"]
    for f in flows:
        att.append(f"tc filter add dev n3 egress prio 1 protocol ip u32 match u32 {P.t._ip_hex(f['ip'])} 0xffffffff at 60 "
                   f"action skbedit mark {f['fid']}")
    out = P.upf_sh(upf, "\n".join(att) + "\n" + reinstall_script(kv, bk, flowcls))
    if not out.strip().endswith("1"):
        raise RuntimeError("attach failed:\n" + out[-2000:])
    snmp0, rcv0 = P.upf_snmp(upf), None
    from pl_testbed import ue_radio_stats
    rcv0 = ue_radio_stats(ue)
    l0 = time.time()
    pc2_now = float(P.ssh("date +%s.%N").stdout)
    l1 = time.time()
    t_start = pc2_now + 10.0
    clock_off = (l0 + l1) / 2 - pc2_now
    loc = lambda tau: t_start + clock_off + tau                    # schedule time -> local wall clock
    # schedules + sender/meter programs
    P.ssh("cat > /tmp/ps_send.py", input=P.SENDER, check=True)
    subprocess.run(["kubectl", "exec", "-i", "-n", P.NS, ue, "-c", "ue", "--", "sh", "-c", "cat > /tmp/ps_meter.py"], input=LIVE_METER,
                   text=True, check=True)
    for fid, pk in sched.items():
        blob = b"".join(struct.pack("<dH", ts, p) for ts, p in pk)
        subprocess.run(P.SSH + [f"cat > /tmp/ps_sched_{fid}.bin"], input=blob, check=True)
    mcfg = dict(t_start=t_start, dur=dur, tail=P.TAIL_S, srv=P.PC2, flows=[dict(fid=f["fid"], ip=f["ip"], port=f["port"]) for f in flows])
    subprocess.run(["kubectl", "exec", "-n", P.NS, ue, "-c", "ue", "--", "sh", "-c",
                    f"nohup python3 /tmp/ps_meter.py '{json.dumps(mcfg)}' > /tmp/ps_meter.out 2>&1 &"], check=True)
    for f in flows:
        P.ssh(f"nohup python3 /tmp/ps_send.py {f['fid']} {f['port']} {t_start} /tmp/ps_sched_{f['fid']}.bin > /tmp/ps_send_{f['fid']}.out 2>&1 &",
              cp=f["fid"] // 8, check=True)
    meta = dict(run=run_id, policy=policy_spec, rep=rep, periods=plan, epoch_s=epoch_s, decide_s=DECIDE_S, confirm=CONFIRM,
                obs_s=OBS_S, heavy_s=HEAVY_S, obs_mode=OBS_MODE, flows=flows, t_start=t_start, clock_offset_local_minus_pc2=clock_off, dur=dur,
                initial_cfg=init_cid, upf=upf, ue=ue, obj_sha=P.obj_sha(), started=time.strftime("%Y-%m-%d %H:%M:%S"))
    json.dump(meta, open(os.path.join(d, "meta.json"), "w"), indent=1, default=str)
    # counter monitor: one long-lived shell in the UPF pod, a sample every SAMPLE_S
    mon_f = gzip.open(os.path.join(d, "monitor.txt.gz"), "wt")
    samples = []
    n_samp = int((dur + 3) / SAMPLE_S) + 20
    mon = subprocess.Popen(["kubectl", "exec", "-i", "-n", P.NS, upf, "-c", "upf", "--", "sh", "-c",
                            f"i=0; while [ $i -lt {n_samp} ]; do echo T $(date +%s.%N) $(/tmp/psctl {P.PIN} stats | tr -d '\\n'); "
                            f"sleep {SAMPLE_S}; i=$((i+1)); done"], stdout=subprocess.PIPE, text=True)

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
    th_r = threading.Thread(target=reader, daemon=True)
    th_r.start()
    dec_f = open(os.path.join(d, "decisions.jsonl"), "w")
    events, seg_drops = [], []

    def log(kind, **kw):
        kw.update(kind=kind, local=time.time(), tau=time.time() - clock_off - t_start)
        events.append(kw)
        dec_f.write(json.dumps(kw, default=str) + "\n")
        dec_f.flush()

    def apply(cid, key, why):
        """bring the scheduler to configuration cid with the settings for the current sessions; -> (action, info)"""
        with apply_lock:
            with lock:
                fc, act = dict(flowcls), sorted(sessions)
            kv_n, bk_n, _ = settings_for(cid, key, fc, act)
            if cid == state["cid"] and kv_n == state["kv"] and bk_n == state["bk"]:
                return "keep", {}
            if needs_reinstall(state["cid"], state["kv"], cid, kv_n):
                a0 = time.time()
                o = P.upf_sh(upf, reinstall_script(kv_n, bk_n, fc))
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
                action, info = "reinstall", dict(queued_lost=lost, enq_drops_segment=drops, seconds=a1 - a0, ok=o.strip().endswith("1"),
                                                 out="" if o.strip().endswith("1") else o[-300:])
            else:
                sc, ch = inplace_script(state["kv"], kv_n, state["bk"], bk_n)
                o = P.upf_sh(upf, sc) if sc else ""
                action, info = "inplace", dict(changed=ch, buckets=bk_n != state["bk"], out=o[-200:])
            state.update(cid=cid, kv=kv_n, bk=bk_n, key=key)
            info["why"] = why
            return action, info

    # period boundaries: the SMF sets up / releases QoS flows; the UPF's flow rules and the running configuration's
    # rate-dependent settings (guaranteed-rate buckets, weights, queues per flow) follow at once, for every policy
    obs_since = {"t": loc(plan[0]["t0"])}

    def boundaries():
        for p_ in plan[1:]:
            time.sleep(max(0.0, loc(p_["t0"]) - time.time()))
            with lock:
                obs_since["t"] = loc(p_["t0"])
                new = {int(f): c for f, c in p_["classes"].items()}
                changed = {f: c for f, c in new.items() if flowcls.get(f) != c}
                flowcls.update(changed)
                sessions.clear()
                sessions.update(new)
                k_ = skey(sessions)
            o = P.upf_sh(upf, "\n".join(f"/tmp/psctl {P.PIN} flow {f} {CLS.index(c)} {GFBR.get(c, 0)}" for f, c in changed.items()) + "\n") if changed else ""
            cid_b = state["cid"]
            if SESSION_RESET and S.parse_cid(cid_b)["tb"] != "none":   # the bucket answered the old sessions' traffic
                cid_b = S.cid(**dict(S.parse_cid(cid_b), tb="none"))
            if SESSION_PICK:                                           # nominal observation: every flow at its guaranteed
                nom = {f: (S.VOICE_WIRE if c == "voice" else GFBR.get(c, 0.0)) for f, c in new.items()}   # rate, best-effort
                rest = max(0.0, C - sum(nom.values()))                 # filling the rest of the link
                nb_ = sum(1 for c in new.values() if c == "be")
                for f, c in new.items():
                    if c == "be":
                        nom[f] = rest / max(1, nb_)
                est_n = estimate(nom, new, nom, sessions=True)
                raw_n, exe_n, status_n, _ = pol.pick(est_n)
                cid_b = exe_n
                log("nominal", period=p_["period"], est={k2: v for k2, v in est_n.items() if k2 != "active"}, raw=raw_n, cfg=exe_n, shield=status_n)
            action, info = apply(cid_b, k_, "session change")
            fresh["v"] = True
            log("session", period=p_["period"], changed=changed, n_sessions=len(new), key=k_, action=action, info=info, out=o[-200:])
    fresh = {"v": False}                                               # first decision after a session change
    th_b = threading.Thread(target=boundaries, daemon=True)
    th_b.start()
    pending = [None, 0]
    k = 1
    while True:
        tau = PRE + k * DECIDE_S
        if tau > dur - 1:
            break
        time.sleep(max(0.0, loc(tau) - time.time()))
        k += 1
        now = time.time()
        with lock:
            ss = dict(sessions)
            since = obs_since["t"]
            if OBS_MODE == "session":                              # everything since the last session change
                smp = [x for x in samples if x[0] > since - 0.25]
            else:
                smp = [x for x in samples if x[0] > now - HEAVY_S - 0.25]
        if OBS_MODE == "session":
            rates, T = window_rates(smp, since - 0.25, now)
            rates_l = rates
        else:
            rates, T = window_rates(smp, now - OBS_S - 0.25, now)
            rates_l, _ = window_rates(smp, now - HEAVY_S - 0.25, now)
        if T < DECIDE_S / 2:
            log("skip", reason="window too short", seconds=T)
            continue
        est = estimate(rates, ss, rates_l, sessions=True)
        raw, exe, status, key = pol.pick(est)
        action, info = "keep", {}
        first = fresh["v"] and SESSION_RESET
        fresh["v"] = False
        if exe != state["cid"]:
            pending = [exe, pending[1] + 1] if pending[0] == exe else [exe, 1]
            if pending[1] >= CONFIRM or first:
                action, info = apply(exe, key, "policy")
                pending = [None, 0]
            else:
                action = "pending"
        else:
            pending = [None, 0]
        log("decide", est={k_: v for k_, v in est.items() if k_ != "active"}, raw=raw, cfg=exe,
            shield=status, action=action, info=info, running=state["cid"], load=os.getloadavg()[0])
    # wait for the end of traffic and the meter
    time.sleep(max(0.0, loc(dur + P.TAIL_S + 3) - time.time()))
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
        o = subprocess.run(["kubectl", "exec", "-n", P.NS, ue, "-c", "ue", "--", "sh", "-c", f"base64 /tmp/psm_{f['fid']}.bin"],
                           capture_output=True, text=True).stdout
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
                hidden_socket_drops=(snmp1 - snmp0 - sched_drops) if (sched_drops is not None and min(snmp0, snmp1) >= 0) else None, upf_sndbuf_errors=snmp1 - snmp0 if min(snmp0, snmp1) >= 0 else None,
                ue_rcvbuf_errors=rcv1 - rcv0 if min(rcv0, rcv1) >= 0 else None, meter_done=meter_done,
                detach=detach[-300:], n_samples=len(samples), ended=time.strftime("%Y-%m-%d %H:%M:%S"),
                n_reinstall=sum(1 for e in events if e.get("action") == "reinstall"),
                n_inplace=sum(1 for e in events if e.get("action") == "inplace"),
                n_policy_switches=sum(1 for e in events if e.get("kind") == "decide" and e.get("action") in ("reinstall", "inplace")))
    json.dump(meta, open(os.path.join(d, "meta.json"), "w"), indent=1, default=str)
    np.savez_compressed(os.path.join(d, "schedule.npz"), **{str(f): np.array(v, dtype=float) for f, v in sched.items()})
    print(f"{run_id}: done, {meta['n_reinstall']} re-installs, {meta['n_inplace']} in-place changes", flush=True)
    return d


# ------------------------------------------------------------------------------------------------ analysis
def analyse(d, win_s=DECIDE_S, settle_s=60.0):
    """per period and per window: voice / gaming miss % (lost or later than the delay budget), best-effort delivered rate
    and its median share of the link while backlogged (from the counters), the v3 gate, the score; and the switching cost.
    Delay baseline: the one-way delay contains the constant offset between the two machines' clocks; it is removed with
    the minimum one-way delay over all flows in each minute (the minute minimum is a packet that met empty queues), and the
    spread of that baseline over the run is reported (clock drift check)."""
    meta = json.load(open(os.path.join(d, "meta.json")))
    recs = P.load_meter(d)
    sz = np.load(os.path.join(d, "schedule.npz"))
    plan = meta["periods"]
    dur = meta["dur"]
    fids = sorted(int(f) for f in sz.files)
    # one-way delays
    allp = {}
    for f in fids:
        st = sz[str(f)]
        a = P.parse_meter(recs[f], len(st)) if f in recs else None
        if a is None or not len(a) or not len(st):
            allp[f] = (st, None)
            continue
        _, first = np.unique(a["seq"], return_index=True)
        u = a[first]
        u = u[u["seq"] < len(st)]
        allp[f] = (st, u)
    # clock baseline: minimum one-way delay over all flows per 10 s bin (some voice packet meets empty queues in every bin:
    # the voice and gaming minima agree within 0.3 ms per minute in the first live run), median of 3 bins against
    # outliers, linear interpolation. The first version (per-minute minimum, 5-minute median) lagged the clocks' NTP
    # slew of up to 5 ms per minute by up to ~10 ms; the drift itself is reported.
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
    ms = np.array(sorted(binmin))
    base = np.array([binmin[m] for m in ms])
    sm = np.array([np.median(base[max(0, i - 1):i + 2]) for i in range(len(base))])
    basef = lambda t: np.interp(t / BIN, ms + 0.5, sm)
    # per packet: class at send time, lost / late
    rows = []
    period_of = lambda t: int(min(len(plan) - 1, max(0, (t - PRE) // meta["epoch_s"])))
    nwin = int(np.ceil((dur - PRE) / win_s))                       # windows aligned with the period starts (t = PRE + i win_s)
    W = {c: np.zeros((nwin, 4)) for c in CLS + ("gaming_heavy",)}                       # sent, missed, delivered wire bytes, offered wire bytes
    snd_late = np.zeros((nwin, 2))
    for f, (st, u) in allp.items():
        tsend = st[:, 0]
        pay = st[:, 1]
        per = np.array([period_of(t) for t in tsend]) if len(tsend) else np.array([], int)
        cl = np.array([plan[p]["classes"].get(str(f), "be") for p in per]) if len(per) else np.array([])
        # the heavy gaming flow (slot 0 = fid 1 in a period with one flow at 2x / 4x its guarantee) is scored apart, as in
        # the simulator evaluation (its own policing loss is intended, not a miss of the well-behaved gaming flows)
        if f == 1 and len(per):
            hv = np.array([bool(plan[p]["mix"][3]) for p in per])
            cl = np.where(hv & (cl == "gaming"), "gaming_heavy", cl)
        recv = np.zeros(len(st), bool)
        late = np.zeros(len(st), bool)
        if u is not None:
            owd = (u["rx"] - u["ns"]) / 1e6
            qd = owd - basef(u["ns"] / 1e9)
            ok = qd <= P.LOSS_TIMEOUT_MS
            recv[u["seq"][ok]] = True
            pdb = np.array([P.PDB_MS.get(c, 50) for c in cl[u["seq"][ok]]])
            late[u["seq"][ok]] = qd[ok] > pdb
            lag = u["ns"] / 1e9 - tsend[u["seq"]]
            wi = np.clip(((tsend[u["seq"]] - PRE) // win_s).astype(int), 0, nwin - 1)
            np.add.at(snd_late[:, 0], wi, 1)
            np.add.at(snd_late[:, 1], wi, (lag > 0.002).astype(float))
        wi = np.clip(((tsend - PRE) // win_s).astype(int), 0, nwin - 1)
        miss = (~recv) | late
        for c in CLS + ("gaming_heavy",):
            m = cl == c
            np.add.at(W[c][:, 0], wi[m], 1)
            np.add.at(W[c][:, 1], wi[m], miss[m].astype(float))
            wb = np.array([P.wire(int(p)) for p in pay[m]]) if m.any() else np.zeros(0)
            np.add.at(W[c][:, 2], wi[m], recv[m] * wb)
            np.add.at(W[c][:, 3], wi[m], wb)
    # best-effort share of the link from the counters (same rule as link_fill_tb), per 0.5 s while best-effort is waiting
    mon = []
    with gzip.open(os.path.join(d, "monitor.txt.gz"), "rt") as fh:
        for ln in fh:
            if ln.startswith("T "):
                try:
                    _, ts, js = ln.split(" ", 2)
                    mon.append((float(ts), json.loads(js)))
                except Exception:
                    pass
    t0l = meta["t_start"] + meta["clock_offset_local_minus_pc2"]
    sh = []
    for (ta, a), (tb_, b) in zip(mon, mon[1:]):
        dt = tb_ - ta
        if dt <= 0.2 or b["class"][2]["deq_b"] < a["class"][2]["deq_b"]:   # a re-install reset the counters
            continue
        if sum(a["qlen_p"][16:24]) > 0 and sum(b["qlen_p"][16:24]) > 0:
            sh.append(((ta + tb_) / 2 - t0l, (b["class"][2]["deq_b"] - a["class"][2]["deq_b"]) * 8 / dt / C))
    sh = np.array(sh) if sh else np.zeros((0, 2))
    dec = [json.loads(x) for x in open(os.path.join(d, "decisions.jsonl"))]

    def summarize(lo, hi):
        hi = max(hi, lo + win_s)
        i0, i1 = int(round((lo - PRE) / win_s)), int(round((hi - PRE) / win_s))
        r = {}
        for c in ("voice", "gaming", "gaming_heavy"):
            s, m = W[c][i0:i1, 0].sum(), W[c][i0:i1, 1].sum()
            r[c] = 100.0 * m / s if s else float("nan")
        r["be_mbps"] = W["be"][i0:i1, 2].sum() * 8 / (hi - lo) / 1e6 * P.BE_PAY / P.wire(P.BE_PAY)   # application data (every best-effort packet carries BE_PAY)
        x = sh[(sh[:, 0] >= lo) & (sh[:, 0] < hi), 1] if len(sh) else []
        r["be_share_median"] = float(np.median(x)) if len(x) else float("nan")
        v = r["voice"]
        r["fail"] = bool((not np.isnan(v) and v > 1.0) or (len(x) and r["be_share_median"] < 0.05))
        sl = snd_late[i0:i1]
        r["sender_late_frac"] = float(sl[:, 1].sum() / max(1, sl[:, 0].sum()))
        vv = 0 if np.isnan(r["voice"]) else r["voice"]
        off = W["be"][i0:i1, 3].sum()
        r["be_frac"] = float(W["be"][i0:i1, 2].sum() / off) if off else 0.0
        r["score"] = -(vv + r["gaming"]) - 20 * r["fail"] + 0.4 * r["be_frac"]    # the training score (phase2c_train)
        return r

    per = []
    for p_ in plan:
        r = dict(period=p_["period"], mix=p_["mix"], whole=summarize(p_["t0"], p_["t1"]), settled=summarize(p_["t0"] + settle_s, p_["t1"]))
        dd = [e for e in dec if e["kind"] == "decide" and p_["t0"] <= e["tau"] < p_["t1"]]
        r["configs_run"] = sorted({e["running"] for e in dd})
        r["config_at_end"] = dd[-1]["running"] if dd else None
        r["switches"] = sum(1 for e in dd if e["action"] == "reinstall")
        r["inplace"] = sum(1 for e in dd if e["action"] == "inplace")
        r["shielded"] = sum(1 for e in dd if e.get("shield") == "shielded")
        r["queued_lost_at_switch"] = sum((e["info"] or {}).get("queued_lost") or 0 for e in dd if e["action"] == "reinstall")
        per.append(r)
    windows = []
    for i in range(nwin):
        lo, hi = PRE + i * win_s, PRE + (i + 1) * win_s
        r = summarize(lo, hi)
        r["t"] = lo
        windows.append(r)
    res = dict(run=meta["run"], policy=meta["policy"], rep=meta["rep"], periods=per, windows=windows,
               total=summarize(PRE, dur), baseline_ms=dict(min=float(sm.min()), max=float(sm.max()), spread=float(sm.max() - sm.min())),
               n_reinstall=meta.get("n_reinstall"), n_inplace=meta.get("n_inplace"), n_policy_switches=meta.get("n_policy_switches"),
               hidden_socket_drops=meta.get("hidden_socket_drops"), meter_done=meta.get("meter_done"),
               upf_sndbuf_errors=meta.get("upf_sndbuf_errors"), ue_rcvbuf_errors=meta.get("ue_rcvbuf_errors"),
               sent=meta.get("sent"))
    json.dump(res, open(os.path.join(d, "analysis.json"), "w"), indent=1, default=float)
    return res


def report(names=None, rep=1):
    """the live runs of one traffic repetition side by side (latest run per policy, smoke runs excluded)
    -> OUT/live_report.json (rep 1) or live_report_r<rep>.json, + figure"""
    import glob
    runs = {}
    for d in sorted(glob.glob(os.path.join(OUT, "runs", "live_*"))):
        if "smoke" in d or not os.path.exists(os.path.join(d, "meta.json")):
            continue
        m = json.load(open(os.path.join(d, "meta.json")))
        if "ended" not in m or m.get("rep", 1) != rep:
            continue
        if not os.path.exists(os.path.join(d, "analysis.json")):
            analyse(d)
        runs[m["policy"]] = d                                       # latest wins
    res = {}
    for pol, d in runs.items():
        a = json.load(open(os.path.join(d, "analysis.json")))
        res[pol] = a
    out = dict(policies=list(res), per_period=[], totals={}, validity={})
    for pol, a in res.items():
        out["totals"][pol] = a["total"]
        out["validity"][pol] = dict(hidden_socket_drops=a["hidden_socket_drops"], meter_done=a["meter_done"],
                                    baseline_spread_ms=a["baseline_ms"]["spread"], sender_late_frac=a["total"]["sender_late_frac"],
                                    ue_rcvbuf_errors=a["ue_rcvbuf_errors"], switches=a["n_policy_switches"], reinstalls=a["n_reinstall"])
    if res:
        n = len(next(iter(res.values()))["periods"])
        for i in range(n):
            row = dict(period=i)
            for pol, a in res.items():
                p = a["periods"][i]
                row["mix"] = p["mix"]
                row[pol] = dict(whole=p["whole"], settled=p["settled"], configs=p["configs_run"], switches=p["switches"],
                                lost_at_switch=p["queued_lost_at_switch"])
            out["per_period"].append(row)
    json.dump(out, open(os.path.join(OUT, "live_report.json" if rep == 1 else f"live_report_r{rep}.json"), "w"), indent=1, default=float)
    try:
        import matplotlib
        matplotlib.use("Agg")
        import matplotlib.pyplot as plt
        fig, ax = plt.subplots(3, 1, figsize=(11, 8), sharex=True)
        for pol, a in res.items():
            w = a["windows"]
            t = np.array([x["t"] for x in w]) / 60.0
            lab = ("adaptive agent + shield (seed 0)" if pol.startswith("agent") else
                   "baseline: strict priority, 1 queue per class, drop when full" if pol == "fixed:1pc|-|SP|FIFO|tail|none" else
                   "best single safe configuration: WFQ (delay-budget weights), 1 queue per flow, drop late"
                   if pol == "fixed:1pf|OHOL|WFQ-pdb|FIFO|late|none" else pol)
            ax[0].plot(t, [x["voice"] for x in w], lw=0.8, label=lab)
            ax[1].plot(t, [x["gaming"] for x in w], lw=0.8, label=lab)
            ax[2].plot(t, [x["be_mbps"] for x in w], lw=0.8, label=lab)
        for p_ in next(iter(res.values()))["periods"]:
            for x in ax:
                x.axvline(PRE / 60 + p_["period"] * EPOCH_S / 60, color="grey", lw=0.4)
        ax[0].set_ylabel("voice miss %")
        ax[1].set_ylabel("gaming miss %")
        ax[2].set_ylabel("best-effort Mbit/s")
        ax[2].set_xlabel("minutes into the run (grey lines: the mix changes)")
        ax[0].legend(fontsize=7)
        fig.tight_layout()
        fig.savefig(os.path.join(OUT, "live_timeline.png" if rep == 1 else f"live_timeline_r{rep}.png"), dpi=130)
    except Exception as e:
        print("figure:", e)
    return out


def smoke():
    """3 periods of 60 s with the agent (switching mechanics, counters, analysis) before the real runs"""
    eps = [(4, 8, 0.80, None), (12, 6, 0.60, None), (4, 8, 0.95, None)]
    pol = os.environ.get("SMOKE_POLICY", "agent:" + os.path.join(P.ROOT, "results", "pktsched", "phase2c", "ppo_s0_shield.zip"))
    d = run(pol, rep=99, eps=eps, epoch_s=60.0, tag="smoke")
    r = analyse(d)
    print(json.dumps(dict(total=r["total"], baseline=r["baseline_ms"], periods=[dict(mix=p["mix"], whole=p["whole"], cfg=p["configs_run"],
                                                                                switches=p["switches"]) for p in r["periods"]]), indent=1, default=float))


if __name__ == "__main__":
    os.makedirs(OUT, exist_ok=True)
    cmd = sys.argv[1] if len(sys.argv) > 1 else "smoke"
    if cmd == "smoke":
        smoke()
    elif cmd == "run":
        run(sys.argv[2], int(sys.argv[3]) if len(sys.argv) > 3 else 1)
    elif cmd == "report":
        print(json.dumps(report(rep=int(sys.argv[2]) if len(sys.argv) > 2 else 1)["totals"], indent=1, default=float))
    elif cmd == "analyse":
        print(json.dumps(analyse(sys.argv[2])["total"], indent=1, default=float))
