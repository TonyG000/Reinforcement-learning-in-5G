/* pktsched.bpf.c — the study's downlink packet scheduler as one BPF qdisc ("pktsched"), root of UPF2's N3 interface.
 * Semantics: results/pktsched/SPEC.md. Every stage is selected by the ps_cfg map (written by psctl before attaching):
 *   classify (skb->mark = flow id from a clsact u32 filter) -> token bucket (flow / class / link) -> dispatch (RR, JSQ-p,
 *   JSQ-b, LEW; per packet or per flow) -> per-queue red-black tree ordered by FIFO / EDF / SPF / EDF-VC key (+ RED at
 *   enqueue) ... dequeue: paced link -> outer rule (SP, WFQ = start-time fair queueing, EDF) -> inner rule (RR, LQF,
 *   OHOL, WRR) -> head (+ EDF-drop / CoDel at dequeue).
 * Enqueue and dequeue run under the qdisc root lock, so the runtime state (ps_rt) is updated without extra locking; the
 * bpf_spin_lock in each queue only satisfies the verifier's rule for red-black tree operations. */
#include "qdisc_common.h"
#include "pktsched_shared.h"
#include "codel_tab.h"

/* index masks the compiler cannot remove: clang proves i < PS_NQ and drops a plain "& 31", but the verifier loses that
 * bound when the value is spilled to the stack; the empty asm makes the value opaque, so the mask stays in the code */
static __always_inline u32 opaque_mask(u32 i, u32 m)
{
	asm volatile("" : "+r"(i));
	return i & m;
}
#define QI(i) opaque_mask((i), PS_QSLOT - 1)
#define CI(i) opaque_mask((i), PS_CSLOT - 1)
#define QS(i) (&rt->q[QI(i)])
#define CS(i) (&rt->c[CI(i)])

char _license[] SEC("license") = "GPL";

struct pnode {
	struct sk_buff __kptr *skb;
	struct bpf_rb_node rb;
	u64 key, seq, enq_ns, deadline_ns;
	u32 len, flow;
};

struct qroot {
	struct bpf_spin_lock lock;
	struct bpf_rb_root root __contains(pnode, rb);
};

struct { __uint(type, BPF_MAP_TYPE_ARRAY); __uint(max_entries, PS_NQ + 1); __type(key, u32); __type(value, struct qroot); } qroots SEC(".maps");
struct { __uint(type, BPF_MAP_TYPE_ARRAY); __uint(max_entries, 1); __type(key, u32); __type(value, struct ps_cfg); } cfgmap SEC(".maps");
struct { __uint(type, BPF_MAP_TYPE_ARRAY); __uint(max_entries, 1); __type(key, u32); __type(value, struct ps_rt); } rtmap SEC(".maps");
struct { __uint(type, BPF_MAP_TYPE_ARRAY); __uint(max_entries, PS_MAXFLOW); __type(key, u32); __type(value, struct ps_flow); } flows SEC(".maps");
struct { __uint(type, BPF_MAP_TYPE_ARRAY); __uint(max_entries, PS_NBKT); __type(key, u32); __type(value, struct ps_bucket); } buckets SEC(".maps");
struct { __uint(type, BPF_MAP_TYPE_ARRAY); __uint(max_entries, PS_NCNT); __type(key, u32); __type(value, struct ps_cnt); } cnts SEC(".maps");
struct { __uint(type, BPF_MAP_TYPE_RINGBUF); __uint(max_entries, 64 << 20); } audit_rb SEC(".maps");

struct ps_glob glob;

static __always_inline bool less_key(struct bpf_rb_node *a, const struct bpf_rb_node *b)
{
	struct pnode *x = container_of(a, struct pnode, rb);
	const struct pnode *y = container_of(b, struct pnode, rb);
	if (x->key != y->key)
		return x->key < y->key;
	return x->seq < y->seq;
}

static bool less(struct bpf_rb_node *a, const struct bpf_rb_node *b)
{
	return less_key(a, b);
}

static __always_inline struct ps_cnt *cnt(u32 i)
{
	return bpf_map_lookup_elem(&cnts, &i);
}

/* head of queue gq without removing it */
static __always_inline bool peek(u32 gq, u64 *enq, u64 *dl, u64 *seq, u32 *len)
{
	struct qroot *qr = bpf_map_lookup_elem(&qroots, &gq);
	struct bpf_rb_node *f;
	struct pnode *n;
	bool ok = false;

	if (!qr)
		return false;
	bpf_spin_lock(&qr->lock);
	f = bpf_rbtree_first(&qr->root);
	if (f) {
		n = container_of(f, struct pnode, rb);
		*enq = n->enq_ns; *dl = n->deadline_ns; *seq = n->seq; *len = n->len;
		ok = true;
	}
	bpf_spin_unlock(&qr->lock);
	return ok;
}

