# Objectives and the need for a state-dependent policy (simulator tables)

Training mixes: 120; ramp points: 15; setups: 528.

## Objective `sum`

- Best single safe setup on the training mixes: `1pf|OHOL|WFQ-pdb|FIFO|late|none`; its mean gap to the oracle on the training mixes 2.86 (max 37.19); mixes where it is more than 2 points behind: 25 %.
- Threshold rule (best fixed setup per regime: light `4pc.RR-pkt|LQF|WFQ-pdb|FIFO|late|none`; near capacity `4pc.JSQB-flow|OHOL|WFQ-pdb|FIFO|late|flow`; overload `1pf|OHOL|WFQ-pdb|FIFO|late|none`): mean gap 2.74.

| ramp point | regime | oracle | oracle value | gap best single safe | gap rule | gap strict priority |
|---|---|---|---|---|---|---|
| balanced-r0.6 | near capacity | `1pc|-|WFQ-prio|FIFO|tail|none` | 0.00 | 0.00 | 0.00 | 0.34 |
| balanced-r0.8 | near capacity | `4pc.JSQP-pkt|RR|WFQ-pdb|FIFO|late|flow` | -1.62 | 0.39 | 0.00 | 18.24 |
| balanced-r1.0 | overload | `4pc.RR-flow|RR|WFQ-pdb|FIFO|late|flow` | -26.10 | 11.87 | 11.87 | 88.37 |
| balanced-r1.2 | overload | `1pf|RR|WFQ-pdb|FIFO|late|flow` | -81.69 | 11.95 | 11.95 | 154.81 |
| balanced-r1.4 | overload | `1pf|RR|WFQ-pdb|FIFO|late|none` | -128.79 | 10.75 | 10.75 | 161.77 |
| gaming-heavy-r0.6 | light | `1pc|-|SP|FIFO|tail|none` | 0.00 | 0.00 | 0.00 | 0.00 |
| gaming-heavy-r0.8 | near capacity | `1pc|-|WFQ-pdb|FIFO|tail|none` | -0.01 | 0.00 | 0.00 | 2.62 |
| gaming-heavy-r1.0 | near capacity | `1pc|-|WFQ-pdb|FIFO|late|none` | -10.57 | 0.00 | 2.67 | 85.92 |
| gaming-heavy-r1.2 | overload | `1pc|-|WFQ-pdb|FIFO|late|none` | -51.43 | 0.00 | 0.00 | 231.03 |
| gaming-heavy-r1.4 | overload | `1pc|-|WFQ-pdb|FIFO|late|none` | -91.52 | 0.00 | 0.00 | 276.50 |
| video-heavy-r0.6 | light | `1pc|-|WFQ-pdb|FIFO|tail|none` | 0.00 | 0.00 | 0.00 | 0.57 |
| video-heavy-r0.8 | near capacity | `1pc|-|WFQ-pdb|FIFO|late|none` | -0.38 | 0.00 | 0.00 | 12.57 |
| video-heavy-r1.0 | near capacity | `1pc|-|WFQ-pdb|FIFO|late|none` | -19.67 | 0.00 | 1.84 | 115.50 |
| video-heavy-r1.2 | overload | `1pc|-|WFQ-pdb|FIFO|late|none` | -63.91 | 0.00 | 0.00 | 229.61 |
| video-heavy-r1.4 | overload | `1pc|-|WFQ-pdb|FIFO|late|none` | -95.48 | 0.00 | 0.00 | 205.69 |

## Objective `prio`

- Best single safe setup on the training mixes: `1pf|OHOL|WFQ-pdb|FIFO|late|none`; its mean gap to the oracle on the training mixes 6.01 (max 93.37); mixes where it is more than 2 points behind: 24 %.
- Threshold rule (best fixed setup per regime: light `4pc.RR-pkt|LQF|WFQ-pdb|FIFO|late|none`; near capacity `4pc.JSQB-flow|OHOL|WFQ-pdb|FIFO|late|flow`; overload `1pf|RR|WFQ-pdb|FIFO|late|none`): mean gap 5.75.

