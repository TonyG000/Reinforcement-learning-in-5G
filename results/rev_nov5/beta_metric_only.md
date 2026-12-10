# Beta justification from the metric alone (no training), 11 Nov 2026

Source: results/v7/train_sweep.jsonl, the full simulator sweep of all 528 configurations on the 120 training mixes (the sweep
the fixed and rule baselines were fitted on; 63,360 runs, no missing cells). Script: overnight7/rev_beta_metric7.py.
For each beta every configuration is re-scored per mix with P = sum_k V_k 1[m_k > theta_k] + beta sum_{k in K'} m_k
(m = late-or-lost %, thresholds/penalties of the paper, K' = gaming, cvideo, bvideo, tcp, igame), the configuration with the
lowest mean P over the 120 mixes is taken, and its per-class miss % (mean over mixes) and total miss over K' are reported.
Full table with runner-up and the minimum-total-miss configuration per beta: beta_metric_only.csv.

| beta | best configuration | mean P | thr part | lin part | ptt | voice | gaming | cvideo | bvideo | tcp | igame | total K' | min total K' of any config |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 0    | 1pc\|-\|SP\|FIFO\|late\|none        | 25.5 | 25.5 | 0.0  | 0 | 0 | 0.00 | 4.61 | 16.61 | 37.67 | 52.83 | 111.7 | 37.0 |
| 0.05 | 1pc\|-\|SP\|FIFO\|late\|none        | 31.0 | 25.5 | 5.6  | 0 | 0 | 0.00 | 4.61 | 16.61 | 37.67 | 52.83 | 111.7 | 37.0 |
| 0.1  | 1pc\|-\|SP\|FIFO\|late\|none        | 36.6 | 25.5 | 11.2 | 0 | 0 | 0.00 | 4.61 | 16.61 | 37.67 | 52.83 | 111.7 | 37.0 |
| 0.2  | 1pf\|OHOL\|WFQ-pdb\|FIFO\|late\|none | 40.8 | 33.4 | 7.4  | 0 | 0 | 2.62 | 9.95 | 19.36 | 3.78 | 1.28 | 37.0 | 37.0 |
| 0.3  | 1pf\|OHOL\|WFQ-pdb\|FIFO\|late\|none | 44.5 | 33.4 | 11.1 | 0 | 0 | 2.62 | 9.95 | 19.36 | 3.78 | 1.28 | 37.0 | 37.0 |
| 0.5  | 1pf\|OHOL\|WFQ-pdb\|FIFO\|late\|none | 51.9 | 33.4 | 18.5 | 0 | 0 | 2.62 | 9.95 | 19.36 | 3.78 | 1.28 | 37.0 | 37.0 |
| 1.0  | 1pf\|OHOL\|WFQ-pdb\|FIFO\|late\|none | 70.4 | 33.4 | 37.0 | 0 | 0 | 2.62 | 9.95 | 19.36 | 3.78 | 1.28 | 37.0 | 37.0 |

Only two configurations ever win. The switch is at beta = 0.106 (where 25.46 + 111.7 beta = 33.42 + 37.0 beta); a 0.01 grid
from 0 to 0.3 shows strict priority up to 0.10 and the WFQ-pdb configuration from 0.11 on, nothing in between. The WFQ-pdb
winner at beta >= 0.2 is the paper's fixed configuration (bss); it is also the configuration with the lowest total K' miss
of all 528 at every beta, so above the switch the metric's best and the loss-minimising configuration coincide.

Per-mix detail of the two winners (fraction of the 120 mixes over each class threshold; worst mix):
- strict priority (beta <= 0.1): gaming 0 %, cvideo 22.5 %, bvideo 42.5 %, tcp 50.8 %, igame 76.7 % of mixes over threshold;
  igame >= 90 % miss on 41 mixes, tcp >= 90 % on 25 mixes, worst mix 100 % for both.
- WFQ-pdb (beta >= 0.2): gaming 20.8 %, cvideo 42.5 %, bvideo 46.7 %, tcp 10.0 %, igame 4.2 % of mixes over threshold;
  no mix above 65 % tcp or 40 % igame miss.

## Answers
1. Giving up tcp / igame almost entirely while lower total loss was available: beta 0, 0.05 and 0.1. The best configuration
   there carries 37.7 % tcp and 52.8 % igame miss on average (100 % on the worst mixes, igame >= 90 % on a third of the mixes)
   with total K' miss 111.7, while a configuration with 37.0 total miss existed.
2. A higher-priority class missing more in exchange for less loss in a lower-priority class: beta 0.2, 0.3, 0.5, 1.0. Relative
   to the strict-priority winner, the best configuration takes gaming from 0.00 to 2.62 % and cvideo from 4.61 to 9.95 %
   (gaming over its 2 % threshold on 21 % of mixes instead of 0 %, cvideo over 3 % on 42 % instead of 22 %) to bring tcp from
   37.7 to 3.8 % and igame from 52.8 to 1.3 %.
3. 0.2 is NOT in a range where neither happens; no beta on this grid is. The metric has exactly one switch, at 0.106, between
   a configuration that sacrifices the two cheapest classes and one that spends gaming / cvideo threshold hits to recover them.
   0.2 lies on the second side, about twice the switch value, and the winner is stable from 0.11 to 1.0 (same configuration,
   same per-class misses). What 0.2 can honestly be justified as: the smallest grid value that is clear of the switch point
   and selects the loss-minimising configuration, not as a value where no priority trade occurs.
