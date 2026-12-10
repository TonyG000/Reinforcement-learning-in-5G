#!/usr/bin/env python3
"""
test_scheduler_hw.py — the scheduling stage on the real UPF: the grid's pipelines rebuilt with stock tc on n3
(testbed_eval.set_tc(queue="hier", sched=..., yellow=...)), driven by traffic that reproduces a grid cell, measured
per UE, next to the fluid model's prediction for the same cell and pipeline.

Traffic per cell (the cell's mix / load / source families; testbed_eval tc rate = cell.capacity_mbps()):
  voice            iperf3 120 kbps per UE (the voice bearer)
  gaming constant  iperf3 12 Mbps per UE;  onoff / trace  the Python generator on the gaming SDF (ports 27800+):
                   ON 12 Mbps 0.5 s of every 1 s in phase / the cloud-gaming pcap replay at 10 ms, mean 12
  best-effort      constant: iperf3 20 Mbps per UE; onoff: generator ON 40 Mbps 1 s / OFF 1 s in phase;
                   trace_*: generator replaying real per-second sessions scaled to a 20 Mbps mean (100 Mbps cap)
RTT probes are bound to the first UE of each class. Per UE: goodput and loss (iperf or generator), per class RTT.
Score = the grid's worst-UE SLA score (min over GBR UEs of min(delay, conforming-loss, throughput) margins).

    python3 scripts/rl/test_scheduler_hw.py --reps 3 --dur 40
Writes sla_compare_rr3/scheduler_hw/scheduler_hw.json (merged per (cell, pipeline)).
"""
import argparse, json, os, sys, threading, time
HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, "..", ".."))
sys.path.insert(0, HERE)
import numpy as np

import sla
import testbed_eval as t
from admission import Cell, run_cell, trace_library, UE_MBR_MBPS
from scheduler import catalogue, hardware_catalogue
from scheduler_grid import _admission, OUT as GRID_OUT
from test_admission_police import run_onoff_flows, kill_generators, gaming_schedule, GAMING_PORT0

SCHEDS = {**dict(catalogue()), **dict(hardware_catalogue())}
CELLS = ["balanced_bursty__d05", "gaming-heavy_bursty__d01", "best-effort-heavy_streaming__d06", "light-load_bursty__d06"]
FIXED = ["yellow|pq-vgb/fifo", "none|wrr1-1-1/wrr", "none|fifo/fifo"]      # global winner, today's rr3, the floor
OUT = os.path.join(ROOT, "sla_compare_rr3", "scheduler_hw")
# voice at 100 kbps payload: the voice QER's 128 kbps MBR counts headers and clips a 120 kbps iperf stream by ~9%
# on an idle link (measured 2026-09-23: 100K 0.0%, 110K 1.9%, 120K 9.2% loss), which is the UPF's policer, not the queue
VOICE_BW, VOICE_MBPS = "100K", 0.10


def cell_from_meta(m):
    kw = {k: m[k] for k in ("rho", "be_source", "gaming_source", "be_onoff_duty", "be_onoff_period_s", "gaming_onoff_duty",
                             "gaming_onoff_period_s", "pareto_alpha", "heavy", "police_gbr_mbr") if k in m}
    return Cell(mix=tuple(m["mix"]), **kw)


def be_schedules(cell, n, seconds, seed=0):
    lib = trace_library()[cell.be_source.split("_", 1)[1]]
    rng = np.random.default_rng(seed)
    out = []
    for _ in range(n):
        x, _dt = lib[int(rng.integers(len(lib)))]
        k = 20.0 / max(1e-9, x.mean())
        for _i in range(12):
            y = np.minimum(x * k, 100.0); m = y.mean()
            if abs(m - 20.0) < 0.02: break
            k *= 20.0 / m
        y = np.minimum(x * k, 100.0)
        start = int(rng.integers(len(y)))
        out.append([float(v) for v in np.roll(y, -start)[:seconds + 5]])
    return out


def schedules_for(cell, rep, seconds):
    """The exact per-UE schedules the testbed replays in this rep: gaming trace windows (10 ms) and best-effort trace
    sessions (1 s). -> {(flow, i): (series, dt)} (empty for constant / on-off sources)."""
    out = {}
    nv, ng, nn = cell.mix
    if cell.gaming_source == "trace":
        for j in range(ng):
            ser, dt = gaming_schedule("trace", seconds=seconds + 5, seed=100 * rep + j)
            out[("gaming", j)] = (ser, dt)
    if cell.be_source.startswith("trace_"):
        for j, ser in enumerate(be_schedules(cell, nn, seconds, seed=rep)):
            out[("nongbr", j)] = (ser, 1.0)
    return out


