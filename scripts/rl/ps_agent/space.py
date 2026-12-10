"""action space = the factorised v3 configuration id; traffic models; the traffic descriptor the agent observes"""
import itertools
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
import ps_study3 as S                                              # noqa: E402

SETUPS = list(S.SETUPS)                                            # 8: 1pc, 1pf, 4pc.{RR,JSQP,JSQB}-{pkt,flow}
INNERS = list(S.INNERS)                                            # 3: RR, LQF, OHOL
OUTERS = list(S.OUTERS)                                            # 5: SP, WFQ-gbr, WFQ-prio, WFQ-pdb, EDF
ORDERS = list(S.ORDERS)                                            # 3: FIFO, EDFSEND, EDFVC
DROPS = list(S.DROPS)                                              # 4: tail, late, RED, CODEL
TBS = ["none", "flow", "class", "link"]                            # 4
NVEC = (len(SETUPS), len(INNERS), len(OUTERS), len(ORDERS), len(DROPS), len(TBS))
STAGES = ("queues+dispatch", "inner rule", "outer rule", "order in queue", "drop policy", "token bucket")

OUT = os.path.join(S.P.ROOT, "results", "pktsched", "agent1")
MODELS = ["g0.70", "g0.90", "g1.10", "m2x", "m4x", "mix-gaming-heavy-1.1", "mix-be-heavy-1.1", "mix-voice-heavy-1.1"]
TRUTH_REPS = list(range(1, 11))                                    # the v3 test seeds: agent and sweep compared on these
TRAIN_REPS = list(range(11, 41))                                   # fresh seeds for training (never evaluated on)


def to_cid(a):
    setup = SETUPS[int(a[0])]
    inner = "-" if setup == "1pc" else INNERS[int(a[1])]
    outer, w = OUTERS[int(a[2])]
    return S.cid(setup, inner, outer, w, ORDERS[int(a[3])], DROPS[int(a[4])], TBS[int(a[5])])


def from_cid(c):
    d = S.parse_cid(c)
    outer = (d["outer"], d["wfq"])
    return (SETUPS.index(d["setup"]), 0 if d["inner"] == "-" else INNERS.index(d["inner"]), OUTERS.index(outer),
            ORDERS.index(d["order"]), DROPS.index(d["drop"]), TBS.index(d["tb"]))


def all_cids():
    """every distinct configuration (1 queue per class has no inner rule): 5 280"""
    seen, out = set(), []
    for a in itertools.product(*[range(n) for n in NVEC]):
        c = to_cid(a)
        if c not in seen:
            seen.add(c)
            out.append(c)
    return out


def descriptor(scn):
    """what the agent observes: the traffic model as 8 numbers in [0, 1]"""
    X = S.SCN[scn]
    C = X["C"]
    g = X["gaming"]
    return [X["nv"] * S.VOICE_WIRE / C, sum(g) / C, X["be"] / C, X["nv"] / 30.0, len(g) / 8.0, X["nb"] / 6.0,
            (max(g) / C if g else 0.0), 1.0 if X["heavy"] is not None else 0.0]


if __name__ == "__main__":
    A = all_cids()
    print(len(A), "configurations;", NVEC)
    for m in MODELS:
        print(m, [round(x, 3) for x in descriptor(m)])


# ------------------------------------------------------------------------------------------- reduced space (13 Oct 2026)
# The user removed: order-inside-queue EDF (same class = same budget = arrival order), virtual clock, RED, CoDel, and the
# whole-link token bucket. Kept: all queue setups and dispatch rules, all inner rules, all outer rules (incl. EDF ACROSS
# classes: voice and gaming budgets differ). 8 x 3 x 5 x 1 x 2 x 3, minus the inner rule of 1 queue per class = 660.
ORDERS_V2 = ["FIFO"]
DROPS_V2 = ["tail", "late"]
TBS_V2 = ["none", "flow", "class"]
NVEC_V2 = (len(SETUPS), len(INNERS), len(OUTERS), len(DROPS_V2), len(TBS_V2))


def to_cid_v2(a):
    setup = SETUPS[int(a[0])]
    inner = "-" if setup == "1pc" else INNERS[int(a[1])]
    outer, w = OUTERS[int(a[2])]
    return S.cid(setup, inner, outer, w, "FIFO", DROPS_V2[int(a[3])], TBS_V2[int(a[4])])


def all_cids_v2():
    seen, out = set(), []
    for a in itertools.product(*[range(n) for n in NVEC_V2]):
        c = to_cid_v2(a)
        if c not in seen:
            seen.add(c)
            out.append(c)
    return out


# ------------------------------------------------------------------------------------------- space v3 (13 Oct 2026, evening)
# v2 + the hybrid outer rule EDFV (voice first, EDF between gaming and best-effort): 6 outer rules -> 792 configurations.
OUTERS_V3 = OUTERS + [("EDFV", None)]
NVEC_V3 = (len(SETUPS), len(INNERS), len(OUTERS_V3), len(DROPS_V2), len(TBS_V2))


def to_cid_v3(a):
    setup = SETUPS[int(a[0])]
    inner = "-" if setup == "1pc" else INNERS[int(a[1])]
    outer, w = OUTERS_V3[int(a[2])]
    return S.cid(setup, inner, outer, w, "FIFO", DROPS_V2[int(a[3])], TBS_V2[int(a[4])])


def all_cids_v3():
    seen, out = set(), []
    for a in itertools.product(*[range(n) for n in NVEC_V3]):
        c = to_cid_v3(a)
        if c not in seen:
            seen.add(c)
            out.append(c)
    return out


# ------------------------------------------------------------------------------------------- space v4 (14 Oct 2026, user)
# The user removed every EDF-based outer rule (plain EDF across classes and the voice-first hybrid EDFV). Outer rules left:
# strict priority and WFQ with weights from guaranteed rates, priority levels or delay budgets. 22 x 4 x 2 x 3 = 528.
OUTERS_V4 = [o for o in OUTERS if o[0] != "EDF"]
NVEC_V4 = (len(SETUPS), len(INNERS), len(OUTERS_V4), len(DROPS_V2), len(TBS_V2))


def to_cid_v4(a):
    setup = SETUPS[int(a[0])]
    inner = "-" if setup == "1pc" else INNERS[int(a[1])]
    outer, w = OUTERS_V4[int(a[2])]
    return S.cid(setup, inner, outer, w, "FIFO", DROPS_V2[int(a[3])], TBS_V2[int(a[4])])


def all_cids_v4():
    seen, out = set(), []
    for a in itertools.product(*[range(n) for n in NVEC_V4]):
        c = to_cid_v4(a)
        if c not in seen:
            seen.add(c)
            out.append(c)
    return out
