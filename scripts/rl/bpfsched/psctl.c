/* psctl.c — control tool for the pktsched BPF qdisc, working on the maps pinned by `loader load ... <pin dir>`.
 * Statically linked, runs in the UPF container. Semantics: results/pktsched/SPEC.md.
 *
 *   psctl <pin dir> cfg key=value ...          set ps_cfg fields (arrays: key=v0,v1,v2 or key.i=v)
 *   psctl <pin dir> cfgshow                    print ps_cfg as JSON
 *   psctl <pin dir> flow <id> <class> <gfbr_bps>  flow id (= skb mark) -> class; GFBR for EDF-VC deadlines
 *   psctl <pin dir> bucket <index> <cir_bps> <cbs_bytes>   PCF interface set_bucket: one bucket in place
 *                                              (index: flow f = f, class c = 64 + c, link = 67); tokens are kept,
 *                                              capped at the new depth
 *   psctl <pin dir> reset                      zero runtime state, counters, the bss globals and every bucket;
 *                                              only while the qdisc is empty (detached)
 *   psctl <pin dir> stats                      counters (per class, per flow), queue lengths, globals as JSON
 *   psctl <pin dir> audit <out file> <seconds> copy audit records (struct ps_ev, raw) from the ring buffer to a file
 */
#include <dirent.h>
#include <errno.h>
#include <signal.h>
#include <stddef.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <time.h>
#include <unistd.h>
#include <bpf/bpf.h>
#include <bpf/libbpf.h>
#include "pktsched_shared.h"

static const char *pin;

static int map_fd(const char *name)
{
	char p[512];
	int fd;

	snprintf(p, sizeof(p), "%s/maps/%s", pin, name);
	fd = bpf_obj_get(p);
	if (fd < 0) {
		fprintf(stderr, "cannot open map %s: %s\n", p, strerror(errno));
		exit(1);
	}
	return fd;
}

/* the .bss map is pinned under a libbpf-generated name ending in ".bss" or "_bss" (pin names replace dots) */
static int bss_fd(void)
{
	char p[512], d[512];
	struct dirent *e;
	DIR *dir;

	snprintf(d, sizeof(d), "%s/maps", pin);
	dir = opendir(d);
	if (!dir)
		return -1;
	while ((e = readdir(dir))) {
		size_t n = strlen(e->d_name);
		if (n > 4 && (!strcmp(e->d_name + n - 4, ".bss") || !strcmp(e->d_name + n - 4, "_bss"))) {
			snprintf(p, sizeof(p), "%s/%s", d, e->d_name);
			closedir(dir);
			return bpf_obj_get(p);
		}
	}
	closedir(dir);
	return -1;
}

struct field { const char *name; size_t off; int sz; int n; };   /* sz 8 or 4 bytes, n elements */
#define F64(f) { #f, offsetof(struct ps_cfg, f), 8, 1 }
#define F32(f) { #f, offsetof(struct ps_cfg, f), 4, 1 }
#define A64(f, k) { #f, offsetof(struct ps_cfg, f), 8, k }
#define A32(f, k) { #f, offsetof(struct ps_cfg, f), 4, k }
static const struct field fields[] = {
	F64(rate_bps), F64(credit_ns), A64(pdb_ns, PS_NCLS), A64(wfq_w, PS_NCLS), F64(codel_target_ns),
	F64(codel_interval_ns), F64(lew_tau_ns), F64(lew_floor_Bps), F64(send_base_ns), A32(nq, PS_NCLS), A32(qlimit, PS_NCLS),
	A32(climit, PS_NCLS),
	A32(sp_order, PS_NCLS), A32(wrr_quantum, PS_NQ), F32(dispatch), F32(gran), F32(order), F32(addons), F32(inner),
	F32(outer), F32(tb), F32(latency_mask), F32(red_minth_pct), F32(red_maxth_pct), F32(red_maxp_milli),
	F32(red_wq_shift), F32(audit),
};
#define NFIELDS (sizeof(fields) / sizeof(fields[0]))

