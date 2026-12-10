# Evaluation parameters, read from the code (11 Nov 2026)

Link C = 20 Mbit/s (overnight7/multi.py:39). Wire size = payload + 86 B (scripts/rl/ps_testbed.py:49).

## 1. GFBR / MFBR per flow
Class table overnight7/multi.py:43-50; rates overnight7/multi.py:89-105 (mix()).
- PTT (65) and voice (1): offered 114.4 kbit/s wire (50 pps x 200 B payload, ps_testbed.py:56, multi.py:58), GFBR 128 kbit/s (multi.py:59). Same in every distribution.
- gaming (3), cvideo (2), bvideo (4): GFBR = share_k x (C - voice/ptt load at rho=1) / n_k (multi.py:102). Depends on the distribution's share and flow count; equal for every flow of a class within a distribution; independent of rho (offered rate scales with rho, GFBR does not). Balanced: gaming 1457 kbit/s x4 (flow 0 offered 2x, multi.py:103-104), cvideo 2429 x2, bvideo 1943 x2. Gaming-heavy: 2429 x4 / 1943 x2 / 1457 x2. Video-heavy: 971 x4 / 3400 x2 / 2914 x2. Voice-video (multi.py:68-69): 1431 x2 / 2227 x3 / 1590 x3. Training mixes: random shares and counts (results/v7/train_mixes.json).
- tcp (6), igame (7), be (9): GFBR 0 (multi.py:100, 102). No MFBR anywhere: no MFBR field in the simulator config used by the study (multi.py:308-313) nor in the eBPF flow entry (scripts/rl/bpfsched/pktsched_shared.h:55-58); the testbed registers each flow with class and GFBR only (overnight7/live7.py:163-166). The only MFBR constants in the repo belong to the earlier single-slice study (scripts/rl/sweeps.py:31) and to an unused helper (scripts/rl/pktsched/bucket.py:81-98).

## 2. Bucket depth sigma
Computed per distribution and per class, not a constant: overnight7/multi.py:231-258 (depths()). Reference traffic = the distribution's compliant flows at rho 1 with each GBR flow sent at 0.8 x GFBR (multi.py:238-240), one trace (rep 1). Flow bucket: zero-loss fluid backlog served at the flow's GFBR, max over the class's flows, x1.2, never below the largest frame (multi.py:250-255). Class bucket: same on the aggregate at the class GFBR sum, x1.2 (multi.py:256). Rate CIR = GFBR of the flow (multi.py:299-300) or GFBR sum of the class (multi.py:303-305). Single-rate two-colour bucket, starts full, non-conformant packet dropped (scripts/rl/pktsched/bucket.py:13-30, 66-68; scripts/rl/bpfsched/pktsched.bpf.c:151-157, 321-324). Testbed uses the same (CIR, CBS) pairs (live7.py:137, 157-160, 174).
Values (bytes, and as ms of the CIR), four testbed distributions:
| dist | ptt flow/class | voice flow/class | gaming flow / class | cvideo flow / class | bvideo flow / class |
|---|---|---|---|---|---|
| balanced | 343 / 343 (21 / 21 ms) | 343 / 669 (21 / 10) | 1,032,586 / 85,951 (5669 / 118) | 32,505 / 43,908 (107 / 72) | 47,540 / 51,031 (196 / 105) |
| gaming-heavy | 343 / 343 (21 / 21) | 343 / 669 (21 / 10) | 2,056,782 / 16,284 (6775 / 13) | 25,907 / 34,986 (107 / 72) | 35,655 / 38,169 (196 / 105) |
| video-heavy | 343 / 343 (21 / 21) | 343 / 669 (21 / 10) | 448,824 / 163,854 (3696 / 337) | 45,617 / 61,575 (107 / 72) | 71,547 / 76,504 (196 / 105) |
| voice-video | 343 / 684 (21 / 21) | 343 / 882 (21 / 9) | 1,011,146 / 152,549 (5651 / 426) | 29,741 / 35,335 (107 / 42) | 41,799 / 46,915 (210 / 79) |
Note: the gaming flow depth is seconds of GFBR because the 60-fps lognormal frame model at 0.8 x GFBR has long bursts above the rate; it is the zero-loss depth the procedure produced, not a chosen value.

## 3. WFQ outer weights (scripts/rl/pktsched/outer.py:86-111; testbed live7.py:141 uses the same functions)
- WFQ-gbr: GBR class weight = class GFBR sum / C (floor 0.01 for a GBR class with no flows); the non-GBR classes (6, 7, 9) share the remainder max(1 - sum, 0.05) equally (outer.py:92-97).
- WFQ-prio: weight = 1 / 3GPP priority level for every class, incl. non-GBR (level 60, 70, 90; multi.py:43-50, outer.py:98-99). Nothing special for non-GBR.
- WFQ-pdb: weight = 1 / UPF delay budget for every class (budgets 15, 20, 20, 30, 60, 60, 20, 300 ms = 20 % of the 3GPP PDB except be; multi.py:43-50, outer.py:100-101). Nothing special.
- All three are normalised to per-mille integers, min 1 (outer.py:105-111, config.py:85).

## 4. Buckets only on GBR classes
Yes. Flow buckets only for flows with gfbr > 0 (multi.py:298-300); class buckets only for i in GBR = (ptt, voice, gaming, cvideo, bvideo) (multi.py:301-305, GBR at multi.py:54). A flow or class with no bucket entry is conformant by definition in both implementations (bucket.py:66-68; pktsched.bpf.c:151-157).
