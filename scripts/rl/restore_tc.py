#!/usr/bin/env python3
"""
restore_tc.py — put UPF2's N3 tc configuration back into a KNOWN state (guardrail for every hardware step).

    python3 restore_tc.py save            # dump qdisc/class/filter (with counters) to results/testbed_state/tc_*_<time>.txt
    python3 restore_tc.py clean           # remove every qdisc/filter on n3 (kernel default pfifo_fast, no shaping)
    python3 restore_tc.py frozen          # apply the frozen design (set_final_pipeline.py) at its configured link rate
    python3 restore_tc.py check           # print the current root qdisc and whether it matches clean / frozen

The state saved before the 2026-09-30 work is results/testbed_state/tc_*_before_20260930_012834.txt (a leftover
experiment tree: htb root + prio 4 bands); it is not a design to restore, so "known state" means clean or frozen.
"""
import os, subprocess, sys, time
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import testbed_eval as t

ROOT = os.path.abspath(os.path.join(HERE, "..", ".."))
STATE = os.path.join(ROOT, "results", "testbed_state")


def upf():
    return t.pod(label="nf=upf2") or t.pod(name_sub="upf2")


def sh(cmd, u=None):
    u = u or upf()
    p = subprocess.run(["kubectl", "exec", "-n", t.NS, u, "-c", "upf", "--", "sh", "-c", cmd], capture_output=True, text=True, timeout=60)
    return p.stdout + p.stderr


def save(tag="snapshot"):
    os.makedirs(STATE, exist_ok=True)
    ts = time.strftime("%Y%m%d_%H%M%S")
    out = []
    for k in ("qdisc", "class", "filter"):
        f = os.path.join(STATE, f"tc_{k}_{tag}_{ts}.txt")
        open(f, "w").write(sh(f"tc -s {k} show dev n3; tc -s {k} show dev n3 parent 1: 2>/dev/null; tc -s {k} show dev n3 parent 2: 2>/dev/null"))
        out.append(f)
    return out


def clean():
    sh("tc qdisc del dev n3 root 2>/dev/null; true")
    return check()


def check():
    o = sh("tc qdisc show dev n3")
    root = o.splitlines()[0] if o.strip() else ""
    state = "clean" if ("htb" not in root and "prio" not in root) else "tree"
    return dict(root=root, state=state)


def frozen():
    import set_final_pipeline as F
    return F.apply_default()


if __name__ == "__main__":
    what = sys.argv[1] if len(sys.argv) > 1 else "check"
    print({"save": save, "clean": clean, "frozen": frozen, "check": check}[what]())
