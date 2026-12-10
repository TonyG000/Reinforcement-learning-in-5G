#!/usr/bin/env python3
"""
pl_repro_check.py — reproduction evidence (review round 2, issue 4) -> results/csv/reproduction_check.csv

  (a) determinism: results/csv/fixed_designs.csv vs an independent rerun of the same sweep (fixed_designs_rerun.csv):
      max absolute difference per metric over all 6 800+ runs (expected 0)
  (b) round-1 -> final: the fixed-design numbers that the round-1 reviewer recomputed from the round-1 CSVs
      (REVIEW_round1.md, "Verification performed", items 6-16), recomputed from the final fixed_designs.csv
"""
import os, sys

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from pl_config import ROOT                  # noqa: E402

C = os.path.join(ROOT, "results", "csv")
KEY = ["traffic_model", "seed", "pipeline"]


def main():
    a = pd.read_csv(os.path.join(C, "fixed_designs.csv")).set_index(KEY).sort_index()
    b = pd.read_csv(os.path.join(C, "fixed_designs_rerun.csv")).set_index(KEY).sort_index()
    rows = []
    num = [c for c in a.columns if a[c].dtype.kind == "f" and c in b.columns]
    for c in num:
        d = (a[c] - b.loc[a.index, c]).abs()
        rows.append(dict(check="determinism: fixed_designs vs independent rerun", item=c, round1_value="", final_value="",
                         max_abs_diff=float(np.nanmax(d.values)) if d.notna().any() else 0.0, n=len(d)))
    # round-1 reviewer's recomputed values (fixed designs) vs final CSV
    def pdiff(A, B, k):
        x = a.xs(A, level="pipeline")[k]; y = a.xs(B, level="pipeline")[k].loc[x.index]
        return float((y - x).mean())

    def mean(P, k):
        return float(a.xs(P, level="pipeline")[k].mean())
    Q = "ADM-0|Q1|O-SP"
    checks = [
        ("S3 Q2/full - Q1 worst-flow SLA", 1.68, pdiff(Q, "ADM-0|Q2/full|O-SP", "sla_worst_flow")),
        ("S3 Q2/full - Q1 gaming p95", 8.40, pdiff(Q, "ADM-0|Q2/full|O-SP", "gaming_delay_p95")),
        ("S3 Q2/full - Q1/scaled worst-flow SLA", 0.55, pdiff("ADM-0|Q1/scaled|O-SP", "ADM-0|Q2/full|O-SP", "sla_worst_flow")),
        ("S3 Q2/full - Q1/scaled best-effort", -1.00, pdiff("ADM-0|Q1/scaled|O-SP", "ADM-0|Q2/full|O-SP", "be_delivered")),
        ("S3 K3/split - Q1 worst-flow SLA", -2.00, pdiff(Q, "ADM-0|K3/split|O-SP", "sla_worst_flow")),
        ("S4 O-SPF - O-SP worst-flow SLA", -5.81, pdiff(Q, "ADM-0|Q1|O-SPF", "sla_worst_flow")),
        ("S4 O-SPF - O-SP best-effort", 5.26, pdiff(Q, "ADM-0|Q1|O-SPF", "be_delivered")),
        ("S4 O-SPF - O-SP starvation", -16.25, pdiff(Q, "ADM-0|Q1|O-SPF", "starvation_rate")),
        ("S4 O-WRR - O-SP worst-flow SLA", -70.24, pdiff(Q, "ADM-0|Q1|O-WRR", "sla_worst_flow")),
        ("S4 O-WFQ-D - O-WFQ worst-flow SLA", 41.36, pdiff("ADM-0|Q1|O-WFQ", "ADM-0|Q1|O-WFQ-D", "sla_worst_flow")),
        ("O-SP-G voice SLA", 83.34, mean("ADM-0|Q1|O-SP-G", "sla_mean_voice")),
        ("O-WRR gaming queue loss", 12.56, mean("ADM-0|Q1|O-WRR", "loss_gaming_queue")),
        ("O-SP gaming queue loss", 2.27, mean(Q, "loss_gaming_queue")),
        ("ADM-2P@1 - ADM-0 under O-SP best-effort", -16.14, pdiff(Q, "ADM-2P@1|Q1|O-SP", "be_delivered")),
        ("ADM-2P@1 - ADM-0 under O-SP starvation", 6.48, pdiff(Q, "ADM-2P@1|Q1|O-SP", "starvation_rate")),
        ("ADM-2P@1 - ADM-0 under O-WRR worst-flow SLA", 38.58, pdiff("ADM-0|Q1|O-WRR", "ADM-2P@1|Q1|O-WRR", "sla_worst_flow")),
        ("ADM-2P@1 - ADM-0 under O-WRR best-effort", -27.03, pdiff("ADM-0|Q1|O-WRR", "ADM-2P@1|Q1|O-WRR", "be_delivered")),
        ("fixed Q1/O-SP worst-flow SLA", 85.89, mean(Q, "sla_worst_flow")),
        ("fixed Q1/O-SP best-effort", 48.33, mean(Q, "be_delivered")),
    ]
    for item, r1, fin in checks:
        rows.append(dict(check="round-1 value (REVIEW_round1.md verification, 2 decimals) vs final fixed_designs.csv", item=item,
                         round1_value=r1, final_value=round(fin, 4), max_abs_diff=round(abs(fin - r1), 4), n=""))
    out = pd.DataFrame(rows)
    out["config_hash"] = a.config_hash.iloc[0]
    out.to_csv(os.path.join(C, "reproduction_check.csv"), index=False)
    print(out[out.check.str.startswith("determinism")].max_abs_diff.max(), "max determinism diff")
    print(out[out.check.str.startswith("round-1")][["item", "round1_value", "final_value", "max_abs_diff"]].to_string())


if __name__ == "__main__":
    main()