/* LEW service-rate estimate (bytes/s) of queue state qs at time now (SPEC §11) */
static __always_inline u64 svc_rate(struct ps_qstate *qs, struct ps_cfg *cfg, u64 now)
{
	u64 tau = cfg->lew_tau_ns ? cfg->lew_tau_ns : 100000000ULL, b = qs->svc_B, dt;
	u64 r;

	dt = now > qs->svc_last_ns ? now - qs->svc_last_ns : 0;
	if (dt >= tau)
		b = 0;
	else
		b = b * (tau - dt) / tau;
	r = b * 1000000000ULL / tau;
	return r > cfg->lew_floor_Bps ? r : cfg->lew_floor_Bps;
}

static __always_inline void svc_add(struct ps_qstate *qs, struct ps_cfg *cfg, u64 now, u32 len)
{
	u64 tau = cfg->lew_tau_ns ? cfg->lew_tau_ns : 100000000ULL, dt;

	dt = now > qs->svc_last_ns ? now - qs->svc_last_ns : 0;
	if (dt >= tau)
		qs->svc_B = 0;
	else
		qs->svc_B = qs->svc_B * (tau - dt) / tau;
	qs->svc_B += len;
	qs->svc_last_ns = now;
}

static __always_inline void audit(u32 type, struct ps_rt *rt, struct ps_cfg *cfg, u64 now, u32 flow, u32 c, u32 gq,
				  u32 len, u32 cause, u64 seq, u64 key, u64 dl)
{
	struct ps_ev *e;
	u32 i;

	if (!cfg->audit)
		return;
	e = bpf_ringbuf_reserve(&audit_rb, sizeof(*e), 0);
	if (!e) {
		__sync_fetch_and_add(&glob.ev_lost, 1);
		return;
	}
	e->ts = now; e->seq = seq; e->key = key; e->deadline = dl; e->V = rt->V;
	e->type = type; e->flow = flow; e->cls = c; e->q = gq; e->len = len; e->cause = cause;
	bpf_for(i, 0, PS_NCLS) {
		e->S[i] = (*CS(i)).S;
		e->clen[i] = (*CS(i)).len_p;
	}
	bpf_for(i, 0, PS_NQ) {
		u64 he = 0, hd = 0, hs = 0;
		u32 hl = 0;
		e->qlen_p[i] = (*QS(i)).len_p;
		e->qlen_b[i] = (*QS(i)).len_b;
		if ((*QS(i)).len_p)
			peek(i, &he, &hd, &hs, &hl);
		e->head_enq[i] = he; e->head_dl[i] = hd; e->head_seq[i] = hs;
		e->svc_rate[i] = svc_rate(&(*QS(i)), cfg, now);
	}
	bpf_ringbuf_submit(e, 0);
}

/* ---------------------------------------------------------------- enqueue side */

static __always_inline bool bucket_green(u32 idx, u32 len, u64 now)
{
	struct ps_bucket *b = bpf_map_lookup_elem(&buckets, &idx);
	u64 cap, dt, add;

	if (!b || !b->cir_bps)
		return true;                         /* no bucket configured at this index: conformant */
	cap = b->cbs_bytes * 1000000000ULL;
	dt = now > b->last_ns ? now - b->last_ns : 0;
	b->last_ns = now;
	/* tokens in 1e-9 byte: + CIR [bit/s] * dt [ns] / 8; saturate before overflow */
	if (dt >= (cap / (b->cir_bps / 8 + 1)) + 1)
		b->tokens = cap;
	else {
		add = b->cir_bps / 8 * dt + (b->cir_bps % 8) * dt / 8;
		b->tokens = b->tokens + add > cap ? cap : b->tokens + add;
	}
	if (b->tokens >= (u64)len * 1000000000ULL) {
		b->tokens -= (u64)len * 1000000000ULL;
		return true;
	}
	return false;
}

/* ORD_EDFSEND: the sender's time stamp in our packet header (flow id u32, sequence u32, send ns u64, network byte order)
 * at the start of the inner UDP payload: outer IP 20 + UDP 8 + GTP-U 16 + inner IP 20 + UDP 8 = 72 bytes after the outer
 * IP header. 0 = unreadable, or the header's flow id is not the skb mark (not one of our packets). */
