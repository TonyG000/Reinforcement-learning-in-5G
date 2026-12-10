#!/usr/bin/env python3
"""2 Dec 2026 (Prof. Limam TODO l.378): buffers sized by the local UPF deadline (BUF_MODE=budget) vs the 3GPP PDB (reference, same seeds),
21 configurations x 5 conditions x 5 seeds each. Reads results/shift_exp/sweep_{pdbref,budget}/sweep.jsonl, writes results/shift_exp/buffer_sensitivity.md."""
import json, collections, statistics as st, os
R = "results/shift_exp"
def load(d):
    m = collections.defaultdict(list)
    seen = set()
    for l in open(f"{R}/{d}/sweep.jsonl"):
        r = json.loads(l); key = (r["dist"], r["rho"], r["cid"], r["rep"])
        if key in seen: continue                                     # two writers appended the same (deterministic) row; keep one
        seen.add(key); m[(r["dist"], r["rho"], r["cid"])].append(r["mean"])
    return {k: st.mean(v) for k, v in m.items()}
ref, bud = load("sweep_pdbref"), load("sweep_budget")
cells = sorted({(d, r) for d, r, _ in ref}); cids = sorted({c for _, _, c in ref})
md = ["# Buffer sensitivity: buffers sized by local deadline (budget) vs 3GPP PDB (reference)", "",
      f"{len(cids)} configurations, {len(cells)} conditions, 5 traffic seeds each, 600 s per run, windows 3-60. Buffer packets (pdb -> budget): "
      "ptt 648->128, voice 872->168, gaming 88->32, cvideo 264->48, bvideo 536->104, tcp 536->104, igame 176->32, be 528 (unchanged).", ""]
md += ["## Mean penalty per configuration (reference | budget), by condition", "", "| configuration | " + " | ".join(f"{d} {r}" for d, r in cells) + " |", "|---|" + "---|" * len(cells)]
for c in cids:
    row = []
    for k in cells:
        a, b = ref.get((k[0], k[1], c)), bud.get((k[0], k[1], c))
        row.append(f"{a:.1f} \\| {b:.1f}" if a is not None and b is not None else "-")
    md.append(f"| `{c}` | " + " | ".join(row) + " |")
md += ["", "## Key questions", ""]
for k in cells:
    sub = {c: (ref.get((k[0], k[1], c)), bud.get((k[0], k[1], c))) for c in cids}
    sub = {c: v for c, v in sub.items() if None not in v}
    if not sub: md.append(f"- **{k[0]} {k[1]}**: budget sweep incomplete"); continue
    br = min(sub, key=lambda c: sub[c][0]); bb = min(sub, key=lambda c: sub[c][1])
    tails = {c: v for c, v in sub.items() if c.split("|")[4] == "tail"}; lates = {c: v for c, v in sub.items() if c.split("|")[4] == "late"}
    bt = min(tails, key=lambda c: tails[c][1]); bl = min(lates, key=lambda c: lates[c][1])
    md.append(f"- **{k[0]} {k[1]}**: best (reference) `{br}` {sub[br][0]:.1f}; best (budget) `{bb}` {sub[bb][1]:.1f}. "
              f"With budget buffers the best tail-drop config `{bt}` scores {tails[bt][1]:.1f} vs best drop-late `{bl}` {lates[bl][1]:.1f} "
              f"(reference: {tails[bt][0]:.1f} vs {lates[bl][0]:.1f}).")
open(f"{R}/buffer_sensitivity.md", "w").write("\n".join(md) + "\n"); print("\n".join(md[-len(cells):]))
