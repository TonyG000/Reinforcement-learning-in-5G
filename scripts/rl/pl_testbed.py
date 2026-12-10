#!/usr/bin/env python3
"""
pl_testbed.py — the S3/S4/S5 fixed designs of the simulator study on the REAL testbed (Open5GS + UERANSIM on k8s, UPF2
n3 link shaped by tc, iperf servers on PC2), next to the fluid model on the same inputs.

For each scenario (pl_sim.scenario(model, seed, "seen"), restricted to sources the testbed can generate: constant,
on/off, real traces; no Pareto, no heavy hitter) and each design (token bucket off; Q1 / Q2 split / Q2 full / Q1 scaled
x strict priority / strict priority + 10 % floor), the harness
  * builds the design's tc tree on n3 (testbed_eval.set_tc(queue="hier", sched=pl_sim.build(cell, design)[1])), the link
    rate = the scenario's capacity x 590/576 (tc counts the 590-byte Ethernet frame, the model a 576-byte packet),
  * drives the scenario's traffic (voice iperf 100 kbps per flow; gaming iperf 12 Mbps or the on/off / trace generator;
    best-effort iperf 20 Mbps or the generator) from PC2 through the UPF to the UEs, for `dur` seconds,
  * records per flow: offered and delivered rate, loss; per class: RTT (probe on the first flow of the class); tc and
    UPF socket counters,
  * runs the fluid model on the same inputs (same schedules, in-phase on/off, voice 100 kbps) as its twin.

Whole-run metrics (per-second series are not available for every generator on hardware, so these are run-level):
  gaming_delivered_ratio   mean over gaming flows of delivered / min(offered, MBR)                        (%)
  worst_flow_delivered     min over voice and gaming flows of delivered / min(offered, MBR)               (%)
  flows_meeting_sla        share of voice/gaming flows with delivered >= 0.99 min(offered, GBR), MBR-conforming loss
                           <= tolerance and class RTT <= budget                                           (%)
  gaming_rtt_ms, voice_rtt_ms, be_delivered (%), upf_sndbuf_errors (must be ~0: drops before tc)

    python3 pl_testbed.py --reps 3 --dur 40      -> results/csv/testbed_designs.csv (+ .meta.json)
"""
import argparse, csv, json, os, sys, threading, time
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import numpy as np

import testbed_eval as t
from admission import Cell, run_cell, UE_MBR_MBPS, AdmissionConfig
from pl_config import CFG, ROOT, config_hash, code_version
from pl_sim import scenario, build, pcfg, pipeline_label
from test_admission_police import run_onoff_flows, kill_generators, gaming_schedule, GAMING_PORT0
from test_scheduler_hw import schedules_for, VOICE_BW, VOICE_MBPS

DESIGNS = [pcfg("ADM-0", "Q1", "O-SP"), pcfg("ADM-0", "Q2", "O-SP", "split"), pcfg("ADM-0", "Q2", "O-SP", "full"),
           pcfg("ADM-0", "Q1", "O-SP", "scaled"), pcfg("ADM-0", "Q1", "O-SPF"), pcfg("ADM-0", "Q2", "O-SPF", "full")]
SUPPORTED_BE = ("constant", "onoff", "trace_netflix", "trace_download")
SUPPORTED_G = ("constant", "onoff", "trace")
OUT = os.path.join(ROOT, "results", "csv")


def pick_scenarios(n_tunnels, per_model=1):
    """Deterministic choice: for each target model, the first seeds (from 0) whose seen-set scenario uses only testbed
    sources, fits the tunnels / PC2 ports, and has the target feasibility."""
    from pl_metrics import scenario_stats
    targets = [("balanced, smooth", "feasible"), ("light load, bursty", "feasible"),
               ("gaming-heavy, smooth", "infeasible"), ("gaming-heavy, bursty", "infeasible")]
    out = []
    for m, feas in targets:
        got = 0
        for s in range(200):
            c = scenario(m, s, "seen")
            if c.heavy or c.be_source not in SUPPORTED_BE or c.gaming_source not in SUPPORTED_G:
                continue
            if sum(c.mix) > n_tunnels or c.mix[0] > 10 or c.mix[1] > 30 or c.mix[2] > 30:
                continue
            if scenario_stats(c, [])["feasibility"] != feas:
                continue
            out.append((m, s, c)); got += 1
            if got >= per_model:
                break
    return out


