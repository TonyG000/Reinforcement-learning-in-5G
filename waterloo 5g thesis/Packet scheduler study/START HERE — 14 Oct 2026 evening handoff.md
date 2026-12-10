# START HERE: 14 Oct 2026 evening handoff (written 19:55, last updated 15 Oct 01:55)

Related: [[Status 14 Oct 2026 — adaptive agent and continuous live run]] · [[Plan 14 Oct 2026 evening — session-change rules (fixes 2 and 3)]] · [[Plan 14 Oct 2026 — agent observation fix (phase 2d)]] · [[Packet scheduler — lessons and testbed traps]] · [[Packet scheduler — glossary]] · [[Meeting 9 Oct 2026 — scheduler review and the plan after it]]

Repo `/home/g6/Aly/open5gs-k8s-pcf`, branch `pipeline-freeze-2026-09`, last commit dbff5b8 (15 Oct 01:55, repetition 3 added). Everything below is committed; nothing is running except the UPF memory logger. Start a new chat in the repo folder and read this note first, then the status note.

## 1. The project in three lines
- Thesis (AUC × UWaterloo; Tony Gerges and Ali Elaswad; supervisor Dr Noura Limam): a packet scheduler in the Open5GS UPF (eBPF), 528 configurations (queue set-up, inner rule, outer rule and weights, order, drop rule, token bucket), chosen per traffic mix by a reinforcement-learning agent in the PCF.
- The result that matters (user's choice): on one hour of shifting traffic (12 five-minute mixes) the agent changes configuration with the traffic and beats the best single safe configuration, with voice protected and best-effort never starved (the gate).
- Baselines (user's choice): (1) no scheduler, one shared queue (stock Open5GS); (2) strict priority per class.

## 2. The numbers to quote (testbed, one hour each, identical traffic within a repetition)
Gaming misses % (flows within their guarantee, lost or later than 50 ms); gate failures = periods of 12 in which voice misses exceed 1 % or best-effort gets under 5 % of the link while waiting.

| policy | rep 1 gaming | rep 1 gate | rep 2 gaming | rep 2 gate | rep 3 gaming (new traffic, 15 Oct) | rep 3 gate | switches |
|---|---|---|---|---|---|---|---|
| agent, first version (phase 2c) + shield | 8.36 | 0 | 9.29 | 0 | – | – | 44 / 59 |
| **agent retrained on live-style observations (phase 2d) + shield** | **7.92** | 0 | **8.67** | 0 | – | – | 22 / 27 |
| phase 2d + fix 2 (session-change rule) | lost (UPF OOM-kill) | – | 9.11 | 0 | – | – | – / 29 |
| **phase 2d + fixes 2 and 3 (pick at the session change): the final agent** | **7.53** | 0 | **8.34** | 0 | **8.11** | 0 | 20 / 25 / 27 |
| best single safe configuration (1 queue per flow, oldest head of line, WFQ delay-budget weights, drop late, no bucket) | 9.46 | 0 | 10.60 | 0 | 9.96 | 0 | – |
| strict priority per class | 3.81 | 5 | 3.91 | 5 | 4.08 | 5 | – |
| no scheduler, one shared queue (voice 24.8 / 23.3 / 23.6 %) | 39.6 | 11 | 35.5 | 11 | 38.6 | 11 | – |

Voice misses under every policy except the shared queue: below 0.01 %. Best-effort delivered: agent 5.65 Mbit/s, strict priority 4.9. Per traffic type (final agent / best single / strict priority, gaming misses %, rep 1): light 0.00 / 0.00 / 0.00; near capacity 10.55 / 13.49 / 3.85 (strict priority fails the gate in 3 of 4); overload 21.78 / 23.18 / 14.80 (gate failed); one flow above its guarantee 0.34 / 3.67 / 1.13. Rep 2: light 0.01 / 0.01 / 0.00; near capacity 11.61 / 14.95 / 4.11; overload 22.11 / 23.54 / 14.52; one flow above its guarantee 2.21 / 6.00 / 0.91. Rep 3: light 0.01 / 0.01 / 0.00; near capacity 12.28 / 15.48 / 5.36; overload 19.80 / 20.40 / 12.25; one flow above its guarantee 0.31 / 2.44 / 0.17; period 11 = 0.00 %.

**Run-to-run noise (important for any claim):** the same phase-2d agent on the same rep-2 traffic gave 8.67 and 9.11 % in two hours; periods with the same configuration sequence differ by 1–2 pp. The final agent's lead over the best single configuration (1.9 / 2.3 / 1.9 pp in reps 1 / 2 / 3) is about four times that spread and held on rep 3, traffic the frozen agent had never seen. Per-period claims under 2 pp need more repetitions.

Simulator results (12 mixes, exhaustive tables): agent 0.20 pp above the best configuration per mix; best single 0.75; the 7 Oct one-setting-for-all 13.6 (fails at light load with 2–4 gaming flows: guaranteed-rate weights give 2 × 2.2 = 4.4 Mbit/s of share for 5 offered). Details: [[RL agent — recommended configuration per traffic type 14 Oct 2026]], [[RL agent on the 7 Oct test points — 14 Oct 2026]].

## 3. What is running right now (check first in the new chat)
- **Nothing is running (15 Oct 01:55).** Repetition 3 (`run_rep3.sh`, four hours, no OOM) finished at 01:45; numbers in §2; it passed three of the four pre-set criteria ([[Plan 14 Oct 2026 night — repetition 3 on new traffic]]) and missed the switch limit by two (27 against 25). Verdict printed by `python3 scripts/rl/ps_agent/p2d_verdict.py results/pktsched/live_cont/runs/live_agent__r3__20261014_214211 final`; figure `config_timeline_final_r3.png` (results/pktsched/live_cont and the report folder); the rep-3 column is in the report table, the context file §6.5, the status note and the plan note. UPF process at 3.8 GiB when the campaign ended (grows about 0.6 GiB per live hour; pod not restarted; restart it with `kubectl delete pod` before any campaign longer than about 6 h). Only the UPF memory logger still runs.
- **Nothing is running any more (21:40).** Fix 3 passed all four plan criteria on both reps: 7.53 / 8.34 % (best single 9.46 / 10.60), period 11 = 0.01 %, 0 gate failures, 20 / 25 switches; figures `config_timeline_fix3_r1.png`, `config_timeline_fix3_r2.png` (results/pktsched/live_cont and the report folder). The lines below describe the campaign as it was; only the memory logger still runs.
- **Fix 3 live hours** (`scripts/rl/ps_agent/run_p2d_fix3.sh`, detached, survives the chat): phase-2d agent + shield seed 0 with `LIVE_OBS_MODE=session LIVE_SESSION_RESET=1 LIVE_SESSION_PICK=1`, policy copy `results/pktsched/phase2d/ppo_s0_shield_nominal.zip`; rep 2 started 19:37 (`results/pktsched/live_cont/runs/live_agent__r2__20261014_193700`), rep 1 follows at about 20:40; log `results/pktsched/phase2d/live_fix3.log`, ends with `P2D FIX3 LIVE DONE` at about 21:45. Frozen simulator predictions: `results/pktsched/live_cont/replay_est/r{1,2}_p2d_nominal/`.
- **Judge it with** (one per run directory, label `fix3`; prints the table, per-period lines, the criteria, and draws `results/pktsched/live_cont/config_timeline_fix3_r<rep>.png`):
  `python3 scripts/rl/ps_agent/p2d_verdict.py results/pktsched/live_cont/runs/<run dir> fix3`
  Success (fixed in the plan note before the run): period 11 of rep 2 within 1 pp of the best single configuration (0.00 %); hour totals below 9.46 / 10.60 %; 0 gate failures; switches not above 22 / 27.
- **UPF memory logger** (`scripts/rl/ps_agent/upf_mem_logger.sh`, detached) writes `results/pktsched/phase2d/upf_mem.log` every minute. Stop it with `pkill -f upf_mem_logg[e]r` (the bracket avoids killing your own shell). At 19:54 the pod used 0.52 GiB (0.43 anon); it grew 0.12 GiB in 13 minutes. If it climbs towards 6 GiB during a campaign, that is the leak that killed the pod at 19:09; measure whether it is the BPF maps of the re-installs (kernel line in the log) or the UPF process (anon line).
- Then: add the fix-3 rows to §6.5 of `Report 14 Oct 2026 — RL agent/CONTEXT_FOR_REVISION.md`, to the status note and to the report table if the user wants them; commit with `git add -f` for `decisions.jsonl` (gitignored), never `*.npz`.

## 4. What was found today, in order (details in the status note)
1. The simulator omits 0.65 ms of real link time; opt-in correction `PS_SCORE_OFFSET_MS` confirmed on the testbed; not the default (user's decision open).
2. The first agent flapped (44 / 59 switches per hour) because it trained on exact rates and lived on 30-s measured rates. Phase 2d retrains on live-style observations (traffic since the last session change). Result above.
3. Remaining loss located: at a period change the old configuration stays until the first pick is confirmed (20 s). In period 11 of rep 2 (2 light gaming flows after the 4× heavy-flow period) the old guaranteed-rate WFQ weights lost 97 % of gaming packets for 20 s = 8.22 pp of the period. The token bucket was first blamed; verified wrong (the simulator table gives 65–87 % for those weights with 2 flows, bucket or not).
4. Fix 2 (`LIVE_SESSION_RESET=1`): bucket dropped at a session change, first pick applied without confirmation. Rep 2: period-11 loss 4.26 pp (one 10-s window). Fix 3 (`LIVE_SESSION_PICK=1`): at the session change the agent picks from what the core knows at flow set-up (counts, guaranteed rates, best-effort filling the rest); replay puts the right family in place from the first second. **Fixes 2 and 3 were my choice, flagged in the plan note.**
5. The UPF pod was OOM-killed at 19:09 (8 GiB limit, up for a day); fix-2 rep 1 lost. Trap recorded.

## 5. The report for the supervisor
**22:05: the reviewer-comment revision is done** in `report_rl_agent_14oct.tex` / `.pdf` (6 pages; copy `REPORT_RL_AGENT_14OCT.pdf` in this folder): 3-bullet summary, all configurations in words, no `|` strings, no equations in the shield paragraph, reward in words, no run counts, the 7 Oct points as a small table, theory section with one equation per line and its checks, final-agent rows, the noise limitation stated. **15 Oct 01:55: the rep-3 column is in (Table 6 now has three repetitions; still 6 pages; `REPORT_RL_AGENT_14OCT.pdf` copied).** The paragraph below describes the folder.

Folder `Report 14 Oct 2026 — RL agent/`: `report_rl_agent_14oct.tex` and `.pdf` (6 pages, compiled with the tectonic binary; no TeX on the machine — a new chat must fetch tectonic again or use the one under `/tmp/claude-1001/…/scratchpad/tectonic_bin/` if it survives), `c1report_rl_agent_14oct.pdf` (the user's annotated copy with 11 reviewer comments), `CONTEXT_FOR_REVISION.md` (every comment mapped, every number, the configuration dictionary, the theory maths one equation per line, 7 Oct style quotes), figures `config_timeline_r2.png` (first agent), `config_timeline_new_r1.png`, `config_timeline_new_r2.png` (phase 2d), and `results/pktsched/live_cont/config_timeline_fix_r2.png` (fix 2). The user revises the PDF in Claude Desktop from the context file; a copy of the current PDF is `REPORT_RL_AGENT_14OCT.pdf` in this folder. Reviewer comments still to apply in the tex (the user may have done them in Desktop): summary as 3 bullets, no `|` configuration strings anywhere (words only), explain "number of calls", remove the shield equations from the fix paragraph, reward in words, no run counts, presentable tables instead of the dense per-point table.

## 6. The user's rules (keep)
- Plain English, every term explained; configurations named in words, never `|` strings; one factor at a time; mark "forced" vs findings; flag choices not asked for; no wire rates or buffer sizes; deliverables are PDFs; write a plan note to the vault before any testbed run; add everything to the vault; commit messages end with `Co-Authored-By: Claude Fable 5.1 <noreply@anthropic.com>`.
- Do not use "regret"; say "best configuration per mix" and "the agent's pick". Do not say "stock UPF"; say "no scheduler (one shared queue)". No CPU-cost section.
- The user starts new chats often: everything must be in the vault; see [[report-writing-rules]] in memory.
- If the supervisor asks why best-effort is not simply starved: the shield (a) blocks any pick that would break voice, (b) keeps a 5 % liveness floor for best-effort; the floor is one number; set to zero the agent picks strict priority as the 7 Oct report did; the floor costs about 4 pp of gaming misses per hour, only where gaming exceeds its guaranteed total; 3GPP owes best-effort nothing, so this is the operator's choice, flagged as ours.

## 7. Open decisions for the user
- The gate's 5 % best-effort floor at gaming 0.9 (keep, lower, or zero).
- Make the 0.65 ms link time the simulator default or keep it opt-in.
- Widen the training pool (6 Mbit/s link, 24 calls: the voice-heavy 7 Oct point where seed 0 loses 1.9 pp).
- More repetitions before publication (the noise above); the dropped 7 Oct sweeps (gaming 0.8, total-load 0.9 mixes, gaming-only, voice-only) stay dropped unless asked.
- Keep fixes 2 and 3 (session-change rules) if the fix-3 hours pass; otherwise revert to phase 2d alone (both are environment switches; off by default).
- NOMS paper by the start of November 2026.

## 8. Do not commit
NWDAF/*, dockerfiles, open5gs/*, mongo-tools, run-end2end-iperf.sh, ueransim, collected_data*, roles.json, `*.npz`, `scripts/rl/bpfsched/staging/pktsched.bpf.o.pre-edfv`.

## 9. Testbed traps (full list in the traps note)
`pkill -f` self-matches; machine-load gate 0.6 × 32 = 19.2 (no heavy CPU during testbed runs; `nice -n 19`, few processes); tunnels 10 and 19 dead; UPF pod OOM after about a day of runs (restart it before long campaigns); monarch pods cause disk-pressure pauses; foreground `sleep` chains are blocked in Claude Code, use background waiters.
