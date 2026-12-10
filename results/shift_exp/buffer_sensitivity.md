# Buffer sensitivity: buffers sized by local deadline (budget) vs 3GPP PDB (reference)

21 configurations, 5 conditions, 5 traffic seeds each, 600 s per run, windows 3-60. Buffer packets (pdb -> budget): ptt 648->128, voice 872->168, gaming 88->32, cvideo 264->48, bvideo 536->104, tcp 536->104, igame 176->32, be 528 (unchanged).

## Mean penalty per configuration (reference | budget), by condition

| configuration | balanced 0.8 | balanced 1.2 | gaming-heavy 1.2 | video-heavy 1.2 | voice-video 0.8 |
|---|---|---|---|---|---|
| `1pc|-|SP|FIFO|late|flow` | 20.4 \| 20.4 | 128.9 \| 128.9 | 130.1 \| 130.2 | 137.0 \| 137.2 | 15.8 \| 15.8 |
| `1pc|-|SP|FIFO|late|none` | 12.3 \| 12.3 | 61.8 \| 62.1 | 84.5 \| 84.7 | 72.0 \| 72.3 | 5.9 \| 5.9 |
| `1pc|-|SP|FIFO|tail|flow` | 22.5 \| 22.5 | 139.3 \| 138.2 | 139.2 \| 137.8 | 148.7 \| 147.7 | 17.6 \| 17.6 |
| `1pc|-|SP|FIFO|tail|none` | 16.4 \| 16.0 | 83.1 \| 80.2 | 110.1 \| 105.5 | 92.3 \| 89.7 | 7.7 \| 7.7 |
| `1pc|-|WFQ-gbr|FIFO|late|flow` | 20.7 \| 20.7 | 141.3 \| 141.3 | 134.4 \| 134.4 | 138.6 \| 138.6 | 14.0 \| 14.0 |
| `1pc|-|WFQ-gbr|FIFO|late|none` | 35.6 \| 35.6 | 143.6 \| 143.6 | 133.9 \| 133.9 | 138.7 \| 138.7 | 4.5 \| 4.5 |
| `1pc|-|WFQ-gbr|FIFO|tail|flow` | 35.9 \| 35.1 | 176.5 \| 172.9 | 165.4 \| 160.1 | 168.0 \| 165.0 | 22.0 \| 21.6 |
| `1pc|-|WFQ-gbr|FIFO|tail|none` | 75.4 \| 71.6 | 213.0 \| 212.2 | 207.2 \| 203.3 | 208.3 \| 205.0 | 14.3 \| 13.7 |
| `1pc|-|WFQ-pdb|FIFO|late|flow` | 14.8 \| 14.8 | 117.8 \| 117.8 | 113.7 \| 113.7 | 114.7 \| 114.7 | 10.2 \| 10.2 |
| `1pc|-|WFQ-pdb|FIFO|late|none` | 15.8 \| 15.8 | 117.1 \| 117.1 | 97.2 \| 96.8 | 63.5 \| 63.5 | 0.0 \| 0.0 |
| `1pc|-|WFQ-pdb|FIFO|tail|flow` | 19.1 \| 19.0 | 155.8 \| 151.0 | 131.7 \| 129.2 | 128.4 \| 128.0 | 10.2 \| 10.2 |
| `1pc|-|WFQ-pdb|FIFO|tail|none` | 48.1 \| 45.4 | 179.6 \| 176.7 | 140.4 \| 138.9 | 91.0 \| 89.7 | 0.1 \| 0.1 |
| `1pc|-|WFQ-prio|FIFO|late|flow` | 18.5 \| 18.5 | 133.4 \| 133.4 | 117.7 \| 117.7 | 117.4 \| 117.4 | 11.6 \| 11.6 |
| `1pc|-|WFQ-prio|FIFO|late|none` | 39.0 \| 39.0 | 134.4 \| 134.4 | 104.2 \| 104.4 | 74.8 \| 74.8 | 2.3 \| 2.3 |
| `1pc|-|WFQ-prio|FIFO|tail|flow` | 40.4 \| 39.3 | 183.8 \| 181.1 | 134.5 \| 133.1 | 144.2 \| 144.0 | 26.5 \| 26.1 |
| `1pc|-|WFQ-prio|FIFO|tail|none` | 93.5 \| 90.2 | 188.3 \| 187.1 | 172.1 \| 165.8 | 111.0 \| 110.3 | 19.5 \| 18.9 |
| `1pf|OHOL|SP|FIFO|late|none` | 12.3 \| 12.3 | 61.8 \| 62.1 | 84.5 \| 84.7 | 72.0 \| 72.3 | 5.9 \| 5.9 |
| `1pf|OHOL|WFQ-pdb|FIFO|late|none` | 15.8 \| 15.8 | 117.1 \| 117.1 | 97.2 \| 96.8 | 63.5 \| 63.5 | 0.0 \| 0.0 |
| `4pc.JSQB-flow|RR|WFQ-pdb|FIFO|late|none` | 9.5 \| 9.5 | 89.7 \| 91.7 | 107.3 \| 107.5 | 63.9 \| 63.9 | 0.1 \| 0.1 |
| `4pc.JSQB-pkt|RR|WFQ-pdb|FIFO|late|none` | 15.7 \| 15.7 | 118.3 \| 118.3 | 99.9 \| 99.8 | 63.5 \| 63.5 | 0.0 \| 0.0 |
| `4pc.RR-pkt|RR|SP|FIFO|late|none` | 12.3 \| 12.3 | 61.8 \| 62.1 | 84.5 \| 84.7 | 72.0 \| 72.3 | 5.9 \| 5.9 |

