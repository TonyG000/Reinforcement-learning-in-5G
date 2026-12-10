#!/usr/bin/env python3
"""Sequential environment for fitted Q iteration (4 Nov 2026, goal brief): one rollout = one 4-minute segment of a mix,
24 decisions every 10 s, in ONE simulator run so queue contents carry over between decisions. A configuration change at
a decision flushes every queued packet (dropped, counted as a miss of its class in that window), as the testbed's
re-install does. State = the 19 policy features + the installed configuration as 5 setting indices + queued bytes per
class (8). Action = a configuration (528 for the UPF agent, the 8 PCF-reachable ones for the PCF agent), installed at once.
Reward = 1 - P / P_max over the 10-s window after the action (P = SLA penalties plus the 0.2 x late-or-lost tie-breaker,
P_max = 315, the penalty when every class violates its target). Choices of ours: gamma 0.9, no two-in-a-row rule, no extra
switch penalty, RL-PCF actions apply with zero delay (until the PCF latency measurement exists)."""
import math
import os
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
for p_ in ("scripts/rl", "scripts/rl/ps_agent", "scripts/rl/ps_theory"):
    sys.path.insert(0, os.path.join(ROOT, p_))
sys.path.insert(0, ROOT)
import ps_testbed as P                                             # noqa: E402
import overnight7.multi as M                                       # noqa: E402
import overnight7.train7 as T7                                     # noqa: E402
from pktsched.sim import Simulator, INF                            # noqa: E402
from pktsched.queues import make_queue, CAUSE_NONE                 # noqa: E402
from pktsched.dispatch import make_dispatcher                      # noqa: E402
from pktsched.inner import make_inner                              # noqa: E402
from pktsched.outer import make_outer                              # noqa: E402
from pktsched.bucket import BucketStage                            # noqa: E402

CAUSE_FLUSH = 6
DECIDE_S = 10.0
SEG_S = 240.0
NDEC = int(SEG_S / DECIDE_S)
P_MAX = float(sum(p for _, p in M.SLA.values()))                  # 315
LAYOUTS, INNERS, OUTERS, DROPS, TBS = T7.LAYOUTS, T7.INNERS, T7.OUTERS, T7.DROPS, T7.TBS
ALL = sorted(M.S.parse_cid(c) and c for c in __import__("overnight.sla", fromlist=["all_setups"]).all_setups())
PCF8 = T7.PCF8
BUDGET = {n: M.BY[n]["budget"] for n in M.NAMES}


def cfg_idx(cid):
    d = M.S.parse_cid(cid)
    o = d["outer"] + (f"-{d['wfq']}" if d["wfq"] else "")
    return [LAYOUTS.index(d["setup"]), INNERS.index(d["inner"]), OUTERS.index(o), DROPS.index(d["drop"]), TBS.index(d["tb"])]


def state_vec(mx, rates, cid, qbytes):
    """19 policy features + 5 config indices + 8 queued bytes per class (in units of 10^5 bytes)"""
    return list(T7.state_feats(mx, rates)) + [float(i) for i in cfg_idx(cid)] + [float(q) / 1e5 for q in qbytes]


def rows_of(mx, sched, t_lo=0.0, t_hi=SEG_S):
    rows = []
    for f, s in zip(mx["flows"], sched):
        ci = M.IDX[f["cls"]]
        for k, (tt, pay) in enumerate(s):
            if t_lo <= tt < t_hi:
                rows.append((tt, f["fid"], ci, P.wire(pay), k))
    rows.sort(key=lambda r: (r[0], r[1], r[4]))
    return rows


def seg_schedule(mx, rep, seg=0, t0=0.0, t1=SEG_S):
    """4 minutes of traffic for the mix with the live harness's models (overnight7/live7.seg_schedule)"""
    import overnight7.live7 as V
    return [V.seg_schedule(f, t0, t1, rep, seg) for f in mx["flows"]]


