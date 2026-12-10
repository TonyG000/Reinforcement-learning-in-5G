#!/usr/bin/env python3
"""
testbed_controller.py — CLOSED-LOOP admission control on the real UPF: every 5 s a policy reads the N3 and
ogstun counters, builds the same observation the simulator's environment uses, and re-programs the best-effort
admission stage (ogstun HTB/police tree) live.

Policies: none | best_fixed (0.5 x residual, shape, 1.2 s) | feedback_shape (EyeQ-style limiter + shaping) |
          agent (the PPO policy trained in the simulator, scripts/rl/ppo_admission.zip) | oracle (grid knobs)
Cells:    onoff   two best-effort UEs bursting in phase (40 Mbps 1 s on / 1 s off)
          netflix two best-effort UEs replaying two real Netflix sessions (5G dataset) scaled to 20 Mbps mean
Both at the balanced 1:2:2 mix, rho 1.4 (tc 45.8 Mbit), static PCF policy.

Observation on hardware (approximating the simulator's): gaming delivered/demanded and loss from N3 per-flow
counters (demanded = what reached N3), gaming RTT/PDB from the class backlog / service rate, burstiness from
1 s counter bins (the simulator uses 100 ms bins), best-effort offered from the ogstun stage's sent + dropped,
delivered from N3, admission-drop and queue-drop shares, class backlog fractions.

    python3 scripts/rl/testbed_controller.py --cells onoff netflix --policies none best_fixed feedback_shape agent --reps 2
Writes sla_compare_rr3/closed_loop/closed_loop.json
"""
import argparse, json, os, sys, threading, time

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, "..", ".."))
sys.path.insert(0, HERE)
os.environ.setdefault("OMP_NUM_THREADS", "1")
import numpy as np
import testbed_eval as t
import sla
from admission import Cell, AdmissionConfig, trace_library
from admission_env import FeedbackPolicy, FixedPolicy, AgentPolicy, observe, admission_to_action, action_to_admission, run_policy
from admission_testbed import OgstunAdmission, N3Colour
from test_admission_police import run_onoff_flows

PERIOD = 5.0
GAMING_BUF_PKTS = 128
PKT_WIRE = 576


def counters(upf, og):
    tc = t.tc_stats(upf)
    st = og.stats() if og.cfg else {}
    return dict(t=time.time(), tc=tc, stage=st)


