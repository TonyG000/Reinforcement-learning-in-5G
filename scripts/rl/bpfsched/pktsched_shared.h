/* pktsched_shared.h — layout shared by the BPF qdisc (pktsched.bpf.c) and its control tool (psctl.c).
 * Semantics: results/pktsched/SPEC.md. Every field is a fixed-width integer; no padding surprises (u64 fields first in
 * each struct group or explicitly padded). */
#pragma once
#ifndef __BPF__
#include <linux/types.h>
typedef __u32 u32;
typedef __u64 u64;
#endif

#define PS_NCLS 8                 /* 2026-10-20: 8 class slots (one per 5QI of the multi-SLA study); was 3 (voice, gaming, best-effort) */
#define PS_MAXQ 8                 /* queues per class */
#define PS_NQ (PS_NCLS * PS_MAXQ) /* queue q of class c has global index c * PS_MAXQ + q */
#define PS_QSLOT 64               /* array sizes are powers of two so every index can be masked (verifier) */
#define PS_CSLOT 8
#define PS_MAXFLOW 64             /* flow id = skb->mark (0 = unmatched traffic) */
#define PS_BKT_CLASS PS_MAXFLOW   /* bucket index: flows 0..63, classes 64..66, link 67 */
#define PS_BKT_LINK (PS_MAXFLOW + PS_NCLS)
#define PS_NBKT (PS_MAXFLOW + PS_NCLS + 1)
#define PS_NOQ 0xffffffffu
#define PS_CTRLQ PS_NQ             /* control FIFO (unmatched traffic: ARP, GTP-U echo, ...), served before every class */
#define PS_CTRLC PS_NCLS           /* its class id in audit records */

enum { DISP_RR = 0, DISP_JSQP = 1, DISP_JSQB = 2, DISP_LEW = 3 };
enum { GRAN_PKT = 0, GRAN_FLOW = 1 };
enum { ORD_FIFO = 0, ORD_EDF = 1, ORD_SPF = 2, ORD_EDFVC = 3, ORD_EDFSEND = 4 };   /* EDFSEND: deadline = send time + PDB (2026-10-07) */
enum { ADD_EDFDROP = 1, ADD_RED = 2, ADD_CODEL = 4 };
enum { INNER_RR = 0, INNER_LQF = 1, INNER_OHOL = 2, INNER_WRR = 3 };
enum { OUTER_SP = 0, OUTER_WFQ = 1, OUTER_EDF = 2, OUTER_EDFV = 3 };   /* EDFV: voice first, EDF for the rest (2026-10-13) */
enum { TB_NONE = 0, TB_FLOW = 1, TB_CLASS = 2, TB_LINK = 3 };
enum { DROP_TB = 0, DROP_BUF = 1, DROP_RED = 2, DROP_CODEL = 3, DROP_DL = 4, NDROP = 5 };
enum { EV_ENQ = 1, EV_DEQ = 2, EV_DROP = 3 };

struct ps_cfg {
	u64 rate_bps;                 /* link rate, wire bits/s (qdisc_pkt_len bytes) */
	u64 credit_ns;                /* link catch-up credit */
	u64 pdb_ns[PS_CSLOT];          /* Packet Delay Budget per class (deadline = enqueue + PDB) */
	u64 wfq_w[PS_CSLOT];           /* WFQ weights, relative integers (larger = more service) */
	u64 codel_target_ns, codel_interval_ns;
	u64 lew_tau_ns;               /* LEW service-rate EWMA time constant */
	u64 lew_floor_Bps;            /* LEW rate floor, bytes/s */
	u64 send_base_ns;             /* ORD_EDFSEND: this host's CLOCK_MONOTONIC (ns) at send-time 0 of the run's packet headers */
	u32 nq[PS_CSLOT];              /* queues per class, 1..PS_MAXQ */
	u32 qlimit[PS_CSLOT];          /* packets per queue of the class */
	u32 climit[PS_CSLOT];          /* shared class limit in packets (0 = off: per-queue limits apply) */
	u32 sp_order[PS_CSLOT];        /* class ids from highest to lowest priority */
	u32 wrr_quantum[PS_QSLOT];       /* inner WRR quantum (bytes) per global queue index */
	u32 dispatch, gran, order, addons, inner, outer, tb;
	u32 latency_mask;             /* bit c set = class c is latency-bound (EDF-drop, deadline misses) */
	u32 red_minth_pct, red_maxth_pct, red_maxp_milli, red_wq_shift; /* RED: avg += (q - avg) >> shift */
	u32 audit;                    /* 1 = log every enqueue / dequeue / drop to the ring buffer */
	u32 pad0;
};

