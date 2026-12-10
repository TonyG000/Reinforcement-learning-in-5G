#!/usr/bin/env python3
"""Why does EDF across classes lose more voice on the testbed than in the simulator? (13 Oct 2026)
1. Run the configuration on the testbed in audit mode (the qdisc logs every arrival, dequeue decision and drop with the
   state it saw), ~8 s of logged traffic at gaming 0.9.
2. Check the qdisc's decisions against the independent checker (ps_audit_check: its own model of every queue).
3. Replay the EXACT logged arrivals (time, flow, class, size) through the simulator with the same configuration and compare
   voice drop-late and delivery decisions packet by packet.
   - simulator reproduces the testbed's voice drops on the recorded arrivals -> the cause is the ARRIVAL PATTERN (the
     simulator's own traffic generator is too clean);
   - it does not -> the two implementations differ; the first diverging decision is reported.
Usage: audit_replay.py run | analyse <run dir>"""
import json
import os
import sys
import time
from collections import Counter

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.dirname(HERE))
import ps_study3 as S                                              # noqa: E402
import ps_audit_check as AC                                        # noqa: E402

P = S.P
OUT = os.path.join(P.ROOT, "results", "pktsched", "testbed2", "audit")
CFGS = ["4pc.JSQP-pkt|RR|EDF|FIFO|late|class", "1pc|-|EDF|FIFO|late|none", "4pc.JSQP-pkt|RR|EDFV|FIFO|late|class"]
SCN = "g0.90"


def run(audit_s=8.0):
    S.OUT = os.path.join(P.ROOT, "results", "pktsched", "testbed2")
    upf, ue = P.pod("open5gs-upf2"), P.pod("ueransim-ue1")
    print(P.install(upf), flush=True)
    R = json.load(open(os.path.join(S.OUT, "roles.json")))
    dirs = []
    for c in CFGS:
        flows = S.bind(SCN, R["ips"], R["ok"], R["rest"])
        lim = P.PRE_S + audit_s + 3
        sched = [dict(x, pkts=[p for p in x["pkts"] if p[0] < lim]) for x in S.schedule(SCN, 1)]
        kv, bk, gf, ex = S.settings(c, SCN, flows)
        cfg = dict(S.parse_cid(c), _id=c, _scn=SCN, _kv=kv, _bk={str(k): v for k, v in bk.items()},
                   _gfbr={str(k): v for k, v in gf.items()}, _nq=ex["nq"], _climit=ex["climit"])
        rid = f"audit13__{SCN}__{c.replace('|', '_')}__{time.strftime('%Y%m%d_%H%M%S')}"
        P.C_BPS = int(S.SCN[SCN]["C"])
        info, recs = P.run_once(upf, ue, flows, cfg, sched, rid, audit_s=audit_s, dur=lim)
        dirs.append(os.path.join(P.RAW, rid))
        print("audit run", rid, "events lost:", info["stats_after"].get("ev_lost"), flush=True)
    P.restore(P.pod("open5gs-upf2"))
    json.dump(dirs, open(os.path.join(OUT, "audit_dirs.json"), "w"), indent=1)
    return dirs


