#!/usr/bin/env python3
"""
pl_e2e_frozen.py — HARDWARE end-to-end test of the frozen downlink pipeline THROUGH THE PCF INTERFACE:
admission (per-UE RFC 2698 policers) -> queueing (one FIFO per flow) -> scheduling (strict priority across classes,
round robin inside a class), all on UPF2's N3 link, with rates changed IN PLACE by set_final_pipeline.set_rates while
traffic runs. The tree is built by FrozenPipeline.apply (not the campaign harness's builder), so what is tested is
exactly what the PCF will drive.

Traffic: the colour-contention scenario at 80 % voice+gaming load (DECISIONS.md D3): 2 voice, 4 gaming 12 Mbit/s
constant, 5 best-effort (one greedy 40 Mbit/s constant, four 3 Mbit/s on/off 1 s/1 s). Sequenced UDP from PC2
(pl_testbed_live SENDER/METER): exact per-second loss and one-way delay per flow. Timeline (sender seconds):
    0-20   no policing (PCF has not acted)
    20     set_rates(greedy UE, CIR 2 Mbit/s, CBS 25 kB, PIR 5 Mbit/s, PBS 62.5 kB)    [in place]
    45     clear_rates(greedy UE)                                                        [in place]
Per-UE tc counters (policer colours; per-flow queue sent/dropped) are snapshotted just before and just after each
PCF action; the transition between the two snapshots belongs to neither phase.

Pass criteria (each stage separately):
  admission   phase 2: greedy delivered within [0.90, 1.03] x PIR; its red share ~ (offered - PIR)/offered; excess
              packets > 0 and green ~ CIR; phases 1 and 3: no red, no excess on any UE (unpoliced)
  queueing    per UE over the run: offered at N3 = red + queue sent + queue dropped (+-0.5 %), and packets received
              at the UE = its own queue's sent (+-0.5 %) -> every packet of every UE went through ITS OWN FIFO
  scheduling  voice and gaming meet the per-second SLA in >= 95 % of flow-seconds in every phase (best-effort never
              takes their capacity); gaming p95 one-way delay < 50 ms; the modest best-effort flows get >= 95 % of their
              demand in every phase (per-flow round robin shields them from the greedy flow); phase 1 is work-conserving
              (delivered >= 97 % of the link while best-effort demand exceeds the residual)
Version 2 (run ids e2e_frozen_v2_*): v1 took the boundary snapshot before the PCF action and compared queue counters
with the 65 scored seconds only (senders run 67 s), and had an ill-posed check (it assumed the modest flows were
squeezed before policing); v1 raw runs are kept under results/raw/testbed_live/e2e_frozen_rep*.

    python3 pl_e2e_frozen.py --reps 3      -> results/csv/e2e_frozen.csv, results/E2E_FROZEN.md, raw per run
"""
import argparse, json, os, re, subprocess, sys, time
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import numpy as np
import pandas as pd

import pl_testbed_live as L
import set_final_pipeline as F
from pl_config import ROOT, code_version
from pl_metrics import flow_second_ok

t, PT = L.t, L.PT
OUT = os.path.join(ROOT, "results", "csv", "e2e_frozen.csv")
REPORT = os.path.join(ROOT, "results", "E2E_FROZEN.md")
T_SET, T_CLEAR = 20, 45
CIR, CBS, PIR, PBS = 2.0, 25_000, 5.0, 62_500
PHASES = {"1 unpoliced": (5, T_SET), "2 greedy policed": (T_SET + 3, T_CLEAR), "3 cleared": (T_CLEAR + 3, L.RUN_S)}


def class_counters(fp):
    """per UE ip: its leaf class (drr) sent / dropped packets, read from the live tree."""
    o = fp._sh("tc -s class show dev n3\necho @@F\nfor q in $(tc qdisc show dev n3 | awk '$2==\"drr\"{print $3}'); do "
               "echo \"@@Q $q\"; tc filter show dev n3 parent $q; done\n")
    cls_txt, flt_txt = o.split("@@F", 1)
    stats, cur = {}, None
    for line in cls_txt.splitlines():
        m = re.match(r"class (\w+) (\S+) ", line)
        if m:
            cur = m.group(2) if m.group(1) == "drr" else None
        m = re.search(r"Sent (\d+) bytes (\d+) pkt \(dropped (\d+)", line)
        if m and cur:
            stats[cur] = dict(sent_p=int(m.group(2)), drop_p=int(m.group(3)))
    ipcls, fl = {}, None
    for line in flt_txt.splitlines():
        m = re.search(r"flowid (\S+)", line)
        if m:
            fl = m.group(1)
        m = re.search(r"match ([0-9a-f]{8})/ffffffff at 60", line)
        if m and fl:
            ipcls[".".join(str(int(m.group(1)[i:i + 2], 16)) for i in range(0, 8, 2))] = fl
    return {ip: dict(cls=c, **stats.get(c, dict(sent_p=0, drop_p=0))) for ip, c in ipcls.items()}


