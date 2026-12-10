#!/usr/bin/env python3
"""
pl_packet.py — packet-level validation of the fluid simulator's queueing conclusions (review round 1, blocking issue 7).

The fluid model serves every backlogged queue in the same 10 ms step, so it cannot distinguish WFQ from WRR and it
cannot show head-of-line effects of sharing one FIFO (Q1) vs one FIFO per flow (Q2). This module re-runs the SAME
scenarios at packet level:

  * arrivals: exactly the per-flow admitted traffic of the fluid run (token bucket off, voice/gaming policed at their
    MBR), recorded per 10 ms step by admission_env.Pipeline (trace hook) and cut into 576-byte packets spaced evenly
    inside each 10 ms step (fractional packets carried over)
  * link: one packet at a time at the scenario's wire rate C (non-preemptive), + the 1.5 ms propagation floor
  * queues: FIFO with tail drop, buffer in PACKETS (class buffer voice 128 / gaming 128 / BE 1500, divided by the
    number of queues for "split", undivided for "full", multiplied by the number of flows for Q1 "scaled")
  * inner rule (Q2/K3): per-packet round robin over the class's non-empty queues
  * outer rule: O-SP strict priority V > G > BE; O-WRR deficit round robin across classes (quantum proportional to the
    weight, 1500 B x weight / min weight); O-WFQ self-clocked fair queueing (SCFQ, Golestani 1994) across classes with
    the same weights; O-FIFO one FIFO order across classes (the earliest head-of-line packet goes first)

Output per flow-second (offered, delivered, admission drops, queue drops, mean delay of the packets delivered in that
second) in the same record format as pl_sim, so pl_metrics.compute gives identical metric definitions.

  python3 pl_packet.py          -> results/csv/packet_validation.csv (+ fluid twin rows) and prints a comparison
"""
from __future__ import annotations
import csv, heapq, os, sys, time
from collections import deque
from multiprocessing import Pool

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from admission import ENCAP                                                    # noqa: E402
from admission_env import Pipeline                                             # noqa: E402
from pl_config import CFG, ROOT, config_hash, code_version, regime_of          # noqa: E402
from pl_metrics import METRICS, compute, scenario_stats                        # noqa: E402
from pl_sim import FixedController, build, class_weights, pcfg, pipeline_label, run, scenario, second_record   # noqa: E402
from traffic_model import MODELS                                               # noqa: E402

PKT_BITS = CFG["packet_bytes"] * 8.0
PLACEMENT = os.environ.get("PKT_PLACEMENT", "even")    # "frame" (round 3): gaming = 60 frames/s per flow, each frame
                                                        # a back-to-back burst (1 Gbit/s spacing) of the bytes accumulated
                                                        # since the previous frame, random per-flow phase, Gaussian frame
                                                        # jitter sigma FRAME_JITTER_MS; voice = one burst every 20 ms, same
                                                        # phase/jitter model; best-effort = uniformly random times
FRAME_JITTER_MS = float(os.environ.get("FRAME_JITTER_MS", "2.0"))
FRAME_SPREAD_MS = float(os.environ.get("FRAME_SPREAD_MS", "0"))      # 0 = frame sent back-to-back at 1 Gbit/s (unpaced);
                                                                      # > 0 = the frame's packets paced evenly over this many ms
TAG = PLACEMENT + (f"_paced{FRAME_SPREAD_MS:g}ms" if PLACEMENT == "frame" and FRAME_SPREAD_MS > 0 else "")   # assumption (not measured on the PSNow/Stadia pcaps, which are 10 ms bins)   # "even": packets evenly spaced in each 10 ms step (periodic);
                                                        # "random": uniformly random times in the step (seeded) -- removes
                                                        # the phase lock-out that periodic arrivals cause at a full FIFO
CLS = {"voice": "voice", "gaming": "gaming", "nongbr": "be"}
DESIGNS = [pcfg("ADM-0", "Q1", "O-SP"), pcfg("ADM-0", "Q2", "O-SP", "split"), pcfg("ADM-0", "Q2", "O-SP", "full"),
           pcfg("ADM-0", "Q1", "O-SP", "scaled"), pcfg("ADM-0", "K3", "O-SP", "split"), pcfg("ADM-0", "K3", "O-SP", "full"),
           pcfg("ADM-0", "Q1", "O-WRR"), pcfg("ADM-0", "Q1", "O-WFQ"), pcfg("ADM-0", "Q1", "O-FIFO")]
