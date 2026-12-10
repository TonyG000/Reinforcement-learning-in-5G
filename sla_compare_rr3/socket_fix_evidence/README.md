Evidence for the UPF GTP-U socket send-buffer bottleneck (2026-09-16).
Same load both times: rr3 queue, 30 Mbit link, static policy, best-effort flows 4M + 20M, 1 rep x 20 s.
before/ : net.core.wmem_default = 212992 (UPF socket tb212992)  -> packets dropped at the socket before tc
after/  : net.core.wmem_default = 8388608 (UPF restarted, socket tb8388608) -> every drop happens in the queue
Hidden drops = tc.upf_sndbuf_errors - tc.dropped_pkts (the kernel also counts qdisc drops as SndbufErrors).
