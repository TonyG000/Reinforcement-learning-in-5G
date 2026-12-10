# Step 2: best fixed configuration per condition (mean penalty per window, windows 3-60, mean over seeds)

| condition | seeds | B* | penalty | runner-up | penalty |
|---|---|---|---|---|---|
| balanced 0.8 | 5 | `4pc.JSQB-flow|RR|WFQ-pdb|FIFO|late|none` | 9.50 | `4pc.JSQP-flow|RR|WFQ-pdb|FIFO|late|none` | 9.50 |
| balanced 1.2 | 5 | `1pf|OHOL|SP|FIFO|late|none` | 61.77 | `4pc.JSQB-pkt|RR|SP|FIFO|late|none` | 61.83 |
| gaming-heavy 0.8 | 6 | `4pc.JSQB-flow|OHOL|WFQ-pdb|FIFO|late|none` | 0.04 | `4pc.JSQP-flow|OHOL|WFQ-pdb|FIFO|late|none` | 0.04 |
| gaming-heavy 1.2 | 5 | `4pc.RR-pkt|RR|SP|FIFO|late|none` | 84.51 | `1pf|OHOL|SP|FIFO|late|none` | 84.51 |
| video-heavy 0.8 | 5 | `1pc|-|WFQ-pdb|FIFO|late|none` | 0.12 | `1pf|OHOL|WFQ-pdb|FIFO|late|none` | 0.12 |
| video-heavy 1.2 | 5 | `4pc.JSQB-pkt|RR|WFQ-pdb|FIFO|late|none` | 63.48 | `4pc.JSQP-pkt|RR|WFQ-pdb|FIFO|late|none` | 63.49 |
| voice-video 0.8 | 5 | `1pc|-|WFQ-pdb|FIFO|late|none` | 0.04 | `1pf|OHOL|WFQ-pdb|FIFO|late|none` | 0.04 |
| voice-video 1.2 | 5 | `4pc.RR-pkt|RR|SP|FIFO|late|none` | 41.35 | `1pc|-|SP|FIFO|late|none` | 41.36 |

## per scenario

| scenario | B*(pre) | pen@pre | pen@post | B*(post) | pen@post | pen@pre | same queues/inner/drop? |
|---|---|---|---|---|---|---|---|
| C0 | `1pc|-|WFQ-pdb|FIFO|late|none` | 0.04 | 64.88 | `4pc.RR-pkt|RR|SP|FIFO|late|none` | 41.35 | 5.87 | no |
| C1 | `1pc|-|WFQ-pdb|FIFO|late|none` | 0.04 | 15.82 | `4pc.JSQB-flow|RR|WFQ-pdb|FIFO|late|none` | 9.50 | 0.09 | no |
| C2 | `1pc|-|WFQ-pdb|FIFO|late|none` | 0.04 | 0.04 | `4pc.JSQB-flow|OHOL|WFQ-pdb|FIFO|late|none` | 0.04 | 0.04 | no |
| C3 | `1pc|-|WFQ-pdb|FIFO|late|none` | 0.04 | 0.12 | `1pc|-|WFQ-pdb|FIFO|late|none` | 0.12 | 0.04 | YES (flag) |