static void put(void *base, const struct field *f, int i, unsigned long long v)
{
	char *p = (char *)base + f->off + (size_t)i * f->sz;
	if (f->sz == 8)
		*(u64 *)p = v;
	else
		*(u32 *)p = (u32)v;
}

static unsigned long long get(const void *base, const struct field *f, int i)
{
	const char *p = (const char *)base + f->off + (size_t)i * f->sz;
	return f->sz == 8 ? *(const u64 *)p : *(const u32 *)p;
}

static int set_kv(struct ps_cfg *c, const char *kv)
{
	char key[64], *val, *dot, *tok, buf[512];
	int idx = -1;
	size_t i;

	snprintf(buf, sizeof(buf), "%s", kv);
	val = strchr(buf, '=');
	if (!val)
		return -1;
	*val++ = 0;
	snprintf(key, sizeof(key), "%s", buf);
	dot = strchr(key, '.');
	if (dot) {
		*dot = 0;
		idx = atoi(dot + 1);
	}
	for (i = 0; i < NFIELDS; i++) {
		const struct field *f = &fields[i];
		if (strcmp(f->name, key))
			continue;
		if (idx >= 0) {
			if (idx >= f->n)
				return -1;
			put(c, f, idx, strtoull(val, NULL, 0));
			return 0;
		}
		int k = 0;
		for (tok = strtok(val, ","); tok && k < f->n; tok = strtok(NULL, ","), k++)
			put(c, f, k, strtoull(tok, NULL, 0));
		if (f->n > 1 && k == 1)               /* one value for an array = every element */
			for (; k < f->n; k++)
				put(c, f, k, get(c, f, 0));
		return 0;
	}
	return -1;
}

static void show_cfg(const struct ps_cfg *c)
{
	size_t i;
	int k;

	printf("{");
	for (i = 0; i < NFIELDS; i++) {
		const struct field *f = &fields[i];
		printf("%s\"%s\": ", i ? ", " : "", f->name);
		if (f->n == 1)
			printf("%llu", get(c, f, 0));
		else {
			printf("[");
			for (k = 0; k < f->n; k++)
				printf("%s%llu", k ? ", " : "", get(c, f, k));
			printf("]");
		}
	}
	printf("}\n");
}

static void print_cnt(const struct ps_cnt *x)
{
	printf("{\"enq_p\": %llu, \"enq_b\": %llu, \"deq_p\": %llu, \"deq_b\": %llu, \"late_p\": %llu, "
	       "\"drop_tb\": %llu, \"drop_buf\": %llu, \"drop_red\": %llu, \"drop_codel\": %llu, \"drop_dl\": %llu, \"ooo_p\": %llu}",
	       (unsigned long long)x->enq_p, (unsigned long long)x->enq_b, (unsigned long long)x->deq_p,
	       (unsigned long long)x->deq_b, (unsigned long long)x->late_p, (unsigned long long)x->drop[DROP_TB],
	       (unsigned long long)x->drop[DROP_BUF], (unsigned long long)x->drop[DROP_RED],
	       (unsigned long long)x->drop[DROP_CODEL], (unsigned long long)x->drop[DROP_DL], (unsigned long long)x->ooo_p);
}

static volatile int stop_flag;
static FILE *audit_out;
static unsigned long long audit_n;

static int on_ev(void *ctx, void *data, size_t sz)
{
	if (sz != sizeof(struct ps_ev))
		return 0;
	fwrite(data, sz, 1, audit_out);
	audit_n++;
	return 0;
}

static void on_sig(int s) { (void)s; stop_flag = 1; }