def snap(fp):
    pol = fp.counters(); cls = class_counters(fp)
    return {ip: dict(pol.get(ip, {}), **{f"q_{k}": v for k, v in cls.get(ip, {}).items()}) for ip in fp.all}


def diff(a, b):
    return {ip: {k: b[ip].get(k, 0) - a[ip].get(k, 0) for k in b[ip] if isinstance(b[ip].get(k), int)} for ip in b}


class PcfScript:
    """the 'PCF': acts at fixed sender seconds through set_rates / clear_rates, snapshots counters at each boundary."""
    def __init__(self, live, p):
        self.live, self.p, self.n = live, p, 0
        self.snaps, self.events = [], []

    def reset(self, cell):
        pass

    def act(self, cell, window):
        k = self.n * L.PERIOD; self.n += 1
        fp = self.live.fp
        if fp is not None and k in (T_SET, T_CLEAR):
            pre = snap(fp)
            ip = self.live.greedy_ip
            w0 = time.time()
            r = fp.set_rates(ip, CIR, CBS, PIR, PBS) if k == T_SET else fp.clear_rates(ip)
            self.events.append(dict(t=k, wall=w0, took_s=time.time() - w0, ue=ip, rates=r))
            self.snaps.append((k, pre, snap(fp)))         # phase before ends at `pre`, phase after starts at the post snapshot
        return self.p


class FrozenLive(L.Live):
    fp = None

    def apply(self, p, t_rel):
        if self.fp is None:
            self.fp = F.FrozenPipeline(self.upf, self.ips)
            w0 = time.time()
            st = self.fp.apply(self.cell.capacity_mbps() * 512.0 / 576.0)      # payload link rate -> tc x 598/512
            self.rebuilds.append(dict(t=t_rel, wall_start=w0, wall_end=time.time(), pipeline="frozen design",
                                      adm=json.dumps(dict(mode="frozen")), tc=st["tc_rate"]))
            self.snap0 = snap(self.fp)
        self.cur_label = L.plabel(p)


