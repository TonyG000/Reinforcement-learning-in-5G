#!/usr/bin/env python3
"""
measure_be_delay.py — what the yellow tier's queueing delay actually looks like, split by which best-effort
BYTES experience it, not blended into one mean the way admission.run_cell's `be_queue_delay_rtt_ms` is
(it means green-tier delay, near-zero, together with yellow-tier delay, the whole reason to ask this question,
into one number that understates the tail for anything that spends most of its time in the yellow queue).

For each cell and each best-effort source: run the fixed yellow-tier policy (r=0.5x residual, depth 0.01s,
gate=lowprio, excess=shape) for real, at 10 ms resolution, same pipeline as the grid, but record delay
SEPARATELY for green-served and yellow-served bytes, and keep the full per-substep sample (not just a running
mean) so percentiles are real, not assumed. Also reports what FRACTION of each source's bytes end up served by
each tier -- a bursty source that periodically exceeds the green rate spends more of its bytes in yellow than a
smooth one at the same mean rate, which is the actual determinant of what a real flow experiences.

    python3 scripts/rl/measure_be_delay.py
Writes sla_compare_rr3/be_delay/be_delay.json and prints a summary table.
"""
import json, os, sys
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, "..", ".."))
sys.path.insert(0, HERE)

from admission import Cell, AdmissionConfig, Admission, Source, FluidRR, ENCAP, YELLOW_CLASS, yellow_flows
from rr_queue import RrConfig

OUT = os.path.join(ROOT, "sla_compare_rr3", "be_delay")

# One representative cell per traffic regime that R3/R4 (admission_conclusions.md) actually recommend the
# yellow tier for -- gaming pressured, mix 1:2:2, both loads, across every best-effort source in the study.
CELLS = [dict(mix=(1, 2, 2), rho=1.2, be_source=b, gaming_source=g) for b in
         ("constant", "onoff", "pareto", "trace_netflix", "trace_amazon", "trace_download") for g in ("constant", "onoff")]
CELLS += [dict(mix=(1, 2, 2), rho=1.4, be_source=b, gaming_source="onoff") for b in
         ("constant", "onoff", "pareto", "trace_netflix", "trace_amazon", "trace_download")]

SEEDS = 4
SECONDS = 60.0
WARMUP_S = 5.0
DT = 0.01


def run_one(cell_kw, seed):
    c = Cell(**cell_kw)
    rf, depth_s = 0.5, 0.01                       # the fixed yellow-tier policy this report recommends
    per_ue = c.residual_mbps() / max(1, c.mix[2]) * rf
    adm = AdmissionConfig(rate_mbps=per_ue, depth_s=depth_s, gate="lowprio", excess="shape", shaper_s=1.0)

    rng = np.random.default_rng(seed)
    nv, ng, nn = c.mix
    v, g, b = c.sources()
    C = c.capacity_mbps()
    rr = RrConfig(link_mbps=C)
    flows = [(("voice", i), "voice") for i in range(nv)] + [(("gaming", i), "gaming") for i in range(ng)] + \
            [(("nongbr", i), "be") for i in range(nn)]
    srcs = {("voice", i): Source(v, rng) for i in range(nv)}
    srcs.update({("gaming", i): Source(g, rng) for i in range(ng)})
    srcs.update({("nongbr", i): Source(b, rng) for i in range(nn)})
    adms = {("nongbr", i): Admission(adm) for i in range(nn)}
    flows, ybuf = yellow_flows(adm, flows, nn)
    q = FluidRR(rr, flows, yellow_buf_mbit=ybuf)

    n_sub = int(round(SECONDS / DT))
    warm_sub = int(round(WARMUP_S / DT))
    green_delay_w, yellow_delay_w = [], []   # (delay_ms, weight_mbit) samples, post-warmup, weighted by bytes served
    green_mbit = yellow_mbit = green_tx = yellow_tx_excess = 0.0
    for i in range(n_sub):
        arr = {}
        for k, cls in flows:
            if cls == YELLOW_CLASS:
                arr[k] = adms[("nongbr", k[1])].yellow / ENCAP
                continue
            r_app = srcs[k].rate(DT)
            a_mbit = r_app * DT
            if k in adms:
                admitted = adms[k].step(r_app, DT, False)   # gate_open unused for lowprio (routed structurally)
            else:
                admitted = a_mbit
            arr[k] = admitted / ENCAP
        res = q.substep(arr, DT)
        if i >= warm_sub:
            for k, cls in flows:
                if k[0] not in ("nongbr", "nongbr_y"):
                    continue
                srv_w, drop_w, delay, active = res[k]
                served_mbit = srv_w * DT * ENCAP
                if not active or served_mbit <= 1e-12:
                    continue
                if cls == YELLOW_CLASS:
                    yellow_delay_w.append((delay, served_mbit))
                    yellow_mbit += served_mbit
                else:
                    green_delay_w.append((delay, served_mbit))
                    green_mbit += served_mbit
    def wpercentile(samples, p):
        if not samples:
            return float("nan")
        d = np.array([s[0] for s in samples]); w = np.array([s[1] for s in samples])
        order = np.argsort(d); d, w = d[order], w[order]
        cw = np.cumsum(w); cw /= cw[-1]
        return float(d[np.searchsorted(cw, p / 100.0)])
    def wfrac_above(samples, thresh_ms):
        """Fraction of BYTES (not substeps) delayed more than thresh_ms. The per-substep delay estimate is
        backlog / this substep's instantaneous granted rate -- a fair point estimate, but a single 10 ms tick
        where other classes momentarily claim nearly everything can spike it hugely while carrying almost no
        bytes; weighting by bytes served is what makes this number mean something (an unweighted max/count
        over ticks is dominated by exactly those near-zero-weight spikes and is not reported here)."""
        if not samples:
            return 0.0
        d = np.array([s[0] for s in samples]); w = np.array([s[1] for s in samples])
        tot = w.sum()
        return float(w[d > thresh_ms].sum() / tot) if tot > 1e-12 else 0.0
    total_mbit = green_mbit + yellow_mbit
    return dict(
        green_frac=green_mbit / total_mbit if total_mbit > 1e-9 else 1.0,
        yellow_frac=yellow_mbit / total_mbit if total_mbit > 1e-9 else 0.0,
        green_p50=wpercentile(green_delay_w, 50), green_p95=wpercentile(green_delay_w, 95),
        yellow_p50=wpercentile(yellow_delay_w, 50), yellow_p95=wpercentile(yellow_delay_w, 95),
        yellow_p99=wpercentile(yellow_delay_w, 99),
        yellow_bytes_over_1s=wfrac_above(yellow_delay_w, 1000),
        yellow_bytes_over_5s=wfrac_above(yellow_delay_w, 5000),
        yellow_bytes_over_30s=wfrac_above(yellow_delay_w, 30000),
        blended_mean=(sum(d * w for d, w in green_delay_w + yellow_delay_w) / total_mbit) if total_mbit > 1e-9 else float("nan"),
    )


