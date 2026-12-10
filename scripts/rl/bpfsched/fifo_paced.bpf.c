/* fifo.bpf.c — feasibility spike: a FIFO BPF qdisc ("bpf_fifo"), the pattern of the kernel selftest
 * tools/testing/selftests/bpf/progs/bpf_qdisc_fifo.c. One list, tail drop at sch->limit packets. */
#include "qdisc_common.h"

char _license[] SEC("license") = "GPL";

struct skb_node {
	struct sk_buff __kptr *skb;
	struct bpf_list_node node;
};

private(A) struct bpf_spin_lock q_lock;
private(A) struct bpf_list_head q_fifo __contains(skb_node, node);

/* counters readable from user space (bss map) */
u64 n_enq, n_deq, n_drop, n_throttle;
/* link model: non-preemptive link of rate_bps (wire bits/s, qdisc_pkt_len bytes); set through the .data map */
u64 rate_bps = 10000000;
u64 next_tx_ns;

SEC("struct_ops/bpf_fifo_enqueue")
int BPF_PROG(bpf_fifo_enqueue, struct sk_buff *skb, struct Qdisc *sch, struct bpf_sk_buff_ptr *to_free)
{
	struct skb_node *skbn;
	u32 len;

	if (sch->q.qlen >= sch->limit)
		goto drop;
	skbn = bpf_obj_new(typeof(*skbn));
	if (!skbn)
		goto drop;
	len = qdisc_pkt_len(skb);
	sch->q.qlen++;
	skb = bpf_kptr_xchg(&skbn->skb, skb);
	if (skb)
		bpf_qdisc_skb_drop(skb, to_free);
	bpf_spin_lock(&q_lock);
	bpf_list_push_back(&q_fifo, &skbn->node);
	bpf_spin_unlock(&q_lock);
	sch->qstats.backlog += len;
	__sync_fetch_and_add(&n_enq, 1);
	return NET_XMIT_SUCCESS;
drop:
	__sync_fetch_and_add(&n_drop, 1);
	bpf_qdisc_skb_drop(skb, to_free);
	return NET_XMIT_DROP;
}

SEC("struct_ops/bpf_fifo_dequeue")
struct sk_buff *BPF_PROG(bpf_fifo_dequeue, struct Qdisc *sch)
{
	struct bpf_list_node *node;
	struct sk_buff *skb = NULL;
	struct skb_node *skbn;

	u64 now = bpf_ktime_get_ns();

	if (now < next_tx_ns) {                       /* link busy: wake up when it is free */
		__sync_fetch_and_add(&n_throttle, 1);
		bpf_qdisc_watchdog_schedule(sch, next_tx_ns, 0);
		return NULL;
	}
	bpf_spin_lock(&q_lock);
	node = bpf_list_pop_front(&q_fifo);
	bpf_spin_unlock(&q_lock);
	if (!node)
		return NULL;
	skbn = container_of(node, struct skb_node, node);
	skb = bpf_kptr_xchg(&skbn->skb, skb);
	bpf_obj_drop(skbn);
	if (!skb)
		return NULL;
	sch->qstats.backlog -= qdisc_pkt_len(skb);
	if (rate_bps) {
		u64 start = next_tx_ns > now ? next_tx_ns : now;
		next_tx_ns = start + (u64)qdisc_pkt_len(skb) * 8ULL * 1000000000ULL / rate_bps;
	}
	bpf_qdisc_bstats_update(sch, skb);
	sch->q.qlen--;
	__sync_fetch_and_add(&n_deq, 1);
	return skb;
}

SEC("struct_ops/bpf_fifo_init")
int BPF_PROG(bpf_fifo_init, struct Qdisc *sch, struct nlattr *opt, struct netlink_ext_ack *extack)
{
	sch->limit = 1000;
	return 0;
}

SEC("struct_ops/bpf_fifo_reset")
void BPF_PROG(bpf_fifo_reset, struct Qdisc *sch)
{
	struct bpf_list_node *node;
	struct skb_node *skbn;
	int i;

	bpf_for(i, 0, sch->q.qlen) {
		struct sk_buff *skb = NULL;

		bpf_spin_lock(&q_lock);
		node = bpf_list_pop_front(&q_fifo);
		bpf_spin_unlock(&q_lock);
		if (!node)
			break;
		skbn = container_of(node, struct skb_node, node);
		skb = bpf_kptr_xchg(&skbn->skb, skb);
		if (skb)
			bpf_kfree_skb(skb);
		bpf_obj_drop(skbn);
	}
	sch->q.qlen = 0;
}

SEC("struct_ops")
void BPF_PROG(bpf_fifo_destroy, struct Qdisc *sch)
{
}

SEC(".struct_ops.link")
struct Qdisc_ops fifop = {
	.enqueue = (void *)bpf_fifo_enqueue,
	.dequeue = (void *)bpf_fifo_dequeue,
	.init    = (void *)bpf_fifo_init,
	.reset   = (void *)bpf_fifo_reset,
	.destroy = (void *)bpf_fifo_destroy,
	.id      = "bpf_fifop",
};
