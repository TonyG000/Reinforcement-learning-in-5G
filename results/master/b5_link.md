# B5 link scale: C = 10 and 40 Mbit/s, hard cells with calls and flows scaled with the link, 5 seeds (outside the main claim)

Runs 31740, errors 0; 12 cells with data.

| cell | C Mbit/s | voice+gaming | base cell oracle (grid) | oracle here | same family | oracle gaming % | best single safe gap | rule R1 (0.91) gap | PCF-reach drop-late gap | PCF-reach drop-when-full gap | best SP gap | best WFQ gap |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| grid-r0.8-g85-C10 | 10 | 0.694 | SP, late, bucket none, 1pc | SP, late, bucket none, 4pc.JSQP-pkt | no | 0.07 | 0.29 | 0.05 | 0.05 | 0.31 | 0.00 | 0.29 |
| grid-r0.8-g85-C40 | 40 | 0.694 | SP, late, bucket none, 1pc | SP, late, bucket none, 1pc | yes | 0.00 | 0.00 | 0.00 | 0.00 | 0.00 | 0.00 | 0.00 |
| grid-r1.0-g75-C10 | 10 | 0.926 | SP, late, bucket none, 1pc | WFQ-gbr, late, bucket none, 1pc | no | 5.56 | 4.13 | 0.00 | 0.00 | 35.92 | 0.10 | 0.00 |
| grid-r1.0-g75-C40 | 40 | 0.816 | SP, late, bucket none, 1pc | SP, late, bucket none, 1pc | yes | 0.05 | 2.67 | 0.00 | 0.00 | 2.36 | 0.00 | 2.67 |
| grid-r1.0-g85-C10 | 10 | 0.926 | WFQ-gbr, late, bucket none, 1pc | WFQ-gbr, late, bucket none, 1pf | no | 5.49 | 0.36 | 0.00 | 0.00 | 39.39 | 0.16 | 0.00 |
| grid-r1.0-g85-C40 | 40 | 0.926 | WFQ-gbr, late, bucket none, 1pc | WFQ-gbr, late, bucket none, 1pc | yes | 4.45 | 0.27 | 0.00 | 0.00 | 35.37 | 0.48 | 0.00 |
| grid-r1.2-g55-C10 | 10 | 0.706 | SP, late, bucket none, 1pf | SP, late, bucket none, 1pc | no | 0.04 | 0.83 | 0.00 | 0.00 | 0.50 | 0.00 | 0.83 |
| grid-r1.2-g55-C40 | 40 | 0.711 | SP, late, bucket none, 1pf | SP, late, bucket none, 1pf | yes | 0.00 | 0.02 | 0.00 | 0.00 | 0.00 | 0.00 | 0.02 |
| grid-r1.2-g75-C10 | 10 | 0.926 | WFQ-gbr, late, bucket none, 4pc.JSQB-flow | WFQ-gbr, late, bucket none, 4pc.JSQB-flow | yes | 5.56 | 4.13 | 0.00 | 0.00 | 33.53 | 0.09 | 0.00 |
| grid-r1.2-g75-C40 | 40 | 0.931 | WFQ-gbr, late, bucket none, 4pc.JSQB-flow | SP, late, bucket flow, 4pc.JSQB-flow | no | 2.43 | 6.38 | 1.86 | 0.00 | 28.42 | 0.00 | 1.86 |
| grid-r1.2-g85-C10 | 10 | 0.926 | WFQ-gbr, late, bucket class, 4pc.JSQB-flow | WFQ-gbr, late, bucket none, 1pf | no | 5.56 | 4.10 | 0.00 | 0.00 | 37.30 | 0.09 | 0.00 |
| grid-r1.2-g85-C40 | 40 | 1.041 | WFQ-gbr, late, bucket class, 4pc.JSQB-flow | WFQ-gbr, late, bucket class, 1pf | no | 9.29 | 5.45 | 0.01 | 0.01 | 71.23 | 13.74 | 0.00 |

Oracle family (outer rule, drop rule, bucket, queue layout) unchanged from the base cell in 5 of 12 cells; drop late in 12 of 12.