def analyse(live, recs, ctrl, snap_end):
    flows = {k: (c, ip) for k, c, ti, ip, port in live.flows}
    bounds = [live.snap0] + [x for _, pre, post in ctrl.snaps for x in (pre, post)] + [snap_end]
    phase_cnt = {name: diff(bounds[2 * i], bounds[2 * i + 1]) for i, name in enumerate(PHASES)}
    run_cnt = diff(live.snap0, snap_end)
    g = live.greedy_key; gip = flows[g][1]
    res, checks = {}, []

    def sec_rows(a, b):
        return [r for r in recs if a <= r["t"] < b]

    for ph, (a, b) in PHASES.items():
        R = sec_rows(a, b)
        d = dict(phase=ph)
        for cls in ("voice", "gaming"):
            ks = [k for k, (c, _) in flows.items() if c == cls]
            oks = [flow_second_ok(cls, r["flows"][k]) for r in R for k in ks if r["flows"][k]["tx"] > 1e-9]
            d[f"{cls}_sla_pct"] = 100.0 * np.mean(oks) if oks else float("nan")
        gp = [r["flows"][k]["delay_p95"] for r in R for k, (c, _) in flows.items() if c == "gaming"]
        d["gaming_p95_ms"] = float(np.nanmax(gp)) if gp else float("nan")
        d["total_delivered_mbps"] = float(np.mean([sum(x["srv"] for x in r["flows"].values()) for r in R]))
        d["greedy_offered_mbps"] = float(np.mean([r["flows"][g]["tx"] for r in R]))
        d["greedy_delivered_mbps"] = float(np.mean([r["flows"][g]["srv"] for r in R]))
        mod = [k for k, (c, _) in flows.items() if c == "be" and k != g]
        off = sum(r["flows"][k]["tx"] for r in R for k in mod); dl = sum(r["flows"][k]["srv"] for r in R for k in mod)
        d["modest_delivered_share_pct"] = 100.0 * dl / off if off else float("nan")
        c = phase_cnt[ph][gip]
        d["greedy_offered_pkts_n3"] = c.get("offered_pkts", 0); d["greedy_red_pkts"] = c.get("red_pkts", 0)
        d["greedy_excess_pkts"] = c.get("excess_pkts", 0); d["greedy_green_pkts"] = c.get("green_pkts", 0)
        d["other_ues_red_pkts"] = sum(v.get("red_pkts", 0) for ip, v in phase_cnt[ph].items() if ip != gip)
        d["other_ues_excess_pkts"] = sum(v.get("excess_pkts", 0) for ip, v in phase_cnt[ph].items() if ip != gip)
        res[ph] = d

    p1, p2, p3 = (res[k] for k in PHASES)
    dur2 = PHASES["2 greedy policed"][1] - PHASES["2 greedy policed"][0]
    checks.append(("admission: greedy delivered within [0.90, 1.03] x PIR while policed",
                   0.90 * PIR <= p2["greedy_delivered_mbps"] <= 1.03 * PIR, f"{p2['greedy_delivered_mbps']:.2f} Mbit/s vs PIR {PIR}"))
    exp_red = max(0.0, 1 - PIR / max(1e-9, p2["greedy_offered_mbps"]))
    got_red = p2["greedy_red_pkts"] / max(1, p2["greedy_offered_pkts_n3"])
    checks.append(("admission: red share = (offered - PIR) / offered (+-3 pp)", abs(got_red - exp_red) <= 0.03,
                   f"red {100 * got_red:.1f} % vs expected {100 * exp_red:.1f} %"))
    adm_pk = p2["greedy_green_pkts"] + p2["greedy_excess_pkts"]
    green_frac = p2["greedy_green_pkts"] / max(1, adm_pk)
    checks.append(("admission: green ~ CIR / PIR of admitted packets, excess > 0 (+-5 pp)",
                   p2["greedy_excess_pkts"] > 0 and abs(green_frac - CIR / PIR) <= 0.05,
                   f"green {100 * green_frac:.1f} % of admitted (CIR/PIR {100 * CIR / PIR:.0f} %), excess {p2['greedy_excess_pkts']} pkts"))
    checks.append(("admission: no red / excess on any UE while unpoliced (phases 1, 3) or on other UEs (phase 2)",
                   p1["greedy_red_pkts"] + p1["greedy_excess_pkts"] + p3["greedy_red_pkts"] + p3["greedy_excess_pkts"]
                   + sum(r["other_ues_red_pkts"] + r["other_ues_excess_pkts"] for r in (p1, p2, p3)) == 0,
                   f"phase1 {p1['greedy_red_pkts']}/{p1['greedy_excess_pkts']}, phase3 {p3['greedy_red_pkts']}/{p3['greedy_excess_pkts']}, "
                   f"others {sum(r['other_ues_red_pkts'] + r['other_ues_excess_pkts'] for r in (p1, p2, p3))}"))
    checks.append(("admission: clear_rates restores the greedy flow (phase 3 delivered >= 0.8 x phase 1)",
                   p3["greedy_delivered_mbps"] >= 0.8 * p1["greedy_delivered_mbps"],
                   f"{p1['greedy_delivered_mbps']:.2f} -> {p2['greedy_delivered_mbps']:.2f} -> {p3['greedy_delivered_mbps']:.2f} Mbit/s"))
    # queueing: conservation per UE over the whole run
    worst_c, worst_r, qrows = 0.0, 0.0, []
    M = live.final or live.meter                          # every sender second the meter saw (senders run RUN_S + 2 s)
    rx_tot = {k: sum(int(v[0]) for v in M.get(k, {}).values()) for k in flows}
    for k, (c, ip) in flows.items():
        x = run_cnt[ip]
        off = x.get("offered_pkts", 0)
        acc = x.get("red_pkts", 0) + x.get("q_sent_p", 0) + x.get("q_drop_p", 0)
        ec = abs(off - acc) / max(1, off)
        er = abs(rx_tot[k] - x.get("q_sent_p", 0)) / max(1, x.get("q_sent_p", 0))
        worst_c, worst_r = max(worst_c, ec), max(worst_r, er)
        qrows.append(dict(flow=k, cls=c, ue_ip=ip, queue=live_cls(live, ip), n3_offered=off, red=x.get("red_pkts", 0),
                          queue_sent=x.get("q_sent_p", 0), queue_dropped=x.get("q_drop_p", 0), ue_received=rx_tot[k]))
    checks.append(("queueing: per UE, N3 offered = red + own-queue sent + own-queue dropped (+-0.5 %)", worst_c <= 0.005,
                   f"worst {100 * worst_c:.2f} %"))
    checks.append(("queueing: per UE, packets received at the UE = own-queue sent (+-0.5 %)", worst_r <= 0.005,
                   f"worst {100 * worst_r:.2f} %"))
    qs = [r["queue"] for r in qrows]
    checks.append(("queueing: one distinct FIFO per flow", len(set(qs)) == len(qs) and None not in qs, f"{len(set(qs))} queues for {len(qs)} flows"))
    for ph, d in res.items():
        checks.append((f"scheduling: voice and gaming SLA >= 95 % of flow-seconds, phase {ph}",
                       d["voice_sla_pct"] >= 95 and d["gaming_sla_pct"] >= 95, f"voice {d['voice_sla_pct']:.1f} %, gaming {d['gaming_sla_pct']:.1f} %"))
    checks.append(("scheduling: gaming p95 one-way delay < 50 ms in every phase", max(d["gaming_p95_ms"] for d in res.values()) < 50,
                   ", ".join(f"{d['gaming_p95_ms']:.1f}" for d in res.values()) + " ms"))
    checks.append(("scheduling: per-flow round robin protects the modest best-effort flows from the greedy one (>= 95 % of their demand, every phase)",
                   min(d["modest_delivered_share_pct"] for d in res.values()) >= 95,
                   " -> ".join(f"{d['modest_delivered_share_pct']:.1f} %" for d in res.values())))
    link = live.cell.capacity_mbps() * 512.0 / 576.0
    checks.append(("scheduling: work-conserving while best-effort demand exceeds the residual (phase 1 delivered >= 97 % of the link)",
                   p1["total_delivered_mbps"] >= 0.97 * link, f"{p1['total_delivered_mbps']:.2f} of {link:.2f} Mbit/s"))
    return res, checks, qrows