def twin(cell, p, reps, seconds):
    """Fluid model on the testbed's exact inputs."""
    rs = []
    for rep in range(reps):
        hw = Cell(**{**cell.__dict__, "tx": dict(cell.tx, voice=VOICE_MBPS),
                     "gaming_phases": (0.0,) * cell.mix[1] if cell.gaming_source == "onoff" else None,
                     "be_phases": (0.0,) * cell.mix[2] if cell.be_source == "onoff" else None,
                     "schedules": schedules_for(cell, rep, seconds - 6) or None,
                     "gaming_onoff_duty": 0.5, "gaming_onoff_period_s": 1.0, "be_onoff_duty": 0.5, "be_onoff_period_s": 2.0})
        adm, sc = build(hw, p)
        rs.append(run_cell(hw, adm, seed=rep, seconds=seconds - 6, warmup_s=2, sched=sc))
    return rs


def pc2_ready(max_wait=20):
    """Round-9 fix: an iperf3 server with a lingering session from the previous run rejects the next client ("server busy"),
    which silently zeroes that flow. Wait until PC2 has no established sessions on the test ports; restart the servers
    if they stay busy."""
    import subprocess
    cmd = "ss -tn state established | grep -cE ':(6[0-9]{3}|270[0-9]{2}|163[89][0-9]) ' || true"
    for _ in range(max_wait // 2):
        n = subprocess.run(["ssh", "-o", "ConnectTimeout=5", f"g6@{t.SRV_IP}", cmd], capture_output=True, text=True, timeout=20).stdout.strip()
        if n in ("0", ""):
            return "idle"
        time.sleep(2)
    subprocess.run(["ssh", f"g6@{t.SRV_IP}", "pkill -x iperf3; sleep 1; nohup bash ~/pc2_servers.sh >/tmp/pc2s.log 2>&1 & sleep 8"],
                   capture_output=True, text=True, timeout=60)
    return "restarted"


t.THR_SRC = "intervals"        # receiver-side goodput: .end.sum reports the sender's rate for starved UDP -R flows


def ue_radio_stats(ue):
    """Post-tc loss in the emulated radio: UDP receive-buffer overflows on nr-ue's RLS sockets (UE pod netns) and the
    number of 'Radio link failure' events UERANSIM logged. Neither is part of the N3 model, so they are recorded per run and
    a run with a radio link failure is invalid (the UE drops its PDU sessions and the iperf end-of-test exchange hangs)."""
    import subprocess
    o = subprocess.run(["kubectl", "exec", "-n", t.NS, ue, "-c", "ue", "--", "sh", "-c", "grep '^Udp:' /proc/net/snmp | sed -n 2p"],
                       capture_output=True, text=True, timeout=30).stdout.split()
    return int(o[5]) if len(o) > 5 else -1                 # RcvbufErrors


def ue_rlf_count(ue, since_s):
    import subprocess
    o = subprocess.run(["kubectl", "logs", "-n", t.NS, ue, "-c", "ue", f"--since={int(since_s) + 5}s"], capture_output=True, text=True, timeout=60).stdout
    return o.count("Radio link failure")


def clean_bounce():
    """Clean gNB-then-UE restart (memory: UE-only restarts leave downlink bearers missing). Returns the new UE pod name."""
    import subprocess
    for d in ("ueransim-gnb", "ueransim-ue1"):
        subprocess.run(["kubectl", "rollout", "restart", "-n", t.NS, f"deploy/{d}"], capture_output=True, text=True, timeout=60)
        subprocess.run(["kubectl", "rollout", "status", "-n", t.NS, f"deploy/{d}", "--timeout=180s"], capture_output=True, text=True, timeout=200)
        time.sleep(20)
    time.sleep(40)                                           # let the 30 PDU sessions come up
    return t.pod(label="app=ueransim,component=ue")


def save_raw(ue, path):
    """Keep the run's raw iperf JSONs and RTT probe outputs (UE pod /tmp/ev) so every number can be re-derived."""
    import subprocess
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "wb") as f:
        subprocess.run(["kubectl", "exec", "-n", t.NS, ue, "-c", "ue", "--", "tar", "czf", "-", "-C", "/tmp/ev", "."],
                       stdout=f, stderr=subprocess.DEVNULL, timeout=60)
    return os.path.relpath(path, os.path.join(OUT, "..", ".."))


def g_is_iperf(cell):
    return cell.gaming_source == "constant"