| ramp point | regime | oracle | oracle value | gap best single safe | gap rule | gap strict priority |
|---|---|---|---|---|---|---|
| balanced-r0.6 | near capacity | `1pc|-|WFQ-prio|FIFO|tail|none` | 0.00 | 0.00 | 0.00 | 0.44 |
| balanced-r0.8 | near capacity | `1pc|-|WFQ-pdb|FIFO|late|none` | -3.82 | 0.00 | 0.26 | 21.72 |
| balanced-r1.0 | overload | `4pc.RR-flow|RR|WFQ-pdb|FIFO|late|flow` | -54.20 | 21.74 | 13.65 | 96.78 |
| balanced-r1.2 | overload | `1pc|-|SP|FIFO|late|class` | -165.80 | 25.76 | 10.24 | 178.52 |
| balanced-r1.4 | overload | `1pf|RR|WFQ-pdb|FIFO|late|none` | -256.58 | 33.39 | 0.00 | 188.03 |
| gaming-heavy-r0.6 | light | `1pc|-|SP|FIFO|tail|none` | 0.00 | 0.00 | 0.00 | 0.00 |
| gaming-heavy-r0.8 | near capacity | `1pc|-|WFQ-pdb|FIFO|tail|none` | -0.01 | 0.00 | 0.00 | 3.36 |
| gaming-heavy-r1.0 | near capacity | `1pc|-|WFQ-pdb|FIFO|late|none` | -27.26 | 0.00 | 5.99 | 103.14 |
| gaming-heavy-r1.2 | overload | `1pc|-|WFQ-pdb|FIFO|late|none` | -128.06 | 0.00 | 2.35 | 310.65 |
| gaming-heavy-r1.4 | overload | `1pc|-|WFQ-pdb|FIFO|late|none` | -221.93 | 0.00 | 3.53 | 392.21 |
| video-heavy-r0.6 | light | `1pc|-|WFQ-pdb|FIFO|tail|none` | 0.00 | 0.00 | 0.00 | 0.73 |
| video-heavy-r0.8 | near capacity | `1pc|-|WFQ-pdb|FIFO|late|none` | -0.75 | 0.00 | 0.00 | 15.98 |
| video-heavy-r1.0 | near capacity | `1pc|-|WFQ-pdb|FIFO|late|none` | -37.25 | 0.00 | 7.19 | 146.21 |
| video-heavy-r1.2 | overload | `1pc|-|WFQ-pdb|FIFO|late|none` | -123.63 | 0.00 | 0.99 | 323.35 |
| video-heavy-r1.4 | overload | `1pc|-|WFQ-pdb|FIFO|late|none` | -187.67 | 0.00 | 1.40 | 273.54 |

## Objective `sla`

- Best single safe setup on the training mixes: `1pf|OHOL|WFQ-pdb|FIFO|late|none`; its mean gap to the oracle on the training mixes 8.85 (max 73.87); mixes where it is more than 2 points behind: 32 %.
- Threshold rule (best fixed setup per regime: light `4pc.RR-pkt|LQF|WFQ-pdb|FIFO|late|none`; near capacity `1pc|-|WFQ-pdb|FIFO|late|none`; overload `1pf|RR|WFQ-pdb|FIFO|late|none`): mean gap 8.66.

| ramp point | regime | oracle | oracle value | gap best single safe | gap rule | gap strict priority |
|---|---|---|---|---|---|---|
| balanced-r0.6 | near capacity | `1pc|-|WFQ-prio|FIFO|tail|none` | 0.00 | 0.00 | 0.00 | 0.07 |
| balanced-r0.8 | near capacity | `4pc.JSQP-pkt|RR|WFQ-pdb|FIFO|late|flow` | -0.32 | 0.08 | 0.08 | 13.65 |
| balanced-r1.0 | overload | `1pc|-|SP|FIFO|late|none` | -21.86 | 60.74 | 35.23 | 16.04 |
| balanced-r1.2 | overload | `1pf|OHOL|SP|FIFO|late|none` | -56.86 | 61.87 | 60.94 | 25.44 |
| balanced-r1.4 | overload | `1pf|RR|SP|FIFO|late|none` | -94.94 | 37.97 | 35.81 | 13.17 |
| gaming-heavy-r0.6 | light | `1pc|-|SP|FIFO|tail|none` | 0.00 | 0.00 | 0.00 | 0.00 |
| gaming-heavy-r0.8 | near capacity | `1pc|-|WFQ-pdb|FIFO|tail|none` | -0.00 | 0.00 | 0.00 | 0.52 |
| gaming-heavy-r1.0 | near capacity | `1pf|RR|SP|FIFO|late|none` | -21.90 | 30.22 | 30.22 | 19.90 |
| gaming-heavy-r1.2 | overload | `1pf|RR|SP|FIFO|late|none` | -86.84 | 8.45 | 23.67 | 34.65 |
| gaming-heavy-r1.4 | overload | `1pc|-|WFQ-pdb|FIFO|late|none` | -118.30 | 0.00 | 0.28 | 20.30 |
| video-heavy-r0.6 | light | `1pc|-|WFQ-pdb|FIFO|tail|none` | 0.00 | 0.00 | 0.00 | 0.11 |
| video-heavy-r0.8 | near capacity | `1pc|-|WFQ-pdb|FIFO|late|none` | -0.08 | 0.00 | 0.00 | 12.51 |
| video-heavy-r1.0 | near capacity | `1pf|RR|SP|FIFO|late|none` | -30.49 | 8.45 | 8.45 | 11.55 |
| video-heavy-r1.2 | overload | `1pc|-|WFQ-pdb|FIFO|late|none` | -62.78 | 0.00 | 0.07 | 30.92 |
| video-heavy-r1.4 | overload | `1pc|-|WFQ-pdb|FIFO|late|none` | -69.10 | 0.00 | 0.16 | 26.14 |