def make_row(cell, prev, cur, prev_bins, ips):
    """One decision window's statistics in the simulator's row format, from counter deltas."""
    dt = max(1e-3, cur["t"] - prev["t"])
    tc0, tc1 = prev["tc"], cur["tc"]
    d = lambda k: max(0, tc1.get(k, 0) - tc0.get(k, 0))
    ng, nn = cell.mix[1], cell.mix[2]
    g_sent = sum(d(f"gaming_f{j}_sent_bytes") for j in range(1, ng + 1)) * 8 / 1e6 / dt          # wire Mbps
    g_drop = sum(d(f"gaming_f{j}_dropped_pkts") for j in range(1, ng + 1)) * PKT_WIRE * 8 / 1e6 / dt
    g_thr = g_sent * 512 / 576
    g_dem = (g_sent + g_drop) * 512 / 576
    g_loss = g_drop / max(1e-9, g_sent + g_drop)
    g_backlog = tc1.get("gaming_backlog_pkts", 0)
    g_delay = 1.5 + 1000.0 * g_backlog * PKT_WIRE * 8 / 1e6 / max(1e-3, g_sent)
    b_sent = sum(d(f"be_f{j}_sent_bytes") for j in range(1, nn + 1)) * 8 / 1e6 / dt * 512 / 576
    b_qdrop = sum(d(f"be_f{j}_dropped_pkts") for j in range(1, nn + 1)) * PKT_WIRE * 8 / 1e6 / dt * 512 / 576
    st0, st1 = prev["stage"], cur["stage"]
    def sd(ip, k):
        return max(0, st1.get(ip, {}).get(k, 0) - st0.get(ip, {}).get(k, 0))
    stage_sent = sum(sd(ip, "sent_pkts") for ip in ips) * 540 * 8 / 1e6 / dt * 512 / 540
    stage_drop = sum(sd(ip, "dropped_pkts") for ip in ips) * 540 * 8 / 1e6 / dt * 512 / 540
    b_offered = (stage_sent + stage_drop) if (stage_sent + stage_drop) > 0 else (b_sent + b_qdrop)
    # burstiness from 1 s bins collected during the window
    def p2m(bins):
        return float(max(bins) / np.mean(bins)) if bins and np.mean(bins) > 1e-9 else 1.0
    row = {
        "gaming": dict(tx_mbps=g_dem, thr_mbps=g_thr, loss_frac=g_loss, delay_ms=g_delay, n=ng, peak_to_mean=p2m(prev_bins.get("gaming", []))),
        "voice": dict(tx_mbps=0.12, thr_mbps=0.12, loss_frac=0.0, delay_ms=1.5, n=1),
        "nongbr": dict(tx_mbps=b_offered, thr_mbps=b_sent, loss_frac=(1 - b_sent / b_offered) if b_offered > 1e-9 else 0.0,
                       drop_admission_frac=stage_drop / max(1e-9, b_offered), drop_queue_frac=b_qdrop / max(1e-9, b_offered),
                       delay_ms=1.5, n=nn, peak_to_mean=p2m(prev_bins.get("nongbr", []))),
        "backlog_frac": {"gaming": min(1.0, g_backlog / GAMING_BUF_PKTS), "be": min(1.0, tc1.get("be_backlog_pkts", 0) / 1500.0), "voice": 0.0},
    }
    p = sla.DEFAULT_PROFILES["gaming"]
    row["gbr_score"] = min(sla.m_delay(g_delay, p.pdb_ms), sla.m_drop(g_loss, p.loss_tol), sla.m_thr(g_thr / ng, p.gbr_mbps, g_dem / ng))
    row["be_frac"] = b_sent / b_offered if b_offered > 1e-9 else 1.0
    return row


def apply_policy(og, ips, adm: AdmissionConfig):
    if adm.rate_mbps is None:
        og.clear()
        return dict(mode="none")
    cfg = {ip: dict(mode="shape" if adm.excess == "shape" else "police", rate_mbps=max(0.05, adm.rate_mbps),
                    depth_s=min(adm.depth_s, 0.05) if adm.excess == "shape" else adm.depth_s, shaper_s=adm.shaper_s) for ip in ips}
    og.apply(cfg)
    return dict(mode=cfg[ips[0]]["mode"], rate_mbps=cfg[ips[0]]["rate_mbps"], depth_s=cfg[ips[0]]["depth_s"])


