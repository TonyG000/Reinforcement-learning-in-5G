"""Spec §9 metrics from a simulator Result (the same functions can be applied to testbed output arranged
as the same per-packet arrays)."""
from __future__ import annotations

import numpy as np

from .config import CLASSES, LATENCY_CLASSES
from .queues import CAUSE_NAMES


def weighted_quantile(x, w, q):
    """Smallest x such that the cumulative weight of values <= x is >= q * total weight."""
    x = np.asarray(x, float)
    w = np.asarray(w, float)
    if len(x) == 0:
        return float("nan")
    o = np.argsort(x, kind="stable")
    cw = np.cumsum(w[o])
    k = int(np.searchsorted(cw, q * cw[-1] - 1e-12 * cw[-1], side="left"))
    return float(x[o][min(k, len(x) - 1)])


def rfc4737(seqs):
    """RFC 4737 reordering on one flow's sequence numbers in receive order.

    A packet is reordered iff s < NextExp (NextExp = 1 + largest in-order seq so far, §3.3). Extent of a
    reordered packet at receive index i (§4.2): e = i - j, j = the smallest receive index with s[j] > s[i].
    Returns (n, n_reordered, n_extent_ge3, extents list)."""
    next_exp = None
    n_re = 0
    n_e3 = 0
    ext = []
    seen = []                     # seqs in receive order
    for i, s in enumerate(seqs):
        if next_exp is None or s >= next_exp:
            next_exp = s + 1
        else:
            n_re += 1
            j = next(k for k, v in enumerate(seen) if v > s)
            e = i - j
            ext.append(e)
            if e >= 3:
                n_e3 += 1
        seen.append(s)
    return len(seqs), n_re, n_e3, ext


def _rfc4737_fast(seqs):
    """Same as rfc4737 but O(n log n) for long flows (counts only)."""
    seqs = np.asarray(seqs)
    n = len(seqs)
    if n == 0:
        return 0, 0, 0
    runmax = np.maximum.accumulate(seqs)
    prevmax = np.concatenate(([seqs[0] - 1], runmax[:-1]))
    reord = seqs < prevmax + 1          # s < NextExp; NextExp = running max + 1 of in-order pkts == runmax+1
    n_re = int(reord.sum())
    n_e3 = 0
    if n_re:
        # j = first index with seq > s[i]: first index where running max exceeds s[i]
        ii = np.where(reord)[0]
        j = np.searchsorted(runmax, seqs[ii], side="right")
        n_e3 = int(np.sum(ii - j >= 3))
    return n, n_re, n_e3


def _stats(x, w):
    if len(x) == 0:
        return dict(mean=np.nan, p50=np.nan, p95=np.nan, p99=np.nan)
    return dict(mean=float(np.average(x, weights=w)), p50=weighted_quantile(x, w, 0.50),
                p95=weighted_quantile(x, w, 0.95), p99=weighted_quantile(x, w, 0.99))


