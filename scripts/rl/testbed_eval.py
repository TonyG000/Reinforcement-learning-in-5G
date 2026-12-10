#!/usr/bin/env python3
"""
testbed_eval.py — REAL-testbed A/B of the RL-PCF vs baselines.

Runs entirely against the LIVE cluster (PCF stays up in RL_MODE=live the whole
time; the rl-policy-server's runtime /mode switch emulates every policy, so the
PCF + its SM-policy associations never churn). For each scenario (3/5/30 UEs,
even-thirds voice/gaming/non-GBR) and each policy:

    static     server returns reduction=1.0   (no PCF throttle)
    heuristic  server echoes the PCF ladder    (Fatemeh's heuristic)
    rl_concave trained PPO, concave reward
    rl_convex  trained PPO, convex  reward

we (1) switch the server mode, (2) set the n3 tc capacity for the scenario,
(3) drive a sustained even-thirds iperf load + per-class UDP-echo RTT probes,
(4) parse per-flow throughput/loss/delay, and (5) score with sla.py under BOTH
reward shapes. Output: per-scenario comparison tables + a results JSON.

Usage:
  python3 testbed_eval.py --scenarios 3 5 30 --dur 45 --out ../../sla_compare_testbed
  python3 testbed_eval.py --scenarios 3 --policies static heuristic rl_concave   # quick
"""
from __future__ import annotations
import argparse, json, os, re, subprocess, sys, time
from statistics import mean, stdev

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import sla  # noqa: E402
import sweeps  # noqa: E402   (plan sweeps A..E2: points described by rho / GBR share)

# two-sided 95% t critical values (n-1 dof) for the small rep counts we use
_T95 = {2: 12.706, 3: 4.303, 4: 3.182, 5: 2.776, 6: 2.571, 7: 2.447, 8: 2.365, 9: 2.306, 10: 2.262,
        11: 2.228, 12: 2.201, 13: 2.179, 14: 2.160, 15: 2.145, 16: 2.131, 17: 2.120, 18: 2.110,
        19: 2.101, 20: 2.093}


def ci95(vals):
    """mean / std / 95% CI half-width / n over the non-NaN values (plan §1.2: >=5 reps, 95% CI)."""
    v = [float(x) for x in vals if x == x]
    n = len(v)
    if n == 0:
        return dict(mean=float("nan"), std=float("nan"), ci95=float("nan"), n=0)
    if n == 1:
        return dict(mean=v[0], std=0.0, ci95=float("nan"), n=1)
    sd = stdev(v)
    return dict(mean=mean(v), std=sd, ci95=_T95.get(n, 1.96) * sd / n ** 0.5, n=n)


def image_tags():
    """deployment -> container image, for the run manifest."""
    rc, o, e = sh(f"kubectl get deploy -n {NS} -o json 2>/dev/null")
    try:
        items = json.loads(o)["items"]
        return {it["metadata"]["name"]: it["spec"]["template"]["spec"]["containers"][0]["image"] for it in items}
    except Exception:
        return {}


def git_rev():
    rc, o, e = sh(f"git -C {os.path.dirname(os.path.abspath(__file__))} rev-parse --short HEAD 2>/dev/null")
    return o.strip() or "unknown"


# One definition per policy (plan rev-2 §2) so a figure never mixes two "heuristics".
POLICY_DEF = {
    "static":    "PCF never acts: best-effort reduction 1.0 (provisioned MBR)",
    "heuristic": "PCF ladder as evaluated in the 25 Jun study (policy server 'heuristic' mode echoes the PCF's "
                 "ladder_range): reduction 0.90 if congLevel>40 & confidence>40; 0.80 if both>60; 0.70 if both>80; "
                 "else 1.0; memoryless per NWDAF notification (~5 s)",
    "rl":        "RL scalar agent (per-flow UPF observation), see manifest.model",
}
SCORE_KEYS = ("sla_maxmin", "gaming_sat", "voice_sat", "log_utility", "score_concave", "score_convex",
              "sla_rate", "sla_maxmin_old", "gaming_sat_old", "voice_sat_old")

NS = "open5gs"
SRV_IP = "192.168.100.2"
ECHO = {"voice": 16414, "gaming": 27031, "nongbr": 6030}   # PC2 UDP-echo ports
BASE = {"voice": 16385, "gaming": 27000, "nongbr": 6000}    # iperf SDF base ports (16384 server flaky)
# RTT-probe SOURCE ports: MUST be inside each class's SDF range so the echo reply
# (dest = source port) returns on the dedicated bearer, not the default bearer.
PSRC = {"voice": 16500, "gaming": 27500, "nongbr": 6500}

# Configured DL QoS per class (Mbps), from the subscriber DB. GBR/MBR are the
# provisioned guarantees/ceilings; the PCF throttles the non-GBR MBR by the
# reduction factor (effective nongbr MBR = mbr_dl_mbps * applied_reduction).
QOS_CONFIG = {
    "voice":  dict(qfi=1, gbr_dl_mbps=0.064, mbr_dl_mbps=0.128),
    "gaming": dict(qfi=3, gbr_dl_mbps=10.0,  mbr_dl_mbps=20.0),
    "nongbr": dict(qfi=9, gbr_dl_mbps=0.0,   mbr_dl_mbps=6.0),
}


def _tc_rate_bps(rate_str):
    """'14mbit' -> 14e6 bits/s."""
    s = rate_str.strip().lower()
    mult = 1e6 if "mbit" in s else (1e3 if "kbit" in s else 1.0)
    num = float(re.sub(r"[^0-9.]", "", s) or 0)
    return num * mult

# scenario(key=total UE) -> split (n_voice, n_gaming, n_nongbr), per-UE offered
# bw, and the shared n3 tc rate. Design:
#  * gaming offers 12 Mbps (above its 10 Mbps GBR) so it can DELIVER >= GBR even
#    with some contention loss -> the GBR throughput guarantee is ACHIEVABLE under
#    the throttle (gaming loss target relaxed to 10% for the emulated radio).
#  * non-GBR offers 20 Mbps >> its 6 Mbps MBR -> a heavy interferer the throttle
#    can shrink (6M -> ~2.4M) to free real capacity.
#  * tc is set so the link is CONGESTED under static (non-GBR floods, gaming loses)
#    but RL's throttled load FITS -> gaming recovered to its SLA. Spans the
#    envelope: low contention (3 UE) -> targeted congestion where RL recovers GBR
#    (4,5 UE), heavier 2-gaming / flood (6,8,9 UE), to extreme oversubscription
#    (30 UE) where even max throttle cannot recover GBR.
# PREVIOUS 7-scenario envelope (KEPT for reference / revert). Mostly multi-gaming,
# tight links: RL beat baselines 7/7 but only reached full GBR in S1 (others were
# multi-flow borrowing-capped or GBR-infeasible). Select with EVAL_SCENARIOS=v1.
SCENARIOS_V1 = {
    1: dict(split=(1, 1, 1),    bw=("120K", "12M", "20M"), tc="14mbit"),   # low contention
    2: dict(split=(2, 2, 1),    bw=("120K", "12M", "20M"), tc="26mbit"),   # GBR-heavy, moderate
    3: dict(split=(1, 2, 2),    bw=("120K", "12M", "20M"), tc="18mbit"),   # GBR-vs-best-effort
    4: dict(split=(1, 2, 3),    bw=("120K", "12M", "20M"), tc="20mbit"),   # non-GBR flood
    5: dict(split=(1, 3, 3),    bw=("120K", "12M", "20M"), tc="22mbit"),   # heavy GBR + non-GBR
    6: dict(split=(1, 1, 4),    bw=("120K", "12M", "20M"), tc="13mbit"),   # heavy non-GBR flood, tight link
    7: dict(split=(10, 10, 10), bw=("120K", "2M",  "3M"),  tc="20mbit"),   # extreme oversubscription
}
# CURRENT envelope (v2): the first four are SINGLE-gaming with the link sized so the
# GBR (10 Mbps) is comfortably achievable once best-effort is throttled -> RL MEETS
# the GBR while best-effort floods crush it under static. The last three are stress
# tests (multi-gaming + extreme) where RL beats baselines but the GBR is hard/
# infeasible. Gaming offers 14 Mbps (> its 10 GBR) so it can DELIVER >= GBR after loss.
SCENARIOS_V2 = {
    1: dict(split=(1, 1, 1),    bw=("120K", "14M", "20M"), tc="14mbit"),   # S1 1G/1BE  -> clean GBR win
    2: dict(split=(1, 1, 2),    bw=("120K", "14M", "20M"), tc="14mbit"),   # S2 1G/2BE  -> clean GBR win
    3: dict(split=(1, 1, 3),    bw=("120K", "14M", "20M"), tc="15mbit"),   # S3 1G/3BE  -> clean GBR win
    4: dict(split=(1, 1, 5),    bw=("120K", "14M", "20M"), tc="16mbit"),   # S4 1G/5BE  -> heavy flood, GBR target
    5: dict(split=(1, 2, 2),    bw=("120K", "12M", "20M"), tc="24mbit"),   # S5 2G/2BE  -> multi-gaming (stress)
    6: dict(split=(1, 2, 4),    bw=("120K", "12M", "20M"), tc="26mbit"),   # S6 2G/4BE  -> multi-gaming flood (stress)
    7: dict(split=(10, 10, 10), bw=("120K", "2M",  "3M"),  tc="20mbit"),   # S7 30 UE   -> extreme (stress)
}
SCENARIOS = SCENARIOS_V2 if os.environ.get("EVAL_SCENARIOS") == "v2" else SCENARIOS_V1
POLICIES = ["static", "heuristic", "rl"]
MODE_MAP = {
    "static":    ("static", None),
    "heuristic": ("heuristic", None),
    "rl":        ("rl", "minmin_upf"),    # the RL agent: UPF per-flow observation
}


def _policy_mode(pol):
    """Policy name -> (server mode, model, const rate). Besides MODE_MAP names, `constX`
    (e.g. const0.7) holds the best-effort reduction FIXED at X for the whole run: the
    controllability measurement of NEXT_PHASE_TODO B7a (policy server mode=const)."""
    if pol in MODE_MAP:
        mode, model = MODE_MAP[pol]
        return mode, model, None
    m = re.fullmatch(r"const(0(?:\.\d+)?|1(?:\.0+)?)", pol)
    if m:
        return "const", None, float(m.group(1))
    raise ValueError(f"unknown policy {pol!r}: use {sorted(MODE_MAP)} or constX with X in [0,1], e.g. const0.7")


def _policy_def(pol):
    if pol in POLICY_DEF:
        return POLICY_DEF[pol]
    mode, _, rate = _policy_mode(pol)
    return (f"fixed best-effort reduction {rate:g} for the whole run (policy server mode=const): "
            f"effective BE MBR = {rate:g} x provisioned BE MBR; controllability measurement (B7a)")


def sh(cmd, timeout=180):
    r = subprocess.run(cmd, shell=True, capture_output=True, text=True, timeout=timeout)
    return r.returncode, r.stdout, r.stderr


def pod(label=None, name_sub=None):
    """Find a pod by label or by name substring. Both paths filter to Running
    ONLY: this namespace accumulates weeks/months of dead pods (Evicted,
    ContainerStatusUnknown, Init:Error, ...) from past crashes and restarts,
    and a plain `kubectl get pods | awk` with no phase filter reliably grabs
    one of those instead of the live pod (confirmed 2026-09-15: this silently
    pointed set_tc/tc_stats/set_server_mode at dead pods for an entire sweep
    run, producing util=0.00 and other physically-inconsistent measurements
    with no error — kubectl exec against a dead pod fails, but sh() swallows
    the failure and callers defaulted to zero-valued results)."""
    if label:
        _, o, _ = sh(f"kubectl get pods -n {NS} -l {label} "
                     f"--field-selector=status.phase=Running -o jsonpath='{{.items[0].metadata.name}}'")
    else:
        _, o, _ = sh(f"kubectl get pods -n {NS} --field-selector=status.phase=Running --no-headers "
                     f"| awk '/{name_sub}/{{print $1; exit}}'")
    return o.strip()


def set_server_mode(rls, mode, model=None, rate=None):
    body = {"mode": mode}
    if model:
        body["model"] = model
    if rate is not None:
        body["rate"] = float(rate)
    py = (f'import urllib.request,json;'
          f'd=json.dumps({json.dumps(body)}).encode();'
          f'print(urllib.request.urlopen(urllib.request.Request('
          f'"http://localhost:8090/mode",data=d,headers={{"Content-Type":"application/json"}}),timeout=10).read().decode())')
    rc, o, e = sh(f"kubectl exec -n {NS} {rls} -- python3 -c '{py}'")
    return o.strip()


def _ip_hex(ip):
    return "0x" + "".join(f"{int(o):02x}" for o in ip.strip().split("."))


def ue_ips(ue, idxs):
    """Inner UE IPs (10.42.x.x) for the given uesimtun indices, in order. Passed via
    STDIN so the awk single-quotes don't collide with the kubectl/sh quoting."""
    if not idxs:
        return []
    script = "\n".join(f"ip -o -4 addr show uesimtun{i} 2>/dev/null | awk '{{print $4}}' | cut -d/ -f1"
                       for i in idxs)
    try:
        p = subprocess.run(["kubectl", "exec", "-i", "-n", NS, ue, "-c", "ue", "--", "bash", "-s"],
                           input=script, capture_output=True, text=True, timeout=30)
        return [ln.strip() for ln in p.stdout.splitlines() if ln.strip()]
    except Exception:
        return []


RR_BASE_QUANTUM = 1514        # DRR bytes per turn for the lowest-weight class (>= one full packet)
RR_CLASSES = (("voice", "2:1", "21"), ("gaming", "2:2", "22"), ("be", "2:3", "23"))


