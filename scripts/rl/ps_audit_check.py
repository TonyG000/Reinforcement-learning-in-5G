#!/usr/bin/env python3
"""ps_audit_check.py — independent replay of the pktsched qdisc's decision log (SPEC §10 "verification").

The qdisc (audit mode) logs every enqueue, dequeue decision and drop with the state it saw (struct ps_ev). This checker
starts from the reset state and keeps its OWN model of every queue (built only from the logged arrivals), every
counter, bucket, WFQ tag, round-robin pointer, LEW estimate, RED average and CoDel state, and recomputes each decision:

  enqueue : class of the flow, token-bucket colour, dispatch queue, RED / buffer drop condition, ordering key, deadline
  dequeue : link free (pacing), outer rule's class, inner rule's queue, head packet (by key, then sequence), EDF-drop /
            CoDel drop or delivery
  state   : the logged per-queue packet / byte counts, class counts and WFQ start tags against the model's

Random RED drops in the probabilistic region cannot be recomputed (the qdisc's random numbers are not logged); the
checker verifies that every RED drop happened with the average at or above min_th and that none was missed above max_th.

  ps_audit_check.py <run dir>      (audit.bin + meta.json written by ps_testbed.py audit)
"""
import json
import os
import struct
import sys
from collections import defaultdict

import numpy as np

NCLS, MAXQ, NQ, NOQ = 3, 8, 24, 0xFFFFFFFF
EV_ENQ, EV_DEQ, EV_DROP = 1, 2, 3
DROP_TB, DROP_BUF, DROP_RED, DROP_CODEL, DROP_DL = range(5)
REC = 1160
U64 = (1 << 64) - 1


def parse(blob):
    n = len(blob) // REC
    out = []
    for i in range(n):
        b = blob[i * REC:(i + 1) * REC]
        ts, seq, key, dl, V = struct.unpack_from("<5Q", b, 0)
        S = struct.unpack_from("<3Q", b, 40)
        typ, flow, cls, q, ln, cause = struct.unpack_from("<6I", b, 64)
        clen = struct.unpack_from("<3I", b, 88)
        qlen_p = struct.unpack_from("<24I", b, 100)
        qlen_b = struct.unpack_from("<24Q", b, 200)
        head_enq = struct.unpack_from("<24Q", b, 392)
        head_dl = struct.unpack_from("<24Q", b, 584)
        head_seq = struct.unpack_from("<24Q", b, 776)
        svc = struct.unpack_from("<24Q", b, 968)
        out.append(dict(ts=ts, seq=seq, key=key, dl=dl, V=V, S=S, type=typ, flow=flow, cls=cls, q=q, len=ln, cause=cause,
                        clen=clen, qlen_p=qlen_p, qlen_b=qlen_b, head_enq=head_enq, head_dl=head_dl, head_seq=head_seq, svc=svc))
    return out


def codel_step(interval, count):
    """RFC 8289 control law interval / sqrt(count) in ns, no cap on count: 1000 * sqrt(count) = isqrt(count * 10^6)"""
    import math
    return interval * 1000 // math.isqrt(max(count, 1) * 1_000_000)


