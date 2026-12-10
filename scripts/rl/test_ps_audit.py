#!/usr/bin/env python3
"""test_ps_audit.py — offline test of ps_audit_check.py's plumbing: a reference emulator of the qdisc (driven by
ps_audit_check.Model) writes an audit log in the qdisc's binary format for every grid configuration; the checker must
report 0 mismatches on it, and must flag each of several deliberate corruptions. (Independence from the qdisc itself is
established on hardware: ps_verify.py audit.)"""
import json
import os
import struct
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import numpy as np

import ps_audit_check as A
import ps_testbed as P


def pack(M, typ, now, flow, c, q, ln, cause, seq, key, dl):
    b = bytearray(A.REC)
    struct.pack_into("<5Q", b, 0, now, seq, key, dl, M.V)
    struct.pack_into("<3Q", b, 40, *M.S)
    struct.pack_into("<6I", b, 64, typ, flow, c, q & 0xFFFFFFFF, ln, cause)
    struct.pack_into("<3I", b, 88, *M.clen)
    struct.pack_into("<24I", b, 100, *[len(x) for x in M.q])
    struct.pack_into("<24Q", b, 200, *M.len_b)
    hs = [M.head(g) for g in range(24)]
    struct.pack_into("<24Q", b, 392, *[h[2] if h else 0 for h in hs])
    struct.pack_into("<24Q", b, 584, *[h[3] if h else 0 for h in hs])
    struct.pack_into("<24Q", b, 776, *[h[1] if h else 0 for h in hs])
    struct.pack_into("<24Q", b, 968, *[M.svc_rate(g, now) for g in range(24)])
    return bytes(b)


def emulate(cfg, flows, sched, seconds=11.0, seed=0):
    kv = P.cfg_kv(cfg, True)
    kv = {k: ([int(x) for x in str(v).split(",")] if isinstance(v, str) else int(v)) for k, v in kv.items()}
    fm = {0: (2, 0)}
    for f in flows:
        fm[f["fid"]] = (P.CLS.index(f["cls"]), P.GFBR.get(f["cls"], 0))
    M = A.Model(kv, fm)
    rf, rc, rl = P.bucket_rates()
    if kv["tb"] == 1:
        for f in flows:
            M.bk[f["fid"]] = [int(rf[f["cls"]]), int(rf[f["cls"]] * P.CBS_S / 8), 0, 0]
    elif kv["tb"] == 2:
        for ci, c in enumerate(P.CLS):
            M.bk[64 + ci] = [int(rc[c]), int(rc[c] * P.CBS_S / 8), 0, 0]
    elif kv["tb"] == 3:
        M.bk[67] = [int(rl), int(rl * P.CBS_S / 8), 0, 0]
    arr = sorted((int((P.PRE_S + tt) * 1e9) + 1_000_000_000, f["fid"], P.wire(p)) for f, s in zip(flows, sched)
                 for tt, p in s["pkts"] if tt < seconds)
    rng = np.random.default_rng(seed)
    out = []
    i = 0
    now = arr[0][0]
    while i < len(arr) or sum(M.clen):
        # next event: an arrival, or a dequeue when the link is free
        t_deq = max(now, M.next_tx) if sum(M.clen) else None
        if i < len(arr) and (t_deq is None or arr[i][0] <= t_deq):
            now, f, ln = arr[i]
            i += 1
            c = fm[f][0]
            seq = M.seq
            M.seq += 1
            if kv["tb"]:
                bi = f if kv["tb"] == 1 else (64 + c if kv["tb"] == 2 else 67)
                if not M.green(bi, ln, now):
                    out.append(pack(M, 3, now, f, c, A.NOQ, ln, 0, seq, 0, 0))
                    continue
            if kv["gran"] == 1 and kv["nq"][c] > 1:
                fq = M.flow_q[f]
                if fq == A.NOQ or fq // 8 != c:
                    if fq != A.NOQ and M.nflows[fq]:
                        M.nflows[fq] -= 1
                    fq = M.dispatch(c, now, True)
                    M.flow_q[f] = fq
                    M.nflows[fq] += 1
                gq = fq
            else:
                gq = M.dispatch(c, now)
            limit = kv["qlimit"][c]
            if kv["addons"] & 2:
                r = M.red(gq, limit)
                if r == "forced" or (r == "maybe" and rng.random() < 0.05):
                    M.red_count[gq] = 0
                    out.append(pack(M, 3, now, f, c, gq, ln, 2, seq, 0, 0))
                    continue
            if len(M.q[gq]) >= limit:
                out.append(pack(M, 3, now, f, c, gq, ln, 1, seq, 0, 0))
                continue
            dl = now + kv["pdb_ns"][c]
            o = kv["order"]
            key = dl if o == 1 else ln if o == 2 else seq
            if o == 3:
                key = dl
                gf = fm[f][1]
                if gf and c != 2:
                    M.flow_vc[f] = max(M.flow_vc[f], now) + ln * 8_000_000_000 // gf
                    key = M.flow_vc[f]
            out.append(pack(M, 1, now, f, c, gq, ln, 0, seq, key, dl))
            M.q[gq].append((key, seq, now, dl, ln, f))
            if M.clen[c] == 0:
                M.S[c] = max(M.V, M.F[c])
            M.len_b[gq] += ln
            M.clen[c] += 1
            continue
        now = t_deq
        for _ in range(16):
            c = M.outer()
            if c < 0:
                break
            gq = M.inner(c, True)
            out.append(pack(M, 2, now, 0, c, gq, 0, 0, 0, 0, 0))
            h = M.head(gq)
            M.q[gq].remove(h)
            key, seq, enq, dl, ln, f = h
            M.len_b[gq] -= ln
            M.clen[c] -= 1
            if (kv["addons"] & 1) and (kv["latency_mask"] >> c & 1) and now > dl:
                out.append(pack(M, 3, now, f, c, gq, ln, 4, seq, key, dl))
                continue
            if (kv["addons"] & 4) and M.codel(gq, now, now - enq):
                out.append(pack(M, 3, now, f, c, gq, ln, 3, seq, key, dl))
                continue
            M.V = M.S[c]
            M.F[c] = M.S[c] + ln * 1_000_000 // (kv["wfq_w"][c] or 1)
            if M.clen[c]:
                M.S[c] = max(M.F[c], M.V)
            M.svc_add(gq, now, ln)
            fl = now - kv["credit_ns"] if now > kv["credit_ns"] else 0
            M.next_tx = max(M.next_tx, fl) + ln * 8_000_000_000 // kv["rate_bps"]
            break
    return out