def analyse(d):
    meta = json.load(open(os.path.join(d, "meta.json")))
    c = meta["cfg"]["_id"]
    ev = AC.parse(open(os.path.join(d, "audit.bin"), "rb").read())
    rep = AC.check(d, verbose=False)
    # arrivals as the qdisc saw them: enqueues + drops at enqueue (bucket, buffer, RED)
    arr = [e for e in ev if e["type"] == AC.EV_ENQ or (e["type"] == AC.EV_DROP and e["cause"] in (AC.DROP_TB, AC.DROP_BUF, AC.DROP_RED))]
    arr.sort(key=lambda e: (e["ts"], e["seq"]))
    t0 = arr[0]["ts"]
    fid_cls = {f["fid"]: S.CLS.index(f["cls"]) for f in meta["flows"]}
    # testbed outcomes per arrival seq
    # packet identity = the qdisc's global enqueue sequence number (enqueue and drop records carry it); a dequeue record
    # logs the state before the decision, so the packet sent is the head of the chosen queue: head_seq[q]
    tb_drop_dl = {e["seq"] for e in ev if e["type"] == AC.EV_DROP and e["cause"] == AC.DROP_DL}
    tb_deq = {}
    for e in ev:
        if e["type"] == AC.EV_DEQ and e["q"] < len(e["head_seq"]):
            tb_deq.setdefault(e["head_seq"][e["q"]], e["ts"])
    # simulator on the same arrivals: reuse sim_one's configuration path with an injected trace
    from pktsched.sim import simulate
    from pktsched.config import SimConfig, ClassConfig
    flows = S.flows_of(SCN)
    kv, bk, gf, ex = S.settings(c, SCN, flows)
    dd = S.parse_cid(c)
    buf = S.buffers(int(S.SCN[SCN]["C"]))
    aqm = {"tail": None, "late": "edf_drop", "RED": "red", "CODEL": "codel"}[dd["drop"]]
    classes = {}
    for ci, k in enumerate(S.CLS):
        classes[ci] = ClassConfig(n_queues=ex["nq"][k], buffer_pkts=buf[k], ordering="fifo",
                                  aqm=(aqm if not (aqm == "edf_drop" and ci == 2) else None),
                                  dispatch={"RR": "rr", "JSQP": "jsq_p", "JSQB": "jsq_b"}[ex["disp"]],
                                  granularity={"pkt": "packet", "flow": "flow"}[ex["gran"]],
                                  inner={"RR": "rr", "LQF": "lqf", "OHOL": "ohol"}[ex["inner"]])
    pl = {"none": None, "flow": "flow", "class": "class", "link": "link"}[dd["tb"]]
    sbk = {}
    for idx, (cir, cbs) in bk.items():
        sbk[idx if pl == "flow" else (idx - 64 if pl == "class" else "link")] = (cir, cbs)
    cfg = SimConfig(C_bps=float(S.SCN[SCN]["C"]), l_max_bytes=1514, classes=classes,
                    outer={"SP": "sp", "WFQ": "wfq", "EDF": "edf", "EDFV": "edfv"}[dd["outer"]],
                    wfq_weights={i: float(x) for i, x in enumerate(ex["w"])}, deadline_mode="pdb",
                    pdb_s={i: S.PDB_MS[k] / 1000 for i, k in enumerate(S.CLS)},
                    gfbr_bps={0: float(S.GFBR["voice"]), 1: float(S.GFBR["gaming"])},
                    gfbr_flow_bps={f["fid"]: float(gf[f["fid"]]) for f in flows if gf[f["fid"]]},
                    bucket_placement=pl, buckets=sbk, seed=1,
                    class_limit={i: ex["climit"][k] for i, k in enumerate(S.CLS) if ex["climit"][k]})
    rows = [((e["ts"] - t0) / 1e9, e["flow"], fid_cls.get(e["flow"], 2), e["len"], i) for i, e in enumerate(arr)]
    res = simulate(rows, cfg)
    seqs = [e["seq"] for e in arr]
    voice = [i for i, r in enumerate(rows) if r[2] == 0]
    tb_v_drop = sum(1 for i in voice if seqs[i] in tb_drop_dl)
    sim_v_drop = int(sum(1 for i in voice if res.dropped[i] and res.cause[i] == 5)) if hasattr(res, "cause") else None
    agree = sum(1 for i in voice if (seqs[i] in tb_drop_dl) == bool(res.cause[i] == 5))
    # voice queueing delay of delivered packets, testbed (dequeue - enqueue in the qdisc's own clock) vs simulator
    tb_d = np.array([(tb_deq[seqs[i]] - arr[i]["ts"]) / 1e6 for i in voice if seqs[i] in tb_deq])
    sim_d = np.array([(res.dequeue[i] - rows[i][0]) * 1e3 for i in voice if res.delivered[i]])
    out = dict(cfg=c, run=os.path.basename(d), checker_events=rep["events"], checker_mismatches=rep["n_errors"],
               checker_first_errors=str(rep["errors"])[:600], arrivals=len(arr), voice_arrivals=len(voice),
               voice_drop_late_testbed=tb_v_drop, voice_drop_late_sim_same_arrivals=sim_v_drop,
               voice_decisions_agreeing=agree,
               voice_delay_p50_tb=float(np.median(tb_d)) if len(tb_d) else None, voice_delay_p50_sim=float(np.median(sim_d)) if len(sim_d) else None,
               voice_in_last_10ms_tb=float(np.mean((tb_d > 90) & (tb_d <= 100)) * 100) if len(tb_d) else None,
               voice_in_last_10ms_sim=float(np.mean((sim_d > 90) & (sim_d <= 100)) * 100) if len(sim_d) else None)
    print(json.dumps(out, indent=1, default=str))
    return out


if __name__ == "__main__":
    os.makedirs(OUT, exist_ok=True)
    if sys.argv[1] == "run":
        dirs = run()
        res = [analyse(d) for d in dirs]
        json.dump(res, open(os.path.join(OUT, "audit_replay.json"), "w"), indent=1, default=str)
    else:
        analyse(sys.argv[2])
