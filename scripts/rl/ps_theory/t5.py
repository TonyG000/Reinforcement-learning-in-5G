#!/usr/bin/env python3
"""T5 — a safety shield for the pipeline agent, derived from the T1 bounds.

It guarantees the two conditions of the v3 gate, for traffic whose voice flows conform to their envelope (voice is constant
bit rate) and whose classes are policed as stated:
  (1) voice delay ≤ its budget (100 ms) with no voice loss to policing;
  (2) best-effort receives ≥ 5 % of the link in the long run whenever it is backlogged.
A configuration is SAFE when all of these hold (C link rate, n_v calls, n_g gaming flows from the traffic descriptor):
  - outer rule is strict priority or WFQ (latency-rate servers, T1). Earliest deadline first across classes has no
    latency-rate guarantee for voice: unsafe.
  - voice's T1 bound ≤ 100 ms: under strict priority voice is served first (bound = (σ_v + L) / C); under WFQ with share
    w_v the bound is σ_v / R_v + L / R_v + 2 L / C and needs ρ_v ≤ R_v = w_v C.
  - no whole-link token bucket: a shared bucket can drop voice for other classes' bursts, and T1 covers only traffic that
    passes the bucket.
  - best-effort ≥ 5 %: WFQ guarantees best-effort its weight (all three v3 mappings give ≥ 5 %); under strict priority the
    higher classes must be policed (token bucket per flow or per class, rate ρ_H = Σ guaranteed rates, depth σ_H) and, so
    that best-effort keeps 5 % in every window of the gate's length τ = 0.5 s, σ_H ≤ τ (0.95 C − ρ_H). (First version
    omitted the depth term; the validation on the exhaustive runs caught it: deep per-flow buckets starved best-effort.)
SHIELD: an unsafe action is replaced by the nearest safe one — EDF → WFQ with guaranteed-rate weights; whole-link bucket →
per-class bucket; strict priority without a per-flow/per-class bucket → per-class bucket — other stages unchanged; if that
is still unsafe, WFQ with guaranteed-rate, then delay-budget, then priority-level weights (first safe one). Every returned
configuration is checked. (First version had an unchecked last-resort fallback; sampling on the phase-2 mixes caught it.)"""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
import ps_study3 as S                                              # noqa: E402

L_BITS = 1514 * 8
PDB_V = 0.100
TAU = 0.5                                                          # the gate's window (best-effort share is judged per 0.5 s)


def counts(scn):
    X = S.SCN[scn]
    return float(X["C"]), X["nv"], len(X["gaming"])


def check(cid, scn):
    """-> (safe, reasons list)"""
    d = S.parse_cid(cid)
    C, nv, ng = counts(scn)
    why = []
    if d["outer"] == "EDF":
        why.append("EDF across classes: no latency-rate bound for voice")
    if d["tb"] == "link":
        why.append("whole-link bucket can drop voice")
    sig_v = nv * S.P.wire(S.P.VOICE_PAY) * 8
    rho_v = nv * S.GFBR["voice"]
    if d["outer"] == "EDFV":
        # voice is served first whenever it has a packet: the strict-priority bound applies to voice
        bv = (sig_v + L_BITS) / C
        # the best-effort argument below needs EDF to compare each class's EARLIEST-deadline packet; with several queues
        # per class that holds only for the oldest-head-of-line inner rule (round robin / largest queue put forward some
        # other queue's head). Found by the validation on 13 Oct: EDFV + 4 queues per class + round robin starved
        # best-effort (4.9 % of the link) at gaming 1.1 and with one flow at 4x.
        if d["setup"] != "1pc" and d["inner"] != "OHOL":
            why.append("EDFV needs one queue per class or the oldest-head-of-line inner rule (EDF must compare the class's oldest packet)")
        # best-effort: (a) with drop-late, every gaming packet still queued at a dequeue instant has deadline >= now, so a
        # best-effort packet older than its 300 ms budget beats every gaming packet: best-effort waits at most its budget
        # plus voice's interference, so it receives its offered rate (>= 10 % of the link in every mix); (b) otherwise, the
        # same policing/burst condition as strict priority (it holds for ANY work-conserving order)
        if d["drop"] != "late":
            rho_h = nv * S.GFBR["voice"] + ng * S.GFBR["gaming"]
            D = S.bucket_depths()
            if d["tb"] == "flow":
                sig_h = 8 * (nv * D["flow_voice"] + ng * D["flow_gaming"])
            elif d["tb"] == "class":
                sig_h = 8 * ((D["class_voice"] if nv else 0) + (D["class_gaming"] if ng else 0))
            else:
                sig_h = float("inf")
            if rho_h >= 0.95 * C or sig_h > TAU * (0.95 * C - rho_h):
                why.append("EDFV with drop-when-full and no adequate policing: best-effort not guaranteed")
    elif d["outer"] == "SP":
        bv = (sig_v + L_BITS) / C
        if d["tb"] not in ("flow", "class"):
            why.append("strict priority without per-flow/per-class policing: best-effort not guaranteed")
        else:
            rho_h = nv * S.GFBR["voice"] + ng * S.GFBR["gaming"]
            D = S.bucket_depths()
            if d["tb"] == "flow":
                sig_h = 8 * (nv * D["flow_voice"] + ng * D["flow_gaming"])
            else:
                sig_h = 8 * ((D["class_voice"] if nv else 0) + (D["class_gaming"] if ng else 0))
            # over any window tau the higher classes take at most sig_h + rho_h * tau; best-effort keeps >= 5 % of C
            # in every window of the gate's length iff sig_h <= tau (0.95 C - rho_h)
            if rho_h >= 0.95 * C or sig_h > TAU * (0.95 * C - rho_h):
                why.append(f"higher-class burst {sig_h / 8e3:.0f} kB can starve best-effort for a {TAU} s window")
    elif d["outer"] == "WFQ":
        w = S.wfq_share(d["wfq"], scn, "voice")
        R = w * C
        bv = float("inf") if rho_v > R else sig_v / R + L_BITS / R + 2 * L_BITS / C
        if S.wfq_share(d["wfq"], scn, "be") < 0.05 - 1e-9:
            why.append("best-effort weight below 5 %")
    else:
        bv = float("inf")
    if nv and bv > PDB_V:
        why.append(f"voice bound {1e3 * bv:.1f} ms > 100 ms")
    return (not why), why