def audit_raw(path, cap_payload, dur):
    """Per-second audit of the iperf flows in a run's raw archive (generator flows are not in it): the longest stretch in
    the load window where the aggregate is < 5 % of capacity (a stall: e.g. the UPF being OOM-killed), and the number of
    seconds where it exceeds 1.05 x capacity (physically impossible through tc: enforcement was lost). Returns
    (stall_s, over_s, n_iperf_flows)."""
    import tarfile
    agg, n = np.zeros(dur), 0
    with tarfile.open(os.path.join(ROOT, path)) as tf:
        for mb in tf.getmembers():
            b = os.path.basename(mb.name)
            if b.endswith(".json") and b.split("_")[0] in ("voice", "gaming", "nongbr"):
                o = json.load(tf.extractfile(mb)); n += 1
                for iv in o.get("intervals", []):
                    st = iv["sum"]["start"]
                    if st < dur:
                        agg[int(st)] += iv["sum"]["bytes"] * 8 / 1e6
    w = agg[:dur - 1]
    stall = max((len(x) for x in "".join("1" if v < 0.05 * cap_payload else "0" for v in w).split("0")), default=0)
    return stall, int((w > 1.05 * cap_payload).sum()), n


def run_hw(cell, p, ue, upf, tunnels, dur, rep):
    nv, ng, nn = cell.mix
    tv, tg, tb = tunnels[:nv], tunnels[nv:nv + ng], tunnels[nv + ng:nv + ng + nn]
    ips = {"voice": t.ue_ips(ue, tv), "gaming": t.ue_ips(ue, tg), "be": t.ue_ips(ue, tb)}
    sched = build(cell, p)[1]
    # the model's capacity is a wire rate of 576-byte packets (pl_config "link"); tc on n3 counts the 590-byte Ethernet
    # frame, so scale by 590/576 or the testbed carries 2.4 % less payload (best-effort residual drops ~30 %)
    tcmsg = t.set_tc(upf, f"{cell.capacity_mbps() * 590.0 / 576.0:.2f}mbit", None, queue="hier", voice_ips=ips["voice"], gaming_ips=ips["gaming"],
                     be_ips=ips["be"], sched=sched, yellow=None)
    t._clean_iperf(ue)
    kill_generators(ue)
    pc2_state = pc2_ready()
    rcv0, t_start = ue_radio_stats(ue), time.time()
    g_iperf = cell.gaming_source == "constant"
    b_iperf = cell.be_source == "constant"
    tl = tv + (tg if g_iperf else []) + (tb if b_iperf else [])
    probe = {"voice": tv[0], "gaming": tg[0], "nongbr": tb[0]}
    holder, errs = {}, {}

    def iperf_job():
        try:
            holder["r"] = t.run_one(ue, upf, nv, ng if g_iperf else 0, nn if b_iperf else 0, VOICE_BW, "12M", "20M", dur, tl, probe=probe)
        except Exception as e:               # the old harness crashed with KeyError 'r' when this thread failed silently
            errs["iperf"] = repr(e)
    th = threading.Thread(target=iperf_job)
    th.start()
    time.sleep(2.0)
    gen, threads = {}, []
    gdur = dur - 6
    if not g_iperf:
        sch = schedules_for(cell, rep, gdur)
        gs = [sch[("gaming", j)] for j in range(ng)] if cell.gaming_source == "trace" else [gaming_schedule("onoff", seconds=gdur + 5)] * ng
        threads.append(threading.Thread(target=lambda: gen.update(g=run_onoff_flows(
            ue, ips["gaming"], gdur, offsets=[0.0] * ng, plen=512, schedules=[x[0] for x in gs], port0=GAMING_PORT0,
            bin_s=gs[0][1], tag="gam", clean=False))))
    if not b_iperf:
        if cell.be_source == "onoff":
            kw = dict(on_rate=40.0, on_s=1.0, off_s=1.0)
        else:
            sch = schedules_for(cell, rep, gdur)
            kw = dict(schedules=[sch[("nongbr", j)][0] for j in range(nn)], bin_s=1.0)
        threads.append(threading.Thread(target=lambda: gen.update(b=run_onoff_flows(
            ue, ips["be"], gdur, offsets=[0.0] * nn, tag="be", clean=False, **kw))))
    for x in threads:
        x.start(); time.sleep(1.0)
    for x in threads:
        x.join()
    th.join()
    if "r" not in holder:
        raise RuntimeError(f"iperf run failed: {errs.get('iperf')}")
    flows, rtt, tcd, out, err = holder["r"]
    rcv1 = ue_radio_stats(ue)
    tcd = dict(tcd, ue_radio_rcvbuf_drops=(rcv1 - rcv0) if min(rcv0, rcv1) >= 0 else None,
               ue_radio_link_failures=ue_rlf_count(ue, time.time() - t_start))
    ues = []
    for cls, idx, thr, loss in flows:
        c = {"voice": "voice", "gaming": "gaming", "nongbr": "be"}[cls]
        sent = {"voice": VOICE_MBPS, "gaming": 12.0, "be": 20.0}[c]
        ues.append(dict(cls=c, idx=int(idx), thr=thr, sent=sent, loss=loss / 100.0, src="iperf"))
    for key, c in (("g", "gaming"), ("b", "be")):
        for j, f in enumerate(gen.get(key, [])):
            sent = f["sent_bytes"] * 8 / 1e6 / gdur; thr = f["recv_bytes"] * 8 / 1e6 / gdur
            ues.append(dict(cls=c, idx=j, thr=thr, sent=sent, loss=(1 - f["recv_bytes"] / f["sent_bytes"]) if f["sent_bytes"] else float("nan"), src="gen"))
    rtts = {"voice": rtt.get("voice", float("nan")), "gaming": rtt.get("gaming", float("nan")), "be": rtt.get("nongbr", float("nan"))}
    return dict(ues=ues, rtt=rtts, tc=tcmsg, tc_delta=tcd, n_flows_expected=sum(cell.mix), pc2=pc2_state)