def model_prediction(cell, pname, reps=3, seconds=40):
    """The fluid model on the SAME inputs as the testbed reps: identical schedules, in-phase on/off, voice at 100 kbps."""
    a, s = pname.split("|")
    rs = []
    for rep in range(reps):
        hw_cell = Cell(**{**cell.__dict__, "tx": dict(cell.tx, voice=VOICE_MBPS),
                          "gaming_phases": (0.0,) * cell.mix[1] if cell.gaming_source == "onoff" else None,
                          "be_phases": (0.0,) * cell.mix[2] if cell.be_source == "onoff" else None,
                          "schedules": schedules_for(cell, rep, seconds - 6) or None,
                          # the testbed generators' on/off shapes (gaming ON 12 for 0.5 s of 1 s; BE 40 for 1 s of 2 s)
                          "gaming_onoff_duty": 0.5, "gaming_onoff_period_s": 1.0, "be_onoff_duty": 0.5, "be_onoff_period_s": 2.0})
        rs.append(run_cell(hw_cell, _admission(hw_cell, a), seed=rep, seconds=seconds - 6, warmup_s=2, sched=SCHEDS[s])["summary"])
    f = lambda k: float(np.mean([r[k] for r in rs]))
    return dict(gbr_worst_ue=f("gbr_worst_ue"), gaming_thr_per_ue=f("gaming_thr_per_ue"), gaming_loss=f("gaming_loss"),
                gaming_rtt=f("gaming_delay_rtt_ms"), be_frac=f("be_frac"), be_goodput=f("be_goodput_mbps"))


def ue_margin(cls, thr, sent, loss, rtt):
    p = sla.DEFAULT_PROFILES[cls]
    conf = min(sent, UE_MBR_MBPS[cls])
    loss_c = max(0.0, 1.0 - thr / conf) if conf > 1e-9 else 0.0
    return min(sla.m_delay(rtt, p.pdb_ms), sla.m_drop(min(loss, loss_c), p.loss_tol), sla.m_thr(thr, p.gbr_mbps, sent))


