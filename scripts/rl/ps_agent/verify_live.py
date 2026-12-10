#!/usr/bin/env python3
"""Live check on the real UPF qdisc: for each of the 660 configurations, write it with the testbed runner's own commands
(psctl reset + cfg + flows + buckets, exactly as a testbed run does), read it back with `psctl cfgshow`, and compare every
field with what was written. Output results/pktsched/agent2/verify_live.json"""
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.dirname(HERE))
import space as X                                                  # noqa: E402
import ps_study3 as S                                              # noqa: E402

P = S.P
OUT = os.path.join(P.ROOT, "results", "pktsched", "agent2")
LISTS = {"pdb_ns", "wfq_w", "nq", "qlimit", "climit", "sp_order", "wrr_quantum"}


def expected(kv):
    e = {}
    for k, v in kv.items():
        if k in LISTS:
            e[k] = [int(x) for x in str(v).split(",")]
        else:
            e[k] = int(v)
    return e


def main():
    upf = P.pod("open5gs-upf2")
    cids = X.all_cids_v3() if os.environ.get("SPACE", "v3") == "v3" else X.all_cids_v2()
    flows = [dict(f, ip="10.42.0.%d" % (i + 2)) for i, f in enumerate(S.flows_of("g0.90"))]
    S.bucket_depths()
    S.MAXFRAME["g0.90"] = S.max_frame_pkts("g0.90", range(1, 11))
    results, mism = [], []
    B = 30
    for i in range(0, len(cids), B):
        batch = cids[i:i + B]
        script = []
        for c in batch:
            kv, bk, gf, ex = S.settings(c, "g0.90", flows)
            cfg = dict(S.parse_cid(c), _kv=kv, _bk={str(k): v for k, v in bk.items()}, _gfbr={str(k): v for k, v in gf.items()})
            script += S.psctl_lines_v3(cfg, flows)
            script.append(f"echo '@@{c}'; /tmp/psctl {P.PIN} cfgshow")
        out = P.upf_sh(upf, "\n".join(script) + "\n", timeout=600)
        blocks = out.split("@@")[1:]
        for c, blk in zip(batch, blocks):
            name, _, js = blk.partition("\n")
            kv, *_ = S.settings(c, "g0.90", flows)
            try:
                got = json.loads(js.strip().splitlines()[0])
            except Exception as e:
                mism.append((c, "no readback", js[:200]))
                continue
            exp = expected(kv)
            diff = {k: (exp[k], got.get(k)) for k in exp if got.get(k) != exp[k]}
            results.append(dict(cfg=c, ok=not diff, diff=diff))
            if diff:
                mism.append((c, "diff", diff))
        print(f"{min(i + B, len(cids))}/{len(cids)} checked, mismatches so far {len(mism)}", flush=True)
    j = dict(n=len(cids), read_back=len(results), matching=sum(r["ok"] for r in results), mismatches=mism[:50], upf_pod=upf)
    os.makedirs(OUT, exist_ok=True)
    json.dump(j, open(os.path.join(OUT, f"verify_live_{os.environ.get('SPACE', 'v3')}.json"), "w"), indent=1, default=str)
    print(json.dumps({k: v for k, v in j.items() if k != "mismatches"}), "first mismatches:", mism[:3])


if __name__ == "__main__":
    main()