if PLACEMENT == "frame":                                    # round 3: memory sweep designs too
    DESIGNS += [pcfg("ADM-0", "Q1", "O-SP", "x2"), pcfg("ADM-0", "Q2", "O-SP", "x2")]
N_SEEDS = int(os.environ.get("PKT_SEEDS", "10"))
FLOOR = 0.10                                                # O-SPF best-effort floor (share of the link), as in the fluid model
DESIGNS += [pcfg("ADM-0", "Q1", "O-SPF"), pcfg("ADM-0", "Q2", "O-SPF", "full"), pcfg("ADM-0", "Q1", "O-SPF", "scaled")]   # round 5


def arrivals(model, seed, seconds, split=None):
    """Run the fluid pipeline once (design-independent for token bucket off) and record per-step arrivals."""
    cell = scenario(model, seed, split)
    adm, sc = build(cell, pcfg())
    pipe = Pipeline(cell, adm, seed=seed, sched=sc)
    pipe.trace = []
    for _ in range(seconds):
        pipe.advance(1.0)
    return cell, pipe.trace, [k for k, _ in pipe.flows]


def queue_layout(cell, flows, p):
    """-> (queue id per flow, class of each queue, buffer in packets per queue)."""
    by = {c: [k for k in flows if CLS[k[0]] == c] for c in ("voice", "gaming", "be")}
    qid, qcls, qbuf = {}, [], []
    lim = CFG["class_buffer_packets"]
    for c, ks in by.items():
        if not ks:
            continue
        n = len(ks)
        if p["queue"] == "Q1":
            K = 1
        elif p["queue"] == "Q2":
            K = n
        else:
            K = min(3, n)
        base = len(qcls)
        for j in range(K):
            qcls.append(c)
            mult = float(p["buffer"][1:]) if p["buffer"].startswith("x") else 1.0
            if p["queue"] == "Q1":
                b = lim[c] * (n if p["buffer"] == "scaled" else mult)
            else:
                b = lim[c] if p["buffer"] == "full" else lim[c] * mult / K
            qbuf.append(max(1, int(round(b))))
        for i, k in enumerate(ks):
            qid[k] = base + (0 if K == 1 else i % K)
    return qid, qcls, qbuf