## Key questions

- **balanced 0.8**: best (reference) `4pc.JSQB-flow|RR|WFQ-pdb|FIFO|late|none` 9.5; best (budget) `4pc.JSQB-flow|RR|WFQ-pdb|FIFO|late|none` 9.5. With budget buffers the best tail-drop config `1pc|-|SP|FIFO|tail|none` scores 16.0 vs best drop-late `4pc.JSQB-flow|RR|WFQ-pdb|FIFO|late|none` 9.5 (reference: 16.4 vs 9.5).
- **balanced 1.2**: best (reference) `1pf|OHOL|SP|FIFO|late|none` 61.8; best (budget) `1pf|OHOL|SP|FIFO|late|none` 62.1. With budget buffers the best tail-drop config `1pc|-|SP|FIFO|tail|none` scores 80.2 vs best drop-late `1pf|OHOL|SP|FIFO|late|none` 62.1 (reference: 83.1 vs 61.8).
- **gaming-heavy 1.2**: best (reference) `4pc.RR-pkt|RR|SP|FIFO|late|none` 84.5; best (budget) `1pc|-|SP|FIFO|late|none` 84.7. With budget buffers the best tail-drop config `1pc|-|SP|FIFO|tail|none` scores 105.5 vs best drop-late `1pc|-|SP|FIFO|late|none` 84.7 (reference: 110.1 vs 84.5).
- **video-heavy 1.2**: best (reference) `4pc.JSQB-pkt|RR|WFQ-pdb|FIFO|late|none` 63.5; best (budget) `4pc.JSQB-pkt|RR|WFQ-pdb|FIFO|late|none` 63.5. With budget buffers the best tail-drop config `1pc|-|SP|FIFO|tail|none` scores 89.7 vs best drop-late `4pc.JSQB-pkt|RR|WFQ-pdb|FIFO|late|none` 63.5 (reference: 92.3 vs 63.5).
- **voice-video 0.8**: best (reference) `1pc|-|WFQ-pdb|FIFO|late|none` 0.0; best (budget) `1pc|-|WFQ-pdb|FIFO|late|none` 0.0. With budget buffers the best tail-drop config `1pc|-|WFQ-pdb|FIFO|tail|none` scores 0.1 vs best drop-late `1pc|-|WFQ-pdb|FIFO|late|none` 0.0 (reference: 0.1 vs 0.0).