def metrics_hw(r):
    ues, rtt = r["ues"], r["rtt"]
    gbr = [u for u in ues if u["cls"] in ("voice", "gaming")]
    def ratio(u):
        ent = min(u["sent"], UE_MBR_MBPS[u["cls"]])
        return 100.0 * min(1.0, u["thr"] / ent) if ent > 1e-9 else float("nan")
    def ok(u):
        s = CFG["sla"][u["cls"]]
        ent = min(u["sent"], UE_MBR_MBPS[u["cls"]])
        loss_c = max(0.0, 1.0 - u["thr"] / ent) if ent > 1e-9 else 0.0
        r_ = rtt.get(u["cls"], float("nan"))
        return (u["thr"] >= 0.99 * min(u["sent"], s["guaranteed_rate_mbps"]) and loss_c <= s["loss_tolerance"]
                and (r_ != r_ or r_ <= s["delay_budget_ms"]))
    g = [u for u in ues if u["cls"] == "gaming"]; be = [u for u in ues if u["cls"] == "be"]
    return dict(gaming_delivered_ratio=float(np.mean([ratio(u) for u in g])) if g else float("nan"),
                worst_flow_delivered=float(min(ratio(u) for u in gbr)) if gbr else float("nan"),
                flows_meeting_sla=100.0 * float(np.mean([ok(u) for u in gbr])) if gbr else float("nan"),
                gaming_rtt_ms=rtt.get("gaming"), voice_rtt_ms=rtt.get("voice"),
                be_delivered=100.0 * sum(u["thr"] for u in be) / max(1e-9, sum(u["sent"] for u in be)),
                n_flows_reported=len(ues), upf_sndbuf_errors=r["tc_delta"].get("upf_sndbuf_errors"),
                ue_radio_rcvbuf_drops=r["tc_delta"].get("ue_radio_rcvbuf_drops"), ue_radio_link_failures=r["tc_delta"].get("ue_radio_link_failures"))


def metrics_model(res):
    s = res["summary"]; rows = res.get("rows")
    per_ue = s.get("per_ue") or {}
    return dict(gaming_delivered_ratio=100.0 * min(1.0, s["gaming_thr_per_ue"] / 12.0) if s.get("gaming_thr_per_ue") is not None else float("nan"),
                gaming_rtt_ms=s.get("gaming_delay_rtt_ms"), be_delivered=100.0 * s.get("be_frac", float("nan")),
                gaming_loss=100.0 * s.get("gaming_loss", float("nan")), worst_ue_margin=s.get("gbr_worst_ue"))