class Model:
    def __init__(self, kv, flows):
        self.k = kv
        self.flows = flows                                    # fid -> (class, gfbr)
        self.q = [[] for _ in range(NQ)]                      # packets: (key, seq, enq, dl, len, flow)
        self.len_b = [0] * NQ
        self.svc_B = [0] * NQ
        self.svc_last = [0] * NQ
        self.red_avg = [0] * NQ
        self.red_count = [0] * NQ
        self.deficit = [0] * NQ
        self.nflows = [0] * NQ
        self.cd = [dict(first_above=0, drop_next=0, count=0, dropping=0, lastcount=0, pending=0) for _ in range(NQ)]
        self.S = [0] * NCLS
        self.F = [0] * NCLS
        self.clen = [0] * NCLS
        self.rr_ptr = [0] * NCLS
        self.disp_rr = [0] * NCLS
        self.V = 0
        self.next_tx = 0
        self.seq = 0
        self.flow_vc = defaultdict(int)
        self.flow_q = defaultdict(lambda: NOQ)
        self.bk = {}                                          # index -> [cir, cbs, tokens, last]
        self.ctrl = []                                        # control FIFO: (seq, len)

    # ---------------------------------------------------------------- helpers mirroring SPEC semantics
    def tau(self):
        return self.k["lew_tau_ns"] or 100_000_000

    def svc_rate(self, gq, now):
        tau, b = self.tau(), self.svc_B[gq]
        dt = now - self.svc_last[gq] if now > self.svc_last[gq] else 0
        b = 0 if dt >= tau else b * (tau - dt) // tau
        r = b * 1_000_000_000 // tau
        return max(r, self.k["lew_floor_Bps"])

    def svc_add(self, gq, now, ln):
        tau = self.tau()
        dt = now - self.svc_last[gq] if now > self.svc_last[gq] else 0
        self.svc_B[gq] = 0 if dt >= tau else self.svc_B[gq] * (tau - dt) // tau
        self.svc_B[gq] += ln
        self.svc_last[gq] = now

    def green(self, idx, ln, now):
        b = self.bk.get(idx)
        if not b or not b[0]:
            return True
        cir, cbs, tok, last = b
        cap = cbs * 1_000_000_000
        dt = now - last if now > last else 0
        last = now
        if dt >= cap // (cir // 8 + 1) + 1:
            tok = cap
        else:
            add = cir // 8 * dt + (cir % 8) * dt // 8
            tok = min(cap, tok + add)
        ok = tok >= ln * 1_000_000_000
        if ok:
            tok -= ln * 1_000_000_000
        self.bk[idx] = [cir, cbs, tok, last]
        return ok

    def nq(self, c):
        return min(self.k["nq"][c], MAXQ)

    def dispatch(self, c, now, byflow=False):
        n, base = self.nq(c), c * MAXQ
        if n <= 1:
            return base
        d = self.k["dispatch"]
        if d == 0:
            k = self.disp_rr[c]
            self.disp_rr[c] = (k + 1) & 0xFFFFFFFF
            return base + k % n
        best, bv, br, bn = 0, 0, 1, 0
        for i in range(n):
            gq = base + i
            nf = self.nflows[gq]
            if d == 1:
                v = len(self.q[gq])
                if i == 0 or v < bv or (byflow and v == bv and nf < bn):
                    bv, bn, best = v, nf, i
            elif d == 2:
                v = self.len_b[gq]
                if i == 0 or v < bv or (byflow and v == bv and nf < bn):
                    bv, bn, best = v, nf, i
            else:
                r = self.svc_rate(gq, now)
                l, m = self.len_b[gq] * br, bv * r
                if i == 0 or l < m or (byflow and l == m and nf < bn):
                    bv, br, bn, best = self.len_b[gq], r, nf, i
        return base + best

    def red(self, gq, limit):
        qpk = len(self.q[gq]) << 16
        sh = self.k["red_wq_shift"] or 9
        a = self.red_avg[gq]
        a = a + ((qpk - a) >> sh) if qpk >= a else a - ((a - qpk) >> sh)
        self.red_avg[gq] = a
        minth = (limit * self.k["red_minth_pct"] << 16) // 100
        maxth = (limit * self.k["red_maxth_pct"] << 16) // 100
        if a < minth:
            self.red_count[gq] = 0
            return "no"
        if a >= maxth:
            self.red_count[gq] = 0
            return "forced"
        self.red_count[gq] += 1
        return "maybe"

    def head(self, gq):
        return min(self.q[gq]) if self.q[gq] else None

    def inner(self, c, commit):
        n, base = self.nq(c), c * MAXQ
        if n <= 1:
            return base
        rule = self.k["inner"]
        if rule == 0:
            p = self.rr_ptr[c]
            for i in range(n):
                j = (p + i) % n
                if self.q[base + j]:
                    if commit:
                        self.rr_ptr[c] = (j + 1) % n
                    return base + j
            return NOQ
        if rule == 3:
            p = self.rr_ptr[c]
            for _ in range(2 * MAXQ + 2):
                gq = base + (p % n)
                h = self.head(gq)
                if h and self.deficit[gq] >= h[4]:
                    if commit:
                        self.deficit[gq] -= h[4]
                        self.rr_ptr[c] = p % n
                    return gq
                if not self.q[gq]:
                    self.deficit[gq] = 0
                p = (p + 1) % n
                g2 = base + p
                if self.q[g2]:
                    self.deficit[g2] += self.k["wrr_quantum"][g2]
            return NOQ
        best, bv = NOQ, 0
        for i in range(n):
            gq = base + i
            if not self.q[gq]:
                continue
            if rule == 1:
                if best == NOQ or self.len_b[gq] > bv:
                    bv, best = self.len_b[gq], gq
            else:
                he = self.head_enq(gq)
                if best == NOQ or he < bv:
                    bv, best = he, gq
        return best

    def head_enq(self, gq):
        h = self.head(gq)
        return h[2] if h else 0

    def outer(self):
        best, bv = -1, 0
        if self.k["outer"] == 3 and self.clen[0]:                 # EDFV (2026-10-13): voice first, then EDF over the rest
            return 0
        for c in self.k["sp_order"][:NCLS]:
            if c >= NCLS or not self.clen[c]:
                continue
            o = self.k["outer"]
            if o == 0:
                return c
            if o == 1:
                if best < 0 or self.S[c] < bv:
                    bv, best = self.S[c], c
            else:
                gq = self.inner(c, False)
                h = self.head(gq) if gq != NOQ else None
                if h and (best < 0 or h[3] < bv):
                    bv, best = h[3], c
        return best

    def codel(self, gq, now, s):
        """RFC 8289 (as the simulator's CodelQueue): one drop per dequeue attempt, pending resumes the drop loop"""
        st, target, interval = self.cd[gq], self.k["codel_target_ns"], self.k["codel_interval_ns"]
        ok = False
        if s < target or self.len_b[gq] <= 1514:
            st["first_above"] = 0
        elif st["first_above"] == 0:
            st["first_above"] = now + interval
        elif now >= st["first_above"]:
            ok = True
        if st["pending"] == 2:
            st["pending"] = 0
            return False
        if st["pending"] == 1:
            st["pending"] = 0
            if not ok:
                st["dropping"] = 0
                return False
            st["drop_next"] += codel_step(interval, st["count"])
            if now >= st["drop_next"]:
                st["count"] += 1
                st["pending"] = 1
                return True
            return False
        if st["dropping"]:
            if not ok:
                st["dropping"] = 0
                return False
            if now >= st["drop_next"]:
                st["count"] += 1
                st["pending"] = 1
                return True
            return False
        if ok:
            delta = st["count"] - st["lastcount"]
            recent = now - st["drop_next"] < 16 * interval
            st["dropping"] = 1
            st["count"] = delta if (delta > 1 and recent) else 1
            st["drop_next"] = now + codel_step(interval, st["count"])
            st["lastcount"] = st["count"]
            st["pending"] = 2
            return True
        return False