def _rr3_tc_script(rate, voice_ips, gaming_ips, be_ips, weights, limits, within="rr"):
    """Shell script building the THREE-QUEUE ROUND-ROBIN hierarchy on n3:

        htb 1: root (shapes the whole link to `rate`)
          class 1:1 rate=ceil=rate
            drr 2:            round robin ACROSS classes, quantum ~ class weight
              class 2:1 voice  -> drr 21:  round robin across voice flows
              class 2:2 gaming -> drr 22:  round robin across gaming flows
              class 2:3 be     -> drr 23:  round robin across best-effort flows
                class 2X:k per flow (one per UE IP) -> pfifo limit = class limit / flows

    Classification is by inner destination IP (the UE) at GTP-U offset 60, the
    same rule strict2 uses. DRR DROPS packets no filter matches, so every DRR
    level ends with a catch-all: unknown traffic goes to best-effort, into its
    own `other` sub-queue (23:ff) so it cannot hide inside a measured flow.

    within="fifo" (queue design "rr3fifo") keeps the three queues and the round
    robin ACROSS them but gives each class ONE shared pfifo (limit = the whole
    class limit) instead of per-flow sub-queues, so comparing rr3 with rr3fifo
    isolates exactly what per-flow round robin inside a class adds."""
    ips = {"voice": list(voice_ips or []), "gaming": list(gaming_ips or []), "be": list(be_ips or [])}
    wmin = min(weights.values())
    quantum = {c: max(600, int(round(RR_BASE_QUANTUM * weights[c] / wmin))) for c in ips}
    L = ["set -u", "FAIL=0",
         'run() { "$@" 2>/tmp/rr3err || { echo "TCFAIL: $* :: $(cat /tmp/rr3err)"; FAIL=1; }; }',
         "tc qdisc del dev n3 root 2>/dev/null",
         "run tc qdisc add dev n3 root handle 1: htb default 1",
         f"run tc class add dev n3 parent 1: classid 1:1 htb rate {rate} ceil {rate} burst 15k quantum 60000",
         "run tc qdisc add dev n3 parent 1:1 handle 2: drr"]
    for cls, classid, h in RR_CLASSES:
        L.append(f"run tc class add dev n3 parent 2: classid {classid} drr quantum {quantum[cls]}")
        if within == "fifo":
            L.append(f"run tc qdisc add dev n3 parent {classid} handle {h}: pfifo limit {limits[cls]}")
            continue
        L.append(f"run tc qdisc add dev n3 parent {classid} handle {h}: drr")
        n = max(1, len(ips[cls]))
        per_flow = max(1, -(-limits[cls] // n))           # ceil(limit / flows)
        for k, ip in enumerate(ips[cls] or [None], start=1):
            L.append(f"run tc class add dev n3 parent {h}: classid {h}:{k:x} drr quantum {RR_BASE_QUANTUM}")
            L.append(f"run tc qdisc add dev n3 parent {h}:{k:x} pfifo limit {per_flow}")
            if ip:
                L.append(f"run tc filter add dev n3 parent {h}: protocol ip prio 1 u32 "
                         f"match u32 {_ip_hex(ip)} 0xffffffff at 60 flowid {h}:{k:x}")
        if cls == "be":                                     # stray traffic: own sub-queue
            L.append(f"run tc class add dev n3 parent {h}: classid {h}:ff drr quantum {RR_BASE_QUANTUM}")
            L.append(f"run tc qdisc add dev n3 parent {h}:ff pfifo limit 64")
            L.append(f"run tc filter add dev n3 parent {h}: protocol all prio 99 u32 match u32 0 0 flowid {h}:ff")
        else:
            L.append(f"run tc filter add dev n3 parent {h}: protocol all prio 99 u32 match u32 0 0 flowid {h}:1")
    for cls, classid, h in RR_CLASSES[:2]:                  # voice / gaming by UE IP ...
        for ip in ips[cls]:
            L.append(f"run tc filter add dev n3 parent 2: protocol ip prio 1 u32 "
                     f"match u32 {_ip_hex(ip)} 0xffffffff at 60 flowid {classid}")
    L.append("run tc filter add dev n3 parent 2: protocol all prio 99 u32 match u32 0 0 flowid 2:3")  # ... rest -> be
    expected = 3 if within == "fifo" else (3 + max(1, len(ips["voice"])) + max(1, len(ips["gaming"]))
                                            + max(1, len(ips["be"])) + 1)
    L.append('echo "RR3_SUMMARY drr_classes=$(tc class show dev n3 | grep -c \'^class drr\') '
             f'expected={expected} fail=$FAIL"')
    return "\n".join(L) + "\n", expected, quantum


def set_rr_weights(upf, weights):
    """Re-weight the rr3 classes ON THE LIVE QUEUE, the Phase-2 action: `tc class
    change ... drr quantum` edits each class's bytes-per-turn in place, so nothing
    queued is dropped and no flow is re-classified (unlike rebuilding with set_tc).
    weights: {"voice": w, "gaming": w, "be": w}, all > 0. Reads the quanta back and
    RAISES if the kernel did not take them. Returns the applied quanta."""
    w = {c: float(weights[c]) for c in ("voice", "gaming", "be")}
    if min(w.values()) <= 0:
        raise ValueError(f"round-robin weights must all be > 0, got {w}")
    wmin = min(w.values())
    quantum = {c: max(600, int(round(RR_BASE_QUANTUM * w[c] / wmin))) for c in w}
    cmds = [f"tc class change dev n3 parent 2: classid {classid} drr quantum {quantum[cls]}"
            for cls, classid, _ in RR_CLASSES]
    cmds.append("tc class show dev n3")
    rc, o, e = sh(f"kubectl exec -n {NS} {upf} -c upf -- sh -c \"{'; '.join(cmds)}\"")
    got = {m.group(1): int(m.group(2)) for m in re.finditer(r"class drr 2:([123])\s.*?quantum (\d+)b", o)}
    want = {"1": quantum["voice"], "2": quantum["gaming"], "3": quantum["be"]}
    if got != want:
        raise RuntimeError(f"live re-weight not applied on {upf}: wanted quanta {want}, kernel shows {got}. {e.strip()}")
    return quantum


# ── generalised hierarchical scheduler (scheduler.SchedConfig on hardware) ─────
HIER_MAP = {}          # upf pod -> {cls: (outer classid, inner handle)} of the tree set_tc(queue="hier") last built


def _adm_lines(adm, be_ips, excess_cid=None):
    """Admission policers at the htb ROOT (parent 1:), in front of every queue/scheduler design, per best-effort UE
    (u32 on the inner IP at GTP-U offset 60). Rates in app Mbps, converted to the 590-byte n3 frame.
      mode "police" (two-colour, ADM-2P): conform -> on to the queues, exceed -> DROP (red)
      mode "trtcm"  (three-colour, spec A4): CIR policer conform -> green; exceed -> `continue` to a PIR policer that
                    only sees the CIR excess: conform -> EXCESS, exceed -> DROP (red). Excess packets get skb mark 2 when
                    adm["excess"] == "queue" and a u32 `match mark` filter (prio 50, before best-effort's catch-all at
                    prio 99) sends them to the excess queue `excess_cid`; with "shared" they stay unmarked and join the
                    green queue (spec A7 arm T3)."""
    w = 598.0 / 512.0                               # tc counts the 598-byte n3 frame of a 512-byte payload (measured 2026-09-29)
    cir = max(0.008, adm["cir_mbps"]) * w
    cbs = max(1600, int(adm.get("cbs_s", 0.05) * cir * 1e6 / 8))
    L = []
    for ip in be_ips or []:
        m = f"protocol ip prio 2 u32 match u32 {_ip_hex(ip)} 0xffffffff at 60"
        if adm["mode"] == "rfc2698":
            # RFC 2698 colour-blind trTCM (DECISIONS.md D1): PIR policer first (exceed -> DROP = red, conform ->
            # continue), then the CIR policer (conform -> green, exceed -> continue), then the excess filter (marked when
            # the excess queue is used). tc police only takes tokens for conforming packets, so the PIR bucket is
            # charged by every non-red packet and the CIR bucket by green only, as the RFC specifies.
            pir = max(0.008, adm["pir_mbps"]) * w
            pbs = max(1600, int(adm["pbs_bytes"] * w)) if "pbs_bytes" in adm else max(1600, int(adm.get("pbs_s", 0.05) * pir * 1e6 / 8))
            cbs_ = max(1600, int(adm["cbs_bytes"] * w)) if "cbs_bytes" in adm else cbs
            ipm = f"u32 match u32 {_ip_hex(ip)} 0xffffffff at 60"
            L.append(f"run tc filter add dev n3 parent 1: protocol ip prio 2 {ipm} action police rate {int(pir * 1000)}kbit burst {pbs} conform-exceed drop/continue")
            L.append(f"run tc filter add dev n3 parent 1: protocol ip prio 3 {ipm} action police rate {int(cir * 1000)}kbit burst {cbs_} conform-exceed continue/pipe flowid 1:1")
            mark = " action skbedit mark 2" if adm.get("excess", "queue") == "queue" else " action ok"
            L.append(f"run tc filter add dev n3 parent 1: protocol ip prio 4 {ipm}{mark} flowid 1:1")
            continue
        if adm["mode"] == "police":
            L.append(f"run tc filter add dev n3 parent 1: {m} action police rate {int(cir * 1000)}kbit burst {cbs} conform-exceed drop/pipe flowid 1:1")
        else:
            pir = max(0.008, adm["pir_mbps"]) * w
            pbs = max(1600, int(adm.get("pbs_s", 0.05) * pir * 1e6 / 8))
            L.append(f"run tc filter add dev n3 parent 1: {m} action police rate {int(cir * 1000)}kbit burst {cbs} conform-exceed continue/pipe flowid 1:1")
            mark = " action skbedit mark 2" if adm.get("excess", "queue") == "queue" else ""
            L.append(f"run tc filter add dev n3 parent 1: protocol ip prio 3 u32 match u32 {_ip_hex(ip)} 0xffffffff at 60 "
                     f"action police rate {int(pir * 1000)}kbit burst {pbs} conform-exceed drop/pipe{mark} flowid 1:1")
    if adm["mode"] in ("trtcm", "rfc2698") and adm.get("excess", "queue") == "queue" and excess_cid:
        L.append(f"run tc filter add dev n3 parent 2: protocol ip prio 50 u32 match mark 2 0xffffffff flowid {excess_cid}")
    return L


def _hier_tc_script(rate, ips, sched, limits, yellow=None, adm=None, count_ips=None):
    """tc twin of scheduler.HierSched: htb 1: (link rate) -> OUTER across class groups -> INNER across UEs -> pfifo.

        outer wrr          drr 2:   classes 2:1 voice / 2:2 gaming / 2:3 be, quantum ~ weight (as rr3)
        outer pq           prio 2:  bands in sched.order (band 1 = highest); unmatched -> best-effort band
        outer pq + floor   htb 2:   classes with htb prio = rank in sched.order, rate = floor x link (else 8 kbit),
                                    ceil = link: guaranteed floor first, then the excess strictly by priority
        outer fifo         one pfifo at 2: (all classes, limit = sum of class limits); inner is then fifo too
        inner wrr          drr 2X:  one class per UE (quantum 1514) -> pfifo limit/n   (as rr3)
        inner pq           prio 2X: one band per UE in UE order + a last band for strays -> pfifo limit/n
        inner fifo         pfifo 2X: limit = the class limit (one shared queue per class)
    Classification by inner destination IP at GTP-U offset 60, as rr3. -> (script, class map, n classes expected).

    yellow=dict(rate_mbps, depth_s, shaper_s): the admission stage's yellow tier (admission gate=lowprio) as a FOURTH
    outer class served last: drr class 2:4 quantum 2 (outer wrr), prio band 4 (outer pq), htb class 2:4 prio 3 rate
    8 kbit (pq + floor); outer fifo becomes prio 2 bands (all classes, then yellow). Per best-effort UE a policer at
    rate_mbps (app Mbps; tc counts the 590-byte frame) sends conforming packets to the best-effort class and
    `continue`s the excess to the yellow class, as admission_testbed.N3Colour."""
    from scheduler import SchedConfig
    order = list(sched.order)
    classes = ["voice", "gaming", "be"]
    L = ["set -u", "FAIL=0",
         'run() { "$@" 2>/tmp/hiererr || { echo "TCFAIL: $* :: $(cat /tmp/hiererr)"; FAIL=1; }; }',
         "tc qdisc del dev n3 root 2>/dev/null",
         "run tc qdisc add dev n3 root handle 1: htb default 1",
         f"run tc class add dev n3 parent 1: classid 1:1 htb rate {rate} ceil {rate} burst 15k quantum 60000"]
    # per-UE OFFERED counters (pl_testbed_live): prio 1 at the root, `action continue` counts every packet that reaches n3
    # (after the UPF's QER, before any policer or queue) and hands it on to the next filter unchanged
    for ip in count_ips or []:
        L.append(f"run tc filter add dev n3 parent 1: protocol ip prio 1 u32 match u32 {_ip_hex(ip)} 0xffffffff at 60 action continue")
    if sched.outer == "fifo":
        if sched.inner != "fifo":
            raise ValueError("outer fifo on hardware means one shared pfifo; use inner fifo")
        if adm and adm["mode"] in ("trtcm", "rfc2698") and adm.get("excess", "queue") == "queue":
            raise ValueError("the three-colour excess queue is implemented for outer strict priority (spec A7 uses O-SP)")
        if not yellow:
            L.append(f"run tc qdisc add dev n3 parent 1:1 handle 2: pfifo limit {sum(limits.values())}")
            if adm:
                L += _adm_lines(adm, ips["be"])
            L.append('echo "HIER_SUMMARY ok fail=$FAIL"')
            return "\n".join(L) + "\n", {}, 0
        L.append("run tc qdisc add dev n3 parent 1:1 handle 2: prio bands 2 priomap " + " ".join(["0"] * 16))
        L.append(f"run tc qdisc add dev n3 parent 2:1 handle 21: pfifo limit {sum(limits.values())}")
        cmap = {"all": ("2:1", "21"), "yellow": ("2:2", "24")}
        L += _yellow_lines(yellow, ips["be"], "2:2", "24", "2:1")
        if adm:
            L += _adm_lines(adm, ips["be"])
        L.append('echo "HIER_SUMMARY ok fail=$FAIL"')
        return "\n".join(L) + "\n", cmap, 0
    floor = sched.starvation_floor or {}
    xq = bool(adm and adm["mode"] in ("trtcm", "rfc2698") and adm.get("excess", "queue") == "queue")
    if xq and yellow:
        raise ValueError("adm trtcm with an excess queue and the legacy yellow tier are exclusive")
    if xq and sched.outer not in ("pq", "wrr", "wfq"):
        raise ValueError("the three-colour excess queue is implemented for outer strict priority (+ floor), wrr and wfq")
    if sched.outer == "wfq":
        # weighted fair queueing: Linux QFQ (weights 1..1024). Class weights = 100 x the configured weight; the yellow
        # tier (below) gets weight 1, i.e. ~0.1-1% of the link when everything is busy (QFQ has no strict priority)
        L.append("run tc qdisc add dev n3 parent 1:1 handle 2: qfq")
        cmap = {c: (f"2:{i + 1}", f"2{i + 1}") for i, c in enumerate(classes)}
        for c in classes:
            L.append(f"run tc class add dev n3 parent 2: classid {cmap[c][0]} qfq weight {max(1, min(1000, int(round(100 * sched.weight[c]))))} maxpkt 1514")
    elif sched.outer == "wrr":
        wmin = min(sched.weight.values())
        L.append("run tc qdisc add dev n3 parent 1:1 handle 2: drr")
        cmap = {c: (f"2:{i + 1}", f"2{i + 1}") for i, c in enumerate(classes)}
        for c in classes:
            q = max(600, int(round(RR_BASE_QUANTUM * sched.weight[c] / wmin)))
            L.append(f"run tc class add dev n3 parent 2: classid {cmap[c][0]} drr quantum {q}")
    elif not floor:
        cmap = {c: (f"2:{order.index(c) + 1}", f"2{order.index(c) + 1}") for c in classes}
        be_band = order.index("be")
        L.append(f"run tc qdisc add dev n3 parent 1:1 handle 2: prio bands {4 if (yellow or xq) else 3} priomap " + " ".join([str(be_band)] * 16))
    else:
        rate_kbit = _rate_kbit(rate)
        be_idx = classes.index("be") + 1
        L.append(f"run tc qdisc add dev n3 parent 1:1 handle 2: htb default {be_idx}")
        # the classes MUST hang under one parent class holding the link rate: HTB root classes cannot borrow,
        # so without 2:100 every class is pinned at its guaranteed rate (found on hardware 2026-09-23)
        L.append(f"run tc class add dev n3 parent 2: classid 2:100 htb rate {rate} ceil {rate} burst 15k quantum 60000")
        cmap = {c: (f"2:{i + 1}", f"2{i + 1}") for i, c in enumerate(classes)}
        for c in classes:
            r = max(8, int(floor.get(c, 0.0) * rate_kbit))
            L.append(f"run tc class add dev n3 parent 2:100 classid {cmap[c][0]} htb rate {r}kbit ceil {rate} burst 15k "
                     f"prio {order.index(c)} quantum 1514")
    if yellow:
        if sched.outer == "wrr":
            L.append("run tc class add dev n3 parent 2: classid 2:4 drr quantum 2")
        elif sched.outer == "wfq":
            L.append("run tc class add dev n3 parent 2: classid 2:4 qfq weight 1 maxpkt 1514")
        elif floor:
            L.append(f"run tc class add dev n3 parent 2:100 classid 2:4 htb rate 8kbit ceil {rate} burst 15k prio 3 quantum 1514")
        L += _yellow_lines(yellow, ips["be"], "2:4", "24", cmap["be"][0])
        cmap = dict(cmap, yellow=("2:4", "24"))
    if adm:
        if xq:
            if floor:                                   # htb outer (priority + floor): the excess class is the lowest priority, no floor
                L.append(f"run tc class add dev n3 parent 2:100 classid 2:4 htb rate 8kbit ceil {rate} burst 15k prio 3 quantum 1514")
            elif sched.outer == "wrr":                  # drr outer: the excess class gets the smallest share (as the legacy tier)
                L.append("run tc class add dev n3 parent 2: classid 2:4 drr quantum 2")
            elif sched.outer == "wfq":
                L.append("run tc class add dev n3 parent 2: classid 2:4 qfq weight 1 maxpkt 1514")
            S = max(4, int(adm.get("excess_s", 1.0) * adm["pir_mbps"] * max(1, len(ips["be"] or [])) * 1e6 / 8 / 512))
            L.append(f"run tc qdisc add dev n3 parent 2:4 handle 24: pfifo limit {S}")
            cmap = dict(cmap, yellow=("2:4", "24"))
        L += _adm_lines(adm, ips["be"], "2:4" if xq else None)
    n_expected = 0
    for c in classes:
        cid, h = cmap[c]
        uips = list(ips[c] or [])
        n = max(1, len(uips))
        # buffer policy (pl_sim / scheduler.SchedConfig.buffer, round-9 testbed twin): "split" (default) divides the class
        # buffer among the class's per-UE queues; "full" gives every queue the whole class buffer; "scaled" (one queue per
        # class) gives it n x the class buffer; "xM" multiplies the class buffer by M, then splits it
        bp = getattr(sched, "buffer", "split") or "split"
        lim_c = int(round(limits[c] * float(bp[1:]))) if bp.startswith("x") else limits[c]
        if sched.inner == "fifo":
            L.append(f"run tc qdisc add dev n3 parent {cid} handle {h}: pfifo limit {lim_c * n if bp == 'scaled' else lim_c}")
        else:
            per_flow = lim_c if bp == "full" else max(1, -(-lim_c // n))
            if sched.inner in ("wrr", "wfq"):
                kind = "drr" if sched.inner == "wrr" else "qfq"
                cls_opt = f"drr quantum {RR_BASE_QUANTUM}" if kind == "drr" else "qfq weight 100 maxpkt 1514"
                L.append(f"run tc qdisc add dev n3 parent {cid} handle {h}: {kind}")
                for k, ip in enumerate(uips or [None], start=1):
                    L.append(f"run tc class add dev n3 parent {h}: classid {h}:{k:x} {cls_opt}")
                    L.append(f"run tc qdisc add dev n3 parent {h}:{k:x} pfifo limit {per_flow}")
                L.append(f"run tc class add dev n3 parent {h}: classid {h}:ff {cls_opt}")
                L.append(f"run tc qdisc add dev n3 parent {h}:ff pfifo limit 64")
                L.append(f"run tc filter add dev n3 parent {h}: protocol all prio 99 u32 match u32 0 0 flowid {h}:ff")
                n_expected += len(uips or [None]) + 1
            else:                                           # inner pq: one band per UE, strays last
                bands = min(16, len(uips) + 1)
                L.append(f"run tc qdisc add dev n3 parent {cid} handle {h}: prio bands {bands} priomap " + " ".join([str(bands - 1)] * 16))
                for k in range(1, bands + 1):
                    L.append(f"run tc qdisc add dev n3 parent {h}:{k:x} pfifo limit {per_flow if k < bands else 64}")
            for k, ip in enumerate(uips[:15], start=1):
                L.append(f"run tc filter add dev n3 parent {h}: protocol ip prio 1 u32 match u32 {_ip_hex(ip)} 0xffffffff at 60 flowid {h}:{k:x}")
    for c in ("voice", "gaming"):
        for ip in ips[c] or []:
            L.append(f"run tc filter add dev n3 parent 2: protocol ip prio 1 u32 match u32 {_ip_hex(ip)} 0xffffffff at 60 flowid {cmap[c][0]}")
    L.append(f"run tc filter add dev n3 parent 2: protocol all prio 99 u32 match u32 0 0 flowid {cmap['be'][0]}")
    L.append('echo "HIER_SUMMARY ok fail=$FAIL"')
    return "\n".join(L) + "\n", cmap, n_expected


def _yellow_lines(yellow, be_ips, ycid, yh, green_cid):
    """Yellow FIFO + per-BE-UE policer (conform -> green class, exceed -> continue to the yellow filter)."""
    r = max(0.008, yellow["rate_mbps"]) * 590.0 / 512.0      # residual 0 in the model = everything yellow; tc needs a rate > 0
    burst = max(1600, int(yellow["depth_s"] * r * 1e6 / 8))
    S = max(4, int(yellow.get("shaper_s", 1.0) * r * 1e6 / 8 / 590)) if yellow.get("excess", "shape") == "shape" else 4
    L = [f"run tc qdisc add dev n3 parent {ycid} handle {yh}: pfifo limit {S}"]
    for ip in be_ips or []:
        L.append(f"run tc filter add dev n3 parent 2: protocol ip prio 2 u32 match u32 {_ip_hex(ip)} 0xffffffff at 60 "
                 f"action police rate {int(r * 1000)}kbit burst {burst} conform-exceed continue/pipe flowid {green_cid}")
        L.append(f"run tc filter add dev n3 parent 2: protocol ip prio 3 u32 match u32 {_ip_hex(ip)} 0xffffffff at 60 flowid {ycid}")
    return L


def _rate_kbit(rate):
    r = str(rate).lower().strip()
    for unit, f in (("gbit", 1e6), ("mbit", 1e3), ("kbit", 1.0)):
        if r.endswith(unit):
            return float(r[:-len(unit)]) * f
    return float(r) / 1e3


def _tc_stats_hier(o, mroot, drops, cmap):
    """Per class and per UE counters of a set_tc(queue='hier') tree; same keys as _tc_stats_rr3."""
    out = dict(sent_bytes=int(mroot.group(1)) if mroot else 0, sent_pkts=int(mroot.group(2)) if mroot else 0,
               dropped_pkts=drops, overlimits=0, hier=1)
    for cls in ("voice", "gaming", "be"):
        if cls not in cmap or cls == "all":
            out.update({f"{cls}_{k}": 0 for k in ("sent_bytes", "sent_pkts", "dropped_pkts", "backlog_pkts")})
            continue
        cid, h = cmap[cls]
        b = _tc_class_block(o, cid)
        out.update({f"{cls}_sent_bytes": b["sent_bytes"], f"{cls}_sent_pkts": b["sent_pkts"],
                    f"{cls}_dropped_pkts": b["dropped_pkts"], f"{cls}_backlog_pkts": b["backlog_pkts"]})
        for mm in re.finditer(rf"class (?:drr|prio|qfq) {h}:([0-9a-f]+)\s", o):
            k = mm.group(1)
            fb = _tc_class_block(o, f"{h}:{k}")
            tag = "other" if k == "ff" else str(int(k, 16))
            out.update({f"{cls}_f{tag}_sent_bytes": fb["sent_bytes"], f"{cls}_f{tag}_dropped_pkts": fb["dropped_pkts"],
                        f"{cls}_f{tag}_backlog_pkts": fb["backlog_pkts"]})
    for extra in ("yellow", "all"):
        if extra in cmap:
            b = _tc_class_block(o, cmap[extra][0])
            out.update({f"{extra}_sent_bytes": b["sent_bytes"], f"{extra}_sent_pkts": b["sent_pkts"],
                        f"{extra}_dropped_pkts": b["dropped_pkts"], f"{extra}_backlog_pkts": b["backlog_pkts"]})
    for k in ("sent_bytes", "sent_pkts", "dropped_pkts", "backlog_pkts"):
        out[f"gbr_{k}"] = out[f"voice_{k}"] + out[f"gaming_{k}"]
    return out


def set_tc(upf, rate, gbr_ips=None, queue="strict2", voice_ips=None, gaming_ips=None, be_ips=None,
           rr_weights=None, rr_limits=None, sched=None, yellow=None, adm=None, count_ips=None):
    """queue="strict2" (default, unchanged): the two-queue strict-priority design
    documented below. queue="rr3": three queues (voice / gaming / best-effort)
    with round robin across them and per-flow round robin inside each — see
    _rr3_tc_script. rr3 RAISES if any tc command fails or a class is missing,
    because a half-built DRR tree silently drops unclassified traffic."""
    if queue == "hier":
        limits = rr_limits or {"voice": 128, "gaming": 128, "be": 1500}
        ips = {"voice": voice_ips, "gaming": gaming_ips, "be": be_ips}
        script, cmap, _ = _hier_tc_script(rate, ips, sched, limits, yellow=yellow, adm=adm, count_ips=count_ips)
        p = subprocess.run(["kubectl", "exec", "-i", "-n", NS, upf, "-c", "upf", "--", "sh", "-s"],
                           input=script, capture_output=True, text=True, timeout=90)
        out = (p.stdout or "") + (p.stderr or "")
        if "HIER_SUMMARY ok fail=0" not in out:
            raise RuntimeError(f"hier tc tree NOT built correctly on {upf} ({sched.label}):\n{out[-2000:]}")
        HIER_MAP[upf] = cmap
        return f"hier {sched.label}{' + yellow' if yellow else ''}{' + adm ' + adm['mode'] if adm else ''}: classes {cmap or 'one shared pfifo'}"
    HIER_MAP.pop(upf, None)
    if queue in ("rr3", "rr3fifo"):
        weights = rr_weights or {"voice": 1.0, "gaming": 1.0, "be": 1.0}
        limits = rr_limits or {"voice": 128, "gaming": 128, "be": 1500}
        within = "fifo" if queue == "rr3fifo" else "rr"
        script, expected, quantum = _rr3_tc_script(rate, voice_ips, gaming_ips, be_ips, weights, limits, within)
        p = subprocess.run(["kubectl", "exec", "-i", "-n", NS, upf, "-c", "upf", "--", "sh", "-s"],
                           input=script, capture_output=True, text=True, timeout=90)
        out = (p.stdout or "") + (p.stderr or "")
        m = re.search(r"RR3_SUMMARY drr_classes=(\d+) expected=(\d+) fail=(\d+)", out)
        if (not m) or m.group(3) != "0" or m.group(1) != m.group(2):
            raise RuntimeError(f"rr3 tc hierarchy NOT built correctly on {upf}:\n{out[-2000:]}")
        return (f"{queue}: {m.group(1)} drr classes, quantum voice/gaming/be="
                f"{quantum['voice']}/{quantum['gaming']}/{quantum['be']} bytes, "
                f"buffer voice/gaming/be={limits['voice']}/{limits['gaming']}/{limits['be']} pkts "
                f"({'split per flow' if within == 'rr' else 'one shared queue per class'})")
    if queue != "strict2":
        raise ValueError(f"unknown queue design {queue!r}; choose strict2, rr3 or rr3fifo")
    """Build the n3 QoS hierarchy that BOTH rate-limits to `rate` AND differentiates
    delay by QoS class:
      1:10 GBR  (gaming+voice, matched by UE IP) -> SHALLOW pfifo  -> low latency
                 (meets the GBR packet-delay budget when the flow is served)
      1:20 BE   (everything else, default)       -> DEEP pfifo     -> bufferbloat (high delay)
    Best-effort keeps bandwidth-borrow priority (prio 0) so the THROUGHPUT contention
    is unchanged from the single-FIFO setup (gaming is still crushed under flood until
    the agent throttles best-effort) — the hierarchy only adds delay differentiation.
    GBR flows are classified by inner destination IP (downlink dst = UE IP) at GTP-U
    offset 60, which covers BOTH a flow's iperf data and its UDP RTT probe."""
    gbr_ips = gbr_ips or []
    cmds = [
        "tc qdisc del dev n3 root 2>/dev/null",
        "tc qdisc add dev n3 root handle 1: htb default 20",
        f"tc class add dev n3 parent 1: classid 1:1 htb rate {rate} ceil {rate} burst 15k",
        # GBR class gets a moderate guaranteed RATE (4 Mbps) so its queue drains fast
        # enough to (a) keep one-way delay within the 50 ms PDB and (b) let gaming REACH
        # its GBR under RL by borrowing up to the link ceil once best-effort is throttled.
        # (rate=1mbit starved the dequeue -> queue built -> ~6.5M cap + high delay.)
        # Best-effort keeps borrow-priority (prio 0) so it still floods until throttled.
        f"tc class add dev n3 parent 1:1 classid 1:10 htb rate 4mbit ceil {rate} burst 15k prio 1",
        f"tc class add dev n3 parent 1:1 classid 1:20 htb rate 1mbit ceil {rate} burst 15k prio 0",
        # GBR leaf: buffer large enough to absorb bursts (low loss) — under RL gaming
        # drains near line rate so occupancy (hence delay) stays low; BE leaf deep -> bufferbloat.
        "tc qdisc add dev n3 parent 1:10 handle 10: pfifo limit 128",
        "tc qdisc add dev n3 parent 1:20 handle 20: pfifo limit 1500",
    ]
    for ip in gbr_ips:
        cmds.append(f"tc filter add dev n3 parent 1: protocol ip prio 1 u32 "
                    f"match u32 {_ip_hex(ip)} 0xffffffff at 60 flowid 1:10")
    cmds.append("tc class show dev n3")
    rc, o, e = sh(f"kubectl exec -n {NS} {upf} -- sh -c \"{'; '.join(cmds)}\"")
    return o.strip()


def _tc_class_block(text, classid):
    """Parse one 'class htb|drr <classid> ...' block from `tc -s class show`:
    'Sent N bytes M pkt (dropped X, overlimits Y requeues Z)' then 'backlog Bb Pp'."""
    m = re.search(rf"class (?:htb|drr|prio|qfq) {re.escape(classid)}\s[^\n]*\n\s*Sent\s+(\d+)\s+bytes\s+(\d+)\s+pkt"
                  rf"\s*\(dropped\s+(\d+),\s*overlimits\s+(\d+)[^\n]*\n\s*backlog\s+(\d+)b\s+(\d+)p",
                  text)
    if not m:
        return dict(sent_bytes=0, sent_pkts=0, dropped_pkts=0, overlimits=0, backlog_pkts=0)
    return dict(sent_bytes=int(m.group(1)), sent_pkts=int(m.group(2)),
                dropped_pkts=int(m.group(3)), overlimits=int(m.group(4)), backlog_pkts=int(m.group(6)))


def _qdisc_backlog(text, handle):
    """Parse the CURRENT backlog (not a delta) of one leaf pfifo, e.g. handle
    '10:' for the GBR class: 'qdisc pfifo 10: ... backlog 0b 0p'."""
    m = re.search(rf"qdisc pfifo {re.escape(handle)}\b.*?backlog\s+(\d+)b\s+(\d+)p", text, re.S)
    return int(m.group(2)) if m else 0


def tc_stats(upf):
    """Snapshot the n3 HTB counters: aggregate (root class 1:1) + PER-CLASS
    (GBR leaf 1:10 / BE leaf 1:20), plus each leaf pfifo's current backlog.
    Per-class fields (NEXT_PHASE_TODO B12: queue-model validation targets) go
    through tc_delta like the aggregate ones; the two `*_backlog_pkts` fields
    are point-in-time snapshots and are read directly from `after`, never
    differenced (see tc_delta's exclusion list)."""
    rc, o, e = sh(f"kubectl exec -n {NS} {upf} -- tc -s class show dev n3 2>/dev/null")
    # UDP send-buffer failures in the UPF's network namespace. The UPF sends all
    # GTP-U traffic through ONE socket; packets waiting in ANY tc queue count
    # against that socket's send buffer, and when it is full the send fails and
    # the UPF drops the packet BEFORE classification (found 2026-09-16). These
    # drops never appear in the tc counters, so record them alongside.
    rc3, osn, e3 = sh(f"kubectl exec -n {NS} {upf} -- cat /proc/net/snmp 2>/dev/null")
    udp = [ln.split() for ln in osn.splitlines() if ln.startswith("Udp:")]
    sndbuf_errors = (int(dict(zip(udp[0][1:], udp[1][1:])).get("SndbufErrors", 0))
                     if len(udp) >= 2 else 0)
    # forwarded = the ROOT class 1:1 (aggregate of both leaf classes). Match it
    # SPECIFICALLY (the leaf 1:10/1:20 may be listed first with Sent 0). Drops happen
    # at the leaf pfifo qdiscs, so ALSO sum the qdisc drops for attribution.
    m = re.search(r"class htb 1:1 root.*?\n\s*Sent\s+(\d+)\s+bytes\s+(\d+)\s+pkt", o, re.S)
    rc2, oq, e2 = sh(f"kubectl exec -n {NS} {upf} -- tc -s qdisc show dev n3 2>/dev/null")
    # Every drop is counted by the leaf qdisc AND by each parent qdisc above it, so
    # summing all qdiscs double/triple-counts (fixed 2026-09-16: strict2 totals were
    # exactly 2x the per-class sums). The root htb qdisc counts each drop once.
    mroot = re.search(r"qdisc htb 1: root[^\n]*\n\s*Sent\s+\d+\s+bytes\s+\d+\s+pkt\s*\(dropped\s+(\d+),", oq)
    drops = int(mroot.group(1)) if mroot else 0
    if upf in HIER_MAP:
        return dict(_tc_stats_hier(o, m, drops, HIER_MAP[upf]), upf_sndbuf_errors=sndbuf_errors)
    if re.search(r"class drr 2:1\s", o):
        return dict(_tc_stats_rr3(o, m, drops), upf_sndbuf_errors=sndbuf_errors)
    gbr = _tc_class_block(o, "1:10")
    be = _tc_class_block(o, "1:20")
    out = dict(sent_bytes=int(m.group(1)) if m else 0,
               sent_pkts=int(m.group(2)) if m else 0,
               dropped_pkts=drops, overlimits=0)
    out.update(gbr_sent_bytes=gbr["sent_bytes"], gbr_sent_pkts=gbr["sent_pkts"],
               gbr_dropped_pkts=gbr["dropped_pkts"], gbr_overlimits=gbr["overlimits"],
               be_sent_bytes=be["sent_bytes"], be_sent_pkts=be["sent_pkts"],
               be_dropped_pkts=be["dropped_pkts"], be_overlimits=be["overlimits"],
               gbr_backlog_pkts=_qdisc_backlog(oq, "10:"), be_backlog_pkts=_qdisc_backlog(oq, "20:"),
               upf_sndbuf_errors=sndbuf_errors)
    return out


def _tc_stats_rr3(o, mroot, drops):
    """rr3 counters. Per class (voice / gaming / be) and per flow (voice_f1,
    gaming_f2, be_f1, be_fother...): sent, drops, current backlog. gbr_* =
    voice + gaming so strict2 and rr3 runs stay directly comparable."""
    out = dict(sent_bytes=int(mroot.group(1)) if mroot else 0,
               sent_pkts=int(mroot.group(2)) if mroot else 0,
               dropped_pkts=drops, overlimits=0, rr3=1)
    for cls, classid, h in RR_CLASSES:
        b = _tc_class_block(o, classid)
        out.update({f"{cls}_sent_bytes": b["sent_bytes"], f"{cls}_sent_pkts": b["sent_pkts"],
                    f"{cls}_dropped_pkts": b["dropped_pkts"], f"{cls}_backlog_pkts": b["backlog_pkts"]})
        for mm in re.finditer(rf"class drr {h}:([0-9a-f]+)\s", o):
            k = mm.group(1)
            fb = _tc_class_block(o, f"{h}:{k}")
            tag = "other" if k == "ff" else str(int(k, 16))
            out.update({f"{cls}_f{tag}_sent_bytes": fb["sent_bytes"],
                        f"{cls}_f{tag}_dropped_pkts": fb["dropped_pkts"],
                        f"{cls}_f{tag}_backlog_pkts": fb["backlog_pkts"]})
    for k in ("sent_bytes", "sent_pkts", "dropped_pkts", "backlog_pkts"):
        out[f"gbr_{k}"] = out[f"voice_{k}"] + out[f"gaming_{k}"]
    return out


def _is_snapshot(key):
    """Point-in-time queue occupancy (not an accumulating counter): tc_delta must
    NOT difference these, it reports the `after` value."""
    return key.endswith("_backlog_pkts")


def tc_delta(before, after):
    d = {k: max(0, after.get(k, 0) - before.get(k, 0)) for k in before if not _is_snapshot(k)}
    for k, v in after.items():
        if _is_snapshot(k) or k == "rr3":
            d[k] = v
    return d


_ANSI = re.compile(r"\x1b\[[0-9;]*m")
_TS = re.compile(r"^(\d\d/\d\d \d\d:\d\d:\d\d\.\d+)")
_QERLINE = re.compile(r"id=(\d+) QFI=(\d+) MBR\(UL/DL\)=\((\d+)/(\d+)\) GBR\(UL/DL\)=\((\d+)/(\d+)\)")


def _classify_qfi(mbr_dl, gbr_dl):
    """Map a QER's (downlink MBR, downlink GBR) to its traffic class. Robust to
    both the static (gbr=0) and throttled (gbr=10Gbps SENTINEL) non-GBR states.
    Values from the live [QER][CREATE]/[UPDATE] logs: voice ~64-128K; gaming
    GBR~10M MBR~20M; nongbr GBR 0 or 10Gbps-sentinel, MBR 6M(base)->2.4M(throttled);
    default GBR 0 MBR 40M."""
    if mbr_dl <= 500_000:
        return "voice"
    if gbr_dl >= 1_000_000_000:        # 10 Gbps MAX-GBR sentinel => throttled non-GBR
        return "nongbr"
    if gbr_dl >= 1_000_000:            # real GBR (~10M) => gaming
        return "gaming"
    if gbr_dl == 0 and mbr_dl <= 10_000_000:   # gbr0 + small MBR (6M base) => non-GBR
        return "nongbr"
    return "default"                   # gbr0 + large MBR (40M) => default bearer


def qfi_class_map(upf, since_s=1800):
    """Derive QFI->class from the live [QER][CREATE]/[UPDATE] MBR/GBR signatures.
    QFI numbering is assigned per PDU session and CHANGES on every gNB/UE bounce,
    so it must be discovered at runtime, never hardcoded. Uses the LATEST line per
    QFI (UPDATEs override CREATEs). Falls back to the post-bounce-typical map for
    any QFI with no log evidence in the window."""
    rc, o, e = sh(f"kubectl logs -n {NS} {upf} --since={int(since_s)}s 2>/dev/null "
                  f"| grep -E '\\[QER\\]\\[(CREATE|UPDATE)\\]'")
    latest = {}
    for ln in o.splitlines():
        m = _QERLINE.search(_ANSI.sub("", ln))
        if not m:
            continue
        qfi = int(m.group(2)); mbr_dl = int(m.group(4)); gbr_dl = int(m.group(6))
        latest[qfi] = (mbr_dl, gbr_dl)
    cmap = {qfi: _classify_qfi(mbr_dl, gbr_dl) for qfi, (mbr_dl, gbr_dl) in latest.items()}
    for qfi, cls in {1: "default", 2: "voice", 3: "gaming", 4: "nongbr"}.items():
        cmap.setdefault(qfi, cls)
    return cmap


def upf_qer_dropstat(upf, since_s):
    """Per-QFI [UPF][QER][DROPSTAT] delta over the window -> bytes passed/dropped
    by the UPF QER shaper. The UPF logs one line PER QER PER SESSION each report
    cycle (no SEID in the line), so naive first/last-per-QFI mixes sessions and can
    go negative. Fix: group lines by report-cycle TIMESTAMP, SUM per QFI within a
    cycle (= class total across all sessions at that instant), then delta the
    summed series (last cycle - first cycle). Monotonic per-QER counters keep the
    summed series monotonic when the session set is stable over the window."""
    rc, o, e = sh(f"kubectl logs -n {NS} {upf} --since={int(since_s)}s 2>/dev/null "
                  f"| grep -F '[UPF][QER][DROPSTAT]'")
    by_ts = {}   # ts -> qfi -> {dl_pass,dl_drop,ul_pass,ul_drop} (summed over sessions)
    for ln in o.splitlines():
        ln = _ANSI.sub("", ln)
        tm = _TS.match(ln)
        if not tm:
            continue
        kv = dict(p.split("=", 1) for p in ln.split() if p.count("=") == 1)
        try:
            qfi = int(kv["QFI"])
            rec = {k: int(kv[k]) for k in ("dl_pass", "dl_drop", "ul_pass", "ul_drop")}
        except (KeyError, ValueError):
            continue
        slot = by_ts.setdefault(tm.group(1), {}).setdefault(qfi, dict(dl_pass=0, dl_drop=0, ul_pass=0, ul_drop=0))
        for k in rec:
            slot[k] += rec[k]
    tss = sorted(by_ts)
    if len(tss) < 2:
        return {}
    first, last = by_ts[tss[0]], by_ts[tss[-1]]
    out = {}
    for qfi in set(first) | set(last):
        d = {k: last.get(qfi, {}).get(k, 0) - first.get(qfi, {}).get(k, 0)
             for k in ("dl_pass", "dl_drop", "ul_pass", "ul_drop")}
        # guard against session-set churn making a delta negative
        out[qfi] = {k: max(0, v) for k, v in d.items()}
    return out


PKT_LEN = {"voice": 512, "gaming": 512, "nongbr": 512}    # iperf3 -l per class; test_pps_ceiling.py varies nongbr


THR_SRC = "end"     # "end" = iperf .end.sum (legacy); "intervals" = receiver's per-second bytes (pl_testbed)
NO_PROBE = False    # True: the load script starts NO RTT probes (pl_testbed_live runs its own per-flow meter)


def in_pod_load_script(nv, ng, nn, vbw, gbw, nbw, dur, tuns, tail=0, probe=None):
    """Bash run inside the UE pod: PBR setup, launch flows + RTT probes, parse,
    emit 'FLOW <class> <idx> <thr_mbps> <loss_pct>' and 'RTT <class> <avg_ms>'.
    `tuns` is a space-separated list of WORKING tunnel indices (>= nv+ng+nn);
    flows map onto them so dead/half-established tunnels are never used.
    `tail`>0: compute goodput/loss from only the LAST `tail` seconds of per-second
    intervals (the CONVERGED window) — used for the UPF agent whose telemetry needs a
    warm-up; tail=0 keeps the whole-run .end.sum (fast-converging baselines)."""
    cnt = int(dur / 0.02)
    tuns_str = " ".join(str(t) for t in tuns)
    # probe={cls: tunnel index}: bind a class's RTT probe to that tunnel even when the class has no iperf flow
    # (e.g. gaming driven by the trace generator); cls in voice / gaming / nongbr
    var = {"voice": "VSRC", "gaming": "GSRC", "nongbr": "NSRC"}
    probe_lines = "\n".join(f"{var[c]}=${{IP[{int(ti)}]}}" for c, ti in (probe or {}).items())
    thr_src = THR_SRC
    if NO_PROBE:
        probe_lines = "VSRC=; GSRC=; NSRC="
    return f"""
set -u
SRV={SRV_IP}; DUR={dur}
cd /ueransim/config 2>/dev/null || cd /tmp
# tunnel IPs
declare -a IP
for i in $(seq 0 29); do IP[$i]=$(ip -o -4 addr show uesimtun$i 2>/dev/null | awk '{{print $4}}' | cut -d/ -f1); done
# PBR so -B <srcip> egresses its own tunnel
t=100
for i in $(seq 0 29); do
  s=${{IP[$i]}}; [ -z "$s" ] && continue
  ip rule add from "$s" table $t 2>/dev/null || true
  ip route replace 192.168.100.0/30 dev uesimtun$i src "$s" table $t 2>/dev/null || true
  t=$((t+1))
done
mkdir -p /tmp/ev; rm -f /tmp/ev/*.json /tmp/ev/*.csv /tmp/ev/*.txt 2>/dev/null
NV={nv}; NG={ng}; NN={nn}
VBW=({" ".join(_bw_list(vbw))}); GBW=({" ".join(_bw_list(gbw))}); NBW=({" ".join(_bw_list(nbw))})   # per-UE rate j = entry j mod length
TUNS=({tuns_str})   # working tunnel indices; flows map onto these
# voice flows on TUNS[0..NV-1], port 16385+
for j in $(seq 0 $((NV-1))); do
  idx=${{TUNS[$j]}}; s=${{IP[$idx]}}; [ -z "$s" ] && continue
  timeout $((DUR+12)) iperf3 --connect-timeout 4000 -c $SRV -B $s -u -b ${{VBW[$((j % ${{#VBW[@]}}))]}} -l {PKT_LEN['voice']} -t $DUR -p $(({BASE['voice']}+j)) --cport $(({BASE['voice']}+j)) -R -J >/tmp/ev/voice_$j.json 2>/dev/null &
done
# gaming flows on TUNS[NV..NV+NG-1], port 27000+
for j in $(seq 0 $((NG-1))); do
  idx=${{TUNS[$((NV+j))]}}; s=${{IP[$idx]}}; [ -z "$s" ] && continue
  timeout $((DUR+12)) iperf3 --connect-timeout 4000 -c $SRV -B $s -u -b ${{GBW[$((j % ${{#GBW[@]}}))]}} -l {PKT_LEN['gaming']} -t $DUR -p $(({BASE['gaming']}+j)) --cport $(({BASE['gaming']}+j)) -R -J >/tmp/ev/gaming_$j.json 2>/dev/null &
done
# nongbr flows on TUNS[NV+NG..], port 6000+
for j in $(seq 0 $((NN-1))); do
  idx=${{TUNS[$((NV+NG+j))]}}; s=${{IP[$idx]}}; [ -z "$s" ] && continue
  timeout $((DUR+12)) iperf3 --connect-timeout 4000 -c $SRV -B $s -u -b ${{NBW[$((j % ${{#NBW[@]}}))]}} -l {PKT_LEN['nongbr']} -t $DUR -p $(({BASE['nongbr']}+j)) --cport $(({BASE['nongbr']}+j)) -R -J >/tmp/ev/nongbr_$j.json 2>/dev/null &
done
# per-class RTT probe: bind the class's FIRST loaded tunnel + a SOURCE PORT inside
# that class's SDF range, so the echo REPLY returns on the SAME dedicated bearer.
# tolerant of a class with no iperf tunnel (set -u): an unset index maps to IP[99] = empty = no probe
VSRC=${{IP[${{TUNS[0]:-99}}]:-}}; GSRC=${{IP[${{TUNS[$NV]:-99}}]:-}}; NSRC=${{IP[${{TUNS[$((NV+NG))]:-99}}]:-}}
{probe_lines}
RTTPY='import socket,sys,time,statistics,threading
# FIXED-RATE, SEQUENCE-MATCHED probe (50 Hz): a sender thread never waits for replies, a
# receiver thread matches each reply to its send time. A lost probe costs nothing, so
# congested seconds are sampled at the same rate as quiet ones (the old stop-and-wait
# probe stalled 0.5 s per loss and under-sampled congestion under bursty traffic).
srcip,sp,dp,dur=sys.argv[1],int(sys.argv[2]),int(sys.argv[3]),float(sys.argv[4])
s=socket.socket(socket.AF_INET,socket.SOCK_DGRAM)
s.setsockopt(socket.SOL_SOCKET,socket.SO_REUSEADDR,1)
s.bind((srcip,sp)); s.settimeout(0.2)
sent={{}}; rtts=[]; lock=threading.Lock(); stop=False
def tx():
    seq=0; t_end=time.perf_counter()+dur; nxt=time.perf_counter()
    while time.perf_counter()<t_end:
        nxt+=0.02
        with lock: sent[seq]=time.perf_counter()
        try: s.sendto(b"P%08d"%seq,("{SRV_IP}",dp))
        except Exception: pass
        seq+=1
        d=nxt-time.perf_counter()
        if d>0: time.sleep(d)
th=threading.Thread(target=tx); th.start()
while th.is_alive() or time.perf_counter()-max(sent.values(),default=0)<0.5:
    try: d,a=s.recvfrom(2048)
    except Exception: continue
    t1=time.perf_counter()
    try: q=int(d[1:9])
    except Exception: continue
    with lock: t0=sent.pop(q,None)
    if t0 is not None: rtts.append((t1-t0)*1000.0)
th.join()
n_sent=len(rtts)+len(sent)
if rtts:
    rs=sorted(rtts); p50=rs[len(rs)//2]; p95=rs[min(len(rs)-1,int(0.95*len(rs)))]
    sys.stdout.write("%.3f %.3f %.3f %.4f %d"%(statistics.mean(rtts),p50,p95,len(sent)/max(1,n_sent),len(rtts)))
else: sys.stdout.write("NA")' 
[ -n "$VSRC" ] && python3 -c "$RTTPY" "$VSRC" {PSRC['voice']}  {ECHO['voice']}  $DUR > /tmp/ev/voice_rtt.txt  2>/dev/null &
[ -n "$GSRC" ] && python3 -c "$RTTPY" "$GSRC" {PSRC['gaming']} {ECHO['gaming']} $DUR > /tmp/ev/gaming_rtt.txt 2>/dev/null &
[ -n "$NSRC" ] && python3 -c "$RTTPY" "$NSRC" {PSRC['nongbr']} {ECHO['nongbr']} $DUR > /tmp/ev/nongbr_rtt.txt 2>/dev/null &
wait
# parse iperf JSONs
TAIL={tail}
for cls in voice gaming nongbr; do
  for f in /tmp/ev/${{cls}}_*.json; do
    [ -e "$f" ] || continue
    case "$f" in *_rtt*) continue;; esac
    idx=$(basename "$f" .json | sed "s/.*_//")
    if [ "$TAIL" -gt 0 ]; then
      # CONVERGED tail: goodput/loss from the last TAIL per-second intervals
      loss=$(jq -r --argjson n $TAIL 'if (.intervals|length)>0 then ([.intervals[-$n:][].sum]|((map(.lost_packets//0)|add) as $l|(map(.packets//0)|add) as $p|if $p>0 then 100*$l/$p else 0 end)) else 0 end' "$f" 2>/dev/null)
      thr=$(jq -r --argjson n $TAIL 'if (.intervals|length)>0 then ([.intervals[-$n:][].sum]|((map(.bits_per_second)|add/length)/1000000)*(1-(((map(.lost_packets//0)|add))/((map(.packets//0)|add)|if .==0 then 1 else . end)))) else 0 end' "$f" 2>/dev/null)
    elif [ "{thr_src}" = "intervals" ]; then
      # RECEIVED goodput from the receiver's own per-second intervals. For a UDP -R flow that is starved, .end.sum
      # carries the SENDER's rate with 0 % loss (seen on the testbed 2026-09-28), so it must not be used.
      # divide by the test duration, not the interval total: in overload the end-of-test exchange can hang until the
      # timeout kills the client, which appends one long zero-byte interval;
      # count only intervals that START inside the load window [0, DUR): a flow whose end-of-test exchange hangs keeps
      # receiving after the other flows stop and would otherwise be credited with the idle link
      thr=$(jq -r --argjson d $DUR '([.intervals[]? | select(.sum.start < $d) | .sum.bytes // 0] | add // 0) * 8 / 1000000 / $d' "$f" 2>/dev/null)
      loss=$(jq -r 'if (.intervals|length)>0 then ([.intervals[].sum]|((map(.lost_packets//0)|add) as $l|(map(.packets//0)|add) as $p|if $p>0 then 100*$l/$p else 100 end)) else 100 end' "$f" 2>/dev/null)
    else
      loss=$(jq -r '(.end.sum.lost_percent // .end.sum_received.lost_percent // 0)' "$f" 2>/dev/null)
      thr=$(jq -r '(((.end.sum.bits_per_second // 0)/1000000) * (1 - ((.end.sum.lost_percent // 0)/100)))' "$f" 2>/dev/null)
    fi
    echo "FLOW $cls $idx ${{thr:-0}} ${{loss:-0}}"
  done
done
# RTT averages (one value per class, written by the inline probes above)
for cls in voice gaming nongbr; do
  f=/tmp/ev/${{cls}}_rtt.txt
  [ -e "$f" ] || continue
  v=$(cat "$f" 2>/dev/null)
  echo "RTT $cls ${{v:-NA}}"          # mean p50 p95 probe_loss n_samples (or NA)
done
"""


def run_one(ue, upf, nv, ng, nn, vbw, gbw, nbw, dur, tuns, tail=0, probe=None):
    script = in_pod_load_script(nv, ng, nn, vbw, gbw, nbw, dur, tuns, tail=tail, probe=probe)
    # bracket the load with n3 HTB counter snapshots -> forwarded/dropped over the run.
    # With tail>0 (UPF agent warm-up), bracket only the CONVERGED tail window so
    # link_util / drop_attribution reflect steady state, not the warm-up flood.
    tc0 = tc_stats(upf)
    if tail and tail < dur:
        import threading
        holder = {}
        def _runner():
            try:
                holder["p"] = subprocess.run(["kubectl", "exec", "-i", "-n", NS, ue, "-c", "ue", "--", "bash", "-s"],
                                             input=script, capture_output=True, text=True, timeout=dur + 200)
            except subprocess.TimeoutExpired:
                holder["timeout"] = True
        th = threading.Thread(target=_runner); th.start()
        time.sleep(max(0, dur - tail))
        tc0 = tc_stats(upf)                     # re-bracket at the tail boundary
        th.join(timeout=dur + 210)
        if "timeout" in holder or "p" not in holder:
            print(f"    [run_one] in-pod load TIMED OUT (dur={dur}) -> discard rep")
            sh(f"kubectl exec -n {NS} {ue} -c ue -- pkill -f iperf3 2>/dev/null || true", timeout=30)
            return [], {}, tc_delta(tc0, tc0), "", "timeout"
        p = holder["p"]
    else:
        try:
            p = subprocess.run(["kubectl", "exec", "-i", "-n", NS, ue, "-c", "ue", "--", "bash", "-s"],
                               input=script, capture_output=True, text=True, timeout=dur + 200)
        except subprocess.TimeoutExpired:
            print(f"    [run_one] in-pod load TIMED OUT (dur={dur}, heavy flood?) -> discard rep")
            sh(f"kubectl exec -n {NS} {ue} -c ue -- pkill -f iperf3 2>/dev/null || true", timeout=30)
            return [], {}, tc_delta(tc0, tc0), "", "timeout"
    tc1 = tc_stats(upf)
    # tail bracketing measures only the converged window for tc-based metrics
    if tail and tail < dur:
        dur = tail
    flows, rtt = [], {}
    for ln in p.stdout.splitlines():
        t = ln.split()
        if t and t[0] == "FLOW" and len(t) >= 5:
            flows.append((t[1], t[2], float(t[3]), float(t[4])))
        elif t and t[0] == "RTT" and len(t) >= 3:
            rtt[t[1]] = (float(t[2]) if t[2] != "NA" else float("nan"))
            if len(t) >= 7:                                   # fixed-rate probe: mean p50 p95 probe_loss n
                rtt[t[1] + "_p50"] = float(t[3]); rtt[t[1] + "_p95"] = float(t[4])
                rtt[t[1] + "_probe_loss"] = float(t[5]); rtt[t[1] + "_n"] = int(t[6])
    return flows, rtt, tc_delta(tc0, tc1), p.stdout, p.stderr


def loop_is_live(pcf, ue, work, secs=16):
    """Drive a short congested load on two working tunnels and check the PCF
    actuates (RL_DECISION src=agent). Returns True if the NWDAF->PCF loop is live."""
    g, n = work[0], work[1]
    sh(f"kubectl exec -n {NS} {ue} -c ue -- sh -c '"
       f"G=$(ip -o -4 addr show uesimtun{g}|awk \"{{print \\$4}}\"|cut -d/ -f1); "
       f"N=$(ip -o -4 addr show uesimtun{n}|awk \"{{print \\$4}}\"|cut -d/ -f1); "
       f"iperf3 --connect-timeout 4000 -c {SRV_IP} -B $G -u -b 12M -l 512 -t {secs} -p 27000 --cport 27000 -R >/dev/null 2>&1 & "
       f"iperf3 --connect-timeout 4000 -c {SRV_IP} -B $N -u -b 20M -l 512 -t {secs} -p 6000 --cport 6000 -R >/dev/null 2>&1 &'",
       timeout=secs + 20)
    for _ in range(6):
        time.sleep(3)
        rc, o, e = sh(f"kubectl logs -n {NS} {pcf} --since={secs+6}s 2>/dev/null | grep -c 'RL_DECISION.*src=agent'")
        if o.strip().isdigit() and int(o.strip()) > 0:
            return True
    return False


def ensure_loop(pcf, ue, work):
    """Keep the congestion loop alive before a policy's reps. IMPORTANT: never
    restart the PCF here — that empties pcf_sess_pool (the SM-policy associations)
    so the per-session throttle loop iterates nothing and actuation silently dies.
    The v13 image fixes the PCF FD leak, so loop death is now only from a lapsed
    NWDAF subscription / stalled UPF reporting -> recover those + re-subscribe,
    PCF (and its pool) preserved."""
    if loop_is_live(pcf, ue, work):
        return pcf
    print("    [loop] dead -> recover (restart nwdaf engine/nbi/sbi + upf-subscriber, re-subscribe; PCF preserved)")
    # the congestion ENGINE (nwdaf-engine-congestion) stalls silently -> PCF gets 0
    # notifications (RL_DECISION=0); restart the whole NWDAF event chain + re-subscribe.
    sh(f"kubectl rollout restart deployment/nwdaf-engine-congestion deployment/nwdaf-nbi-events "
       f"deployment/upf-subscriber deployment/nwdaf-sbi -n {NS}")
    sh(f"kubectl rollout status deployment/nwdaf-nbi-events -n {NS} --timeout=90s")
    time.sleep(6)
    ip = sh(f"kubectl get svc -n {NS} pcf-npcf -o jsonpath='{{.spec.clusterIP}}'")[1].strip()
    sh(f"curl -sS -m10 http://{ip}:8081/subscribe")
    loop_is_live(pcf, ue, work)   # prime
    return pcf


def _clean_iperf(ue):
    """Kill any lingering verify-load iperf3 in the UE pod so it can't contaminate
    or port-conflict the next rep, then let things settle."""
    sh(f"kubectl exec -n {NS} {ue} -c ue -- pkill -f iperf3 2>/dev/null || true", timeout=30)
    time.sleep(2)


def aggregate(flows, rtt, tx=None):
    """Per-class mean throughput/loss + class RTT->one-way delay + per-UE transmission
    rate (`tx` = {cls: Mbps}, the configured iperf rate; needed for the §3.3 margin)."""
    out = {}
    tx = tx or {}
    for cls in ("voice", "gaming", "nongbr"):
        thrs = [f[2] for f in flows if f[0] == cls]
        losses = [f[3] for f in flows if f[0] == cls]
        owd = (rtt.get(cls, float("nan")) / 2.0) if rtt.get(cls) == rtt.get(cls) else float("nan")
        out[cls] = dict(
            thr_mbps=(mean(thrs) if thrs else float("nan")),
            loss_frac=((mean(losses) / 100.0) if losses else float("nan")),
            delay_ms=owd, n=len(thrs), tx_mbps=tx.get(cls, float("nan")))
    return out


UNDER_UTIL_THRESH = 0.85   # link_util below this while congested => RL wastes the link


def _one_rate_mbps(bw_str):
    s = bw_str.strip().upper()
    if s.endswith("M"): return float(s[:-1])
    if s.endswith("K"): return float(s[:-1]) / 1000.0
    return float(s) / 1e6


def _bw_list(bw_str):
    """'12M' -> ['12M'];  '5M,40M' -> ['5M', '40M'] (UE j sends entry j mod len)."""
    return [b.strip() for b in str(bw_str).split(",") if b.strip()]


def _per_ue_rates(bw_str, n):
    rates = [_one_rate_mbps(b) for b in _bw_list(bw_str)]
    return [rates[j % len(rates)] for j in range(n)]


def _offered_mbps(bw_str):
    """Per-UE transmission rate; for a per-UE list, the mean over the list."""
    rates = [_one_rate_mbps(b) for b in _bw_list(bw_str)]
    return sum(rates) / len(rates)


_ENCAP_APP = 512.0 / 576.0   # de-encapsulate n3 GTP-U bytes (~576B) to app payload (512B)


def stage_drops(offered, qer_config, sent_bytes, delivered_bytes, dur):
    """Physical drop attribution to the 3 sinks, reconciling EXACTLY to offered:
        UPF per-flow MBR shaper (QER)  ->  shared n3 tc bottleneck  ->  air/RAN.
    The QER output is MODELLED as sum_class min(offered_per_ue, effective_MBR) * n
    (the per-flow MBR is verified-binding); `delivered` and the link-forwarded bytes
    (tc.sent, de-encapsulated) are MEASURED. We model the QER/tc split because the
    HTB reports overlimits not drops (tc.dropped_pkts==0) and the per-QER DROPSTAT
    byte magnitudes are unreliable across many sessions."""
    offered_b = offered["total_mbps"] * 1e6 / 8.0 * dur
    qer_out = sum(min(offered[c]["per_ue_mbps"],
                      qer_config[c].get("effective_mbr_dl_mbps", qer_config[c]["mbr_dl_mbps"]))
                  * offered[c]["n"] for c in ("voice", "gaming", "nongbr")) * 1e6 / 8.0 * dur
    tc_fwd_app = sent_bytes * _ENCAP_APP
    D = delivered_bytes
    total_lost = max(0.0, offered_b - D)
    qer_drop = min(max(0.0, offered_b - qer_out), total_lost)   # excess shaped at the per-flow MBR
    rem = total_lost - qer_drop                                  # downstream of the QER
    air = min(max(0.0, tc_fwd_app - D), rem)                     # admitted to the air but lost (RAN)
    tc_drop = rem - air                                          # dropped at the saturated shared link
    return dict(offered_bytes=offered_b, delivered_bytes=D,
                qer_shaped_bytes=qer_drop, tc_bottleneck_bytes=tc_drop, air_loss_bytes=air,
                reconcile_residual_bytes=offered_b - (D + qer_drop + tc_drop + air))


def rep_extras(flows, counts, tc_d, upf_qer, bw, tc_rate_bps, dur, cmap=None):
    """Per-UE rows, aggregate-RAN throughput, offered load, link utilization, and
    drop attribution (where packets die) for one rep. `cmap` maps QFI->class so
    UPF QER pass/drop bytes are attributed to voice/gaming/nongbr/default."""
    nv, ng, nn = counts
    vbw, gbw, nbw = bw
    per_ue, ran = {}, {}
    for cls in ("voice", "gaming", "nongbr"):
        rows = [dict(idx=int(f[1]), thr_mbps=f[2], loss_frac=f[3] / 100.0)
                for f in flows if f[0] == cls]
        per_ue[cls] = rows
        ran[cls + "_mbps"] = sum(r["thr_mbps"] for r in rows)
    ran["total_mbps"] = ran["voice_mbps"] + ran["gaming_mbps"] + ran["nongbr_mbps"]
    offered = {}
    for c, b, n in (("voice", vbw, nv), ("gaming", gbw, ng), ("nongbr", nbw, nn)):
        rates = _per_ue_rates(b, n)
        offered[c] = dict(per_ue_mbps=(sum(rates) / n) if n else _offered_mbps(b), n=n,
                          total_mbps=sum(rates), per_ue_list_mbps=rates)
    offered["total_mbps"] = sum(offered[c]["total_mbps"] for c in ("voice", "gaming", "nongbr"))
    link_util = (tc_d["sent_bytes"] / ((tc_rate_bps / 8.0) * dur)) if (dur > 0 and tc_rate_bps > 0) else float("nan")
    delivered_bytes = ran["total_mbps"] * 1e6 / 8.0 * dur
    # attribute UPF QER pass/drop bytes to traffic class via the runtime QFI map
    cmap = cmap or {}
    upf_qer_class = {}
    for qfi, v in upf_qer.items():
        cls = cmap.get(int(qfi), "default")
        slot = upf_qer_class.setdefault(cls, dict(dl_pass_bytes=0, dl_drop_bytes=0))
        slot["dl_pass_bytes"] += v.get("dl_pass", 0)
        slot["dl_drop_bytes"] += v.get("dl_drop", 0)
    # the throttle drops non-GBR at the QER; count drops on the dedicated bearers
    # (exclude the default bearer, which only spills excess and isn't the shaper)
    upf_drop_bytes = sum(s["dl_drop_bytes"] for c, s in upf_qer_class.items() if c != "default")
    air_loss_bytes = max(0.0, tc_d["sent_bytes"] - delivered_bytes)   # admitted by tc but lost on air
    # RELIABLE drop decomposition (offered cfg, iperf delivered, tc.sent on n3). n3
    # bytes are GTP-U encapsulated (~576B vs 512B app payload) -> de-encap to compare.
    # 3 parts that sum to offered: delivered / shaped-before-bottleneck (per-flow MBR
    # shaping incl. the throttle) / lost-at-bottleneck+air. Used for the report figure
    # because the per-QER DROPSTAT byte magnitudes are unreliable across many sessions.
    offered_bytes = offered["total_mbps"] * 1e6 / 8.0 * dur
    ENCAP = 512.0 / 576.0
    tc_sent_app = tc_d["sent_bytes"] * ENCAP
    admitted = min(tc_sent_app, offered_bytes)
    # exact 3-way split (sums to offered): total lost = offered - delivered; the part
    # shaped before the link (offered - admitted) is bounded by total_lost; the rest
    # is lost at the bottleneck/air. bottleneck_air is the exact remainder so the
    # decomposition reconciles to 0 despite the approximate de-encap factor.
    total_lost = max(0.0, offered_bytes - delivered_bytes)
    shaped_pre = min(max(0.0, offered_bytes - admitted), total_lost)
    bottleneck_air = total_lost - shaped_pre
    return dict(
        per_ue=per_ue, aggregate_ran_thr=ran, offered=offered,
        # Hidden drops: the kernel counts BOTH a full socket send buffer AND a tc queue
        # drop as a UDP SndbufError, so drops that never reached the queue are the
        # difference. A valid run has ~0; before the 2026-09-16 socket-buffer fix this
        # was ~45% of all traffic under congestion.
        tc=dict(rate_bps=tc_rate_bps, dur_s=dur, **tc_d,
                hidden_socket_drops_pkts=max(0, tc_d.get("upf_sndbuf_errors", 0) - tc_d.get("dropped_pkts", 0))),
        link_util=link_util,
        under_utilized=bool(link_util < UNDER_UTIL_THRESH) if link_util == link_util else False,
        upf_qer={str(q): v for q, v in upf_qer.items()},
        upf_qer_class=upf_qer_class,
        drop_attribution=dict(
            offered_bytes=offered_bytes,
            admitted_bytes=tc_d["sent_bytes"], tc_dropped_pkts=tc_d["dropped_pkts"],
            upf_qer_drop_bytes=upf_drop_bytes, upf_qer_drop_bytes_RAW_dropstat=upf_drop_bytes,
            air_loss_bytes=air_loss_bytes, delivered_bytes=delivered_bytes,
            admitted_to_link_bytes=admitted, shaped_pre_bottleneck_bytes=shaped_pre,
            bottleneck_air_bytes=bottleneck_air,
            reconcile_residual_bytes=offered_bytes - (delivered_bytes + shaped_pre + bottleneck_air)))


def avg_extras(extras):
    """Average per-rep extras (link_util, aggregate-RAN, tc, drop attribution);
    keep the raw per-rep extras for honest reporting."""
    if not extras:
        return {}
    ran = {k: mean([e["aggregate_ran_thr"][k] for e in extras]) for k in extras[0]["aggregate_ran_thr"]}
    lu = [e["link_util"] for e in extras if e["link_util"] == e["link_util"]]
    link_util = mean(lu) if lu else float("nan")
    da = {k: mean([e["drop_attribution"][k] for e in extras]) for k in extras[0]["drop_attribution"]}
    tcm = {k: mean([e["tc"][k] for e in extras]) for k in extras[0]["tc"]}
    # average per-class UPF QER pass/drop bytes across reps
    classes = set()
    for e in extras:
        classes |= set(e.get("upf_qer_class", {}))
    uqc = {cls: {kk: mean([e.get("upf_qer_class", {}).get(cls, {}).get(kk, 0) for e in extras])
                 for kk in ("dl_pass_bytes", "dl_drop_bytes")} for cls in classes}
    return dict(aggregate_ran_thr=ran, link_util=link_util,
                under_utilized=bool(link_util < UNDER_UTIL_THRESH) if link_util == link_util else False,
                offered=extras[0]["offered"], tc=tcm, drop_attribution=da, upf_qer_class=uqc,
                per_rep_extras=[{k: e.get(k) for k in ("per_ue", "aggregate_ran_thr", "link_util",
                                                       "under_utilized", "tc", "drop_attribution",
                                                       "upf_qer", "upf_qer_class")}
                                for e in extras])


def avg_aggs(aggs):
    """Average a list of per-class aggregate dicts (NaN-safe)."""
    out = {}
    for cls in ("voice", "gaming", "nongbr"):
        for key in ("thr_mbps", "loss_frac", "delay_ms", "tx_mbps"):
            vals = [a[cls].get(key, float("nan")) for a in aggs if a[cls].get(key, float("nan")) == a[cls].get(key, float("nan"))]  # drop NaN
            out.setdefault(cls, {})[key] = (mean(vals) if vals else float("nan"))
        out[cls]["n"] = aggs[0][cls]["n"] if aggs else 0
    return out


def pcf_applied(pcf, since_s):
    """Mean reduction the PCF actually applied in the last `since_s` (from RL_DECISION
    logs), + fraction of cycles where the agent answer was used. Tells us what the
    policy DID, independent of the iperf measurement noise."""
    rc, o, e = sh(f"kubectl logs -n {NS} {pcf} --since={int(since_s)}s 2>/dev/null "
                  f"| grep -F '[PCF][RL_DECISION]'")
    applied, agent_used, congs, confs = [], 0, [], []
    for ln in o.splitlines():
        kv = dict(p.split("=", 1) for p in ln.split() if "=" in p and p.count("=") == 1)
        try:
            applied.append(float(kv.get("applied", "nan")))
            if kv.get("src") == "agent" and kv.get("got_agent") == "1":
                agent_used += 1
            if "cong" in kv: congs.append(float(kv["cong"]))
            if "conf" in kv: confs.append(float(kv["conf"]))
        except ValueError:
            pass
    applied = [a for a in applied if a == a]
    # NWDAF inputs the PCF actually received this window (plan rev-2 §2: the heuristic's
    # behaviour must be explainable from its inputs; confidence is NOT assumed saturated)
    nwdaf = dict(cong=ci95(congs), conf=ci95(confs),
                 frac_conf_gt40=(sum(1 for c in confs if c > 40) / len(confs)) if confs else float("nan"))
    return (mean(applied) if applied else float("nan"),
            len(applied), (agent_used / len(applied) if applied else 0.0), nwdaf)


def discover_tunnels(ue, max_n=30):
    """Return the list of tunnel indices that actually FORWARD downlink data
    (some re-establish with an IP but no data path after a gNB/UE bounce). Probes
    each tunnel briefly against the known-good gaming server."""
    script = f"""
set -u
for t in $(seq 0 {max_n - 1}); do
  ip=$(ip -o -4 addr show uesimtun$t 2>/dev/null | awk '{{print $4}}' | cut -d/ -f1)
  [ -z "$ip" ] && continue
  cp=$((27000 + (t % 10)))
  bps=$(iperf3 --connect-timeout 2500 -c {SRV_IP} -B $ip -u -b 6M -l 512 -t 2 -p 27000 --cport $cp -R -J 2>/dev/null | jq -r '.end.sum.bits_per_second // 0' 2>/dev/null)
  awk "BEGIN{{exit !(${{bps:-0}} > 1000000)}}" && echo "OKTUN $t"
done
"""
    try:
        p = subprocess.run(["kubectl", "exec", "-i", "-n", NS, ue, "-c", "ue", "--", "bash", "-s"],
                           input=script, capture_output=True, text=True, timeout=360)
    except subprocess.TimeoutExpired as e:
        out = e.stdout.decode() if isinstance(e.stdout, bytes) else (e.stdout or "")
        return [int(ln.split()[1]) for ln in out.splitlines()
                if ln.startswith("OKTUN") and len(ln.split()) == 2]
    return [int(ln.split()[1]) for ln in p.stdout.splitlines()
            if ln.startswith("OKTUN") and len(ln.split()) == 2]


# --- Evaluation QoS-satisfaction metrics (computed from MEASURED KPIs and applied
# IDENTICALLY to all four policies to compare them — these are NOT the agent's
# training reward; the RL training reward lives in the simulator/env). Formulation
# follows TL-DIRP (IEEE OJ-COMS 2023): per-flow satisfaction s = min(goodput/target,
# PDB/delay, 1). goodput already discounts loss, so loss is NOT a separate term
# (avoids the double-count that floored the old metric to 0).
GBR_MBPS = {"voice": 0.064, "gaming": 10.0}     # guaranteed rate target (Mbps)
PDB_MS = {"voice": 100.0, "gaming": 50.0}       # packet-delay budget (one-way, ms); 5QI-1 = 100 ms (plan Table 2)
NONGBR_LOGUTIL_TARGET = 2.0                      # best-effort nominal target (Mbps), log-utility only


def flow_sat(cls, thr_mbps, delay_ms, target_mbps, tx_mbps=None):
    """Per-flow QoS satisfaction in [0,1] = min(goodput/target, PDB/delay, 1).
    `tx_mbps` (the flow's transmission rate) enables the plan §3.3 margin: the
    throughput target becomes min(tx, target), so an idle source that received
    everything it sent is not charged a phantom violation. tx_mbps=None reproduces
    the old target-only margin exactly."""
    if thr_mbps != thr_mbps:
        return float("nan")
    if tx_mbps is not None and tx_mbps == tx_mbps:
        target_mbps = min(tx_mbps, target_mbps)
    s_thr = min(thr_mbps / target_mbps, 1.0) if target_mbps > 0 else 1.0
    s_del = (min(PDB_MS[cls] / delay_ms, 1.0)
             if (cls in PDB_MS and delay_ms == delay_ms and delay_ms > 0) else 1.0)
    return max(0.0, min(s_thr, s_del))


# Convex protection score: strict exponential SLA score. With x = target/measured
# (x>1 == SLA violated), s(x)=1 when the GBR is met and decays exponentially once
# violated. We use the [0,1]-bounded, continuous form (e^{-k(x-1)}); the user's
# written form had a -1 offset that made it discontinuous/negative, which yields
# illogical aggregate numbers — bounded is interpretable as a graded per-method score.
# k tunes penalty steepness (smaller k = more graded spread across methods).
SLA_K = 0.5


def convex_sla_score(thr_mbps, target_mbps, k=SLA_K):
    import math
    if thr_mbps != thr_mbps or target_mbps <= 0:
        return float("nan")
    if thr_mbps <= 0:
        return 0.0
    x = target_mbps / thr_mbps
    return 1.0 if x <= 1.0 else math.exp(-k * (x - 1.0))


def score(agg):
    """QoS-satisfaction evaluation metrics for one aggregated run (all policies):
      sla_maxmin   : max-min fairness over the GBR flows {voice, gaming}
                     = min(s_voice, s_gaming)  (TL-DIRP max-min reward). The headline
                     GBR-protection metric: high iff the worst GBR flow is well served.
      gaming_sat   : the protected gaming flow's satisfaction alone.
      log_utility  : (1/N) Σ log2(s_n + 1) over voice/gaming/best-effort (TL-DIRP
                     log-utility reward): always >=0, rewards aggregate efficiency.
      score_concave/score_convex : concave (sqrt, generous) / convex (square, strict)
                     UTILITY of the gaming satisfaction — robustness check that the
                     ordering does not depend on how partial protection is credited.
      sla_rate     : fraction of flows meeting their strict (binary) SLA."""
    import math
    txv, txg = agg["voice"].get("tx_mbps"), agg["gaming"].get("tx_mbps")
    sv = flow_sat("voice",  agg["voice"]["thr_mbps"],  agg["voice"]["delay_ms"],  GBR_MBPS["voice"],  txv)
    sg = flow_sat("gaming", agg["gaming"]["thr_mbps"], agg["gaming"]["delay_ms"], GBR_MBPS["gaming"], txg)
    # OLD margin (delivered / target, no demand conditioning) kept side by side so every
    # run is scored twice on the same traces — plan §1.9 (E2) measures the gap directly.
    sv_old = flow_sat("voice",  agg["voice"]["thr_mbps"],  agg["voice"]["delay_ms"],  GBR_MBPS["voice"])
    sg_old = flow_sat("gaming", agg["gaming"]["thr_mbps"], agg["gaming"]["delay_ms"], GBR_MBPS["gaming"])
    sn = min(agg["nongbr"]["thr_mbps"] / NONGBR_LOGUTIL_TARGET, 1.0) if agg["nongbr"]["thr_mbps"] == agg["nongbr"]["thr_mbps"] else 0.0
    sla_maxmin = min(sv, sg)
    log_utility = (math.log2(sv + 1) + math.log2(sg + 1) + math.log2(sn + 1)) / 3.0
    score_concave = sg ** 0.5
    # convex protection score: strict exponential SLA score on the protected GBR flows
    # (min over voice+gaming so a violated GBR flow drives it down). Headline metric.
    score_convex = min(convex_sla_score(agg["voice"]["thr_mbps"],  GBR_MBPS["voice"]),
                       convex_sla_score(agg["gaming"]["thr_mbps"], GBR_MBPS["gaming"]))
    fin = {
        "voice":  dict(delay_ms=agg["voice"]["delay_ms"],  loss_frac=agg["voice"]["loss_frac"],  thr_mbps=agg["voice"]["thr_mbps"],  tx_mbps=agg["voice"].get("tx_mbps", float("nan"))),
        "gaming": dict(delay_ms=agg["gaming"]["delay_ms"], loss_frac=agg["gaming"]["loss_frac"], thr_mbps=agg["gaming"]["thr_mbps"], tx_mbps=agg["gaming"].get("tx_mbps", float("nan"))),
        "nongbr": dict(thr_mbps=agg["nongbr"]["thr_mbps"], tx_mbps=agg["nongbr"].get("tx_mbps", float("nan"))),
    }
    ok = {f: sla.sla_ok(f, **kw) for f, kw in fin.items()}
    return dict(sla_maxmin=sla_maxmin, gaming_sat=sg, voice_sat=sv, log_utility=log_utility,
                sla_maxmin_old=min(sv_old, sg_old), gaming_sat_old=sg_old, voice_sat_old=sv_old,
                score_concave=score_concave, score_convex=score_convex,
                sla_rate=sla.sla_satisfaction_rate(ok), per_flow_ok=ok)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--scenarios", type=int, nargs="+", default=[3, 5, 30])
    ap.add_argument("--policies", nargs="+", default=POLICIES)
    ap.add_argument("--tc", default=None, help="override tc rate for ALL scenarios (e.g. 10mbit)")
    ap.add_argument("--vbw", default=None, help="override per-UE voice offered rate (e.g. 120K)")
    ap.add_argument("--gbw", default=None, help="override per-UE gaming offered rate (e.g. 8M, or per-UE list 5M,30M)")
    ap.add_argument("--nbw", default=None, help="override per-UE non-GBR offered rate (e.g. 20M, or per-UE list 5M,40M)")
    ap.add_argument("--queue", choices=["strict2", "rr3", "rr3fifo"], default="strict2",
                    help="n3 queue design. strict2 (default): two queues, strict priority, best-effort borrows first. "
                         "rr3: separate voice/gaming/best-effort queues, round robin across them and per-flow "
                         "round robin inside each. rr3fifo: rr3 but one shared first-in-first-out queue per class "
                         "(isolates what per-flow round robin adds)")
    ap.add_argument("--rr-weights", type=float, nargs=3, default=[1.0, 1.0, 1.0], metavar=("VOICE", "GAMING", "BE"),
                    help="rr3 round-robin weight per class (share of the link when all are backlogged)")
    ap.add_argument("--rr-limits", type=int, nargs=3, default=[128, 128, 1500], metavar=("VOICE", "GAMING", "BE"),
                    help="rr3 total buffer per class in packets, split evenly across the class's flows")
    ap.add_argument("--dur", type=int, default=60)
    ap.add_argument("--tail", type=int, default=0,
                    help="measure only the last N s (converged window) — for the UPF agent's warm-up")
    ap.add_argument("--reps", type=int, default=5, help="repetitions per policy; plan §1.2 requires >=5, reported as mean +/- 95%% CI")
    ap.add_argument("--tunnels", default=None, help="explicit working tunnel indices, e.g. '0 1 4 5'; default auto-discover")
    ap.add_argument("--out", default="sla_compare_testbed")
    ap.add_argument("--sweep", default=None, help="plan sweep A|A2|B|C|D|E1|E2 (overrides --scenarios; points from sweeps.py)")
    ap.add_argument("--values", type=float, nargs="+", default=None, help="subset of the sweep's values, e.g. --sweep A --values 1.0 1.2")
    ap.add_argument("--anchor-rho", type=float, default=None, help=f"anchor rho defining C_B for B/C/E1/E2 (default {sweeps.ANCHOR_RHO})")
    args = ap.parse_args()
    for pol in args.policies:          # fail fast on a typo BEFORE touching the cluster
        _policy_mode(pol)

    ue = pod(label="app=ueransim,component=ue")
    upf = pod(label="nf=upf2") or pod(name_sub="upf2")
    rls = pod(name_sub="rl-policy-server")
    pcf = pod(label="nf=pcf") or pod(name_sub="open5gs-pcf")
    if not (ue and upf and rls):
        sys.exit(f"missing pods: ue={ue} upf={upf} rls={rls}")

    if args.tunnels:
        work = [int(x) for x in args.tunnels.split()]
    else:
        print("discovering working tunnels (some re-establish without a data path)...")
        work = discover_tunnels(ue)
    print(f"ue={ue}\nupf={upf}\nrls={rls}\npcf={pcf}\nworking tunnels ({len(work)}): {work}\n")
    images, rev = image_tags(), git_rev()
    if len(work) < 3:
        sys.exit(f"only {len(work)} working tunnels — need >=3. Bounce the UE/gNB and retry.")

    results = {}
    if args.sweep:
        anchor = args.anchor_rho or sweeps.ANCHOR_RHO
        pts = sweeps.sweep_points(args.sweep, args.values, anchor)
        scen_items = [(sweeps.to_testbed_cfg(pt)["label"], dict(sweeps.to_testbed_cfg(pt), point=sweeps.manifest(pt)))
                      for pt in pts]
        print(f"sweep {args.sweep.upper()} (plan §{sweeps.PLAN_SECTION[args.sweep.upper()]}), "
              f"C_B={sweeps.anchor_capacity(anchor):.2f} Mbps: {[lab for lab, _ in scen_items]}")
    else:
        scen_items = [(sc, SCENARIOS[sc]) for sc in args.scenarios]
    for sc, cfg in scen_items:
        if any(v < 1.0 for v in cfg.get("duty", {}).values()):
            sys.exit(f"[{sc}] ON/OFF (duty-cycle) traffic generation is not implemented yet "
                     f"(NEXT_PHASE_TODO item B10); E1/E2 points cannot run.")
        nv, ng, nn = cfg["split"]
        # cap the scenario to available working tunnels, keeping even-thirds shape
        if nv + ng + nn > len(work):
            third = len(work) // 3
            nv, ng, nn = third, third, len(work) - 2 * third
            print(f"[scenario {sc}] capped to {nv+ng+nn} UE (only {len(work)} tunnels work): {nv}/{ng}/{nn}")
        tuns = work[:nv + ng + nn]
        voice_ips = ue_ips(ue, tuns[:nv])
        gaming_ips = ue_ips(ue, tuns[nv:nv + ng])
        be_ips = ue_ips(ue, tuns[nv + ng:nv + ng + nn])
        gbr_ips = voice_ips + gaming_ips       # strict2: voice+gaming share the low-latency GBR class
        rr_weights = dict(zip(("voice", "gaming", "be"), args.rr_weights))
        rr_limits = dict(zip(("voice", "gaming", "be"), args.rr_limits))

        def apply_tc():
            return set_tc(upf, tc_rate, gbr_ips, queue=args.queue, voice_ips=voice_ips, gaming_ips=gaming_ips,
                          be_ips=be_ips, rr_weights=rr_weights, rr_limits=rr_limits)

        vbw, gbw, nbw = cfg["bw"]
        if args.vbw: vbw = args.vbw
        if args.gbw: gbw = args.gbw
        if args.nbw: nbw = args.nbw
        tc_rate = args.tc or cfg["tc"]
        tx_per_ue = {"voice": _offered_mbps(vbw), "gaming": _offered_mbps(gbw), "nongbr": _offered_mbps(nbw)}
        # provisioned BE MBR the policies scale (plan rev-2 §1.2: = peak tx at this point). Must
        # match what the subscriber DB holds for the BE bearer (scripts/rl/provision_be_mbr.sh).
        be_mbr = float(cfg.get("be_mbr_mbps", QOS_CONFIG["nongbr"]["mbr_dl_mbps"]))
        qos_cfg = {c: dict(QOS_CONFIG[c]) for c in QOS_CONFIG}
        qos_cfg["nongbr"]["mbr_dl_mbps"] = be_mbr
        print(f"\n########## SCENARIO {sc} UE  (voice={nv} gaming={ng} nongbr={nn}, tc={tc_rate}) ##########")
        tcout = apply_tc()
        print(f"tc [{args.queue}]: {tcout.splitlines()[0] if tcout else '(set)'} | "
              f"voice IPs={voice_ips} gaming IPs={gaming_ips} best-effort IPs={be_ips}")
        results[sc] = {}
        for pol in args.policies:
            pcf = ensure_loop(pcf, ue, work)   # keep NWDAF->PCF actuation live for THIS policy's reps
            apply_tc()                         # RE-ASSERT tc every policy: a UPF restart (OOM) mid-scenario
                                                # resets n3 tc to the configmap default and silently breaks the
                                                # bottleneck (util>1). Re-applying here keeps enforcement correct.
            _clean_iperf(ue)                    # clear lingering verify-load flows before the reps
            cmap = qfi_class_map(upf)           # runtime QFI->class (changes per bounce)
            mode, model, rate = _policy_mode(pol)
            print(f"\n--- {pol}: server -> {set_server_mode(rls, mode, model, rate)}  ({args.reps} reps x {args.dur}s)  qfi_map={cmap}")
            time.sleep(2)
            aggs, reds, extras, nwdafs = [], [], [], []
            tc_rate_bps = _tc_rate_bps(tc_rate)
            # collect args.reps GOOD reps; a rep that returns no flows OR ~zero
            # aggregate RAN (a transient PC2/iperf failure) is DISCARDED + retried
            # so a flaky rep never pollutes the average. Cap total attempts.
            MIN_GOOD_RAN = 0.5   # Mbps; below this the whole rep clearly failed
            rep = 0; attempts = 0; max_attempts = args.reps + 4
            while len(aggs) < args.reps and attempts < max_attempts:
                attempts += 1
                meas_dur = args.tail if args.tail else args.dur     # tc-window duration
                flows, rtt, tc_d, out, err = run_one(ue, upf, nv, ng, nn, vbw, gbw, nbw, args.dur, tuns, tail=args.tail)
                a = aggregate(flows, rtt, tx_per_ue) if flows else None
                ex = (rep_extras(flows, (nv, ng, nn), tc_d, upf_qer_dropstat(upf, meas_dur + 6),
                                 (vbw, gbw, nbw), tc_rate_bps, meas_dur, cmap) if flows else None)
                ran_tot = ex["aggregate_ran_thr"]["total_mbps"] if ex else 0.0
                util = ex["link_util"] if ex else float("nan")
                if (not flows) or ran_tot < MIN_GOOD_RAN:
                    print(f"    attempt{attempts}: [WARN] failed rep (flows={len(flows) if flows else 0} "
                          f"RAN={ran_tot:.1f}M) -> discard+retry. stderr:", (err or '')[:120])
                    _clean_iperf(ue); pcf = ensure_loop(pcf, ue, work); continue
                if util == util and util > 1.05:
                    # tc forwarded MORE than its configured rate => the bottleneck was reset
                    # (UPF restart/OOM). Re-assert tc and redo the rep; never record un-enforced data.
                    print(f"    attempt{attempts}: [WARN] util={util:.2f}>1 (tc not enforcing — UPF likely restarted) "
                          f"-> re-assert tc + discard+retry")
                    apply_tc(); _clean_iperf(ue); pcf = ensure_loop(pcf, ue, work); continue
                red_mean, red_n, agent_frac, nwdaf = pcf_applied(pcf, meas_dur + 6)
                aggs.append(a); reds.append((red_mean, agent_frac)); extras.append(ex); nwdafs.append(nwdaf)
                print(f"    rep{rep}: g_thr={a['gaming']['thr_mbps']:.2f}M g_loss={a['gaming']['loss_frac']*100:.0f}% "
                      f"n_thr={a['nongbr']['thr_mbps']:.2f}M RAN={ran_tot:.1f}M "
                      f"util={ex['link_util']:.2f} applied~{red_mean:.2f}")
                hid_ = ex["tc"]["hidden_socket_drops_pkts"]
                if hid_ > 0.01 * max(1.0, ex["tc"].get("sent_pkts", 0)):
                    print(f"          [WARN] {hid_:.0f} packets dropped at the UPF socket BEFORE the tc queue "
                          f"(>1% of sent) — the configured queue is not what dropped them; check net.core.wmem_default")
                for cls_, b_ in (("voice", vbw), ("gaming", gbw), ("nongbr", nbw)):
                    if "," in str(b_):             # per-UE rates differ: show each flow's outcome
                        rows_ = ", ".join(f"{r_['thr_mbps']:.2f}M/{r_['loss_frac']*100:.0f}%"
                                          for r_ in sorted(ex["per_ue"][cls_], key=lambda r_: r_["idx"]))
                        print(f"          {cls_} per flow (sent {b_}): {rows_}")
                rep += 1
            if not aggs:
                print("    [WARN] all reps failed"); continue
            agg = avg_aggs(aggs)
            red_vals = [r[0] for r in reds if r[0] == r[0]]
            applied_mean = mean(red_vals) if red_vals else float("nan")
            agent_frac_mean = mean([r[1] for r in reds]) if reds else 0.0
            sc_m = score(agg)
            ex_avg = avg_extras(extras)
            # plan §1.2: >=5 reps, mean +/- 95% CI. Score EVERY rep (not only the mean agg)
            # so the CI of each score is real, then summarise per metric.
            per_rep_scores = [score(a) for a in aggs]
            score_stats = {k: ci95([s_[k] for s_ in per_rep_scores]) for k in SCORE_KEYS}
            kpi_stats = {c: {k: ci95([a[c][k] for a in aggs]) for k in ("thr_mbps", "loss_frac", "delay_ms")}
                         for c in ("voice", "gaming", "nongbr")}
            link_util_stats = ci95([e["link_util"] for e in extras])
            tc_verified = all(e["link_util"] == e["link_util"] and e["link_util"] <= 1.05 for e in extras)
            cap_mbps = tc_rate_bps / 1e6
            run_manifest = dict(
                label=str(sc), policy=pol, policy_def=_policy_def(pol), model=model,
                mix=dict(voice=nv, gaming=ng, nongbr=nn), tx_per_ue_mbps=tx_per_ue, capacity_mbps=cap_mbps,
                # recompute from what ACTUALLY ran whenever the link or any rate was overridden
                rho=(sum(sum(_per_ue_rates(b, n_)) for b, n_ in ((vbw, nv), (gbw, ng), (nbw, nn))) / cap_mbps
                     if (args.tc or args.vbw or args.gbw or args.nbw) else
                     cfg.get("rho", sweeps.rho(cap_mbps, (nv, ng, nn), tx_per_ue))),
                gbr_share=(sweeps.gbr_share(cap_mbps, (nv, ng, nn)) if args.tc else
                           cfg.get("gbr_share", sweeps.gbr_share(cap_mbps, (nv, ng, nn)))),
                nominal_rho=cfg.get("rho"),
                sweep=cfg.get("sweep"), value=cfg.get("value"), plan_section=cfg.get("plan_section"),
                point=cfg.get("point"), dur_s=args.dur, tail_s=args.tail,
                reps_good=len(aggs), reps_attempted=attempts, tc_verified=tc_verified,
                tunnels=tuns, qfi_map=cmap, images=images, git_rev=rev,
                pdb_ms=PDB_MS, gbr_mbps=GBR_MBPS, be_mbr_mbps=be_mbr,
                queue=dict(design=args.queue,
                           weights=rr_weights if args.queue != "strict2" else None,
                           limits_total_pkts=rr_limits if args.queue != "strict2" else {"gbr": 128, "be": 1500},
                           flows=dict(voice=len(voice_ips), gaming=len(gaming_ips), be=len(be_ips))),
                tx_per_ue_list_mbps={c: _per_ue_rates(b, n) for c, b, n in
                                     (("voice", vbw, nv), ("gaming", gbw, ng), ("nongbr", nbw, nn))},
                heuristic_can_bind=bool(0.70 * be_mbr < tx_per_ue["nongbr"]),
                nwdaf_inputs=dict(cong_mean=ci95([n_["cong"]["mean"] for n_ in nwdafs]),
                                  conf_mean=ci95([n_["conf"]["mean"] for n_ in nwdafs]),
                                  frac_conf_gt40=ci95([n_["frac_conf_gt40"] for n_ in nwdafs]),
                                  per_rep=nwdafs),
                margin="delivered / min(transmission rate, target) (plan §3.3); *_old = delivered / target",
                timestamp_utc=time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()))
            qcfg = {c: dict(qos_cfg[c],
                            effective_mbr_dl_mbps=(qos_cfg[c]["mbr_dl_mbps"] * applied_mean
                                                   if c == "nongbr" and applied_mean == applied_mean
                                                   else qos_cfg[c]["mbr_dl_mbps"]))
                    for c in ("voice", "gaming", "nongbr")}
            # physical 3-sink drop attribution (QER per-flow MBR -> tc bottleneck -> air)
            meas_dur = args.tail if args.tail else args.dur
            ex_avg["drop_attribution"].update(
                stage_drops(ex_avg["offered"], qcfg, ex_avg["tc"]["sent_bytes"],
                            ex_avg["aggregate_ran_thr"]["total_mbps"] * 1e6 / 8.0 * meas_dur, meas_dur))
            results[sc][pol] = dict(agg=agg,
                                    per_rep_scores=per_rep_scores, score_stats=score_stats, kpi_stats=kpi_stats,
                                    link_util_stats=link_util_stats, manifest=run_manifest,
                                    sla_maxmin_old=sc_m["sla_maxmin_old"], gaming_sat_old=sc_m["gaming_sat_old"],
                                    voice_sat_old=sc_m["voice_sat_old"],
                                    sla_maxmin=sc_m["sla_maxmin"], gaming_sat=sc_m["gaming_sat"],
                                    voice_sat=sc_m["voice_sat"], log_utility=sc_m["log_utility"],
                                    score_concave=sc_m["score_concave"], score_convex=sc_m["score_convex"],
                                    sla_rate=sc_m["sla_rate"], per_flow_ok=sc_m["per_flow_ok"], reps=len(aggs),
                                    applied_reduction=applied_mean, agent_frac=agent_frac_mean,
                                    qer_config=qcfg,
                                    per_rep=[{c: aa[c] for c in ("voice", "gaming", "nongbr")} for aa in aggs],
                                    per_rep_applied=[r[0] for r in reds],
                                    **ex_avg)
            ut = ex_avg["link_util"]
            print(f"  AVG({len(aggs)}): gaming {agg['gaming']['thr_mbps']:.2f}M loss {agg['gaming']['loss_frac']*100:.1f}% | "
                  f"nongbr {agg['nongbr']['thr_mbps']:.2f}M | RAN {ex_avg['aggregate_ran_thr']['total_mbps']:.1f}M | "
                  f"util {ut:.2f}{' [UNDER-UTILIZED]' if ex_avg['under_utilized'] else ''} | applied~{applied_mean:.2f}")
            print(f"  SLA-maxmin={sc_m['sla_maxmin']:.3f} (old-margin {sc_m['sla_maxmin_old']:.3f}) gaming_sat={sc_m['gaming_sat']:.3f} "
                  f"log-util={sc_m['log_utility']:.3f} | concave={sc_m['score_concave']:.3f} convex={sc_m['score_convex']:.3f}")
            print(f"  95% CI (n={len(aggs)}): gaming thr +/-{kpi_stats['gaming']['thr_mbps']['ci95']:.2f}M  "
                  f"maxmin +/-{score_stats['sla_maxmin']['ci95']:.3f}  util +/-{link_util_stats['ci95']:.3f}  "
                  f"tc_verified={tc_verified}  rho={run_manifest['rho']:.2f} gbr_share={run_manifest['gbr_share']:.2f}")

    os.makedirs(args.out, exist_ok=True)
    jpath = os.path.join(args.out, "testbed_results.json")
    with open(jpath, "w") as f:
        json.dump(results, f, indent=2)
    for sc, byp in results.items():                       # one manifest file per (point, policy)
        for pol, r in byp.items():
            with open(os.path.join(args.out, f"manifest_{sc}_{pol}.json"), "w") as f:
                json.dump(r["manifest"], f, indent=2)
    print_tables(results)
    print(f"\nsaved -> {jpath}")


def print_tables(results):
    for sc, byp in results.items():
        print(f"\n================ POINT {sc} — comparison ================")
        hdr = ["policy", "applied", "g_thr", "g_loss", "n_thr", "RAN", "util", "maxmin", "mm_old", "g_sat", "logU"]
        print(" ".join(f"{h:>10s}" for h in hdr))
        for pol, r in byp.items():
            a = r["agg"]
            ran = r.get("aggregate_ran_thr", {}).get("total_mbps", float("nan"))
            util = r.get("link_util", float("nan"))
            uflag = "*" if r.get("under_utilized") else ""
            row = [pol, f"{r.get('applied_reduction', float('nan')):.2f}",
                   f"{a['gaming']['thr_mbps']:.2f}", f"{a['gaming']['loss_frac']*100:.1f}",
                   f"{a['nongbr']['thr_mbps']:.2f}", f"{ran:.1f}", f"{util:.2f}{uflag}",
                   f"{r['sla_maxmin']:.2f}", f"{r.get('sla_maxmin_old', float('nan')):.2f}",
                   f"{r['gaming_sat']:.2f}", f"{r['log_utility']:.2f}"]
            print(" ".join(f"{c:>10s}" for c in row))
        print("  (util '*' = link under-utilized: RL left capacity on the table)")


if __name__ == "__main__":
    main()