def compute_metrics(res, duration_s=None):
    """Per-class §9 metrics. delay = departure - arrival (queueing + own serialisation at C);
    wait = dequeue - arrival. duration (for throughput) defaults to last departure/drop - first arrival."""
    cfg = res.cfg
    deliv = res.delivered
    if duration_s is None:
        ends = np.concatenate((res.departure[deliv], res.drop_time[res.dropped], res.arrival))
        duration_s = float(ends.max() - res.arrival.min()) if len(res.arrival) else 0.0
    delay = res.departure - res.arrival
    wait = res.dequeue - res.arrival
    out = {}
    for c in range(cfg.n_classes):
        m = res.cls == c
        n_sent = int(m.sum())
        md = m & deliv
        x = delay[md]
        L = res.size[md].astype(float)
        row = dict(n_sent=n_sent, n_delivered=int(md.sum()))
        row["delay_pkt"] = _stats(x, np.ones_like(x))
        row["delay_byte"] = _stats(x, L)
        row["wait_pkt"] = _stats(wait[md], np.ones(int(md.sum())))
        row["throughput_mbps"] = float(L.sum() * 8 / duration_s / 1e6) if duration_s > 0 else np.nan
        row["drops"] = {name: int(np.sum(m & (res.cause == code))) for code, name in CAUSE_NAMES.items()}
        row["still_queued"] = int(np.sum(m & ~deliv & (res.cause == 0)))
        # end-to-end loss from sequence numbers must reconcile with drop counters
        lost_seq = 0
        for f in np.unique(res.flow[m]):
            mf = m & (res.flow == f)
            lost_seq += int(mf.sum()) - len(np.unique(res.seq[mf & deliv])) - int(np.sum(mf & ~deliv & (res.cause == 0)))
        row["loss_seq"] = lost_seq
        row["loss_reconciles"] = lost_seq == sum(row["drops"].values())
        pdb = cfg.pdb_s[c]
        late = int(np.sum(x > pdb))
        dropped = int(np.sum(m & res.dropped))
        row["deadline"] = dict(pdb_s=pdb, late=late, dropped=dropped,
                               late_rate=late / n_sent if n_sent else np.nan,
                               drop_rate=dropped / n_sent if n_sent else np.nan,
                               miss_rate=(late + dropped) / n_sent if n_sent else np.nan,
                               latency_class=c in cfg.latency_classes)
        # reordering per flow: receive order = transmission (dequeue) order, the path after the qdisc being
        # FIFO (departure = dequeue + own serialisation could invert two packets started at the same
        # instant under the link credit, which is not a reordering on the wire)
        per_flow = {}
        for f in np.unique(res.flow[md]):
            mf = md & (res.flow == f)
            o = np.argsort(res.send_rank[mf], kind="stable")
            n, nre, ne3 = _rfc4737_fast(res.seq[mf][o])
            per_flow[int(f)] = dict(n=n, reordered_share=nre / n, extent3_share=ne3 / n)
        if per_flow:
            rs = [v["reordered_share"] for v in per_flow.values()]
            e3 = [v["extent3_share"] for v in per_flow.values()]
            row["reorder"] = dict(worst_flow_share=max(rs), mean_share=float(np.mean(rs)),
                                  worst_flow_extent3=max(e3), mean_extent3=float(np.mean(e3)))
        else:
            row["reorder"] = dict(worst_flow_share=np.nan, mean_share=np.nan, worst_flow_extent3=np.nan,
                                  mean_extent3=np.nan)
        row["reorder_per_flow"] = per_flow
        out[CLASSES[c] if c < len(CLASSES) else f"class{c}"] = row
    out["_duration_s"] = duration_s
    return out


def metrics_table(met) -> str:
    """Human-readable table of compute_metrics output."""
    cols = ["class", "sent", "deliv", "thr_Mbps", "d_mean_ms", "d_p50", "d_p95", "d_p99", "dB_p99",
            "bucket", "buffer", "red", "codel", "deadl", "late", "miss%", "reord%", "ext3%"]
    lines = ["  ".join(f"{c:>9}" for c in cols)]
    for cname in CLASSES:
        r = met[cname]
        if r["n_sent"] == 0:
            continue
        d, db, dr, dl, ro = r["delay_pkt"], r["delay_byte"], r["drops"], r["deadline"], r["reorder"]
        vals = [cname[:9], r["n_sent"], r["n_delivered"], f"{r['throughput_mbps']:.3f}",
                f"{d['mean']*1e3:.3f}", f"{d['p50']*1e3:.3f}", f"{d['p95']*1e3:.3f}", f"{d['p99']*1e3:.3f}",
                f"{db['p99']*1e3:.3f}", dr["bucket"], dr["buffer"], dr["red"], dr["codel"], dr["deadline"],
                dl["late"], f"{dl['miss_rate']*100:.2f}", f"{ro['worst_flow_share']*100:.2f}",
                f"{ro['worst_flow_extent3']*100:.2f}"]
        lines.append("  ".join(f"{str(v):>9}" for v in vals))
    lines.append(f"duration {met['_duration_s']:.3f} s; delay = departure - arrival; reord/ext3 = worst flow")
    return "\n".join(lines)