def check(run_dir, verbose=True):
    meta = json.load(open(os.path.join(run_dir, "meta.json")))
    import ps_testbed as P
    v3 = "_kv" in meta["cfg"]                       # ps_study3 runs carry their exact settings (kv, flow GFBRs, buckets)
    kv = dict(meta["cfg"]["_kv"], audit=1) if v3 else P.cfg_kv(meta["cfg"], True)
    kv = {k: ([int(x) for x in str(v).split(",")] if isinstance(v, str) else int(v)) for k, v in kv.items()}
    flows = {0: (2, 0)}
    for f in meta["flows"]:
        gf = meta["cfg"]["_gfbr"].get(str(f["fid"]), 0) if v3 else P.GFBR.get(f["cls"], 0)
        flows[f["fid"]] = (P.CLS.index(f["cls"]), gf)
    M = Model(kv, flows)
    rf, rc, rl = P.bucket_rates()
    tb = kv["tb"]
    if v3:
        for idx, (cir, cbs) in meta["cfg"]["_bk"].items():
            M.bk[int(idx)] = [int(cir), int(cbs), 0, 0]
    elif tb == 1:
        for f in meta["flows"]:
            r = rf[f["cls"]]
            M.bk[f["fid"]] = [int(r), int(r * P.CBS_S / 8), 0, 0]
    elif tb == 2:
        for ci, c in enumerate(P.CLS):
            M.bk[64 + ci] = [int(rc[c]), int(rc[c] * P.CBS_S / 8), 0, 0]
    elif tb == 3:
        M.bk[67] = [int(rl), int(rl * P.CBS_S / 8), 0, 0]
    ev = parse(open(os.path.join(run_dir, "audit.bin"), "rb").read())
    err = defaultdict(list)
    cnt = defaultdict(int)

    def E(kind, i, msg):
        if len(err[kind]) < 5:
            err[kind].append(f"event {i}: {msg}")
        cnt["err_" + kind] += 1

    def state_ok(e, i):
        for gq in range(NQ):
            if e["qlen_p"][gq] != len(M.q[gq]) or e["qlen_b"][gq] != M.len_b[gq]:
                E("state_queue", i, f"q{gq} logged {e['qlen_p'][gq]}/{e['qlen_b'][gq]} model {len(M.q[gq])}/{M.len_b[gq]}")
                return
            h = M.head(gq)
            if (e["head_seq"][gq] if e["qlen_p"][gq] else None) != (h[1] if h else None):
                E("state_head", i, f"q{gq} logged head seq {e['head_seq'][gq]} model {h[1] if h else None}")
                return
        for c in range(NCLS):
            if e["clen"][c] != M.clen[c]:
                E("state_class", i, f"class {c} logged {e['clen'][c]} model {M.clen[c]}")
            if kv["outer"] == 1 and e["S"][c] != M.S[c]:
                E("state_wfq", i, f"class {c} S logged {e['S'][c]} model {M.S[c]}")

    i = 0
    n = len(ev)
    while i < n:
        e = ev[i]
        now = e["ts"]
        if e["cls"] == 3:                                    # control FIFO (unmatched traffic), served before every class
            if e["type"] == EV_ENQ:
                if e["seq"] != M.seq:
                    E("seq", i, f"seq {e['seq']} model {M.seq}")
                M.seq = e["seq"] + 1
                M.ctrl.append((e["seq"], e["len"]))
                cnt["ctrl_enq"] += 1
            elif e["type"] == EV_DROP:
                M.seq = e["seq"] + 1
                if len(M.ctrl) < 256:
                    E("ctrl", i, "control drop below its limit")
            elif e["type"] == EV_DEQ:
                if kv["rate_bps"] and now < M.next_tx:
                    E("pacing", i, f"control dequeue at {now} before link free at {M.next_tx}")
                if not M.ctrl:
                    E("ctrl", i, "control dequeue with an empty control FIFO")
                else:
                    _, ln = M.ctrl.pop(0)
                    if kv["rate_bps"]:
                        floor = now - kv["credit_ns"] if now > kv["credit_ns"] else 0
                        M.next_tx = max(M.next_tx, floor) + ln * 8_000_000_000 // kv["rate_bps"]
                cnt["ctrl_deq"] += 1
            i += 1
            continue
        if e["type"] in (EV_ENQ, EV_DROP) and (e["type"] == EV_ENQ or e["cause"] in (DROP_TB, DROP_BUF, DROP_RED)):
            cnt["arrivals"] += 1
            state_ok(e, i)
            f = e["flow"] if e["flow"] < 64 else 0
            c_exp = flows.get(f, (2, 0))[0]
            if e["cls"] != c_exp:
                E("classify", i, f"flow {f} class {e['cls']} expected {c_exp}")
            c = c_exp
            if e["seq"] != M.seq:
                E("seq", i, f"seq {e['seq']} model {M.seq}")
            M.seq = e["seq"] + 1
            # bucket
            if tb:
                bi = f if tb == 1 else (64 + c if tb == 2 else 67)
                g = M.green(bi, e["len"], now)
                if (e["type"] == EV_DROP and e["cause"] == DROP_TB) == g:
                    E("bucket", i, f"bucket {bi} model {'green' if g else 'red'}, qdisc {'dropped' if e['type'] == EV_DROP else 'passed'}")
                if not g:
                    cnt["drop_tb"] += 1
                    i += 1
                    continue
            # dispatch
            if kv["gran"] == 1 and kv["nq"][c] > 1:
                fq = M.flow_q[f]
                if fq == NOQ or fq // MAXQ != c:
                    if fq != NOQ and M.nflows[fq]:
                        M.nflows[fq] -= 1
                    fq = M.dispatch(c, now, True)
                    M.flow_q[f] = fq
                    M.nflows[fq] += 1
                gq = fq
            else:
                gq = M.dispatch(c, now)
            if e["q"] != gq:
                E("dispatch", i, f"queue {e['q']} model {gq} (lens {[len(M.q[c * 8 + j]) for j in range(M.nq(c))]})")
                gq = e["q"] if e["q"] < NQ else gq
            if kv["dispatch"] == 3 and kv["nq"][c] > 1:
                for j in range(M.nq(c)):
                    if e["svc"][c * 8 + j] != M.svc_rate(c * 8 + j, now):
                        E("lew_rate", i, f"q{c * 8 + j} logged {e['svc'][c * 8 + j]} model {M.svc_rate(c * 8 + j, now)}")
                        break
            limit = kv["qlimit"][c]
            if kv["addons"] & 2:
                r = M.red(gq, limit)
                red_drop = e["type"] == EV_DROP and e["cause"] == DROP_RED
                if r == "forced" and not red_drop:
                    E("red", i, "average above max_th but no drop")
                if r == "no" and red_drop:
                    E("red", i, "RED drop with average below min_th")
                if red_drop:
                    M.red_count[gq] = 0
                    cnt["drop_red"] += 1
                    i += 1
                    continue
            cl = (kv.get("climit") or [0, 0, 0])[c]
            full = M.clen[c] >= cl if cl else len(M.q[gq]) >= limit       # shared class limit (2026-10-07)
            if (e["type"] == EV_DROP and e["cause"] == DROP_BUF) != full:
                E("buffer", i, f"q{gq} len {len(M.q[gq])} limit {limit}, qdisc {'dropped' if e['type'] == EV_DROP else 'enqueued'}")
            if e["type"] == EV_DROP:
                cnt["drop_" + {0: "tb", 1: "buf", 2: "red"}[e["cause"]]] += 1
                i += 1
                continue
            dl = now + kv["pdb_ns"][c]
            o = kv["order"]
            if o == 4:
                # deadline = send time (packet header, not logged) + PDB: cannot be recomputed; check it is the key and lies
                # within [arrival + PDB - 1 s, arrival + PDB] (send time precedes arrival; the PC2 -> UPF path takes < 1 s)
                if not (now + kv["pdb_ns"][c] - 1_000_000_000 <= e["dl"] <= now + kv["pdb_ns"][c] + 20_000_000):
                    E("deadline", i, f"send-time deadline {e['dl']} outside [arrival + PDB - 1 s, arrival + PDB + 20 ms]")
                dl = e["dl"]
                key = dl
            elif o == 1:
                key = dl
            elif o == 2:
                key = e["len"]
            elif o == 3:
                key = dl
                gf = flows.get(f, (2, 0))[1]
                if gf and c != 2:
                    st = max(M.flow_vc[f], now)
                    M.flow_vc[f] = st + e["len"] * 8_000_000_000 // gf
                    key = M.flow_vc[f]
            elif o != 4:
                key = e["seq"]
            if e["key"] != key:
                E("key", i, f"key {e['key']} model {key}")
            if e["dl"] != dl:
                E("deadline", i, f"deadline {e['dl']} model {dl}")
            M.q[gq].append((e["key"], e["seq"], now, e["dl"], e["len"], f))
            if M.clen[c] == 0:
                M.S[c] = max(M.V, M.F[c])
            M.len_b[gq] += e["len"]
            M.clen[c] += 1
            cnt["enq"] += 1
            i += 1
            continue
        if e["type"] == EV_DEQ:
            cnt["deq_decisions"] += 1
            if M.ctrl:
                E("ctrl", i, "a class was served while control packets waited")
            state_ok(e, i)
            if kv["rate_bps"] and now < M.next_tx:
                E("pacing", i, f"dequeue at {now} before link free at {M.next_tx}")
            c = M.outer()
            if e["cls"] != c:
                E("outer", i, f"class {e['cls']} model {c} (S {M.S}, lens {M.clen})")
                c = e["cls"]
            gq = M.inner(c, True)
            if e["q"] != gq:
                E("inner", i, f"queue {e['q']} model {gq}")
                gq = e["q"]
            h = M.head(gq)
            if h is None:
                E("head", i, f"model queue {gq} empty")
                i += 1
                continue
            M.q[gq].remove(h)
            key, seq, enq, dl, ln, f = h
            M.len_b[gq] -= ln
            M.clen[c] -= 1
            nxt = ev[i + 1] if i + 1 < n else None
            dropped = nxt is not None and nxt["type"] == EV_DROP and nxt["cause"] in (DROP_CODEL, DROP_DL) and nxt["seq"] == seq
            if dropped is False and nxt is not None and nxt["type"] == EV_DROP and nxt["cause"] in (DROP_CODEL, DROP_DL):
                E("head", i, f"dequeue-time drop of seq {nxt['seq']}, model head {seq}")
            want_dl = bool(kv["addons"] & 1) and (kv["latency_mask"] >> c & 1) and now > dl
            if want_dl:
                if not (dropped and nxt["cause"] == DROP_DL):
                    E("edfdrop", i, f"seq {seq} late by {(now - dl) / 1e6:.2f} ms but not dropped")
                cnt["drop_dl"] += 1
                i += 2 if dropped else 1
                continue
            if kv["addons"] & 4:
                want_cd = M.codel(gq, now, now - enq)
                if want_cd != (dropped and nxt["cause"] == DROP_CODEL):
                    E("codel", i, f"seq {seq}: model {'drop' if want_cd else 'deliver'}, qdisc {'drop' if dropped else 'deliver'}")
                if want_cd:
                    cnt["drop_codel"] += 1
                    i += 2 if dropped else 1
                    continue
            if dropped:
                E("dequeue_drop", i, f"qdisc dropped seq {seq} (cause {nxt['cause']}) where the model delivers")
                i += 2
                continue
            # delivered
            M.V = M.S[c]
            w = kv["wfq_w"][c] or 1
            M.F[c] = M.S[c] + ln * 1_000_000 // w
            if M.clen[c]:
                M.S[c] = max(M.F[c], M.V)
            M.svc_add(gq, now, ln)
            if kv["rate_bps"]:
                floor = now - kv["credit_ns"] if now > kv["credit_ns"] else 0
                M.next_tx = max(M.next_tx, floor) + ln * 8_000_000_000 // kv["rate_bps"]
            cnt["delivered"] += 1
            if f in flows and (kv["latency_mask"] >> c & 1) and now > dl:
                cnt["late"] += 1
            i += 1
            continue
        E("unexpected", i, f"event type {e['type']} cause {e['cause']}")
        i += 1
    rep = dict(run=os.path.basename(run_dir), events=n, counts=dict(cnt), errors={k: v for k, v in err.items()},
               n_errors=sum(v for k, v in cnt.items() if k.startswith("err_")),
               backlog_end=sum(len(x) for x in M.q))
    if verbose:
        print(json.dumps(rep, indent=1))
    return rep


if __name__ == "__main__":
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    check(sys.argv[1])