static __always_inline u64 send_time(struct sk_buff *skb, u32 f)
{
	struct { u32 fid, seq; u64 ns; } h;
	unsigned char *head = skb->head;
	u16 nh = skb->network_header;

	if (bpf_probe_read_kernel(&h, sizeof(h), head + nh + 72))
		return 0;
	if (__builtin_bswap32(h.fid) != f)
		return 0;
	return __builtin_bswap64(h.ns);
}

/* byflow: a flow's first packet (per-flow granularity) -> ties go to the queue with the fewest flows (SPEC §11) */
static __always_inline u32 dispatch(struct ps_cfg *cfg, struct ps_rt *rt, u32 c, u64 now, bool byflow)
{
	u32 n = cfg->nq[CI(c)], base = c * PS_MAXQ, best = 0, i, bn = 0;
	u64 bv = 0, br = 1;

	if (n <= 1)
		return base;
	if (n > PS_MAXQ)
		n = PS_MAXQ;
	if (cfg->dispatch == DISP_RR) {
		u32 k = (*CS(c)).disp_rr++;
		return base + k % n;
	}
	bpf_for(i, 0, PS_MAXQ) {
		u32 gq = base + i;
		struct ps_qstate *qs;
		if (i >= n || gq >= PS_NQ)
			break;
		qs = &(*QS(gq));
		if (cfg->dispatch == DISP_JSQP) {
			if (i == 0 || qs->len_p < bv || (byflow && qs->len_p == bv && qs->nflows < bn)) {
				bv = qs->len_p; bn = qs->nflows; best = i;
			}
		} else if (cfg->dispatch == DISP_JSQB) {
			if (i == 0 || qs->len_b < bv || (byflow && qs->len_b == bv && qs->nflows < bn)) {
				bv = qs->len_b; bn = qs->nflows; best = i;
			}
		} else {                                      /* LEW: min len_b / rate, compared by cross-multiplication */
			u64 r = svc_rate(qs, cfg, now), l = qs->len_b * br, m = bv * r;
			if (i == 0 || l < m || (byflow && l == m && qs->nflows < bn)) {
				bv = qs->len_b; br = r; bn = qs->nflows; best = i;
			}
		}
	}
	return base + best;
}

static __always_inline bool red_drop(struct ps_cfg *cfg, struct ps_qstate *qs, u32 limit)
{
	u64 qpk = (u64)qs->len_p << 16, minth, maxth, pb, pa;
	u32 sh = cfg->red_wq_shift ? cfg->red_wq_shift : 9;

	if (qpk >= qs->red_avg)
		qs->red_avg += (qpk - qs->red_avg) >> sh;
	else
		qs->red_avg -= (qs->red_avg - qpk) >> sh;
	minth = ((u64)limit * cfg->red_minth_pct << 16) / 100;
	maxth = ((u64)limit * cfg->red_maxth_pct << 16) / 100;
	if (qs->red_avg < minth) {
		qs->red_count = 0;
		return false;
	}
	if (qs->red_avg >= maxth) {
		qs->red_count = 0;
		return true;
	}
	qs->red_count++;
	pb = (u64)cfg->red_maxp_milli * 1000 * (qs->red_avg - minth) / (maxth - minth);   /* ppm */
	if ((u64)qs->red_count * pb >= 1000000)
		pa = 1000000;
	else
		pa = pb * 1000000 / (1000000 - (u64)qs->red_count * pb);
	if ((bpf_get_prandom_u32() % 1000000) < pa) {
		qs->red_count = 0;
		return true;
	}
	return false;
}