int main(int argc, char **argv)
{
	u32 zero = 0;

	if (argc < 3) {
		fprintf(stderr, "usage: psctl <pin dir> cfg|cfgshow|flow|bucket|reset|stats|audit|progstats ...\n");
		return 2;
	}
	pin = argv[1];
	const char *cmd = argv[2];

	/* progstats (2026-10-13, read-only): run count and total run time of every loaded BPF program whose name starts with
	 * "ps_" (the qdisc's struct_ops programs). Needs kernel.bpf_stats_enabled=1; used for the processing-cost metric. */
	if (!strcmp(cmd, "progstats")) {
		__u32 id = 0;
		while (!bpf_prog_get_next_id(id, &id)) {
			int fd = bpf_prog_get_fd_by_id(id);
			if (fd < 0)
				continue;
			struct bpf_prog_info info = {};
			__u32 len = sizeof(info);
			if (!bpf_obj_get_info_by_fd(fd, &info, &len) && !strncmp(info.name, "ps_", 3))
				printf("%u %s %llu %llu\n", id, info.name, (unsigned long long)info.run_cnt,
				       (unsigned long long)info.run_time_ns);
			close(fd);
		}
		return 0;
	}

	if (!strcmp(cmd, "cfg") || !strcmp(cmd, "cfgshow")) {
		int fd = map_fd("cfgmap");
		struct ps_cfg c;
		if (bpf_map_lookup_elem(fd, &zero, &c)) { perror("lookup cfg"); return 1; }
		if (!strcmp(cmd, "cfgshow")) { show_cfg(&c); return 0; }
		for (int i = 3; i < argc; i++)
			if (set_kv(&c, argv[i])) { fprintf(stderr, "bad setting: %s\n", argv[i]); return 1; }
		if (bpf_map_update_elem(fd, &zero, &c, BPF_ANY)) { perror("update cfg"); return 1; }
		return 0;
	}
	if (!strcmp(cmd, "flow") && argc == 6) {
		int fd = map_fd("flows");
		u32 id = strtoul(argv[3], NULL, 0);
		struct ps_flow f = { .gfbr_bps = strtoull(argv[5], NULL, 0), .valid = 1, .cls = strtoul(argv[4], NULL, 0) };
		if (id >= PS_MAXFLOW || f.cls >= PS_NCLS) { fprintf(stderr, "flow id < %d, class < %d\n", PS_MAXFLOW, PS_NCLS); return 1; }
		if (bpf_map_update_elem(fd, &id, &f, BPF_ANY)) { perror("update flow"); return 1; }
		return 0;
	}
	if (!strcmp(cmd, "bucket") && argc == 6) {
		int fd = map_fd("buckets");
		u32 idx = strtoul(argv[3], NULL, 0);
		struct ps_bucket b;
		if (idx >= PS_NBKT) { fprintf(stderr, "bucket index < %d\n", PS_NBKT); return 1; }
		if (bpf_map_lookup_elem(fd, &idx, &b)) { perror("lookup bucket"); return 1; }
		b.cir_bps = strtoull(argv[4], NULL, 0);
		b.cbs_bytes = strtoull(argv[5], NULL, 0);
		if (b.tokens > b.cbs_bytes * 1000000000ULL)
			b.tokens = b.cbs_bytes * 1000000000ULL;
		if (bpf_map_update_elem(fd, &idx, &b, BPF_ANY)) { perror("update bucket"); return 1; }
		return 0;
	}
	if (!strcmp(cmd, "reset")) {
		int fr = map_fd("rtmap"), fc = map_fd("cnts"), fb = map_fd("buckets");
		struct ps_rt *rt = calloc(1, sizeof(*rt));
		struct ps_cnt z = {0};
		for (int i = 0; i < PS_MAXFLOW; i++)
			rt->flow_q[i] = PS_NOQ;
		if (bpf_map_update_elem(fr, &zero, rt, BPF_ANY)) { perror("reset rt"); return 1; }
		for (u32 i = 0; i < PS_NCNT; i++)
			bpf_map_update_elem(fc, &i, &z, BPF_ANY);
		for (u32 i = 0; i < PS_NBKT; i++) {           /* no bucket anywhere; set_bucket afterwards configures them */
			struct ps_bucket b = {0};                 /* last_ns 0: the first packet sees a huge gap -> bucket full */
			bpf_map_update_elem(fb, &i, &b, BPF_ANY);
		}
		int fbss = bss_fd();
		if (fbss >= 0) {                          /* .bss: ev_lost, n_watchdog, n_nostat (u64 each) */
			struct bpf_map_info info = {0};
			u32 il = sizeof(info);
			bpf_obj_get_info_by_fd(fbss, &info, &il);
			void *zb = calloc(1, info.value_size);
			bpf_map_update_elem(fbss, &zero, zb, BPF_ANY);
		}
		free(rt);
		return 0;
	}
	if (!strcmp(cmd, "stats")) {
		int fr = map_fd("rtmap"), fc = map_fd("cnts");
		struct ps_rt *rt = calloc(1, sizeof(*rt));
		struct ps_cnt x;
		if (bpf_map_lookup_elem(fr, &zero, rt)) { perror("lookup rt"); return 1; }
		struct timespec ts;
		clock_gettime(CLOCK_MONOTONIC, &ts);
		printf("{\"mono_ns\": %llu, \"class\": [", (unsigned long long)ts.tv_sec * 1000000000ULL + ts.tv_nsec);
		for (u32 i = 0; i < PS_NCLS; i++) {
			memset(&x, 0, sizeof(x));
			bpf_map_lookup_elem(fc, &i, &x);
			printf("%s", i ? ", " : "");
			print_cnt(&x);
		}
		printf("], \"flow\": {");
		int first = 1;
		for (u32 f = 0; f < PS_MAXFLOW; f++) {
			u32 i = PS_NCLS + f;
			memset(&x, 0, sizeof(x));
			bpf_map_lookup_elem(fc, &i, &x);
			if (!x.enq_p)
				continue;
			printf("%s\"%u\": ", first ? "" : ", ", f);
			print_cnt(&x);
			first = 0;
		}
		printf("}, \"qlen_p\": [");
		for (int q = 0; q < PS_NQ; q++)
			printf("%s%u", q ? ", " : "", rt->q[q].len_p);
		printf("], \"qlen_b\": [");
		for (int q = 0; q < PS_NQ; q++)
			printf("%s%llu", q ? ", " : "", (unsigned long long)rt->q[q].len_b);
		printf("], \"flow_q\": [");
		for (int q = 0; q < PS_MAXFLOW; q++)
			printf("%s%d", q ? ", " : "", rt->flow_q[q] == PS_NOQ ? -1 : (int)rt->flow_q[q]);
		printf("], \"V\": %llu, \"seq\": %llu", (unsigned long long)rt->V, (unsigned long long)rt->seq);
		int fbss = bss_fd();
		struct ps_glob g = {0};
		if (fbss >= 0)
			bpf_map_lookup_elem(fbss, &zero, &g);
		printf(", \"ev_lost\": %llu, \"n_watchdog\": %llu, \"n_nostat\": %llu, \"n_sendmiss\": %llu}\n", (unsigned long long)g.ev_lost,
		       (unsigned long long)g.n_watchdog, (unsigned long long)g.n_nostat, (unsigned long long)g.n_sendmiss);
		free(rt);
		return 0;
	}
	if (!strcmp(cmd, "audit") && argc == 5) {
		int fd = map_fd("audit_rb");
		audit_out = fopen(argv[3], "wb");
		if (!audit_out) { perror("open out"); return 1; }
		struct ring_buffer *rb = ring_buffer__new(fd, on_ev, NULL, NULL);
		if (!rb) { perror("ring_buffer__new"); return 1; }
		signal(SIGINT, on_sig);
		signal(SIGTERM, on_sig);
		double secs = atof(argv[4]);
		struct timespec t0, t;
		clock_gettime(CLOCK_MONOTONIC, &t0);
		while (!stop_flag) {
			ring_buffer__poll(rb, 100);
			clock_gettime(CLOCK_MONOTONIC, &t);
			if ((t.tv_sec - t0.tv_sec) + (t.tv_nsec - t0.tv_nsec) / 1e9 >= secs)
				break;
		}
		ring_buffer__consume(rb);                     /* whatever is left */
		ring_buffer__free(rb);
		fclose(audit_out);
		printf("{\"records\": %llu, \"record_size\": %zu}\n", audit_n, sizeof(struct ps_ev));
		return 0;
	}
	fprintf(stderr, "unknown or malformed command\n");
	return 2;
}
