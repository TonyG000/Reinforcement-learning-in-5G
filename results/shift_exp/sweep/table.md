# Step 2: best fixed configuration per condition (mean penalty per window, windows 3-60, mean over seeds)

| condition | seeds | B* | penalty | runner-up | penalty |
|---|---|---|---|---|---|
| balanced 0.8 | 5 | `4pc.JSQB-flow|RR|WFQ-pdb|FIFO|late|none` | 9.50 | `4pc.JSQP-flow|RR|WFQ-pdb|FIFO|late|none` | 9.50 |
| balanced 1.2 | 5 | `1pf|OHOL|SP|FIFO|late|none` | 61.77 | `4pc.JSQB-pkt|RR|SP|FIFO|late|none` | 61.83 |
| gaming-heavy 1.2 | 5 | `4pc.RR-pkt|RR|SP|FIFO|late|none` | 84.51 | `1pf|OHOL|SP|FIFO|late|none` | 84.51 |
| video-heavy 1.2 | 5 | `4pc.JSQB-pkt|RR|WFQ-pdb|FIFO|late|none` | 63.48 | `4pc.JSQP-pkt|RR|WFQ-pdb|FIFO|late|none` | 63.49 |
| voice-video 0.8 | 5 | `1pc|-|WFQ-pdb|FIFO|late|none` | 0.04 | `1pf|OHOL|WFQ-pdb|FIFO|late|none` | 0.04 |

## per scenario

| scenario | B*(pre) | pen@pre | pen@post | B*(post) | pen@post | pen@pre | same queues/inner/drop? |
|---|---|---|---|---|---|---|---|
| S1 | `4pc.JSQB-flow|RR|WFQ-pdb|FIFO|late|none` | 9.50 | 89.71 | `1pf|OHOL|SP|FIFO|late|none` | 61.77 | 12.27 | no |
| S2 | `4pc.RR-pkt|RR|SP|FIFO|late|none` | 84.51 | 72.03 | `4pc.JSQB-pkt|RR|WFQ-pdb|FIFO|late|none` | 63.48 | 99.94 | no |
| S3 | `1pc|-|WFQ-pdb|FIFO|late|none` | 0.04 | 97.22 | `4pc.RR-pkt|RR|SP|FIFO|late|none` | 84.51 | 5.87 | no |
| S4 | `4pc.JSQB-pkt|RR|WFQ-pdb|FIFO|late|none` | 63.48 | 0.04 | `1pc|-|WFQ-pdb|FIFO|late|none` | 0.04 | 63.50 | no |