def simulate(cell, trace, flows, p, dt=0.01, rng_seed=0, schedule=None):
    """schedule (round 5, replay of adaptive controllers): list of (t_s, pipeline cfg) switches after t = 0; only the
    strict-priority family (O-SP / O-SPF) may appear in a schedule; on a switch the queue layout is rebuilt and queued
    packets are carried over (tail-dropped if the new queue is smaller)."""
    C = cell.capacity_mbps() * 1e6                              # wire bit/s
    tx_time = PKT_BITS / C
    qid, qcls, qbuf = queue_layout(cell, flows, p)
    nq = len(qcls)
    classes = [c for c in ("voice", "gaming", "be") if c in qcls]
    cq = {c: [i for i in range(nq) if qcls[i] == c] for c in classes}
    rr_ptr = {c: 0 for c in classes}
    queues = [deque() for _ in range(nq)]                       # items: (arrival time, flow key, seq)
    # packet arrivals (sorted) from the per-step trace
    carry = {k: 0.0 for k in flows}
    arr = []
    prng = np.random.default_rng(rng_seed)
    seconds = int(round(len(trace) * dt))
    rec = [{k: dict(tx=0.0, srv=0.0, drop_a=0.0, drop_q=0.0, dsum=0.0, wsum=0.0) for k in flows} for _ in range(seconds)]
    gsamp = [[] for _ in range(seconds)]
    bsamp = [[] for _ in range(seconds)]
    seconds = int(round(len(trace) * dt))
    rec = [{k: dict(tx=0.0, srv=0.0, drop_a=0.0, drop_q=0.0, dsum=0.0, wsum=0.0) for k in flows} for _ in range(seconds)]
    gsamp = [[] for _ in range(seconds)]
    if PLACEMENT == "frame":
        period = {"gaming": 1.0 / 60.0, "voice": 0.020}
        cum = {k: np.cumsum([st[k][1] for st in trace]) * 1e6 for k in flows}          # wire bits admitted by the end of each step
        for k in flows:
            if k[0] not in period:
                continue
            T = period[k[0]]
            ph = prng.uniform(0, T)
            ts = np.arange(ph, len(trace) * dt, T)
            ts = np.clip(ts + prng.normal(0, FRAME_JITTER_MS / 1000.0, len(ts)), 0, len(trace) * dt - 1e-9)
            ts.sort()
            # bits available at a frame instant = cumulative admitted bits up to that time (linear inside a step)
            idx = np.minimum((ts / dt).astype(int), len(trace) - 1)
            prev = np.where(idx > 0, cum[k][np.maximum(idx - 1, 0)], 0.0)
            avail = prev + (cum[k][idx] - prev) * (ts / dt - idx)
            sent = 0
            for t_, a_ in zip(ts, avail):
                n = int(a_ // PKT_BITS) - sent
                gap = max(PKT_BITS / 1e9, FRAME_SPREAD_MS / 1000.0 / max(1, n))
                for j in range(max(0, n)):
                    arr.append((t_ + j * gap, k))
                sent += max(0, n)
    for i, step in enumerate(trace):
        t0 = i * dt
        sec = min(seconds - 1, int(t0 + 1e-9))
        for k, (tx_app, adm_wire) in step.items():
            rec[sec][k]["tx"] += tx_app
            rec[sec][k]["drop_a"] += max(0.0, tx_app - adm_wire * ENCAP)
            if PLACEMENT == "frame" and k[0] in ("gaming", "voice"):
                continue                                          # emitted above as frame bursts
            x = carry[k] + adm_wire * 1e6 / PKT_BITS
            n = int(x)
            carry[k] = x - n
            if PLACEMENT == "random":
                for u in prng.random(n):
                    arr.append((t0 + u * dt, k))
            else:
                for j in range(n):
                    arr.append((t0 + (j + 0.5) * dt / n, k))
    arr.sort(key=lambda a: a[0])
    # outer-rule state
    o = p["outer"]
    if o in ("O-WRR", "O-WFQ"):
        w = class_weights(cell)
        wmin = min(w[c] for c in classes)
        quantum = {c: 1500.0 * 8 * w[c] / wmin for c in classes}
        deficit = {c: 0.0 for c in classes}
        drr_ptr = 0
        vfin = {c: 0.0 for c in classes}                       # SCFQ: finish tag of the class's head packet
        vtime = 0.0
    order = ["voice", "gaming", "be"] if o != "O-SP-G" else ["gaming", "voice", "be"]
    order = [c for c in order if c in classes]
    seq = 0

    def cls_nonempty(c):
        return any(queues[i] for i in cq[c])

    def pop_from_class(c):
        qs = cq[c]
        for step_ in range(len(qs)):
            j = qs[(rr_ptr[c] + step_) % len(qs)]
            if queues[j]:
                rr_ptr[c] = (qs.index(j) + 1) % len(qs)
                return queues[j].popleft()
        return None

    def head_time(c):
        return min(queues[i][0][0] for i in cq[c] if queues[i])

    t, ai, na = 0.0, 0, len(arr)
    sched_ = sorted(schedule or [], key=lambda x: x[0])
    be_credit, last_t = 0.0, 0.0
    wfq_tags = {c: deque() for c in classes}                   # SCFQ finish tags in arrival order per class (approx: per class FIFO of tags)
    end = seconds
    while ai < na or any(queues):
        # admit arrivals up to t
        while ai < na and arr[ai][0] <= t + 1e-12:
            ta, k = arr[ai]; ai += 1
            q = qid[k]
            sec = min(seconds - 1, int(ta))
            if len(queues[q]) >= qbuf[q]:
                rec[sec][k]["drop_q"] += PKT_BITS / 1e6 * ENCAP
            else:
                queues[q].append((ta, k, seq)); seq += 1
                if o == "O-WFQ":
                    c = qcls[q]
                    start = max(vtime, wfq_tags[c][-1] if wfq_tags[c] else 0.0)
                    wfq_tags[c].append(start + PKT_BITS / w[c])
        if not any(queues):
            if ai >= na:
                break
            t = arr[ai][0]
            continue
        # adaptive controller replay: apply every switch whose time has come
        while sched_ and sched_[0][0] <= t:
            _, pn = sched_.pop(0)
            assert pn["outer"] in ("O-SP", "O-SPF") and o in ("O-SP", "O-SPF"), "schedules only within SP / SPF"
            o = pn["outer"]
            nqid, nqcls, nqbuf = queue_layout(cell, flows, pn)
            if (nqid, nqbuf) != (qid, qbuf):
                held = sorted((pk for qq in queues for pk in qq), key=lambda x: x[0])
                qid, qcls, qbuf = nqid, nqcls, nqbuf
                nq = len(qcls)
                cq.clear(); cq.update({c_: [i for i in range(nq) if qcls[i] == c_] for c_ in classes})
                rr_ptr.clear(); rr_ptr.update({c_: 0 for c_ in classes})
                queues[:] = [deque() for _ in range(nq)]
                for pk in held:
                    q_ = qid[pk[1]]
                    if len(queues[q_]) < qbuf[q_]:
                        queues[q_].append(pk)
                    else:
                        rec[min(seconds - 1, int(t))][pk[1]]["drop_q"] += PKT_BITS / 1e6 * ENCAP
        # choose class
        if o == "O-SPF" and "be" in classes:                      # 10 % best-effort floor: credit at 0.1 x C while BE is backlogged
            be_credit = min(be_credit + FLOOR * C * max(0.0, t - last_t), 2 * PKT_BITS) if cls_nonempty("be") else 0.0
        last_t = t
        if o == "O-SPF" and "be" in classes and cls_nonempty("be") and be_credit >= PKT_BITS:
            c = "be"; be_credit -= PKT_BITS
        elif o in ("O-SP", "O-SPF", "O-SP-G"):
            c = next(cc for cc in order if cls_nonempty(cc))
        elif o == "O-FIFO":
            c = min((cc for cc in classes if cls_nonempty(cc)), key=head_time)
        elif o == "O-WRR":                                       # deficit round robin across classes
            while True:
                cc = classes[drr_ptr]
                if cls_nonempty(cc) and deficit[cc] >= PKT_BITS:
                    c = cc; deficit[cc] -= PKT_BITS; break
                if not cls_nonempty(cc):
                    deficit[cc] = 0.0
                drr_ptr = (drr_ptr + 1) % len(classes)
                nxt = classes[drr_ptr]
                if cls_nonempty(nxt):
                    deficit[nxt] += quantum[nxt]
        else:                                                     # O-WFQ (SCFQ): smallest finish tag
            c = min((cc for cc in classes if cls_nonempty(cc)), key=lambda cc: wfq_tags[cc][0])
            vtime = wfq_tags[c].popleft()
        if t + tx_time > end:                                    # the run ends: packets still queued are neither delivered
            break                                                 # nor counted as delay samples (as in the fluid model)
        ta, k, _ = pop_from_class(c)
        dep = t + tx_time
        sec = min(seconds - 1, int(dep)) if dep < end else seconds - 1
        d_ms = CFG["propagation_floor_ms"] + 1000.0 * (dep - ta)
        r = rec[sec][k]
        r["srv"] += PKT_BITS / 1e6 * ENCAP
        r["dsum"] += d_ms; r["wsum"] += 1.0
        if k[0] == "gaming":
            gsamp[sec].append((d_ms, PKT_BITS / 1e6))
        elif k[0] == "nongbr":
            bsamp[sec].append((d_ms, PKT_BITS / 1e6))
        t = dep
        if t > end + 5.0:                                         # drain limit
            break
    records = []
    for s_ in range(seconds):
        row = {"flows": {k: dict(tx=v["tx"], srv=v["srv"], drop_a=v["drop_a"], drop_q=v["drop_q"], dsum=v["dsum"], wsum=v["wsum"])
                         for k, v in rec[s_].items()}, "gaming_delay_samples": gsamp[s_],
               "be_delay_samples": bsamp[s_]}
        records.append(second_record(s_, row, pipeline_label(p)))
    return dict(records=records, switches=0, labels_used=[pipeline_label(p)], cell=cell)


def job(args):
    model, seed = args
    cell, trace, flows = arrivals(model, seed, CFG["run_seconds"])
    out = []
    for p in DESIGNS:
        pk = simulate(cell, trace, flows, p, rng_seed=seed)
        fl = run(model, seed, FixedController(p))
        st = scenario_stats(cell, fl["records"])
        for mode, r in (("packet", pk), ("fluid", fl)):
            out.append(dict(traffic_model=model, regime=regime_of(model), seed=seed, pipeline=pipeline_label(p), model_type=mode,
                            **compute(r), **{k: st[k] for k in ("rho", "gbr_load", "feasibility")}))
    return out


def main():
    t0 = time.time()
    jobs = [(m, s) for m in MODELS for s in CFG["seeds"][:N_SEEDS]]
    rows = []
    with Pool(24) as pool:
        for i, r in enumerate(pool.imap_unordered(job, jobs)):
            rows.extend(r)
            if (i + 1) % 20 == 0:
                print(f"{i + 1}/{len(jobs)} {time.time() - t0:.0f}s", flush=True)
    h, cv = config_hash(dict(script="pl_packet.py", designs=[pipeline_label(p) for p in DESIGNS], seeds=N_SEEDS, placement=PLACEMENT, frame_jitter_ms=FRAME_JITTER_MS, frame_spread_ms=FRAME_SPREAD_MS)), code_version()
    path = os.path.join(ROOT, "results", "csv", f"packet_validation_{TAG}.csv")
    cols = list(rows[0].keys()) + ["config_hash", "git_commit", "git_dirty", "source_hash"]
    with open(path, "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=cols); w.writeheader()
        for r in rows:
            w.writerow(dict(r, config_hash=h, **cv))
    print(f"done {len(jobs)} scenarios x {len(DESIGNS)} designs in {time.time() - t0:.0f}s -> {path} (config {h})")


def label_to_cfg(lab):
    adm, q, o = lab.split("|")
    if "/" in q:
        q, b = q.split("/")
    else:
        b = "split"
    return pcfg(adm.split("@")[0], q, o, b)


def replay_job(args):
    model, seed, split, schedules = args
    cell, trace, flows = arrivals(model, seed, CFG["run_seconds"], split)
    out = []
    for name, labs in schedules.items():
        if any(not l.startswith("ADM-0|") or l.split("|")[2] not in ("O-SP", "O-SPF") for l in labs):
            out.append(dict(traffic_model=model, seed=seed, seen_or_unseen=split, controller=name, replayable=False))
            continue
        p0 = label_to_cfg(labs[0])
        sch = [(float(t), label_to_cfg(labs[t])) for t in range(1, len(labs)) if labs[t] != labs[t - 1]]
        m = compute(simulate(cell, trace, flows, p0, rng_seed=seed, schedule=sch))
        out.append(dict(traffic_model=model, seed=seed, seen_or_unseen=split, controller=name, replayable=True, **dict(m, switches=len(sch))))
    return out


def replay():
    """Round 5: replay the fluid runs' per-second pipeline sequences of the S6 controllers at packet level, on the
    infeasible scenarios of both sets (the stratum of the S6 headline), and compare the headline difference in both models."""
    import gzip, json
    import pandas as pd
    R_ = os.path.join(ROOT, "results")
    ctl = pd.read_csv(os.path.join(R_, "csv", "controllers_with_oracle.csv"))
    ch = json.load(open(os.path.join(R_, "csv", "s6_choice.json")))
    bf = pd.read_csv(os.path.join(R_, "csv", "s6_vs_best_fixed.csv"))
    best = {sp: bf[(bf.set == sp) & (bf.stratum == "infeasible") & (bf.regime == "all")].best_fixed.iloc[0] for sp in ("seen", "unseen")}
    names = [c for c in ctl.controller.unique() if c.startswith("RL, model-selected") or c.startswith("toggle rule on Q2/full")
             or c == "fixed ADM-0|Q2/full|O-SP"]
    inf = ctl[(ctl.feasibility == "infeasible") & (ctl.controller == names[0])][["traffic_model", "seed", "seen_or_unseen"]]
    ser = pd.read_csv(os.path.join(R_, "series", "controllers_series.csv.gz"), usecols=["controller", "traffic_model", "seed", "seen_or_unseen", "t", "pipeline", "flow"])
    ser = ser[ser.controller.isin(names)].drop_duplicates(["controller", "traffic_model", "seed", "seen_or_unseen", "t"])
    jobs = []
    for _, r in inf.iterrows():
        sc = {}
        for n in names:
            x = ser[(ser.controller == n) & (ser.traffic_model == r.traffic_model) & (ser.seed == r.seed) & (ser.seen_or_unseen == r.seen_or_unseen)]
            sc[n] = x.sort_values("t").pipeline.tolist()
        sc["best fixed (" + best[r.seen_or_unseen] + ")"] = [best[r.seen_or_unseen]] * CFG["run_seconds"]
        for q_ in ("Q1", "Q2/split", "Q1/scaled", "Q2/full"):          # every replayable menu design (round 5)
            for o_ in ("O-SP", "O-SPF"):
                lab = f"ADM-0|{q_}|{o_}".replace("|Q2/split|", "|Q2/split|")
                sc["fixed " + lab] = [lab] * CFG["run_seconds"]
        jobs.append((r.traffic_model, int(r.seed), r.seen_or_unseen, sc))
    rows = []
    with Pool(24) as pool:
        for o in pool.imap_unordered(replay_job, jobs):
            rows.extend(o)
    d = pd.DataFrame(rows)
    h, cv = config_hash(dict(script="pl_packet.py replay", placement=PLACEMENT, frame_spread_ms=FRAME_SPREAD_MS, names=names, best=best)), code_version()
    d["config_hash"] = h
    for k, v in cv.items():
        d[k] = v
    d.to_csv(os.path.join(R_, "csv", f"packet_replay_{TAG}.csv"), index=False)
    # headline difference, packet vs fluid, paired over the replayed scenarios
    from pl_stats import paired, boot_ci, fmt
    K = ["traffic_model", "seed"]
    L = [f"# Packet-level replay of the S6 controllers, infeasible scenarios, timing '{TAG}'\n\nSource: results/csv/packet_replay_{TAG}.csv "
         f"(config {h}) and controllers_with_oracle.csv / menu_fixed.csv (fluid); script PKT_PLACEMENT={PLACEMENT} scripts/rl/pl_packet.py replay. "
         f"Not replayable (a pipeline outside ADM-0 x SP/SPF): {int((~d.replayable).sum())} of {len(d)} runs.\n",
         "| set | controller | metric | packet: controller - best fixed | fluid: controller - best fixed |\n|---|---|---|---|---|"]
    mf = pd.read_csv(os.path.join(R_, "csv", "menu_fixed.csv"))
    for sp in ("seen", "unseen"):
        bname = "best fixed (" + best[sp] + ")"
        A = d[(d.seen_or_unseen == sp) & (d.controller == bname)].set_index(K).sort_index()
        Af = mf[(mf.seen_or_unseen == sp) & (mf.controller == best[sp])].set_index(K).sort_index().loc[A.index]
        for n in names:
            B = d[(d.seen_or_unseen == sp) & (d.controller == n) & d.replayable].set_index(K).sort_index()
            idx = A.index.intersection(B.index)
            Bf = ctl[(ctl.seen_or_unseen == sp) & (ctl.controller == n)].set_index(K).sort_index().loc[idx]
            for k in ("sla_worst_flow", "be_delivered", "starvation_rate", "gaming_delay_p95"):
                L.append(f"| {sp} | {n} (n={len(idx)}) | {k} | {fmt(*paired(A.loc[idx, k].values, B.loc[idx, k].values)[:3], 2)} | "
                         f"{fmt(*paired(Af.loc[idx, k].values, Bf[k].values)[:3], 2)} |")
    # best fixed design chosen WITHIN this packet timing (6.5 rule over the 8 replayable menu designs), and every
    # adaptive controller vs it
    EPS = 100.0 * CFG["oracle_epsilon"]
    L.append(f"\n## Versus the best fixed design chosen at packet level under this timing (6.5 rule over the 8 ADM-0 SP/SPF menu designs)\n")
    L.append("| set | best fixed (packet) | controller | worst-flow SLA diff | best-effort diff | starvation diff | gaming p95 diff |\n|---|---|---|---|---|---|---|")
    fixed_names = [n for n in d.controller.unique() if n.startswith("fixed ADM-0|")]
    for sp in ("seen", "unseen"):
        dd = d[(d.seen_or_unseen == sp) & d.replayable]
        m = dd[dd.controller.isin(fixed_names)].groupby("controller")[["sla_worst_flow", "be_delivered", "starvation_rate"]].mean()
        kept = m[m.sla_worst_flow >= m.sla_worst_flow.max() - EPS]
        bpk = kept.sort_values(["be_delivered", "starvation_rate"], ascending=[False, True]).index[0]
        A = dd[dd.controller == bpk].set_index(K).sort_index()
        for n in names:
            B = dd[dd.controller == n].set_index(K).sort_index()
            idx = A.index.intersection(B.index)
            cells = [fmt(*paired(A.loc[idx, k].values, B.loc[idx, k].values)[:3], 2) for k in ("sla_worst_flow", "be_delivered", "starvation_rate", "gaming_delay_p95")]
            L.append(f"| {sp} | {bpk} | {n} | " + " | ".join(cells) + " |")
    open(os.path.join(R_, "tables", f"packet_replay_{TAG}.md"), "w").write("\n".join(L) + "\n")
    print("\n".join(L))


def report():
    import pandas as pd
    from pl_stats import boot_ci, paired, fmt
    path = os.path.join(ROOT, "results", "csv", f"packet_validation_{TAG}.csv")
    d = pd.read_csv(path)
    h = d.config_hash.iloc[0]
    K = ["traffic_model", "seed"]
    MET = ("sla_worst_flow", "sla_mean_voice", "sla_mean_gaming", "be_delivered", "starvation_rate", "gaming_delay_p95",
           "gaming_delay_p99", "loss_gaming_queue", "be_delay_p95")
    L = [f"# Packet-level validation of the fluid model, packet timing '{TAG}'\n\nSource: results/csv/packet_validation_{TAG}.csv (config {h}), script "
         f"PKT_PLACEMENT={PLACEMENT} FRAME_SPREAD_MS={FRAME_SPREAD_MS:g} scripts/rl/pl_packet.py report. {d.groupby(K).ngroups} scenarios ({d.seed.nunique()} seeds x {d.traffic_model.nunique()} "
         "traffic models), token bucket off, identical per-flow arrivals in both models.\n",
         "\n## 1. Packet minus fluid, per design (paired over scenarios), mean [95 % CI]\n",
         "| design | " + " | ".join(MET) + " |\n|" + "---|" * (len(MET) + 1)]
    for p_, g in d.groupby("pipeline", sort=False):
        a = g[g.model_type == "fluid"].set_index(K).sort_index(); b = g[g.model_type == "packet"].set_index(K).sort_index()
        L.append(f"| {p_} | " + " | ".join(fmt(*paired(a[k].values, b[k].values)[:3], 2) for k in MET) + " |")
    EQ = 2.0      # equivalence margin (pp or ms), stated before looking at the result
    L.append(f"\n## 2. Do the design comparisons (B - A) agree between the models? Equivalence test, margin +-{EQ:g}\n")
    L.append("Agreement = the 95 % CI of the discrepancy [(B-A) packet - (B-A) fluid], paired over scenarios, lies inside "
             f"+-{EQ:g} (pp for % metrics, ms for delays).\n")
    pairs = [("ADM-0|Q1|O-SP", "ADM-0|K3/split|O-SP"), ("ADM-0|Q1|O-SP", "ADM-0|K3/full|O-SP"), ("ADM-0|Q1|O-SP", "ADM-0|Q2/split|O-SP"),
             ("ADM-0|Q1|O-SP", "ADM-0|Q2/full|O-SP"), ("ADM-0|Q1|O-SP", "ADM-0|Q1/scaled|O-SP"), ("ADM-0|Q1/scaled|O-SP", "ADM-0|Q2/full|O-SP"),
             ("ADM-0|Q1|O-SP", "ADM-0|Q1/x2|O-SP"), ("ADM-0|Q1/x2|O-SP", "ADM-0|Q2/x2|O-SP"),
             ("ADM-0|Q1|O-WRR", "ADM-0|Q1|O-WFQ"), ("ADM-0|Q1|O-SP", "ADM-0|Q1|O-WFQ"), ("ADM-0|Q1|O-SP", "ADM-0|Q1|O-FIFO")]
    have = set(d.pipeline)
    pairs = [(a_, b_) for a_, b_ in pairs if a_ in have and b_ in have]
    L.append("| B vs A | metric | fluid B-A | packet B-A | discrepancy [95 % CI] | models agree (within +-2)? |\n|---|---|---|---|---|---|")
    for A_, B_ in pairs:
        for k in ("sla_worst_flow", "be_delivered", "gaming_delay_p95", "loss_gaming_queue"):
            res, dd = {}, {}
            for mt in ("fluid", "packet"):
                x = d[d.model_type == mt]
                a = x[x.pipeline == A_].set_index(K).sort_index(); b = x[x.pipeline == B_].set_index(K).sort_index().loc[a.index]
                res[mt] = paired(a[k].values, b[k].values)[:3]
                dd[mt] = b[k].values - a[k].values
            disc = boot_ci(dd["packet"] - dd["fluid"])
            agree = "yes" if (disc[1] >= -EQ and disc[2] <= EQ) else "NO"
            L.append(f"| {B_} vs {A_} | {k} | {fmt(*res['fluid'], 2)} | {fmt(*res['packet'], 2)} | {fmt(*disc, 2)} | {agree} |")
    L.append(f"\n## 3. S3 at packet level, per traffic model: worst-flow SLA, B - A (pp), mean [95 % CI]; 'equiv' = CI inside +-{EQ:g} pp\n")
    s3 = [(A_, B_) for A_, B_ in pairs if "O-SP" in A_ and "O-SP" in B_ and "WFQ" not in B_ and "FIFO" not in B_]
    x = d[d.model_type == "packet"]
    models = sorted(x.traffic_model.unique())
    L.append("| B vs A | all | " + " | ".join(models) + " |\n|" + "---|" * (len(models) + 2))
    for A_, B_ in s3:
        cells = []
        for m in [None] + models:
            xm = x if m is None else x[x.traffic_model == m]
            a = xm[xm.pipeline == A_].set_index(K).sort_index(); b = xm[xm.pipeline == B_].set_index(K).sort_index().loc[a.index]
            mu, lo, hi = paired(a.sla_worst_flow.values, b.sla_worst_flow.values)[:3]
            tag = " equiv" if (lo >= -EQ and hi <= EQ) else ""
            cells.append(f"{mu:+.1f} [{lo:.1f}, {hi:.1f}]{tag}")
        L.append(f"| {B_} vs {A_} | " + " | ".join(cells) + " |")
    L.append("\n## 4. Delay cost at packet level (mean [95 % CI] over scenarios)\n")
    L.append("| design | gaming p99 ms | best-effort p50 ms | best-effort p95 ms | best-effort p99 ms | best-effort % |\n|---|---|---|---|---|---|")
    for p_ in [p for p in d.pipeline.unique() if "O-SP" in p]:
        g = x[x.pipeline == p_]
        if "be_delay_p95" not in g:
            break
        L.append(f"| {p_} | {fmt(*boot_ci(g.gaming_delay_p99.values))} | {fmt(*boot_ci(g.be_delay_p50.values), 0)} | "
                 f"{fmt(*boot_ci(g.be_delay_p95.values), 0)} | {fmt(*boot_ci(g.be_delay_p99.values), 0)} | {fmt(*boot_ci(g.be_delivered.values))} |")
    out = os.path.join(ROOT, "results", "tables", f"packet_validation_{TAG}.md")
    open(out, "w").write("\n".join(L) + "\n")
    print("\n".join(L))


if __name__ == "__main__":
    if len(sys.argv) > 1 and sys.argv[1] == "report":
        report()
    elif len(sys.argv) > 1 and sys.argv[1] == "replay":
        replay()
    else:
        main()