def metrics_model_flows(res, warmup_s=2):
    """The model's metrics with EXACTLY the hardware definitions (metrics_hw): per flow, whole-run delivered / offered
    (byte-weighted over the run, not a mean of per-second ratios), class RTT = time-mean of the model's RTT-basis delay.
    In the fluid model all flows of a class sharing one FIFO get the same share, so worst-flow spread comes only from
    per-flow queues or different offered rates."""
    keep = res["per_sec"][int(warmup_s):]
    ues = []
    for k in keep[0]["ue"]:
        tx = float(np.mean([r["ue"][k][0] for r in keep])); srv = float(np.mean([r["ue"][k][1] for r in keep]))
        ues.append(dict(cls=k[0], idx=int(k[1]) if len(k) > 1 else 0, thr=srv, sent=tx, loss=1 - srv / tx if tx > 1e-9 else 0.0))
    s = res["summary"]
    ues.append(dict(cls="be", idx=0, thr=s["be_goodput_mbps"], sent=s["be_offered_mbps"], loss=s["be_loss"]))
    rtt = {"voice": float(np.mean([r["voice"]["delay_ms"] for r in keep])), "gaming": s["gaming_delay_rtt_ms"],
           "be": s["be_queue_delay_rtt_ms"]}
    m = metrics_hw(dict(ues=ues, rtt=rtt, tc_delta={}))
    m.pop("upf_sndbuf_errors", None); m.pop("ue_radio_rcvbuf_drops", None); m.pop("ue_radio_link_failures", None)
    return m


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--reps", type=int, default=3)
    ap.add_argument("--dur", type=int, default=40)
    ap.add_argument("--per-model", type=int, default=1)
    ap.add_argument("--out", default="testbed_designs")
    ap.add_argument("--resume", action="store_true")
    a = ap.parse_args()
    ue = t.pod(label="app=ueransim,component=ue"); upf = t.pod(label="nf=upf2") or t.pod(name_sub="upf2")
    rls = t.pod(name_sub="rl-policy-server")
    if rls:
        print("policy server:", t.set_server_mode(rls, "static"))
    tunnels = t.discover_tunnels(ue)
    print(f"ue={ue} upf={upf} {len(tunnels)} working tunnels", flush=True)
    scen = pick_scenarios(len(tunnels), a.per_model)
    extra = dict(script="pl_testbed.py", designs=[pipeline_label(p) for p in DESIGNS], scenarios=[(m, s) for m, s, _ in scen],
                 reps=a.reps, dur=a.dur, voice_bw=VOICE_BW, tunnels=len(tunnels))
    h, cv = config_hash(extra), code_version()
    rows = []
    path = os.path.join(OUT, a.out + ".csv")
    done = set()
    if a.resume and os.path.exists(path):                   # keep valid rows of an interrupted campaign
        import pandas as pd
        old = pd.read_csv(path)
        if "hw_error" in old:
            old = old[old.hw_error.isna()]
        rows = old.to_dict("records")
        done = {(r["traffic_model"], int(r["seed"]), r["pipeline"], int(r["rep"])) for r in rows}
        print(f"resuming: {len(done)} valid rows kept", flush=True)
    def ensure_tunnels(ue, tunnels, need):
        for _ in range(3):
            if len(tunnels) >= need:
                break
            print(f"   only {len(tunnels)} working tunnels (need {need}): clean gNB->UE bounce", flush=True)
            ue = clean_bounce(); tunnels = t.discover_tunnels(ue)
            print(f"   after bounce: {len(tunnels)} working tunnels", flush=True)
        return ue, tunnels
    for m, s, cell in scen:
        from pl_metrics import scenario_stats
        feas = scenario_stats(cell, [])["feasibility"]
        print(f"\n== {m} seed {s}: mix {cell.mix} rho {cell.rho:.2f} be {cell.be_source} gaming {cell.gaming_source} "
              f"tc {cell.capacity_mbps():.1f} Mbit ({feas})", flush=True)
        ue, tunnels = ensure_tunnels(ue, tunnels, sum(cell.mix))
        for p in DESIGNS:
            lab = pipeline_label(p)
            tw = twin(cell, p, a.reps, a.dur)
            for rep in range(a.reps):
                if (m, s, lab, rep) in done:
                    continue
                mh, r = dict(error="not run"), None
                for attempt in range(3):              # validity: all flows reported, link actually carried traffic, no pre-tc drops
                    try:
                        r = run_hw(cell, p, ue, upf, tunnels, a.dur, rep)
                        safe = lambda x: "".join(ch if ch.isalnum() else "_" for ch in x)
                        r["raw_path"] = save_raw(ue, os.path.join(OUT, "..", "raw", "testbed_designs",
                                                                  f"{safe(m)}_s{s}_{safe(lab)}_rep{rep}_a{attempt}.tgz"))
                        mh = metrics_hw(r)
                        tot = sum(u["thr"] for u in r["ues"])
                        hidden = (r["tc_delta"].get("upf_sndbuf_errors") or 0) - (r["tc_delta"].get("dropped_pkts") or 0)
                        mh.update(hw_total_goodput=tot, hidden_pre_tc_drops=hidden, attempts=attempt + 1)
                        bad = []
                        if mh["n_flows_reported"] < sum(cell.mix): bad.append("missing flows")
                        if tot < 0.05 * cell.capacity_mbps(): bad.append(f"goodput {tot:.1f}")
                        dead = [f"{u['cls']}{u['idx']}" for u in r["ues"] if u["sent"] > 1e-6 and u["thr"] < 1e-3
                                and (u["cls"] != "be" or feas == "feasible")]   # BE may be starved by design in overload
                        if dead: bad.append("zero-throughput flows " + ",".join(dead))
                        if mh.get("ue_radio_link_failures"): bad.append(f"radio link failure x{mh['ue_radio_link_failures']}")
                        # per-second audit, only meaningful when the iperf flows carry most of the load (not the
                        # generator-driven bursty scenarios, whose per-second series are not in the archive)
                        if g_is_iperf(cell):
                            stall, over, _ = audit_raw(r["raw_path"], cell.capacity_mbps() * 512 / 576, a.dur)
                            mh.update(audit_stall_s=stall, audit_over_capacity_s=over)
                            if stall >= 2: bad.append(f"stall {stall} s")
                            if over >= 3: bad.append(f"over capacity {over} s")
                        if hidden > 0.01 * max(1, r["tc_delta"].get("dropped_pkts") or 1) and hidden > 100: bad.append(f"hidden drops {hidden}")
                        if not bad:
                            break
                        print(f"   {lab} rep{rep} attempt {attempt + 1} invalid: {bad}; retrying", flush=True)
                        if any(b.startswith(("zero-throughput", "missing", "radio")) for b in bad):
                            tunnels = t.discover_tunnels(ue)     # a UE tunnel died: re-discover the working ones
                            print(f"   re-discovered {len(tunnels)} working tunnels", flush=True)
                            ue, tunnels = ensure_tunnels(ue, tunnels, sum(cell.mix))
                        mh = dict(error="invalid: " + ",".join(bad)); r = None
                    except Exception as e:
                        print(f"   {lab} rep{rep} attempt {attempt + 1}: FAILED {e!r}"[:300], flush=True)
                        mh, r = dict(error=repr(e)[:200]), None
                    time.sleep(3)
                mm = metrics_model(tw[rep])
                row = dict(traffic_model=m, seed=s, feasibility=feas, rho=cell.rho, mix="-".join(map(str, cell.mix)), be_shape=cell.be_source,
                           gaming_shape=cell.gaming_source, capacity_mbps=cell.capacity_mbps(), pipeline=lab, rep=rep,
                           **{f"hw_{k}": v for k, v in mh.items()}, **{f"model_{k}": v for k, v in mm.items()},
                           hw_raw=json.dumps(r["ues"] if r else [], default=float), hw_raw_path=(r or {}).get("raw_path"),
                           config_hash=h, **cv)
                rows.append(row)
                if "error" not in mh:
                    print(f"   {lab:22s} rep{rep}: worst-flow {mh['worst_flow_delivered']:.1f}% SLA-flows {mh['flows_meeting_sla']:.0f}% "
                          f"gaming {mh['gaming_delivered_ratio']:.1f}% RTT {mh['gaming_rtt_ms']:.1f} BE {mh['be_delivered']:.1f}% "
                          f"| model gaming {mm['gaming_delivered_ratio']:.1f}% RTT {mm['gaming_rtt_ms']:.1f} BE {mm['be_delivered']:.1f}% "
                          f"| flows {mh['n_flows_reported']}/{sum(cell.mix)} sndbuf {mh['upf_sndbuf_errors']} radio-drops {mh['ue_radio_rcvbuf_drops']}", flush=True)
                cols = sorted({k for rr in rows for k in rr})
                with open(path, "w", newline="") as f:
                    wr = csv.DictWriter(f, fieldnames=cols); wr.writeheader(); wr.writerows(rows)
    json.dump(dict(config=CFG, extra=extra, config_hash=h, code_version=cv), open(os.path.join(OUT, a.out + ".meta.json"), "w"), indent=1, default=str)
    print("saved", path)


if __name__ == "__main__":
    main()