def run_case(cell, pname, ue, upf, tunnels, dur, rep):
    nv, ng, nn = cell.mix
    tv, tg, tb = tunnels[:nv], tunnels[nv:nv + ng], tunnels[nv + ng:nv + ng + nn]
    ips = {"voice": t.ue_ips(ue, tv), "gaming": t.ue_ips(ue, tg), "be": t.ue_ips(ue, tb)}
    a, s = pname.split("|")
    sched = SCHEDS[s]
    yellow = None
    if a == "yellow":
        adm = _admission(cell, a)
        yellow = dict(rate_mbps=adm.rate_mbps, depth_s=adm.depth_s, shaper_s=adm.shaper_s, excess=adm.excess)
    rate = f"{cell.capacity_mbps():.2f}mbit"
    tcmsg = t.set_tc(upf, rate, None, queue="hier", voice_ips=ips["voice"], gaming_ips=ips["gaming"], be_ips=ips["be"],
                     sched=sched, yellow=yellow)
    t._clean_iperf(ue)
    kill_generators(ue)
    g_iperf = cell.gaming_source == "constant"
    b_iperf = cell.be_source == "constant"
    # iperf tunnel list: voice, then (gaming if iperf), then (best-effort if iperf); probes bound per class explicitly
    tl = tv + (tg if g_iperf else []) + (tb if b_iperf else [])
    probe = {"voice": tv[0], "gaming": tg[0], "nongbr": tb[0]}
    holder = {}
    th = threading.Thread(target=lambda: holder.update(r=t.run_one(ue, upf, nv, ng if g_iperf else 0, nn if b_iperf else 0,
                                                                  VOICE_BW, "12M", "20M", dur, tl, probe=probe)))
    th.start()
    time.sleep(2.0)
    gen = {}
    threads = []
    gdur = dur - 6
    if not g_iperf:
        # one INDEPENDENT schedule per gaming UE (the model draws a session per UE; replaying one window on every UE
        # in phase stacks the frame bursts and overloads the link, found 2026-09-23). on/off stays in phase, as modelled.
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
    flows, rtt, tcd, out, err = holder["r"]
    # per UE
    ues = []
    for cls, idx, thr, loss in flows:
        c = {"voice": "voice", "gaming": "gaming", "nongbr": "be"}[cls]
        sent = {"voice": VOICE_MBPS, "gaming": 12.0, "be": 20.0}[c]
        ues.append(dict(cls=c, idx=int(idx), thr=thr, sent=sent, loss=loss / 100.0, src="iperf"))
    for key, c in (("g", "gaming"), ("b", "be")):
        for j, f in enumerate(gen.get(key, [])):
            sent = f["sent_bytes"] * 8 / 1e6 / gdur; thr = f["recv_bytes"] * 8 / 1e6 / gdur
            ues.append(dict(cls=c, idx=j, thr=thr, sent=sent, loss=(1 - f["recv_bytes"] / f["sent_bytes"]) if f["sent_bytes"] else float("nan"),
                            src="gen"))
    rtts = {"voice": rtt.get("voice", float("nan")), "gaming": rtt.get("gaming", float("nan")), "be": rtt.get("nongbr", float("nan"))}
    margins = [ue_margin(u["cls"], u["thr"], u["sent"], u["loss"], rtts[u["cls"]] if rtts[u["cls"]] == rtts[u["cls"]] else 1.5)
               for u in ues if u["cls"] in ("voice", "gaming")]
    be = [u for u in ues if u["cls"] == "be"]
    g = [u for u in ues if u["cls"] == "gaming"]
    res = dict(cell=None, pipeline=pname, rep=rep, tc=tcmsg, ues=ues, rtt=rtts, tc_delta=tcd,
               gbr_worst_ue=float(min(margins)) if margins else float("nan"),
               gaming_thr_per_ue=float(np.mean([u["thr"] for u in g])), gaming_loss=float(np.mean([u["loss"] for u in g])),
               gaming_rtt=rtts["gaming"], be_frac=float(sum(u["thr"] for u in be) / max(1e-9, sum(u["sent"] for u in be))),
               be_goodput=float(sum(u["thr"] for u in be)), upf_sndbuf_errors=tcd.get("upf_sndbuf_errors"))
    return res


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--cells", nargs="+", default=CELLS)
    ap.add_argument("--reps", type=int, default=3)
    ap.add_argument("--dur", type=int, default=40)
    ap.add_argument("--pipelines", nargs="+", default=None, help="default: the cell's oracle + " + " ".join(FIXED))
    a = ap.parse_args()
    A = json.load(open(os.path.join(GRID_OUT, "grid_analysis.json")))
    ue = t.pod(label="app=ueransim,component=ue"); upf = t.pod(label="nf=upf2") or t.pod(name_sub="upf2")
    rls = t.pod(name_sub="rl-policy-server")
    if rls:
        print("policy server:", t.set_server_mode(rls, "static"))
    tunnels = t.discover_tunnels(ue)
    print(f"ue={ue} upf={upf} {len(tunnels)} working tunnels")
    os.makedirs(OUT, exist_ok=True)
    path = os.path.join(OUT, "scheduler_hw.json")
    store = json.load(open(path)) if os.path.exists(path) else {}
    for cid in a.cells:
        meta = A["cells"][cid]
        cell = cell_from_meta(meta)
        if sum(cell.mix) > len(tunnels):
            print(f"skip {cid}: needs {sum(cell.mix)} tunnels"); continue
        pipes = a.pipelines or list(dict.fromkeys([meta["oracle"]] + FIXED))
        print(f"\n== {cid}: mix {cell.mix} rho {cell.rho:.2f} be {cell.be_source} gaming {cell.gaming_source} tc {cell.capacity_mbps():.1f} Mbit")
        for pname in pipes:
            model = model_prediction(cell, pname, reps=a.reps, seconds=a.dur)
            reps = []
            for rep in range(a.reps):
                try:
                    r = run_case(cell, pname, ue, upf, tunnels, a.dur, rep)
                except Exception as e:
                    print(f"   {pname} rep{rep}: FAILED {e!r}"[:300]); continue
                r["cell"] = cid; reps.append(r)
                print(f"   {pname:26s} rep{rep}: worst-UE {r['gbr_worst_ue']:.3f} gaming {r['gaming_thr_per_ue']:.2f}/UE loss {100*r['gaming_loss']:.1f}% "
                      f"RTT {r['gaming_rtt']:.1f} | BE {100*r['be_frac']:.0f}% | model worst-UE {model['gbr_worst_ue']:.3f} gaming "
                      f"{model['gaming_thr_per_ue']:.2f} loss {100*model['gaming_loss']:.1f}% RTT {model['gaming_rtt']:.1f} BE {100*model['be_frac']:.0f}%")
            m = lambda k: float(np.nanmean([r[k] for r in reps])) if reps else float("nan")
            store[f"{cid}|{pname}"] = dict(cell=cid, meta=meta, pipeline=pname, model=model, reps=reps,
                                           measured={k: m(k) for k in ("gbr_worst_ue", "gaming_thr_per_ue", "gaming_loss", "gaming_rtt", "be_frac", "be_goodput")})
            with open(path, "w") as fh:
                json.dump(store, fh, indent=1, default=float)
    print(t.set_tc(upf, f"{Cell(mix=(1, 2, 2), rho=1.4).capacity_mbps():.2f}mbit", None, queue="rr3",
                   voice_ips=t.ue_ips(ue, tunnels[:1]), gaming_ips=t.ue_ips(ue, tunnels[1:3]), be_ips=t.ue_ips(ue, tunnels[3:5])))
    print("saved", os.path.relpath(path, ROOT))


if __name__ == "__main__":
    main()
