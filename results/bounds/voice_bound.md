# Corrected voice bound at the 20 ms budget (T1b)

Eq. 4 (strict priority): D_v <= (b_v + L) / C with L = 1514 B. Eq. 6 (WFQ): D_x <= b_x(R_x) / R_x + L_x / R_x + 2 L / C with L_x the class's own largest packet (measured on the generated traffic) and L = 1514 B; valid while lambda_x <= R_x = w_x C. Bursts b from the arrival envelopes of the mix's seeds (max over seeds). Legacy = run 1's check with L = 1514 B in both terms.

Largest voice packet on the wire: [286] B; gaming [1386] B; best effort [1386] B.

| cell | voice+gaming load | SP voice (ms) | WFQ-gbr voice: legacy / corrected (ms) | WFQ-pdb voice | WFQ-prio voice | SP gaming (ms) | WFQ-gbr gaming | gaming feasible | setups forbidden by the voice check: legacy / corrected (of 528) | allowed (voice and gaming) legacy / corrected |
|---|---|---|---|---|---|---|---|---|---|---|
| grid-r0.6-g55 | 0.359 | 0.7 | 33.0 / 17.6 | 2.3 | 1.8 | 8.2 | inf | yes | 132 / 0 | 264 / 264 |
| grid-r0.6-g75 | 0.469 | 0.7 | 33.0 / 17.6 | 2.3 | 1.8 | 8.2 | inf | yes | 132 / 0 | 132 / 132 |
| grid-r0.6-g85 | 0.579 | 0.7 | 33.0 / 17.6 | 2.3 | 1.8 | 10.9 | inf | yes | 132 / 0 | 132 / 132 |
| grid-r0.8-g55 | 0.474 | 0.8 | 28.8 / 16.0 | 2.5 | 1.9 | 8.3 | inf | yes | 132 / 0 | 132 / 132 |
| grid-r0.8-g75 | 0.584 | 0.8 | 28.8 / 16.0 | 2.5 | 1.9 | 11.0 | inf | yes | 132 / 0 | 132 / 132 |
| grid-r0.8-g85 | 0.694 | 0.8 | 28.8 / 16.0 | 2.5 | 1.9 | 13.2 | inf | yes | 132 / 0 | 132 / 132 |
| grid-r1.0-g55 | 0.596 | 0.8 | 21.7 / 12.1 | 2.5 | 1.9 | 11.1 | inf | yes | 132 / 0 | 132 / 132 |
| grid-r1.0-g75 | 0.816 | 0.8 | 21.7 / 12.1 | 2.5 | 1.9 | 112.3 | inf | no | 132 / 0 | 396 / 528 |
| grid-r1.0-g85 | 0.926 | 0.8 | 21.7 / 12.1 | 2.5 | 1.9 | 799.7 | inf | no | 132 / 0 | 396 / 528 |
| grid-r1.2-g55 | 0.711 | 0.8 | 20.0 / 11.5 | 2.5 | 1.9 | 13.5 | inf | yes | 0 / 0 | 132 / 132 |
| grid-r1.2-g75 | 0.931 | 0.8 | 20.0 / 11.5 | 2.5 | 1.9 | 873.9 | inf | no | 0 / 0 | 528 / 528 |
| grid-r1.2-g85 | 1.041 | 0.8 | 22.4 / 13.0 | 2.5 | 1.9 | inf | inf | no | 132 / 0 | 396 / 528 |

Training mixes: corrected voice check forbids [0, 132] setups per mix (legacy: 132 or 0 depending on the mix); allowed sets [132, 264, 396, 528].

Reading: the L/R_v term for voice shrinks from 1514 B to the voice packet size, which cuts 13 to 17 ms off the guaranteed-rate WFQ bound; guaranteed-rate WFQ is admitted for voice wherever the corrected bound is at or below 20 ms (see the column). The gaming bounds are unchanged in spirit (gaming packets are near 1514 B).
