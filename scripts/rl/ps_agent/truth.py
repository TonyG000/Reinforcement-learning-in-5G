#!/usr/bin/env python3
"""exhaustive ground truth: every configuration x the v3 test seeds 1-10, per traffic model, in the v3 simulator.
Output results/pktsched/agent1/truth_<model>.csv.gz (compact rows). Resumable per model. Usage: truth.py [models...]"""
import csv
import gzip
import os
import sys
import time
from multiprocessing import Pool

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.dirname(HERE))
import space as X                                                  # noqa: E402
import ps_study3 as S                                              # noqa: E402

COLS = ["scn", "cfg", "rep", "group", "sent", "lost_pct", "late_pct", "miss_pct", "thr_mbps", "offered_mbps", "d_p95", "d_p99", "d_max", "d_mean",
        "flow_miss_worst", "be_share_median", "fill_median"]
CHUNK = 40                                                         # configurations per job (one trace build per job)


def job(a):
    scn, rep, cfgs = a
    sched = S.schedule(scn, rep)
    out = []
    for c in cfgs:
        try:
            g, lf = S.sim_one(scn, rep, c, sched)
        except Exception as e:                                     # a configuration the simulator refuses: recorded, not fatal
            out.append([scn, c, rep, "error", 0, "", "", "", "", "", "", "", "", "", "", "", repr(e)[:80]])
            continue
        for gn, r in g.items():
            out.append([scn, c, rep, gn, r["sent"], f'{r["lost_pct"]:.4f}', f'{r["late_pct"]:.4f}', f'{r["miss_pct"]:.4f}',
                        f'{r["thr_mbps"]:.4f}', f'{r["offered_mbps"]:.4f}', f'{r["d_p95"]:.3f}', f'{r["d_p99"]:.3f}', f'{r["d_max"]:.3f}', f'{r["d_mean"]:.3f}', f'{r["flow_miss_worst"]:.3f}',
                        f'{lf["be_share_median"]:.5f}', f'{lf["fill_median"]:.5f}'])
    return out


def path_of(model):
    return os.path.join(X.OUT, f"truth_{model}.csv.gz")


def run(model, cids, reps=X.TRUTH_REPS, procs=int(os.environ.get("TRUTH_PROCS", "20")), log=print):
    os.makedirs(X.OUT, exist_ok=True)
    p = path_of(model)
    if os.path.exists(p):
        log(f"{model}: exists, skipped")
        return p
    S.bucket_depths()
    S.MAXFRAME.setdefault(model, S.max_frame_pkts(model, range(1, 11)))
    jobs = [(model, r, cids[i:i + CHUNK]) for r in reps for i in range(0, len(cids), CHUNK)]
    t0 = time.time()
    tmp = p + ".part"
    with gzip.open(tmp, "wt", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(COLS)
        with Pool(procs) as pool:
            for k, rows in enumerate(pool.imap_unordered(job, jobs)):
                w.writerows(rows)
                if k % 50 == 0 or k == len(jobs) - 1:
                    log(f"{model}: {k + 1}/{len(jobs)} jobs, {time.time() - t0:.0f} s")
    os.replace(tmp, p)
    return p


if __name__ == "__main__":
    v3 = "--v3" in sys.argv                                        # 13 Oct night: all 792 of space v3, simulator after the drop-late fix
    edfv = "--edfv" in sys.argv                                    # 13 Oct: only the 132 EDFV configurations of space v3
    models = [m for m in sys.argv[1:] if not m.startswith("--")] or X.MODELS
    cids = X.all_cids_v3() if v3 else ([c for c in X.all_cids_v3() if "|EDFV|" in c] if edfv else X.all_cids())
    if edfv or v3:
        _p = path_of
        _tag = "truth_v3_" if v3 else "truth_edfv_"
        path_of = lambda model: _p(model).replace("truth_", _tag)
    logf = open(os.path.join(X.OUT, "truth.log"), "a")

    def log(s):
        print(s, flush=True)
        logf.write(time.strftime("%H:%M:%S ") + s + "\n")
        logf.flush()

    log(f"start: {len(cids)} configurations x {len(X.TRUTH_REPS)} seeds x {models}")
    for m in models:
        run(m, cids, log=log)
    log("done")
