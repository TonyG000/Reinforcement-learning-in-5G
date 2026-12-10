# Packet scheduler — lessons and testbed traps (updated 2026-10-11)

Related: [[Packet scheduler — status and handoff]] · [[Meeting 9 Oct 2026 — scheduler review and the plan after it]]

## Things that silently corrupt results (all found the hard way)
- **ARP through the scheduler.** The UPF's own ARP probes leave through N3. As best-effort they waited behind seconds of
  backlog → neighbour entry failed → every flow lost exactly 1.000 s before the qdisc, invisible to all counters. Fixed:
  unmatched traffic goes to a control FIFO served first.
- **CoDel capped at count 256** in the first qdisc version; the checker mirrored the cap, so the audit was blind. Always
  compare against the simulator / RFC, not only the audit.
- **Validity rule diluted by gaming volume.** Pre-scheduler loss must be judged per class (voice loses 0 before the qdisc).
- **Throughput columns of the OLD CSVs are payload rate** (`thr_mbps`); wire = payload × (payload + 86) / payload. v3 reports
  application-data rates only, by the user's rule (no wire rate, no buffer sizes in any table).
- **5 s loss timeout** turns very late best-effort deliveries into "lost"; deep best-effort buffers make this huge. This plus
  payload-vs-wire counting was the whole "17.7 of 20 Mbit/s" puzzle. v3 pilot: link fill ≥ 99.1 % in every backlogged
  half-second; best-effort share 9.5 % vs 9.4 % weight.
- **UPF per-flow MBR** cuts a gaming flow at ~20.7 Mbit/s wire before the qdisc; voice at 128 kbit/s.
- **SndbufErrors of the UPF socket = qdisc drops**; hidden drops = SndbufErrors − qdisc drops.
- **PC2 cannot reach UE IPs** (UPF NAT): every downlink generator must NAT-punch from the UE first.
- **QFI-check helper on PC2** must be stopped after the check, or it answers the next run's handshake.
- **pkill/pgrep -f self-match:** use `[p]attern` and keep the launch command out of the same shell line.
- **Disk eviction storms** (monarch) stall the data path ~0.8 s and can evict the UPF. Gate on free disk, the disk-pressure
  taint and recent evictions. The taint can stay ON for 10–15 min after the condition clears.
- **SSH session limit on PC2 (new, 7 Oct):** all senders shared one ControlMaster connection; sshd allows ~10 sessions per
  connection, so scenarios with > 10 flows (voice-heavy: 29) had senders that never started → "a sender did not complete
  its schedule". Fixed in `ps_testbed.ssh(cp=...)`: one master connection per 8 flows.
- **A killed campaign leaves a truncated CSV** (and, if it was the first run, a CSV with no header): `tb_run` then crashes
  with `KeyError: 'valid'`. Drop incomplete rows and re-add `TB_COLS` before resuming.
- **BPF verifier:** clang removes `& mask` when it can prove bounds; use the `asm volatile` barrier (opaque_mask). Reading the
  packet payload from the qdisc works with `bpf_probe_read_kernel(skb->head + skb->network_header + 72)` (send-time EDF).
- **bpffs refuses plain files;** the install stamp lives in `/tmp/pktsched.sha` in the UPF pod (lost on pod restart).

## Method lessons
- **Within one class, any deadline order with a constant budget = FIFO** (deadline = send/arrival time + constant). Measured:
  7 of ~23 000 packets differ (path jitter), misses change by ≤ 0.01 pp. Only different budgets inside one queue would make
  reordering matter (professor: in-band control packets — to be checked).
- **Per-flow dispatch rules cannot be told apart in our setup:** a flow's queue is chosen at its first packet, during the
  near-idle pre-phase when all queues are empty, so shortest-queue falls back to its tie-break (fewest flows) = round robin.
  All three per-flow rules produced the same flow→queue map (verified in meta.json `flow_q`). No rule ever saw a flow's rate.
  A load-aware assignment needs a test where flows start while queues are loaded, or an explicit rate-based rule.
- **Per-packet dispatch ≡ one queue per class** when the inner rule is oldest head of line (simulator: identical); with inner
  round robin it reorders 12–18 % of a flow's packets; round robin per packet ignores queue length and is worse than one queue.
- **Dispatch can't change a class's mean delay** (conservation); per-flow queues change *where drops fall* (T3 of the plan):
  a flow's burst fills its own quarter-size queue instead of everyone's buffer. The queue-mate of the heavy flow still pays.