SEC("struct_ops/ps_enqueue")
int BPF_PROG(ps_enqueue, struct sk_buff *skb, struct Qdisc *sch, struct bpf_sk_buff_ptr *to_free)
{
	u32 zero = 0, f, c = 2, len, gq, limit, cause = NDROP;
	struct ps_cfg *cfg = bpf_map_lookup_elem(&cfgmap, &zero);
	struct ps_rt *rt = bpf_map_lookup_elem(&rtmap, &zero);
	struct ps_flow *fl;
	struct ps_cnt *cc, *cf;
	struct qroot *qr;
	struct pnode *n;
	u64 now = bpf_ktime_get_ns(), key, dl, seq;

	if (!cfg || !rt)
		goto drop_nostat;
	f = skb->mark;
	if (f >= PS_MAXFLOW)
		f = 0;
	if (f == 0) {                        /* unmatched (ARP, GTP-U echo, ...): control FIFO, ahead of every class */
		u32 cq = PS_CTRLQ;
		len = qdisc_pkt_len(skb);
		seq = rt->seq++;
		cf = cnt(PS_NCLS);
		if (cf) { cf->enq_p++; cf->enq_b += len; }
		if (rt->ctrl_len >= 256) {
			if (cf) cf->drop[DROP_BUF]++;
			audit(EV_DROP, rt, cfg, now, 0, PS_CTRLC, cq, len, DROP_BUF, seq, 0, 0);
			bpf_qdisc_skb_drop(skb, to_free);
			return NET_XMIT_DROP;
		}
		audit(EV_ENQ, rt, cfg, now, 0, PS_CTRLC, cq, len, 0, seq, seq, now);
		n = bpf_obj_new(typeof(*n));
		if (!n)
			goto drop_nostat;
		n->key = seq; n->seq = seq; n->enq_ns = now; n->deadline_ns = now; n->len = len; n->flow = 0;
		skb = bpf_kptr_xchg(&n->skb, skb);
		if (skb)
			bpf_qdisc_skb_drop(skb, to_free);
		qr = bpf_map_lookup_elem(&qroots, &cq);
		if (!qr) {
			bpf_obj_drop(n);
			return NET_XMIT_DROP;
		}
		bpf_spin_lock(&qr->lock);
		bpf_rbtree_add(&qr->root, &n->rb, less);
		bpf_spin_unlock(&qr->lock);
		rt->ctrl_len++;
		sch->q.qlen++;
		sch->qstats.backlog += len;
		return NET_XMIT_SUCCESS;
	}
	fl = bpf_map_lookup_elem(&flows, &f);
	if (fl && fl->valid && fl->cls < PS_NCLS)
		c = fl->cls;
	len = qdisc_pkt_len(skb);
	cc = cnt(c);
	cf = cnt(PS_NCLS + f);
	if (cc) { cc->enq_p++; cc->enq_b += len; }
	if (cf) { cf->enq_p++; cf->enq_b += len; }
	seq = rt->seq++;

	/* token bucket */
	if (cfg->tb != TB_NONE) {
		u32 bi = cfg->tb == TB_FLOW ? f : (cfg->tb == TB_CLASS ? PS_BKT_CLASS + c : PS_BKT_LINK);
		if (!bucket_green(bi, len, now)) { cause = DROP_TB; gq = PS_NOQ; goto drop; }
	}
	/* dispatch */
	if (cfg->gran == GRAN_FLOW && cfg->nq[CI(c)] > 1) {
		u32 fq = rt->flow_q[f & (PS_MAXFLOW - 1)];
		if (fq == PS_NOQ || fq / PS_MAXQ != c) {
			if (fq != PS_NOQ && (*QS(fq)).nflows)
				(*QS(fq)).nflows--;
			fq = dispatch(cfg, rt, c, now, true);
			rt->flow_q[f & (PS_MAXFLOW - 1)] = fq;
			(*QS(fq)).nflows++;
		}
		gq = fq;
	} else {
		gq = dispatch(cfg, rt, c, now, false);
	}
	if (gq >= PS_NQ)
		goto drop_nostat;
	limit = cfg->qlimit[CI(c)];
	if (cfg->addons & ADD_RED) {
		if (red_drop(cfg, &(*QS(gq)), limit)) { cause = DROP_RED; goto drop; }
	}
	if (cfg->climit[CI(c)]) {                        /* one shared limit for all queues of the class (2026-10-07) */
		if ((*CS(c)).len_p >= cfg->climit[CI(c)]) { cause = DROP_BUF; goto drop; }
	} else if ((*QS(gq)).len_p >= limit) { cause = DROP_BUF; goto drop; }

	/* ordering key and deadline */
	dl = now + cfg->pdb_ns[CI(c)];
	if (cfg->order == ORD_EDFSEND) {                 /* deadline = send time (from the packet's own header) + PDB */
		u64 st = send_time(skb, f);
		if (st)
			dl = cfg->send_base_ns + st + cfg->pdb_ns[CI(c)];
		else
			__sync_fetch_and_add(&glob.n_sendmiss, 1);
		key = dl;
	} else if (cfg->order == ORD_EDF)
		key = dl;
	else if (cfg->order == ORD_SPF)
		key = len;
	else if (cfg->order == ORD_EDFVC) {
		key = dl;
		if (fl && fl->gfbr_bps && c != 2) {
			u64 *vc = &rt->flow_vc[f & (PS_MAXFLOW - 1)];
			u64 st = *vc > now ? *vc : now;
			*vc = st + (u64)len * 8000000000ULL / fl->gfbr_bps;
			key = *vc;
		}
	} else
		key = seq;

	audit(EV_ENQ, rt, cfg, now, f, c, gq, len, 0, seq, key, dl);
	n = bpf_obj_new(typeof(*n));
	if (!n)
		goto drop_nostat;
	if ((*QS(gq)).len_p && key < (*QS(gq)).kmax) {    /* queued ahead of an earlier arrival: order differs from arrival */
		if (cc) cc->ooo_p++;
		if (cf) cf->ooo_p++;
	}
	if (!(*QS(gq)).len_p || key > (*QS(gq)).kmax)
		(*QS(gq)).kmax = key;
	n->key = key; n->seq = seq; n->enq_ns = now; n->deadline_ns = dl; n->len = len; n->flow = f;
	skb = bpf_kptr_xchg(&n->skb, skb);
	if (skb)
		bpf_qdisc_skb_drop(skb, to_free);
	qr = bpf_map_lookup_elem(&qroots, &gq);
	if (!qr) {
		bpf_obj_drop(n);
		return NET_XMIT_DROP;
	}
	bpf_spin_lock(&qr->lock);
	bpf_rbtree_add(&qr->root, &n->rb, less);
	bpf_spin_unlock(&qr->lock);

	if ((*CS(c)).len_p == 0) {                     /* class becomes backlogged: S = max(V, F) */
		(*CS(c)).S = rt->V > (*CS(c)).F ? rt->V : (*CS(c)).F;
	}
	(*QS(gq)).len_p++;
	(*QS(gq)).len_b += len;
	(*CS(c)).len_p++;
	sch->q.qlen++;
	sch->qstats.backlog += len;
	return NET_XMIT_SUCCESS;

drop:
	if (cc && cause < NDROP) cc->drop[cause]++;
	if (cf && cause < NDROP) cf->drop[cause]++;
	audit(EV_DROP, rt, cfg, now, f, c, gq, len, cause, seq, 0, 0);
	bpf_qdisc_skb_drop(skb, to_free);
	return NET_XMIT_DROP;                      /* counted drop: must not fall through into the uncounted path */
drop_nostat:
	__sync_fetch_and_add(&glob.n_nostat, 1);
	bpf_qdisc_skb_drop(skb, to_free);
	return NET_XMIT_DROP;
}

