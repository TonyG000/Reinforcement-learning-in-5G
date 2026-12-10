#!/usr/bin/env python3
"""
testbed_sched_controller.py — the pipeline chooser in closed loop on the real UPF.

Every 5 s a controller reads the N3 tc counters (per class sent / dropped / backlog, 1 s bins inside the window),
builds scheduler_env.observe()'s observation, picks one of the 54 pipelines and, if it changed, rebuilds the tc tree
(testbed_eval.set_tc(queue="hier", ...), yellow tier included). Traffic replays a grid cell exactly as
test_scheduler_hw.py does. Controllers: agent (PPO), lookup (starvation-safe, told the distribution), fixed winner.

    python3 scripts/rl/testbed_sched_controller.py --cells balanced_bursty__d05 light-load_bursty__d06 --reps 2
Writes sla_compare_rr3/scheduler_closed_loop/closed_loop.json
"""
import argparse, json, os, sys, threading, time
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.abspath(os.path.join(HERE, "..", ".."))
sys.path.insert(0, HERE)
import numpy as np

import testbed_eval as t
from scheduler_env import observe, PIPE_NAMES, STARVE_MIN, LAMBDA, FeedbackPipeline, FEEDBACK_VARIANTS
from scheduler_grid import _admission, SCHEDS, OUT as GRID_OUT
from test_scheduler_hw import (cell_from_meta, schedules_for, VOICE_BW, VOICE_MBPS, ue_margin)
from test_admission_police import run_onoff_flows, kill_generators, gaming_schedule, GAMING_PORT0

OUT = os.path.join(ROOT, "sla_compare_rr3", "scheduler_closed_loop")
FEEDBACK_NAME = json.load(open(os.path.join(ROOT, "sla_compare_rr3", "scheduler_agent", "feedback_choice.json")))["chosen"]
PERIOD = 5.0
PKT = 590
LIM = {"voice": 128, "gaming": 128, "be": 1500}


def apply_pipeline(upf, cell, name, ips):
    a, s = name.split("|")
    y = None
    if a == "yellow":
        adm = _admission(cell, a)
        y = dict(rate_mbps=adm.rate_mbps, depth_s=adm.depth_s, shaper_s=adm.shaper_s, excess=adm.excess)
    t.set_tc(upf, f"{cell.capacity_mbps():.2f}mbit", None, queue="hier", voice_ips=ips["voice"], gaming_ips=ips["gaming"],
             be_ips=ips["be"], sched=SCHEDS[s], yellow=y)


def cls_bytes(tc, c):
    if c == "be":
        return tc.get("be_sent_bytes", 0) + tc.get("yellow_sent_bytes", 0) + tc.get("all_sent_bytes", 0) * 0
    return tc.get(f"{c}_sent_bytes", 0)


def window_row(cell, snaps, dt_total):
    """snaps: list of tc_stats snapshots, one per second, over the window (first = start). -> a row like Pipeline.advance()."""
    first, last = snaps[0], snaps[-1]
    d = lambda k: max(0, last.get(k, 0) - first.get(k, 0))
    row = {}
    for f, c in (("voice", "voice"), ("gaming", "gaming"), ("nongbr", "be")):
        sent = (d(f"{c}_sent_bytes") + (d("yellow_sent_bytes") if c == "be" else 0)) * 8 / 1e6 / dt_total * 512 / PKT
        drop = (d(f"{c}_dropped_pkts") + (d("yellow_dropped_pkts") if c == "be" else 0)) * PKT * 8 / 1e6 / dt_total * 512 / PKT
        tx = sent + drop
        bl = last.get(f"{c}_backlog_pkts", 0)
        delay = 1.5 + 1000.0 * bl * PKT * 8 / 1e6 / max(1e-3, sent)
        bins = [max(0, snaps[i + 1].get(f"{c}_sent_bytes", 0) - snaps[i].get(f"{c}_sent_bytes", 0)) for i in range(len(snaps) - 1)]
        pm = float(max(bins) / np.mean(bins)) if bins and np.mean(bins) > 0 else 1.0
        row[f] = dict(tx_mbps=tx, thr_mbps=sent, loss_frac=drop / tx if tx > 1e-9 else 0.0, delay_ms=delay, n=1, peak_to_mean=pm)
    be_tx = []
    for i in range(len(snaps) - 1):
        s0, s1 = snaps[i], snaps[i + 1]
        sb = sum(max(0, s1.get(k, 0) - s0.get(k, 0)) for k in ("be_sent_bytes", "yellow_sent_bytes"))
        db = sum(max(0, s1.get(k, 0) - s0.get(k, 0)) for k in ("be_dropped_pkts", "yellow_dropped_pkts")) * PKT
        be_tx.append((sb, sb + db))
    row["be_frac"] = row["nongbr"]["thr_mbps"] / row["nongbr"]["tx_mbps"] if row["nongbr"]["tx_mbps"] > 1e-9 else 1.0
    row["be_starve"] = float(min((a / b) for a, b in be_tx if b > 0)) if any(b > 0 for _, b in be_tx) else 1.0
    import sla
    ms = []
    for f in ("voice", "gaming"):
        p = sla.DEFAULT_PROFILES[f]; x = row[f]
        ms.append(min(sla.m_delay(x["delay_ms"], p.pdb_ms), sla.m_drop(x["loss_frac"], p.loss_tol), 1.0))
    row["gbr_worst_ue"] = row["gbr_score"] = float(min(ms))
    row["backlog_frac"] = {"voice": min(1, last.get("voice_backlog_pkts", 0) / LIM["voice"]),
                           "gaming": min(1, last.get("gaming_backlog_pkts", 0) / LIM["gaming"]),
                           "be": min(1, last.get("be_backlog_pkts", 0) / LIM["be"])}
    return row