def shield(cid, scn):
    """nearest safe configuration (identity if already safe)"""
    ok, _ = check(cid, scn)
    if ok:
        return cid
    d = S.parse_cid(cid)
    if d["outer"] == "EDF":                                        # nearest safe: keep EDF's ordering, put voice first
        d["outer"], d["wfq"] = "EDFV", None
        if d["drop"] != "late":
            d["drop"] = "late"
    if d["outer"] == "EDFV" and d["drop"] != "late":                # EDFV's best-effort guarantee comes from drop-late
        d["drop"] = "late"
    if d["outer"] == "EDFV" and d["setup"] != "1pc" and d["inner"] != "OHOL":
        d["inner"] = "OHOL"
    if d["tb"] == "link":
        d["tb"] = "class"
    if d["outer"] == "SP" and d["tb"] not in ("flow", "class"):
        d["tb"] = "class"
    c2 = S.cid(d["setup"], d["inner"], d["outer"], d["wfq"], d["order"], d["drop"], d["tb"])
    if check(c2, scn)[0]:
        return c2
    # still unsafe (typically: guaranteed rates add up to more than the link, so strict priority cannot protect best-effort
    # and guaranteed-rate weights cannot protect voice). Try the other WFQ weight mappings, other stages unchanged.
    for w in ("gbr", "pdb", "prio"):
        c3 = S.cid(d["setup"], d["inner"], "WFQ", w, d["order"], d["drop"], d["tb"])
        if check(c3, scn)[0]:
            return c3
    return None                                                    # no safe configuration with these stages: caller decides


def shield_or_flag(cid, scn):
    """-> (executed configuration, status) where status is 'safe', 'shielded' or 'infeasible' (no safe variant found;
    the proposed configuration runs unchanged and the epoch is counted as unprotected)"""
    if check(cid, scn)[0]:
        return cid, "safe"
    c = shield(cid, scn)
    return (c, "shielded") if c else (cid, "infeasible")


if __name__ == "__main__":
    import json
    sys.path.insert(0, os.path.join(os.path.dirname(HERE), "ps_agent"))
    import evalc as E
    import space as X
    out = {}
    for m in X.MODELS:
        D = E.load_truth(m)
        ranked = E.rank_all(D)
        safe = [(c, s) for c, s in ranked if check(c, m)[0]]
        unsafe = [(c, s) for c, s in ranked if not check(c, m)[0]]
        safe_fail_runs = sum(sum(1 for r in D[c].values() if r["fail"]) for c, _ in safe)
        safe_runs = sum(len(D[c]) for c, _ in safe)
        unsafe_fail_cfg = sum(1 for c, s in unsafe if s["fail"])
        best, sb = ranked[0]
        bsafe, sbs = safe[0]
        m_, hw, n = E.paired(D, best, bsafe, "score")
        out[m] = dict(n_safe=len(safe), n_unsafe=len(unsafe), safe_runs=safe_runs, safe_runs_failing_gate=safe_fail_runs,
                      unsafe_cfgs_failing=unsafe_fail_cfg, optimum=best, optimum_score=sb["score"], optimum_safe=check(best, m)[0],
                      best_safe=bsafe, best_safe_score=sbs["score"], price_of_safety_pp=m_, price_hw=hw,
                      best_safe_equivalent_to_optimum=E.equivalent(D, best, bsafe))
        print(f"{m:22s} safe {len(safe):4d}/{len(ranked)}  safe runs failing gate {safe_fail_runs}/{safe_runs}  "
              f"unsafe configs failing {unsafe_fail_cfg}/{len(unsafe)}  price of safety {m_:+.2f} ± {hw:.2f} pp "
              f"(best safe = optimum? {out[m]['best_safe_equivalent_to_optimum']})", flush=True)
    os.makedirs(os.path.join(S.P.ROOT, "results", "pktsched", "theory"), exist_ok=True)
    json.dump(out, open(os.path.join(S.P.ROOT, "results", "pktsched", "theory", "t5_validation.json"), "w"), indent=1, default=float)