/* ---------------------------------------------------------------- dequeue side */

/* inner rule: queue of class c to serve (commit = update RR / WRR state) */
static __always_inline u32 inner_pick(struct ps_cfg *cfg, struct ps_rt *rt, u32 c, bool commit)
{
	u32 n = cfg->nq[CI(c)], base = c * PS_MAXQ, i, best = PS_NOQ;
	u64 bv = 0;

	if (n <= 1)
		return base;
	if (n > PS_MAXQ)
		n = PS_MAXQ;
	if (cfg->inner == INNER_RR) {
		u32 p = (*CS(c)).rr_ptr;
		bpf_for(i, 0, PS_MAXQ) {
			u32 j, gq;
			if (i >= n)
				break;
			j = (p + i) % n;
			gq = base + j;
			if (gq < PS_NQ && (*QS(gq)).len_p) {
				if (commit)
					(*CS(c)).rr_ptr = (j + 1) % n;
				return gq;
			}
		}
		return PS_NOQ;
	}
	if (cfg->inner == INNER_WRR) {                     /* deficit round robin over the class's queues */
		u32 p = (*CS(c)).rr_ptr;
		bpf_for(i, 0, 2 * PS_MAXQ + 2) {
			u32 gq = base + (p % n), hl = 0;
			u64 he, hd, hs;
			if (gq >= PS_NQ)
				break;
			if ((*QS(gq)).len_p && peek(gq, &he, &hd, &hs, &hl) && (*QS(gq)).deficit >= hl) {
				if (commit) {
					(*QS(gq)).deficit -= hl;
					(*CS(c)).rr_ptr = p % n;
				}
				return gq;
			}
			if (!(*QS(gq)).len_p)
				(*QS(gq)).deficit = 0;
			p = (p + 1) % n;
			{
				u32 g2 = base + p;
				if (g2 < PS_NQ && (*QS(g2)).len_p)
					(*QS(g2)).deficit += cfg->wrr_quantum[QI(g2)];
			}
		}
		return PS_NOQ;
	}
	bpf_for(i, 0, PS_MAXQ) {
		u32 gq = base + i;
		if (i >= n || gq >= PS_NQ)
			break;
		if (!(*QS(gq)).len_p)
			continue;
		if (cfg->inner == INNER_LQF) {
			if (best == PS_NOQ || (*QS(gq)).len_b > bv) { bv = (*QS(gq)).len_b; best = gq; }
		} else {                                       /* OHOL */
			u64 he = 0, hd, hs;
			u32 hl;
			if (peek(gq, &he, &hd, &hs, &hl) && (best == PS_NOQ || he < bv)) { bv = he; best = gq; }
		}
	}
	return best;
}

