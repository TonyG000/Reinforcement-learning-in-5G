# B4 robustness: per-flow gaming rate scaled by 0.8 and 1.2 (guarantee 2.2 Mbit/s unchanged), 12 cells x 10 seeds, core20 lambda 20

Runs 126960, errors 0; 24 cells with data.

| cell | C Mbit/s | voice+gaming | base cell oracle (grid) | oracle here | same family | oracle gaming % | best single safe gap | rule R1 (0.91) gap | PCF-reach drop-late gap | PCF-reach drop-when-full gap | best SP gap | best WFQ gap |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| grid-r0.6-g55-rate0.8 | 20 | 0.293 | SP, late, bucket none, 1pc | SP, late, bucket flow, 1pc | no | 0.00 | 0.00 | 0.00 | 0.00 | 0.00 | 0.00 | 0.00 |
| grid-r0.6-g55-rate1.2 | 20 | 0.425 | SP, late, bucket none, 1pc | SP, late, bucket none, 1pc | yes | 0.00 | 0.00 | 0.00 | 0.00 | 0.00 | 0.00 | 0.00 |
| grid-r0.6-g75-rate0.8 | 20 | 0.381 | SP, late, bucket none, 1pc | SP, late, bucket flow, 1pc | no | 0.00 | 0.00 | 0.00 | 0.00 | 0.00 | 0.00 | 0.00 |
| grid-r0.6-g75-rate1.2 | 20 | 0.557 | SP, late, bucket none, 1pc | SP, late, bucket none, 1pc | yes | 0.00 | 0.00 | 0.00 | 0.00 | 0.00 | 0.00 | 0.00 |
| grid-r0.6-g85-rate0.8 | 20 | 0.469 | WFQ-gbr, late, bucket none, 1pc | SP, late, bucket flow, 1pc | no | 0.00 | 0.00 | 0.00 | 0.00 | 0.00 | 0.00 | 0.00 |
| grid-r0.6-g85-rate1.2 | 20 | 0.689 | WFQ-gbr, late, bucket none, 1pc | WFQ-gbr, late, bucket none, 1pc | yes | 0.00 | 0.00 | 0.00 | 0.00 | 0.00 | 0.00 | 0.00 |
| grid-r0.8-g55-rate0.8 | 20 | 0.386 | SP, late, bucket none, 1pc | SP, late, bucket flow, 1pc | no | 0.00 | 0.00 | 0.00 | 0.00 | 0.00 | 0.00 | 0.00 |
| grid-r0.8-g55-rate1.2 | 20 | 0.562 | SP, late, bucket none, 1pc | SP, late, bucket none, 1pc | yes | 0.00 | 0.00 | 0.00 | 0.00 | 0.00 | 0.00 | 0.00 |
| grid-r0.8-g75-rate0.8 | 20 | 0.474 | SP, late, bucket none, 1pc | SP, late, bucket flow, 1pc | no | 0.00 | 0.00 | 0.00 | 0.00 | 0.00 | 0.00 | 0.00 |
| grid-r0.8-g75-rate1.2 | 20 | 0.694 | SP, late, bucket none, 1pc | SP, late, bucket none, 1pc | yes | 0.00 | 0.09 | 0.00 | 0.00 | 0.00 | 0.00 | 0.09 |
| grid-r0.8-g85-rate0.8 | 20 | 0.562 | SP, late, bucket none, 1pc | SP, late, bucket flow, 1pc | no | 0.00 | 0.00 | 0.00 | 0.00 | 0.00 | 0.00 | 0.00 |
| grid-r0.8-g85-rate1.2 | 20 | 0.826 | SP, late, bucket none, 1pc | SP, late, bucket none, 1pc | yes | 0.16 | 2.21 | 0.00 | 0.00 | 5.91 | 0.00 | 2.21 |
| grid-r1.0-g55-rate0.8 | 20 | 0.486 | WFQ-pdb, late, bucket none, 1pc | SP, late, bucket flow, 1pc | no | 0.00 | 0.00 | 0.00 | 0.00 | 0.00 | 0.00 | 0.00 |
| grid-r1.0-g55-rate1.2 | 20 | 0.706 | WFQ-pdb, late, bucket none, 1pc | SP, late, bucket none, 1pc | no | 0.00 | 0.15 | 0.00 | 0.00 | 0.00 | 0.00 | 0.15 |
| grid-r1.0-g75-rate0.8 | 20 | 0.662 | SP, late, bucket none, 1pc | SP, late, bucket flow, 1pc | no | 0.00 | 0.00 | 0.00 | 0.00 | 0.00 | 0.00 | 0.00 |
| grid-r1.0-g75-rate1.2 | 20 | 0.970 | SP, late, bucket none, 1pc | SP, late, bucket flow, 1pf | no | 7.84 | 2.74 | 6.32 | 0.19 | 21.78 | 0.00 | 2.74 |
| grid-r1.0-g85-rate0.8 | 20 | 0.750 | WFQ-gbr, late, bucket none, 1pc | SP, late, bucket flow, 1pc | no | 0.00 | 0.03 | 0.00 | 0.00 | 0.00 | 0.00 | 0.02 |
| grid-r1.0-g85-rate1.2 | 20 | 1.102 | WFQ-gbr, late, bucket none, 1pc | WFQ-gbr, late, bucket none, 1pc | yes | 15.38 | 0.45 | 0.00 | 0.00 | 67.79 | 0.26 | 0.00 |
| grid-r1.2-g55-rate0.8 | 20 | 0.579 | SP, late, bucket none, 1pf | WFQ-pdb, late, bucket flow, 1pc | no | 0.00 | 0.00 | 0.00 | 0.00 | 0.00 | 0.00 | 0.00 |
| grid-r1.2-g55-rate1.2 | 20 | 0.843 | SP, late, bucket none, 1pf | SP, late, bucket none, 4pc.RR-pkt | no | 0.30 | 4.32 | 0.00 | 0.00 | 7.84 | 0.00 | 4.32 |
| grid-r1.2-g75-rate0.8 | 20 | 0.755 | WFQ-gbr, late, bucket none, 4pc.JSQB-flow | SP, late, bucket flow, 1pc | no | 0.00 | 0.47 | 0.00 | 0.00 | 0.00 | 0.00 | 0.02 |
| grid-r1.2-g75-rate1.2 | 20 | 1.107 | WFQ-gbr, late, bucket none, 4pc.JSQB-flow | WFQ-gbr, late, bucket none, 4pc.JSQB-flow | yes | 15.34 | 5.88 | 0.00 | 0.00 | 67.94 | 0.31 | 0.00 |
| grid-r1.2-g85-rate0.8 | 20 | 0.843 | WFQ-gbr, late, bucket class, 4pc.JSQB-flow | SP, late, bucket class, 1pc | no | 0.18 | 3.09 | 0.00 | 0.00 | 6.98 | 0.00 | 0.53 |
| grid-r1.2-g85-rate1.2 | 20 | 1.239 | WFQ-gbr, late, bucket class, 4pc.JSQB-flow | WFQ-gbr, late, bucket class, 4pc.JSQB-flow | yes | 21.66 | 5.27 | 0.14 | 0.14 | 72.10 | 14.81 | 0.00 |

Oracle family (outer rule, drop rule, bucket, queue layout) unchanged from the base cell in 9 of 24 cells; drop late in 24 of 24.