def main():
    flows = []
    fid = 1
    for c in P.CLS:
        for j in range(P.N_FLOWS[c]):
            flows.append(dict(fid=fid, cls=c, j=j, ip=f"10.42.0.{fid}", port=P.PORT0[c] + j))
            fid += 1
    sched = P.schedule("overload", 99)
    fails = 0
    with tempfile.TemporaryDirectory() as d:
        for name, cfg in P.configs().items():
            ev = emulate(cfg, flows, sched)
            json.dump(dict(cfg=cfg, flows=flows), open(os.path.join(d, "meta.json"), "w"))
            open(os.path.join(d, "audit.bin"), "wb").write(b"".join(ev))
            r = A.check(d, verbose=False)
            ok = r["n_errors"] == 0
            fails += not ok
            cov = " ".join(f"{k[5:]}={r['counts'].get(k, 0)}" for k in ("drop_tb", "drop_buf", "drop_red", "drop_codel", "drop_dl"))
            print(f"{name:18s} events {r['events']:6d}  mismatches {r['n_errors']}  [{cov}]  {'PASS' if ok else 'FAIL ' + json.dumps(r['errors'])[:300]}")
            if name in ("T2_JSQB_pkt", "T7_WFQ-pdb", "T3_EDFVC", "T6_flow"):
                # corruptions: each must be detected
                for what in ("swap_queue", "drop_event", "wrong_class"):
                    bad = list(ev)
                    k = next(i for i, b in enumerate(bad) if struct.unpack_from("<I", b, 64)[0] == 2 and i > len(bad) // 2)
                    b = bytearray(bad[k])
                    if what == "swap_queue":
                        q = struct.unpack_from("<I", b, 76)[0]
                        struct.pack_into("<I", b, 76, q ^ 1)
                        bad[k] = bytes(b)
                    elif what == "drop_event":
                        k2 = next(i for i, x in enumerate(bad) if struct.unpack_from("<I", x, 64)[0] == 1 and i > len(bad) // 2)
                        del bad[k2]
                    else:
                        c = struct.unpack_from("<I", b, 72)[0]
                        struct.pack_into("<I", b, 72, (c + 1) % 3)
                        bad[k] = bytes(b)
                    open(os.path.join(d, "audit.bin"), "wb").write(b"".join(bad))
                    r2 = A.check(d, verbose=False)
                    det = r2["n_errors"] > 0
                    fails += not det
                    print(f"   corruption {what:11s} detected: {det} ({r2['n_errors']} mismatches)")
    print("FAILURES:", fails)
    sys.exit(1 if fails else 0)


if __name__ == "__main__":
    main()