def run_case(cell, cid, model_name, ctrl, ue, upf, tunnels, dur, rep, agent=None, lookup=None, fixed=None):
    nv, ng, nn = cell.mix
    tv, tg, tb = tunnels[:nv], tunnels[nv:nv + ng], tunnels[nv + ng:nv + ng + nn]
    ips = {"voice": t.ue_ips(ue, tv), "gaming": t.ue_ips(ue, tg), "be": t.ue_ips(ue, tb)}
    fb = None
    if ctrl == "feedback":
        fb = FeedbackPipeline(**FEEDBACK_VARIANTS[FEEDBACK_NAME]); fb.reset(cell)
    cur = {"agent": "none|wrr1-1-1/wrr", "lookup": lookup, "fixed": fixed, "feedback": fb.cur if fb else None}[ctrl]
    apply_pipeline(upf, cell, cur, ips)
    t._clean_iperf(ue); kill_generators(ue)
    g_iperf, b_iperf = cell.gaming_source == "constant", cell.be_source == "constant"
    tl = tv + (tg if g_iperf else []) + (tb if b_iperf else [])
    holder, gen, threads = {}, {}, []
    th = threading.Thread(target=lambda: holder.update(r=t.run_one(ue, upf, nv, ng if g_iperf else 0, nn if b_iperf else 0, VOICE_BW,
                                                                  "12M", "20M", dur, tl, probe={"voice": tv[0], "gaming": tg[0], "nongbr": tb[0]})))
    th.start(); time.sleep(2.0)
    gdur = dur - 6
    sch = schedules_for(cell, rep, gdur)
    if not g_iperf:
        gs = [sch[("gaming", j)] for j in range(ng)] if cell.gaming_source == "trace" else [gaming_schedule("onoff", seconds=gdur + 5)] * ng
        threads.append(threading.Thread(target=lambda: gen.update(g=run_onoff_flows(ue, ips["gaming"], gdur, offsets=[0.0] * ng, plen=512,
                        schedules=[x[0] for x in gs], port0=GAMING_PORT0, bin_s=gs[0][1], tag="gam", clean=False))))
    if not b_iperf:
        kw = dict(on_rate=40.0, on_s=1.0, off_s=1.0) if cell.be_source == "onoff" else dict(schedules=[sch[("nongbr", j)][0] for j in range(nn)], bin_s=1.0)
        threads.append(threading.Thread(target=lambda: gen.update(b=run_onoff_flows(ue, ips["be"], gdur, offsets=[0.0] * nn, tag="be", clean=False, **kw))))
    for x in threads:
        x.start(); time.sleep(1.0)
    log, snaps = [], [t.tc_stats(upf)]
    t_end = time.time() + gdur - 3
    while time.time() < t_end:
        time.sleep(1.0)
        snaps.append(t.tc_stats(upf))
        if len(snaps) - 1 >= PERIOD:
            row = window_row(cell, snaps, PERIOD)
            new = cur
            if ctrl == "agent":
                a, _ = agent.predict(observe(cell, row, cur), deterministic=True); new = PIPE_NAMES[int(a)]
            elif ctrl == "feedback":
                new = fb.act(cell, row)
            log.append(dict(pipeline=cur, gbr_window=row["gbr_worst_ue"], be_frac=row["be_frac"], be_starve=row["be_starve"],
                            gaming_loss=row["gaming"]["loss_frac"]))
            if new != cur:
                apply_pipeline(upf, cell, new, ips); cur = new
            snaps = [t.tc_stats(upf)]
    for x in threads:
        x.join()
    th.join()
    flows, rtt, tcd, out, err = holder["r"]
    ues = [dict(cls={"voice": "voice", "gaming": "gaming", "nongbr": "be"}[c], thr=thr, sent={"voice": VOICE_MBPS, "gaming": 12.0, "nongbr": 20.0}[c],
                loss=l / 100.0) for c, i, thr, l in flows]
    for key, c in (("g", "gaming"), ("b", "be")):
        for f in gen.get(key, []):
            ues.append(dict(cls=c, thr=f["recv_bytes"] * 8 / 1e6 / gdur, sent=f["sent_bytes"] * 8 / 1e6 / gdur,
                            loss=(1 - f["recv_bytes"] / f["sent_bytes"]) if f["sent_bytes"] else float("nan")))
    rtts = {"voice": rtt.get("voice", 1.5), "gaming": rtt.get("gaming", 1.5), "be": rtt.get("nongbr", 1.5)}
    margins = [ue_margin(u["cls"], u["thr"], u["sent"], u["loss"], rtts[u["cls"]] if rtts[u["cls"]] == rtts[u["cls"]] else 1.5)
               for u in ues if u["cls"] in ("voice", "gaming")]
    be = [u for u in ues if u["cls"] == "be"]
    starve = min((w["be_starve"] for w in log), default=1.0)
    be_frac = float(sum(u["thr"] for u in be) / max(1e-9, sum(u["sent"] for u in be)))
    worst = float(min(margins)) if margins else float("nan")
    return dict(cell=cid, controller=ctrl, rep=rep, decisions=log, ues=ues, rtt=rtts, gbr_worst_ue=worst, be_frac=be_frac, be_starve=starve,
                reward=worst + LAMBDA * be_frac - max(0.0, STARVE_MIN - starve) / STARVE_MIN,
                gaming_thr=float(np.mean([u["thr"] for u in ues if u["cls"] == "gaming"])),
                gaming_loss=float(np.mean([u["loss"] for u in ues if u["cls"] == "gaming"])))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--cells", nargs="+", default=["balanced_bursty__d05", "light-load_bursty__d06"])
    ap.add_argument("--controllers", nargs="+", default=["agent", "lookup", "fixed"])
    ap.add_argument("--agent", default=os.path.join(HERE, "sched_agents", "main_s3.zip"))
    ap.add_argument("--reps", type=int, default=2)
    ap.add_argument("--dur", type=int, default=65)
    a = ap.parse_args()
    from stable_baselines3 import PPO
    agent = PPO.load(a.agent, device="cpu")
    A = json.load(open(os.path.join(GRID_OUT, "grid_analysis.json")))
    ue = t.pod(label="app=ueransim,component=ue"); upf = t.pod(label="nf=upf2") or t.pod(name_sub="upf2")
    tunnels = t.discover_tunnels(ue)
    os.makedirs(OUT, exist_ok=True); path = os.path.join(OUT, "closed_loop.json")
    store = json.load(open(path)) if os.path.exists(path) else {}
    for cid in a.cells:
        meta = A["cells"][cid]; cell = cell_from_meta(meta); m = meta["model"]
        lookup = A["models"][m]["best_fixed_nostarve"]["pipeline"]; fixed = A["global_best_fixed"]["pipeline"]
        print(f"\n== {cid} ({m}): lookup {lookup}, fixed {fixed}")
        for ctrl in a.controllers:
            reps = []
            for rep in range(a.reps):
                r = run_case(cell, cid, m, ctrl, ue, upf, tunnels, a.dur, rep, agent=agent, lookup=lookup, fixed=fixed)
                reps.append(r)
                picks = [d["pipeline"] for d in r["decisions"]]
                print(f"   {ctrl:7s} rep{rep}: reward {r['reward']:.3f} worst-UE {r['gbr_worst_ue']:.3f} gaming {r['gaming_thr']:.2f} loss {100*r['gaming_loss']:.1f}% "
                      f"BE {100*r['be_frac']:.0f}% worst-second BE {100*r['be_starve']:.0f}% | picks {sorted(set(picks))}")
            store[f"{cid}|{ctrl}"] = dict(cell=cid, model=m, controller=ctrl, reps=reps,
                                          mean={k: float(np.mean([r[k] for r in reps])) for k in ("reward", "gbr_worst_ue", "be_frac", "be_starve", "gaming_thr", "gaming_loss")})
            json.dump(store, open(path, "w"), indent=1, default=float)
    print("saved", os.path.relpath(path, ROOT))


if __name__ == "__main__":
    main()