class Env:
    """one rollout; call reset(mx, sched) then step(cid) NDEC times"""

    def __init__(self, mx, sched, rep, noflush=False, rows=None):
        self.mx, self.rep = mx, rep
        self.noflush = noflush                                     # True: a configuration change keeps the queued packets (re-inserted into the new queues)
        self.rows = rows if rows is not None else rows_of(mx, sched)
        self.sched = sched
        self.sim = None
        self.cid = None
        self.t = 0.0
        self.k = 0
        self.flushed_pkts = 0
        self.switches = 0
        self.cfgs = {}

    def _cfg(self, cid):
        if cid not in self.cfgs:
            cfg, _ = M.settings(cid, self.mx, self.sched, self.rep)
            cfg.check_invariants = False
            self.cfgs[cid] = cfg
        return self.cfgs[cid]

    def reset(self, cid0):
        self.cid = cid0
        self.sim = Simulator(self._cfg(cid0), self.rows)
        self.t, self.k, self.flushed_pkts, self.switches = 0.0, 0, 0, 0
        self.i = 0                                                 # next arrival index
        self.n = self.sim.n
        return self.observe({})

    # ---- simulator driving: advance to time t_to with the current config
    def _advance(self, t_to):
        sim = self.sim
        tarr = sim.t
        while True:
            ta = tarr[self.i] if self.i < self.n else INF
            td = (sim.T_free if sim.T_free > sim.now else sim.now) if sim.total > 0 else INF
            t = min(ta, td)
            if t >= t_to:
                break
            if ta <= t:
                sim.now = t
                sim._arrive(self.i, t)
                self.i += 1
            else:
                sim.now = td
                sim._dequeue(td)
        sim.now = max(sim.now, t_to)

    def _swap(self, cid):
        """flush every queued packet (dropped, cause 6) and rebuild the stages for the new configuration"""
        sim = self.sim
        now = sim.now
        n_fl = 0
        kept = []
        for qs in sim.queues:
            for q in qs:
                while q.heap:
                    idx = q._pop()
                    if self.noflush:
                        kept.append(idx)
                        continue
                    sim.cause[idx] = CAUSE_FLUSH
                    sim.dropt[idx] = now
                    n_fl += 1
        sim.total = 0
        sim.class_n = [0] * sim.nc
        cfg = self._cfg(cid)
        sim.cfg = cfg
        sim.queues, sim.disp, sim.inner, sim.queue_map = [], [], [], []
        qid = 0
        for c in range(sim.nc):
            cc = cfg.classes[c]
            qs = []
            for k in range(cc.n_queues):
                qs.append(make_queue(cfg, c, k, qid, sim.size, sim.t, sim.dl))
                sim.queue_map.append((c, k))
                qid += 1
            sim.queues.append(qs)
            if cc.n_queues > 1:
                sim.disp.append(make_dispatcher(cfg, c, qs, sim.flow))
                sim.inner.append(make_inner(cfg, c, qs))
            else:
                sim.disp.append(None)
                sim.inner.append(None)
        gsum = {}
        for f, g in sim.gfbr_flow.items():
            gsum[sim.flows[f]] = gsum.get(sim.flows[f], 0.0) + g
        sim.outer = make_outer(cfg, gsum)
        sim.bucket = BucketStage(cfg.bucket_placement, cfg.buckets) if cfg.bucket_placement else None
        sim.pdb = [cfg.pdb_s[c] for c in range(sim.nc)]
        for idx in sorted(kept):                                   # re-insert kept packets into the new structure (rates only change)
            c = sim.cls[idx]
            d = sim.disp[c]
            k = d.choose(now, idx) if d is not None else 0
            Q = sim.queues[c][k]
            if Q.n >= Q.cap:
                sim.cause[idx] = 2; sim.dropt[idx] = now           # buffer of the new (smaller) queue is full
                continue
            Q.push(idx, idx)
            sim.total += 1
            sim.class_n[c] += 1
            if sim.class_n[c] == 1:
                sim.outer.on_backlog(c, False)
        self.flushed_pkts += n_fl
        self.switches += 1
        self.cid = cid
        return n_fl

    def observe(self, rates):
        sim = self.sim
        qb = [0.0] * len(M.NAMES)
        for c, qs in enumerate(sim.queues):
            qb[c] = float(sum(q.bytes for q in qs))
        return state_vec(self.mx, rates, self.cid, qb)

    def window_metrics(self, t_lo, t_hi):
        """per class late-or-lost % for packets that arrived in [t_lo, t_hi): lost = dropped or still queued past the
        window with more than the loss timeout, late = queueing delay above the class budget"""
        sim = self.sim
        g = {}
        tarr = np.asarray(sim.t)
        lo = int(np.searchsorted(tarr, t_lo)); hi = int(np.searchsorted(tarr, t_hi))
        if hi <= lo:
            return g, {}
        cls = np.asarray(sim.cls[lo:hi]); flow = np.asarray(sim.flow[lo:hi])
        deq = np.asarray(sim.deq[lo:hi], float); cause = np.asarray(sim.cause[lo:hi])
        arr = tarr[lo:hi]
        qd = (deq - arr) * 1e3
        delivered = ~np.isnan(deq)
        rates = {}
        size = np.asarray(sim.size[lo:hi], float)
        for f in np.unique(flow):
            rates[int(f)] = float(size[flow == f].sum() * 8 / (t_hi - t_lo))
        heavy = {f["fid"] for f in self.mx["flows"] if f["heavy"]}
        for c, name in enumerate(M.NAMES):
            for hv in ((False, True) if name == "gaming" else (False,)):
                m = (cls == c) & (np.isin(flow, list(heavy)) if hv else ~np.isin(flow, list(heavy)))
                n = int(m.sum())
                if not n:
                    continue
                bud = BUDGET["gaming" if hv else name]
                late = int((delivered[m] & (qd[m] > bud)).sum())
                lost = int((cause[m] > 0).sum()) + int((~delivered[m] & (cause[m] == 0)).sum())   # still queued at window end counts as lost
                g["gaming_heavy" if hv else name] = dict(sent=n, lol_pct=100.0 * (late + lost) / n, late_pct=100.0 * late / n, lost_pct=100.0 * lost / n)
        return g, rates

    def step(self, cid):
        """install cid (flush if it differs), run 10 s, return (reward, next_state, done, info)"""
        n_fl = self._swap(cid) if cid != self.cid else 0
        t0, t1 = self.t, self.t + DECIDE_S
        self._advance(t1)
        self.t, self.k = t1, self.k + 1
        g, rates = self.window_metrics(t0, t1)
        pen = -M.score_sla(g) if all(n in g for n in M.SCORED) else P_MAX
        r = 1.0 - pen / P_MAX
        done = self.k >= NDEC
        s2 = self.observe(rates)
        return r, s2, done, dict(penalty=pen, flushed=n_fl, groups=g, score7=(M.score7(g) if all(n in g for n in M.SCORED) else float("nan")))


def ramp_episode(dist, policy_fn, rep=1, cid0=None, rhos=M.RHOS, seg_s=SEG_S, noflush=False):
    """one continuous ramp (5 segments, one simulator run per segment but the installed config and the queue carry over
    between segments through a flush-free hand-over is NOT possible across different traffic schedules, so segments are
    chained by installing the last config at the next segment's start without a flush); returns per-window records"""
    out = []
    cid = cid0
    for i, rho in enumerate(rhos):
        mx = M.mix_named(dist, rho)
        sched = seg_schedule(mx, rep, seg=i, t0=0.0, t1=seg_s)
        env = Env(mx, sched, rep, noflush=noflush)
        s = env.reset(cid or policy_fn(None, None, mx))
        cid = env.cid
        for k in range(NDEC):
            a = policy_fn(s, cid, mx)
            r, s, done, info = env.step(a)
            cid = env.cid
            out.append(dict(dist=dist, rho=rho, seg=i, k=k, t=i * seg_s + k * DECIDE_S, cid=cid, reward=r, penalty=info["penalty"], flushed=info["flushed"], score7=info["score7"], groups=info["groups"],
                            switch=bool(info["flushed"] or (k == 0 and i > 0 and False))))
    return out