static __always_inline int outer_pick(struct ps_cfg *cfg, struct ps_rt *rt)
{
	int best = -1;
	u64 bv = 0;
	u32 k;

	/* EDFV (2026-10-13): voice (class 0) is served whenever it has a packet; otherwise the loop below runs as EDF across
	 * the remaining classes (voice has no packet, so it is skipped) */
	if (cfg->outer == OUTER_EDFV && (*CS(0)).len_p)
		return 0;

	bpf_for(k, 0, PS_NCLS) {
		u32 c = cfg->sp_order[k];
		if (c >= PS_NCLS || !(*CS(c)).len_p)
			continue;
		if (cfg->outer == OUTER_SP)
			return c;
		if (cfg->outer == OUTER_WFQ) {
			if (best < 0 || (*CS(c)).S < bv) { bv = (*CS(c)).S; best = c; }
		} else {                                       /* EDF across classes: deadline of the class's candidate head */
			u32 gq = inner_pick(cfg, rt, c, false);
			u64 he, hd = ~0ULL, hs;
			u32 hl;
			if (gq < PS_NQ && peek(gq, &he, &hd, &hs, &hl) && (best < 0 || hd < bv)) { bv = hd; best = c; }
		}
	}
	return best;
}

/* interval / sqrt(count) in ns, the RFC 8289 control law without a cap on count: 1000 * sqrt(count) by exact integer
 * square root of count * 10^6 (bitwise, 27 steps; count * 10^6 < 2^52 for any u32 count) */
static __always_inline u64 codel_step(u64 interval, u32 count)
{
	u64 x = (u64)(count ? count : 1) * 1000000ULL, r = 0, b;
	u32 i;

	bpf_for(i, 0, 27) {
		b = 1ULL << (26 - i);
		if ((r + b) * (r + b) <= x)
			r += b;
	}
	return interval * 1000ULL / r;
}

/* CoDel (RFC 8289) decision for a packet just popped from queue state qs, with sojourn time s; true = drop it.
 * The RFC's dequeue() is split at every drop (SPEC §11: one drop per dequeue attempt, then the scheduler re-selects):
 * codel_pending = 1 resumes the RFC drop loop on the next packet of this queue, = 2 delivers the packet that follows
 * the entering drop unconditionally. Same state machine as the simulator (pktsched/queues.py CodelQueue). */
static __always_inline bool codel_drop(struct ps_cfg *cfg, struct ps_qstate *qs, u64 now, u64 s)
{
	u64 target = cfg->codel_target_ns, interval = cfg->codel_interval_ns;
	bool ok = false;

	if (s < target || qs->len_b <= 1514) {              /* dodequeue(): ok_to_drop */
		qs->codel_first_above = 0;
	} else if (qs->codel_first_above == 0) {
		qs->codel_first_above = now + interval;
	} else if (now >= qs->codel_first_above) {
		ok = true;
	}
	if (qs->codel_pending == 2) {                     /* the packet after the entering drop is delivered */
		qs->codel_pending = 0;
		return false;
	}
	if (qs->codel_pending == 1) {                     /* second half of the RFC drop-loop body */
		qs->codel_pending = 0;
		if (!ok) {
			qs->codel_dropping = 0;
			return false;
		}
		qs->codel_drop_next += codel_step(interval, qs->codel_count);
		if (now >= qs->codel_drop_next) {
			qs->codel_count++;
			qs->codel_pending = 1;
			return true;
		}
		return false;
	}
	if (qs->codel_dropping) {
		if (!ok) {
			qs->codel_dropping = 0;
			return false;
		}
		if (now >= qs->codel_drop_next) {
			qs->codel_count++;
			qs->codel_pending = 1;
			return true;
		}
		return false;
	}
	if (ok) {                                          /* enter the dropping state */
		u32 delta = qs->codel_count - qs->codel_lastcount;
		bool recent = now < qs->codel_drop_next || now - qs->codel_drop_next < 16 * interval;

		qs->codel_dropping = 1;
		qs->codel_count = (qs->codel_count > qs->codel_lastcount && delta > 1 && recent) ? delta : 1;
		qs->codel_drop_next = now + codel_step(interval, qs->codel_count);
		qs->codel_lastcount = qs->codel_count;
		qs->codel_pending = 2;
		return true;
	}
	return false;
}