- **Shared token buckets punish the whole class**: tokens go in arrival order, so one flow's bursts drain them for everyone.
  Per-flow bucket at GFBR isolates — but caps a flow even on an idle link; deploy at MBR or only under congestion.
- **Token-bucket depth for zero loss of a well-behaved VBR video flow is seconds of its rate** (1.86 MB here), not one frame.
  Fit the depth on held-out seeds, not the test reps (council decision, 7 Oct).
- **In overload the delivered rate is fixed by the link**; policies choose WHICH packets are lost/late. Results that follow
  from arithmetic (light mixes, gaming-only overload) are "forced", not findings.
- **EDF across classes collapses in overload** (old best-effort packets go first → voice misses ~60 % at 0.7 C).
- Always pair configurations on the same traffic; report late and lost separately; state the reference of every ± interval
  (±4.0 vs ±4.4 confusion came from two references).
- **Simulator → testbed selection works:** 72 distinct behaviours of 110 configurations; the 5 check configurations all
  matched their simulator group on the testbed; simulator vs testbed miss rates differ by 0.44 pp on average (EDF-across-
  classes excluded).
- **Deliver rates with the offered rate beside them** — "best-effort got 1.61 Mbit/s" is meaningless alone.

## Added 14 Oct 2026 (continuous live run, adaptive agent)
- **UDP NAT mappings expire after 30 s without traffic** (`nf_conntrack_udp_timeout = 30`). A flow that is idle for a
  period and then starts again never reaches the UE. Long runs with flows that come and go need a keep-alive from the UE
  (the live meter sends one every 5 s).
- **"UDP SndbufErrors" in the UPF are the scheduler's own enqueue drops**, not drops before the scheduler: the kernel
  returns NET_XMIT_DROP as ENOBUFS and counts it as a socket send error. Verified: equal to drop_tb + drop_buf + drop_red
  in every coverage run. Hidden drops = SndbufErrors minus the scheduler's enqueue drops; must be 0.
- **Changing the queue count in place is unsafe when it goes down**: flows already mapped to a removed queue keep
  landing there and the dequeue never scans it (stranded packets). More queues, weights, buckets and limits are safe in
  place; anything else needs delete, reset, configure, add (the queued packets are lost: count them).
- **Guaranteed-rate settings must follow the session table at once.** If a class bucket is sized for 4 calls and 12 are
  set up, the bucket drops about half of all voice until the settings catch up. A real SMF updates the UPF when it sets
  up the flow; the live controller does the same.
- **Real gaming traces vary over minutes** (loading screens, scenes): a 10 s measurement of the gaming load misses the
  period's nominal value by 14 % (median), 60 s by 10 %. Measure over 30 s and test for a heavy flow over 60 s.
- **Learning from single noisy runs hides adaptation**: when run-to-run noise (about 1 pp) is as large as the gain from
  switching, PPO settles on one configuration. Train from mean scores per (mix, configuration) and reward the regret
  against the best for that mix.
- **`pkill -f <pattern>` matches its own shell** when the command line contains the pattern; use `[p]attern` or
  separate commands.

## 14 Oct 2026 evening: the UPF pod can be OOM-killed in the middle of a live hour
- At 19:09:29 the UPF container (`open5gs-upf2`, memory limit 8 GiB) was killed by the kernel for memory (`OOMKilled`, exit 137) during the fix-2 rep-1 live hour (18:35–19:35). The controller kept logging but every decision after that was a skip (no counters); the meter was never fetched; that hour has no packet data. Periods 1–7 (switch counts only) survive in `results/pktsched/live_cont/runs/live_agent__r1__20261014_183503/decisions.jsonl`.
- The pod had been up since 13 Oct 19:22 (one earlier restart). A fresh pod uses about 0.4 GiB (0.31 anon, 0.07 kernel), so something grows over a day of hour-long runs; the suspects are kernel memory charged to the container by the BPF maps created at every scheduler re-install (about 25–60 per hour) and the UPF process itself. Not yet measured.
- **Rule now:** `scripts/rl/ps_agent/upf_mem_logger.sh` logs the pod's cgroup memory every 60 s to `results/pktsched/phase2d/upf_mem.log` (read on the host under `/sys/fs/cgroup/kubepods.slice/…pod<uid>…`; the in-container `/sys/fs/cgroup` shows the whole machine). Before a campaign of several hours, check that log; if the pod is above about 6 GiB, restart it first (`kubectl delete pod`), which takes about a minute and re-registers the scheduler on the next run.
- Also re-learned: `pgrep -f`/`pkill -f` on a pattern that appears in your own command line kills your own shell (exit 144). Build the pattern from two pieces.