def live_cls(live, ip):
    return class_counters(live.fp).get(ip, {}).get("cls") if not hasattr(live, "_cls") else live._cls.get(ip, {}).get("cls")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--reps", type=int, default=3)
    a = ap.parse_args()
    import pl_colour2
    cell = pl_colour2.contention_cell(0.80, "constant", 0)[0]
    ue = t.pod(label="app=ueransim,component=ue"); upf = t.pod(label="nf=upf2") or t.pod(name_sub="upf2")
    tunnels = t.discover_tunnels(ue)
    print(f"ue={ue} upf={upf} {len(tunnels)} tunnels; mix {cell.mix} capacity {cell.capacity_mbps():.1f} Mbit/s (576-B basis)", flush=True)
    rows, lines = [], []
    for rep in range(a.reps):
        ok_run = False
        for attempt in range(2):                          # retry once, then log
            L.wait_node_ok()
            live = FrozenLive(cell, "e2e frozen, contention moderate", 0, None, "frozen design via PCF interface", rep, ue, upf,
                              tunnels, f"e2e_frozen_v2_rep{rep}_a{attempt}")
            srcs = live.source_cfgs(L.RUN_S + 2)
            be = [k for k, c, *_ in live.flows if c == "be"]
            mean = {k: (np.mean(srcs[k]["sched"]) if srcs[k].get("kind") == "sched" else srcs[k].get("rate", 0)) for k in be}
            live.greedy_key = max(be, key=mean.get)
            live.greedy_ip = next(ip for k, c, ti, ip, port in live.flows if k == live.greedy_key)
            ctrl = PcfScript(live, F.frozen_pipeline(cell)); live.ctrl = ctrl
            try:
                recs, info = live.run()
                live._cls = class_counters(live.fp)
                snap_end = snap(live.fp)
                bad = L.validity(recs, info, cell)
                rawp = live.write_raw(recs, dict(info, invalid=bad, pcf_events=ctrl.events))
            except Exception as e:
                bad, rawp = [f"FAILED {e!r}"[:300]], None
            if bad:
                print(f"   rep{rep} attempt {attempt + 1} invalid: {bad}", flush=True)
                continue
            res, checks, qrows = analyse(live, recs, ctrl, snap_end)
            npass = sum(1 for c in checks if c[1])
            print(f"   rep{rep}: {npass}/{len(checks)} checks pass; set_rates took "
                  + ", ".join(f"{e['took_s']:.2f} s" for e in ctrl.events), flush=True)
            for c in checks:
                print(f"      [{'PASS' if c[1] else 'FAIL'}] {c[0]}: {c[2]}", flush=True)
            for c in checks:
                rows.append(dict(rep=rep, check=c[0], passed=bool(c[1]), value=c[2], raw_dir=rawp))
            pd.DataFrame([dict(rep=rep, **d) for d in res.values()]).to_csv(OUT.replace(".csv", f"_phases_rep{rep}.csv"), index=False)
            pd.DataFrame(qrows).to_csv(OUT.replace(".csv", f"_queues_rep{rep}.csv"), index=False)
            lines.append((rep, res, checks, qrows, ctrl.events, rawp))
            ok_run = True
            break
        if not ok_run:
            rows.append(dict(rep=rep, check="run", passed=False, value="; ".join(bad), raw_dir=None))
        pd.DataFrame(rows).to_csv(OUT, index=False)
    write_report(lines, rows, cell)
    F.apply_default()                                     # leave the frozen tree (all UEs, unpoliced) in place
    print("saved", OUT, REPORT)