SEC("struct_ops/ps_dequeue")
struct sk_buff *BPF_PROG(ps_dequeue, struct Qdisc *sch)
{
	u32 zero = 0, it;
	struct ps_cfg *cfg = bpf_map_lookup_elem(&cfgmap, &zero);
	struct ps_rt *rt = bpf_map_lookup_elem(&rtmap, &zero);
	u64 now = bpf_ktime_get_ns();

	if (!cfg || !rt || !sch->q.qlen)
		return NULL;
	if (cfg->rate_bps && now < rt->next_tx_ns) {      /* link busy: wake up when it is free */
		glob.n_watchdog++;
		bpf_qdisc_watchdog_schedule(sch, rt->next_tx_ns, 0);
		return NULL;
	}
	bpf_for(it, 0, 16) {
		struct sk_buff *skb = NULL;
		struct bpf_rb_node *fnode;
		struct qroot *qr;
		struct pnode *n;
		struct ps_cnt *cc, *cf;
		u64 enq, dl, seq, key;
		u32 gq, len, flow;
		int c;

		if (rt->ctrl_len) {                            /* control FIFO first: no class state, only link time */
			u32 cq = PS_CTRLQ;
			if (cfg->audit)
				audit(EV_DEQ, rt, cfg, now, 0, PS_CTRLC, cq, 0, 0, 0, 0, 0);
			qr = bpf_map_lookup_elem(&qroots, &cq);
			if (!qr)
				return NULL;
			bpf_spin_lock(&qr->lock);
			fnode = bpf_rbtree_first(&qr->root);
			if (fnode)
				fnode = bpf_rbtree_remove(&qr->root, fnode);
			bpf_spin_unlock(&qr->lock);
			if (!fnode)
				return NULL;
			n = container_of(fnode, struct pnode, rb);
			skb = bpf_kptr_xchg(&n->skb, skb);
			len = n->len;
			bpf_obj_drop(n);
			if (!skb)
				return NULL;
			rt->ctrl_len--;
			sch->q.qlen--;
			sch->qstats.backlog -= len;
			cf = cnt(PS_NCLS);
			if (cf) { cf->deq_p++; cf->deq_b += len; }
			if (cfg->rate_bps) {
				u64 floor = now > cfg->credit_ns ? now - cfg->credit_ns : 0;
				u64 start = rt->next_tx_ns > floor ? rt->next_tx_ns : floor;
				rt->next_tx_ns = start + (u64)len * 8000000000ULL / cfg->rate_bps;
			}
			bpf_qdisc_bstats_update(sch, skb);
			return skb;
		}
		c = outer_pick(cfg, rt);
		if (c < 0 || c >= PS_NCLS)
			return NULL;
		gq = inner_pick(cfg, rt, c, true);
		if (gq >= PS_NQ)
			return NULL;
		if (cfg->audit)
			audit(EV_DEQ, rt, cfg, now, 0, c, gq, 0, 0, 0, 0, 0);    /* state before the pop */
		qr = bpf_map_lookup_elem(&qroots, &gq);
		if (!qr)
			return NULL;
		bpf_spin_lock(&qr->lock);
		fnode = bpf_rbtree_first(&qr->root);
		if (!fnode) {
			bpf_spin_unlock(&qr->lock);
			return NULL;
		}
		fnode = bpf_rbtree_remove(&qr->root, fnode);
		bpf_spin_unlock(&qr->lock);
		if (!fnode)
			return NULL;
		n = container_of(fnode, struct pnode, rb);
		skb = bpf_kptr_xchg(&n->skb, skb);
		enq = n->enq_ns; dl = n->deadline_ns; seq = n->seq; len = n->len; flow = n->flow; key = n->key;
		bpf_obj_drop(n);
		if (!skb)
			return NULL;
		(*QS(gq)).len_p--;
		(*QS(gq)).len_b -= len;
		(*CS(c)).len_p--;
		sch->q.qlen--;
		sch->qstats.backlog -= len;
		cc = cnt(c);
		cf = cnt(PS_NCLS + (flow & (PS_MAXFLOW - 1)));

		/* dequeue-time drops */
		if ((cfg->addons & ADD_EDFDROP) && (cfg->latency_mask >> c & 1) && now > dl) {
			if (cc) cc->drop[DROP_DL]++;
			if (cf) cf->drop[DROP_DL]++;
			audit(EV_DROP, rt, cfg, now, flow, c, gq, len, DROP_DL, seq, key, dl);
			bpf_kfree_skb(skb);
			continue;
		}
		if ((cfg->addons & ADD_CODEL) && codel_drop(cfg, &(*QS(gq)), now, now - enq)) {
			if (cc) cc->drop[DROP_CODEL]++;
			if (cf) cf->drop[DROP_CODEL]++;
			audit(EV_DROP, rt, cfg, now, flow, c, gq, len, DROP_CODEL, seq, key, dl);
			bpf_kfree_skb(skb);
			continue;
		}

		/* deliver */
		rt->V = (*CS(c)).S;                                /* STFQ: V = start tag of the packet in service */
		{
			u64 w = cfg->wfq_w[CI(c)] ? cfg->wfq_w[CI(c)] : 1;
			(*CS(c)).F = (*CS(c)).S + (u64)len * 1000000ULL / w;
			if ((*CS(c)).len_p)
				(*CS(c)).S = (*CS(c)).F > rt->V ? (*CS(c)).F : rt->V;
		}
		svc_add(&(*QS(gq)), cfg, now, len);
		if (cfg->rate_bps) {
			u64 floor = now > cfg->credit_ns ? now - cfg->credit_ns : 0;
			u64 start = rt->next_tx_ns > floor ? rt->next_tx_ns : floor;
			rt->next_tx_ns = start + (u64)len * 8000000000ULL / cfg->rate_bps;
		}
		if (cc) { cc->deq_p++; cc->deq_b += len; if ((cfg->latency_mask >> c & 1) && now > dl) cc->late_p++; }
		if (cf) { cf->deq_p++; cf->deq_b += len; if ((cfg->latency_mask >> c & 1) && now > dl) cf->late_p++; }
		bpf_qdisc_bstats_update(sch, skb);
		return skb;
	}
	/* 16 consecutive dequeue-time drops: packets remain, so come back at once instead of waiting for an arrival */
	if (sch->q.qlen)
		bpf_qdisc_watchdog_schedule(sch, now, 0);
	return NULL;
}

