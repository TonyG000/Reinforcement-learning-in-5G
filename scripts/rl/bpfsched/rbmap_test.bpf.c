#include "qdisc_common.h"
char _license[] SEC("license") = "GPL";
struct pnode { struct sk_buff __kptr *skb; struct bpf_rb_node rb; u64 key; u32 len; };
struct qroot { struct bpf_spin_lock lock; struct bpf_rb_root root __contains(pnode, rb); };
struct { __uint(type, BPF_MAP_TYPE_ARRAY); __uint(max_entries, 4); __type(key, u32); __type(value, struct qroot); } qroots SEC(".maps");
static bool less(struct bpf_rb_node *a, const struct bpf_rb_node *b)
{ struct pnode *x = container_of(a, struct pnode, rb); const struct pnode *y = container_of(b, struct pnode, rb); return x->key < y->key; }
u64 n_enq;
SEC("struct_ops/t_enqueue")
int BPF_PROG(t_enqueue, struct sk_buff *skb, struct Qdisc *sch, struct bpf_sk_buff_ptr *to_free)
{
	u32 qi = skb->mark & 3; struct qroot *qr = bpf_map_lookup_elem(&qroots, &qi); struct pnode *n;
	if (!qr) goto drop;
	n = bpf_obj_new(typeof(*n)); if (!n) goto drop;
	n->key = bpf_ktime_get_ns(); n->len = qdisc_pkt_len(skb);
	skb = bpf_kptr_xchg(&n->skb, skb); if (skb) bpf_qdisc_skb_drop(skb, to_free);
	bpf_spin_lock(&qr->lock); bpf_rbtree_add(&qr->root, &n->rb, less); bpf_spin_unlock(&qr->lock);
	sch->q.qlen++; n_enq++; return NET_XMIT_SUCCESS;
drop:	bpf_qdisc_skb_drop(skb, to_free); return NET_XMIT_DROP;
}
SEC("struct_ops/t_dequeue")
struct sk_buff *BPF_PROG(t_dequeue, struct Qdisc *sch)
{
	struct sk_buff *skb = NULL; struct bpf_rb_node *f; struct pnode *n; u32 i;
	bpf_for(i, 0, 4) {
		struct qroot *qr = bpf_map_lookup_elem(&qroots, &i); if (!qr) continue;
		bpf_spin_lock(&qr->lock); f = bpf_rbtree_first(&qr->root);
		if (!f) { bpf_spin_unlock(&qr->lock); continue; }
		f = bpf_rbtree_remove(&qr->root, f); bpf_spin_unlock(&qr->lock);
		if (!f) continue;
		n = container_of(f, struct pnode, rb); skb = bpf_kptr_xchg(&n->skb, skb); bpf_obj_drop(n);
		if (skb) { sch->q.qlen--; bpf_qdisc_bstats_update(sch, skb); return skb; }
	}
	return NULL;
}
SEC("struct_ops/t_init") int BPF_PROG(t_init, struct Qdisc *sch, struct nlattr *opt, struct netlink_ext_ack *e) { sch->limit = 1000; return 0; }
SEC("struct_ops/t_reset") void BPF_PROG(t_reset, struct Qdisc *sch) { }
SEC("struct_ops") void BPF_PROG(t_destroy, struct Qdisc *sch) { }
SEC(".struct_ops.link") struct Qdisc_ops rbt = { .enqueue = (void *)t_enqueue, .dequeue = (void *)t_dequeue, .init = (void *)t_init, .reset = (void *)t_reset, .destroy = (void *)t_destroy, .id = "bpf_rbt" };