def write_report(lines, rows, cell):
    L_ = ["# End-to-end test of the frozen pipeline through the PCF interface (hardware)\n",
          f"Generated by `scripts/rl/pl_e2e_frozen.py` ({code_version().get('git_commit', '')[:10]}). Admission (per-UE RFC 2698 "
          "policers) → queueing (one FIFO per flow) → scheduling (strict priority voice > gaming > best-effort, round robin "
          "inside a class) on UPF2's N3 link, built by `FrozenPipeline.apply`; the greedy best-effort UE is policed at "
          f"t = {T_SET} s with `set_rates(ue, CIR {CIR:g} Mbit/s, CBS {CBS} B, PIR {PIR:g} Mbit/s, PBS {PBS} B)` and released at "
          f"t = {T_CLEAR} s with `clear_rates`, in place, while traffic runs. Traffic: colour-contention scenario, voice + gaming "
          f"at 80 % of the link, mix {cell.mix} (voice, gaming, best-effort; one greedy 40 Mbit/s + four 3 Mbit/s on/off).\n"]
    df = pd.DataFrame(rows)
    if len(df):
        L_.append(f"**{int(df.passed.sum())} of {len(df)} checks pass over {df.rep.nunique()} reps.**\n")
        piv = df.pivot_table(index="check", columns="rep", values="passed", aggfunc="first")
        L_.append("| check | " + " | ".join(f"rep {r}" for r in piv.columns) + " |")
        L_.append("|---|" + "---|" * len(piv.columns))
        for chk in dict.fromkeys(df.check):
            vals = [df[(df.check == chk) & (df.rep == r)] for r in piv.columns]
            L_.append(f"| {chk} | " + " | ".join(("PASS" if v.passed.iloc[0] else "**FAIL**") + f": {v.value.iloc[0]}" if len(v) else "–" for v in vals) + " |")
        L_.append("")
    for rep, res, checks, qrows, ev, rawp in lines:
        L_.append(f"## Rep {rep} (`{rawp}`)\n")
        L_.append("PCF actions: " + "; ".join(f"t={e['t']} s {e['ue']} → CIR {e['rates']['cir_mbps']:g} / PIR {e['rates']['pir_mbps']:g} Mbit/s "
                                               f"(applied in {e['took_s']:.2f} s)" for e in ev) + "\n")
        ph = pd.DataFrame(list(res.values()))
        cols = ["phase", "voice_sla_pct", "gaming_sla_pct", "gaming_p95_ms", "greedy_offered_mbps", "greedy_delivered_mbps",
                "greedy_red_pkts", "greedy_excess_pkts", "greedy_green_pkts", "modest_delivered_share_pct"]
        L_.append("| " + " | ".join(cols) + " |"); L_.append("|" + "---|" * len(cols))
        for _, r in ph[cols].iterrows():
            L_.append("| " + " | ".join(f"{v:.2f}" if isinstance(v, float) else str(v) for v in r.values) + " |")
        L_.append("\nPer flow over the whole run (packets): N3 offered = red + own-queue sent + own-queue dropped; UE received = own-queue sent.\n")
        q = pd.DataFrame(qrows)
        L_.append("| " + " | ".join(q.columns) + " |"); L_.append("|" + "---|" * len(q.columns))
        for _, r in q.iterrows():
            L_.append("| " + " | ".join(str(v) for v in r.values) + " |")
        L_.append("")
    open(REPORT, "w").write("\n".join(L_) + "\n")


if __name__ == "__main__":
    main()