/* free every queued packet (reset / destroy) */
static __always_inline void drain(struct Qdisc *sch)
{
	u32 gq, k;

	bpf_for(gq, 0, PS_NQ + 1) {
		struct qroot *qr = bpf_map_lookup_elem(&qroots, &gq);
		if (!qr)
			continue;
		bpf_for(k, 0, 4096) {
			struct bpf_rb_node *f;
			struct sk_buff *skb = NULL;
			struct pnode *n;
			bpf_spin_lock(&qr->lock);
			f = bpf_rbtree_first(&qr->root);
			if (!f) {
				bpf_spin_unlock(&qr->lock);
				break;
			}
			f = bpf_rbtree_remove(&qr->root, f);
			bpf_spin_unlock(&qr->lock);
			if (!f)
				break;
			n = container_of(f, struct pnode, rb);
			skb = bpf_kptr_xchg(&n->skb, skb);
			if (skb)
				bpf_kfree_skb(skb);
			bpf_obj_drop(n);
		}
	}
	sch->q.qlen = 0;
	sch->qstats.backlog = 0;
}

SEC("struct_ops/ps_init")
int BPF_PROG(ps_init, struct Qdisc *sch, struct nlattr *opt, struct netlink_ext_ack *extack)
{
	sch->limit = 1000000;           /* per-queue limits are enforced by the scheduler itself */
	return 0;
}

SEC("struct_ops/ps_reset")
void BPF_PROG(ps_reset, struct Qdisc *sch)
{
	drain(sch);
}

SEC("struct_ops/ps_destroy")
void BPF_PROG(ps_destroy, struct Qdisc *sch)
{
	drain(sch);
}

SEC(".struct_ops.link")
struct Qdisc_ops pktsched = {
	.enqueue = (void *)ps_enqueue,
	.dequeue = (void *)ps_dequeue,
	.init    = (void *)ps_init,
	.reset   = (void *)ps_reset,
	.destroy = (void *)ps_destroy,
	.id      = "pktsched",
};