struct ps_flow {                  /* configured per flow id (mark) by the control tool */
	u64 gfbr_bps;                 /* for EDF-VC deadlines */
	u32 valid, cls;
};

struct ps_bucket {                /* two-colour single-rate token bucket; tokens in units of 1e-9 byte */
	u64 cir_bps, cbs_bytes, tokens, last_ns;
};

struct ps_qstate {                /* runtime, per global queue index */
	u64 len_b, svc_B, svc_last_ns, red_avg;           /* red_avg is packets << 16 */
	u64 codel_first_above, codel_drop_next;
	u32 len_p, codel_count, codel_dropping, deficit;
	u32 red_count, nflows;          /* nflows: flows assigned to the queue (per-flow dispatch tie-break) */
	u32 codel_lastcount, codel_pending;   /* RFC 8289 lastcount; drop-loop continuation (1) / delivery after entry (2) */
	u64 kmax;                     /* largest ordering key queued since the queue was last empty */
};

struct ps_cstate {                /* runtime, per class */
	u64 S, F;                     /* WFQ start / finish tags */
	u32 len_p, rr_ptr, disp_rr, pad;
};

struct ps_rt {
	struct ps_qstate q[PS_QSLOT];
	struct ps_cstate c[PS_CSLOT];
	u64 V, next_tx_ns, seq;
	u64 flow_vc[PS_MAXFLOW];      /* EDF-VC virtual clock per flow */
	u32 flow_q[PS_MAXFLOW];       /* per-flow dispatch: assigned queue (global index) or PS_NOQ */
	u32 ctrl_len, pad1;           /* packets in the control FIFO */
};

struct ps_cnt {                   /* counters per class (index 0..2) and per flow (index 3 + flow) */
	u64 enq_p, enq_b, deq_p, deq_b, late_p;
	u64 drop[NDROP];
	u64 ooo_p;                    /* packets queued ahead of an earlier arrival of the same queue (order differs from arrival) */
};
#define PS_NCNT (PS_NCLS + PS_MAXFLOW)

struct ps_glob {                  /* the qdisc's only global (.bss offset 0) */
	u64 ev_lost;                  /* audit records that did not fit in the ring buffer */
	u64 n_watchdog;               /* dequeues deferred because the link was busy */
	u64 n_nostat;                 /* packets dropped outside the per-cause counters (allocation / map failure) */
	u64 n_sendmiss;               /* ORD_EDFSEND: send time unreadable or header flow id != mark (deadline = arrival + PDB) */
};

struct ps_ev {                    /* audit record */
	u64 ts, seq, key, deadline, V;
	u64 S[PS_NCLS];
	u32 type, flow, cls, q, len, cause;
	u32 clen[PS_NCLS];
	u32 qlen_p[PS_NQ];
	u64 qlen_b[PS_NQ];
	u64 head_enq[PS_NQ];          /* head packet enqueue time per queue (0 = empty), before the decision */
	u64 head_dl[PS_NQ];
	u64 head_seq[PS_NQ];
	u64 svc_rate[PS_NQ];          /* LEW estimate (bytes/s) per queue at the decision */
};