def run_case(cell, be_kind, policy_name, model, ue, upf, tuns, ips, og, dur, rep, sched, model2=None, n3c=None):
    per_ue = cell.residual_mbps() / cell.mix[2]
    fixed_stage = False
    if policy_name == "none":
        pol = FixedPolicy(None)
    elif policy_name == "best_fixed":
        pol = FixedPolicy(0.5, 1.2, "shape")
    elif policy_name == "feedback_shape":
        pol = FeedbackPolicy(excess="shape")
    elif policy_name == "agent":
        pol = AgentPolicy(model)
    elif policy_name == "agent2":                       # the loss-floor-randomised agent
        pol = AgentPolicy(model2)
    elif policy_name == "yellow_fixed":                 # no controller at all: the yellow tier on n3, set once
        pol = FixedPolicy(None)
        fixed_stage = True
    else:
        raise ValueError(policy_name)
    pol.reset(cell)
    og.clear()
    if n3c is not None:
        n3c.clear()
    if fixed_stage:
        n3c.apply(ips, 0.5 * per_ue, 0.01, excess="shape", shaper_s=1.0)
    t._clean_iperf(ue)
    holder = {}
    th = threading.Thread(target=lambda: holder.update(r=t.run_one(ue, upf, 1, 2, 0, "120K", "12M", "20M", dur, tuns)))
    th.start()
    time.sleep(2.0)
    gen = threading.Thread(target=lambda: holder.update(be=run_onoff_flows(
        ue, ips, dur - 8, offsets=[0.0] * len(ips), on_rate=40.0, on_s=1.0, off_s=1.0, schedules=sched)))
    gen.start()
    time.sleep(1.5)
    log = []
    prev = counters(upf, og)
    bins = {"gaming": [], "nongbr": []}
    last1 = prev
    t_end = time.time() + dur - 6
    k = 0
    while time.time() < t_end:
        # 1 s bins for burstiness, decision every PERIOD
        time.sleep(1.0)
        cur1 = counters(upf, og)
        dt1 = max(1e-3, cur1["t"] - last1["t"])
        bins["gaming"].append(sum(max(0, cur1["tc"].get(f"gaming_f{j}_sent_bytes", 0) - last1["tc"].get(f"gaming_f{j}_sent_bytes", 0)) for j in (1, 2)) / dt1)
        st0, st1 = last1["stage"], cur1["stage"]
        if st1:
            bins["nongbr"].append(sum(max(0, st1.get(ip, {}).get("sent_pkts", 0) + st1.get(ip, {}).get("dropped_pkts", 0)
                                          - st0.get(ip, {}).get("sent_pkts", 0) - st0.get(ip, {}).get("dropped_pkts", 0)) for ip in ips) / dt1)
        else:
            bins["nongbr"].append(sum(max(0, cur1["tc"].get(f"be_f{j}_sent_bytes", 0) - last1["tc"].get(f"be_f{j}_sent_bytes", 0)) for j in (1, 2)) / dt1)
        last1 = cur1
        if cur1["t"] - prev["t"] >= PERIOD - 0.3:
            row = make_row(cell, prev, cur1, bins, ips)
            adm = pol.act(cell, row)
            applied = dict(mode="yellow_fixed", rate_mbps=0.5 * per_ue, depth_s=0.01) if fixed_stage else apply_policy(og, ips, adm)
            log.append(dict(t=round(cur1["t"], 1), k=k, gbr_score=row["gbr_score"], be_frac=row["be_frac"],
                            gaming_loss=row["gaming"]["loss_frac"], gaming_thr=row["gaming"]["thr_mbps"], gaming_delay=row["gaming"]["delay_ms"],
                            be_offered=row["nongbr"]["tx_mbps"], be_thr=row["nongbr"]["thr_mbps"], applied=applied))
            prev = counters(upf, og)
            bins = {"gaming": [], "nongbr": []}
            k += 1
    gen.join()
    th.join()
    og.clear()
    if n3c is not None:
        n3c.clear()
    flows, rtt, tcd, out, err = holder["r"]
    g = [(thr, loss) for cls, idx, thr, loss in flows if cls == "gaming"]
    be = holder["be"]
    sent = sum(x["sent_bytes"] for x in be); recv = sum(x["recv_bytes"] for x in be)
    return dict(policy=policy_name, cell=be_kind, rep=rep, decisions=log,
                gaming_thr=float(np.mean([x[0] for x in g])), gaming_loss=float(np.mean([x[1] for x in g])) / 100,
                gaming_rtt=float(rtt.get("gaming", float("nan"))), be_goodput=recv * 8 / 1e6 / (dur - 8),
                be_frac=recv / sent if sent else float("nan"), hidden=tcd.get("hidden_socket_drops_pkts"))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--cells", nargs="+", default=["onoff", "netflix"])
    ap.add_argument("--policies", nargs="+", default=["none", "best_fixed", "feedback_shape", "agent"])
    ap.add_argument("--reps", type=int, default=2)
    ap.add_argument("--dur", type=int, default=65)
    ap.add_argument("--model", default=os.path.join(HERE, "ppo_admission.zip"))
    ap.add_argument("--model2", default=os.path.join(HERE, "ppo_admission_lf.zip"), help="policy agent2")
    ap.add_argument("--out", default=os.path.join(ROOT, "sla_compare_rr3", "closed_loop"))
    a = ap.parse_args()
    from stable_baselines3 import PPO
    model = PPO.load(a.model, device="cpu")
    model2 = PPO.load(a.model2, device="cpu") if os.path.exists(a.model2) else None
    ue = t.pod(label="app=ueransim,component=ue"); upf = t.pod(label="nf=upf2") or t.pod(name_sub="upf2")
    rls = t.pod(name_sub="rl-policy-server")
    tuns = t.discover_tunnels(ue)[:5]
    ips = {"voice": t.ue_ips(ue, tuns[:1]), "gaming": t.ue_ips(ue, tuns[1:3]), "be": t.ue_ips(ue, tuns[3:5])}
    cell = Cell(mix=(1, 2, 2), rho=1.4)
    print("policy server:", t.set_server_mode(rls, "static"))
    print("tc:", t.set_tc(upf, f"{cell.capacity_mbps():.2f}mbit", ips["voice"] + ips["gaming"], queue="rr3", voice_ips=ips["voice"],
                          gaming_ips=ips["gaming"], be_ips=ips["be"]))
    og = OgstunAdmission(upf)
    n3c = N3Colour(upf)
    n3c.clear()
    # Netflix schedules: two real sessions, scaled to a 20 Mbps mean under the 100 Mbps cap (as in the simulator)
    lib = trace_library()["netflix"]
    rng = np.random.default_rng(0)
    scheds = []
    for j in range(2):
        x = lib[int(rng.integers(len(lib)))]
        k = 20.0 / x.mean()
        for _ in range(12):
            y = np.minimum(x * k, 100.0); m = y.mean()
            if abs(m - 20.0) < 0.02: break
            k *= 20.0 / m
        y = np.minimum(x * k, 100.0)
        start = int(rng.integers(len(y)))
        scheds.append(list(np.roll(y, -start)[:a.dur]))
    results = []
    for be_kind in a.cells:
        c = Cell(mix=(1, 2, 2), rho=1.4, be_source="onoff" if be_kind == "onoff" else "trace_netflix", be_phases=(0.0, 0.0))
        sched = scheds if be_kind == "netflix" else None
        for pname in a.policies:
            for rep in range(a.reps):
                r = run_case(c, be_kind, pname, model, ue, upf, tuns, ips["be"], og, a.dur, rep, sched, model2=model2, n3c=n3c)
                results.append(r)
                acts = [d["applied"] for d in r["decisions"]]
                print(f"  {be_kind:8s} {pname:15s} rep{rep}: gaming {r['gaming_thr']:.2f} Mbps loss {r['gaming_loss']*100:.1f}% RTT {r['gaming_rtt']:.1f} | "
                      f"BE {r['be_goodput']:.1f} Mbps ({r['be_frac']*100:.0f}%) | decisions: " +
                      ", ".join(f"{x.get('mode','?')[:2]}{x.get('rate_mbps', 0):.1f}" for x in acts[:6]) + (" ..." if len(acts) > 6 else ""))
    os.makedirs(a.out, exist_ok=True)
    path = os.path.join(a.out, "closed_loop.json")
    if os.path.exists(path):                        # merge: keep earlier (cell, policy) results not re-run now
        old = json.load(open(path)).get("results", [])
        done = {(r["cell"], r["policy"]) for r in results}
        results = [r for r in old if (r["cell"], r["policy"]) not in done] + results
    with open(path, "w") as f:
        json.dump(dict(cell=dict(mix=cell.mix, rho=cell.rho, tc=cell.capacity_mbps()), dur=a.dur, reps=a.reps, period_s=PERIOD,
                       results=results, timestamp_utc=time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())), f, indent=1)
    print("\ncell     policy           gaming Mbps  loss%   RTT   BE%")
    for be_kind in sorted({r["cell"] for r in results}):
        for pname in sorted({r["policy"] for r in results if r["cell"] == be_kind}):
            rs = [r for r in results if r["cell"] == be_kind and r["policy"] == pname]
            if rs:
                print(f"{be_kind:8s} {pname:15s} {np.mean([r['gaming_thr'] for r in rs]):6.2f}  {np.mean([r['gaming_loss'] for r in rs])*100:5.1f}  "
                      f"{np.mean([r['gaming_rtt'] for r in rs]):5.1f}  {np.mean([r['be_frac'] for r in rs])*100:4.0f}")
    print("saved", os.path.relpath(os.path.join(a.out, "closed_loop.json"), ROOT))


if __name__ == "__main__":
    main()
