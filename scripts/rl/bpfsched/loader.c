/* loader.c — load a BPF qdisc object, register its struct_ops, and pin the link so the qdisc type stays registered
 * after the loader exits. Statically linked (libbpf/libelf/libz), so it runs in the UPF container as is.
 *
 *   loader load <obj.bpf.o> <struct_ops map name> <pin dir>   register + pin link (and pin the .bss map as <pin>/bss)
 *   loader unload <pin dir>                                    remove the pins -> the qdisc type is unregistered
 */
#include <errno.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/mount.h>
#include <sys/stat.h>
#include <unistd.h>
#include <bpf/libbpf.h>
#include <bpf/bpf.h>

static int ensure_bpffs(void)
{
	struct stat st;
	if (stat("/sys/fs/bpf", &st) != 0)
		mkdir("/sys/fs/bpf", 0700);
	/* mounting twice fails with EBUSY, which is fine */
	if (mount("bpf", "/sys/fs/bpf", "bpf", 0, NULL) != 0 && errno != EBUSY)
		return -errno;
	return 0;
}

int main(int argc, char **argv)
{
	char path[512];
	if (argc >= 3 && !strcmp(argv[1], "unload")) {
		snprintf(path, sizeof(path), "%s/link", argv[2]); unlink(path);
		snprintf(path, sizeof(path), "rm -rf '%s'", argv[2]);
		if (system(path)) {}
		printf("unloaded %s\n", argv[2]);
		return 0;
	}
	if (argc < 5 || strcmp(argv[1], "load")) {
		fprintf(stderr, "usage: %s load <obj> <struct_ops map> <pin dir> | unload <pin dir>\n", argv[0]);
		return 2;
	}
	libbpf_set_strict_mode(LIBBPF_STRICT_ALL);
	ensure_bpffs();
	struct bpf_object *obj = bpf_object__open_file(argv[2], NULL);
	if (!obj) { fprintf(stderr, "open failed: %s\n", strerror(errno)); return 1; }
	int err = bpf_object__load(obj);
	if (err) { fprintf(stderr, "load failed: %d (%s)\n", err, strerror(-err)); return 1; }
	struct bpf_map *ops = bpf_object__find_map_by_name(obj, argv[3]);
	if (!ops) { fprintf(stderr, "struct_ops map %s not found\n", argv[3]); return 1; }
	struct bpf_link *link = bpf_map__attach_struct_ops(ops);
	if (!link) { fprintf(stderr, "attach_struct_ops failed: %s\n", strerror(errno)); return 1; }
	mkdir(argv[4], 0700);
	snprintf(path, sizeof(path), "%s/link", argv[4]);
	err = bpf_link__pin(link, path);
	if (err) { fprintf(stderr, "pin link failed: %d\n", err); return 1; }
	snprintf(path, sizeof(path), "%s/maps", argv[4]);
	mkdir(path, 0700);
	err = bpf_object__pin_maps(obj, path);
	if (err) { fprintf(stderr, "pin maps failed: %d\n", err); return 1; }
	printf("registered %s, pinned under %s\n", argv[3], argv[4]);
	return 0;
}