def main():
    os.makedirs(OUT, exist_ok=True)
    rows = []
    for cell_kw in CELLS:
        c = Cell(**cell_kw)
        reps = [run_one(cell_kw, seed) for seed in range(SEEDS)]
        agg = {k: float(np.nanmean([r[k] for r in reps])) for k in reps[0]}
        agg.update(cell=c.label, mix=cell_kw["mix"], rho=cell_kw["rho"], be_source=cell_kw["be_source"], gaming_source=cell_kw["gaming_source"])
        rows.append(agg)
        print(f"{c.label:48s} green {100*agg['green_frac']:4.0f}% (p50 {agg['green_p50']:5.1f}ms p95 {agg['green_p95']:5.1f}ms) | "
              f"yellow {100*agg['yellow_frac']:4.0f}% (p50 {agg['yellow_p50']:6.0f}ms p95 {agg['yellow_p95']:6.0f}ms p99 {agg['yellow_p99']:6.0f}ms | "
              f">1s {100*agg['yellow_bytes_over_1s']:4.1f}% >5s {100*agg['yellow_bytes_over_5s']:4.2f}% >30s {100*agg['yellow_bytes_over_30s']:5.3f}%) | "
              f"blended mean {agg['blended_mean']:5.0f}ms")
    with open(os.path.join(OUT, "be_delay.json"), "w") as f:
        json.dump(dict(cells=rows, policy="r=0.5x residual, depth=0.01s, gate=lowprio, excess=shape (shaper_s=1.0)",
                       seconds=SECONDS, warmup_s=WARMUP_S, seeds=SEEDS), f, indent=1, default=float)
    print("\nsaved", os.path.relpath(os.path.join(OUT, "be_delay.json"), ROOT))
    by_src = {}
    for r in rows:
        by_src.setdefault(r["be_source"], []).append(r)
    print("\n== by best-effort source (mean over cells+seeds) ==")
    print(f"{'source':16s} {'green%':>7s} {'yellow%':>8s} {'yel p50':>8s} {'yel p95':>8s} {'yel p99':>8s} {'byt>1s':>7s} {'byt>5s':>7s} {'byt>30s':>8s}")
    for src, rs in by_src.items():
        print(f"{src:16s} {100*np.mean([r['green_frac'] for r in rs]):6.0f}% {100*np.mean([r['yellow_frac'] for r in rs]):7.0f}% "
              f"{np.nanmean([r['yellow_p50'] for r in rs]):7.0f}ms {np.nanmean([r['yellow_p95'] for r in rs]):7.0f}ms "
              f"{np.nanmean([r['yellow_p99'] for r in rs]):7.0f}ms {100*np.mean([r['yellow_bytes_over_1s'] for r in rs]):6.1f}% "
              f"{100*np.mean([r['yellow_bytes_over_5s'] for r in rs]):6.2f}% {100*np.mean([r['yellow_bytes_over_30s'] for r in rs]):7.3f}%")


if __name__ == "__main__":
    main()
