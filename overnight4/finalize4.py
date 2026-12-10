#!/usr/bin/env python3
"""Compose overnight4/SUMMARY4.md: the verdict block (results/v4/verdicts.md), the paper outcome, validation flags, the
body (problems, deviations, questions) and the status; mark what is UNVALIDATED (V5 FLAG) or not run. Usage: python3 overnight4/finalize4.py"""
import json
import os
import subprocess
import time

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
V4 = os.path.join(ROOT, "results", "v4")


def main():
    verdicts = open(os.path.join(V4, "verdicts.md")).read().strip().splitlines() if os.path.exists(os.path.join(V4, "verdicts.md")) else ["verdicts not produced"]
    body = open(os.path.join(HERE, "SUMMARY4_body.md")).read()
    status = open(os.path.join(HERE, "STATUS4.md")).read().strip().splitlines()[-6:]
    chain = open(os.path.join(HERE, "logs", "t2_chain.log")).read().strip().splitlines() if os.path.exists(os.path.join(HERE, "logs", "t2_chain.log")) else []
    tb_done = any(l.startswith("tb DONE") for l in chain)
    full = any(l.startswith("FULL EVAL DONE") for l in chain)
    now = time.strftime("%H:%M")
    L = [f"# Overnight 4 (19/20 Oct 2026): summary and handoff (final, {now} Africa/Cairo; branch overnight-2026-10-20, tag frozen-v4)", "",
         "## Verdict block (pre-registered criteria, FROZEN/prereg.md; every number from results/v4/; test oracles are APPROXIMATE (halving); online gaps are ASSUMED)", ""]
    L += verdicts
    L += ["", f"Notes on validity: V5 is FLAG (selection bias up to 0.78 points in the overload grid cell, mean +0.15 over the hard cells; oracle-set structures agree across seed sets in the other cells), so every grid-based number (route 1 schedule source S1, the grid rows) is marked UNVALIDATED for the overload cell; T-B {'is included' if tb_done and full else 'is NOT included (sweep or evaluation not finished by the deadline; T-B was the first cut in the brief)'}; H-R3 not run (route 3b needs a simulator change). "
         "The frozen rule R* = R2 is weak on the grid and on the test sets (DECISIONS4 16, 20, 22), which inflates every 'vs the rule' pass and the size of slice W; the 'vs the selector' and 'vs PCF-reach drop-late' numbers are the ones to read.", ""]
    L += [body.strip(), ""]
    L += ["## Files", "overnight4/FILES4.md indexes every output; results/v4/summary.md holds every table; overnight4/README4.md regenerates them; overnight4/testbed_slots.md lists the testbed work for Tony.", "",
          "## Status (last lines of STATUS4.md)", ""] + [f"- {s.lstrip('- ')}" for s in status]
    open(os.path.join(HERE, "SUMMARY4.md"), "w").write("\n".join(L) + "\n")
    print("\n".join(L[:40]))


if __name__ == "__main__":
    main()
