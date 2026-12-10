#!/bin/sh
# build.sh — the pktsched BPF qdisc and its static user-space tools (needs clang, llvm, libbpf-dev, gcc).
#   vmlinux.h is the running kernel's BTF: bpftool btf dump file /sys/kernel/btf/vmlinux format c > vmlinux.h
set -e
cd "$(dirname "$0")"
clang -O2 -g -target bpf -D__TARGET_ARCH_x86 -D__BPF__ -I. -c pktsched.bpf.c -o pktsched.bpf.o
gcc -O2 -static -o loader loader.c -lbpf -lelf -lz -lzstd
gcc -O2 -static -o psctl psctl.c -lbpf -lelf -lz -lzstd
sha256sum pktsched.bpf.o | cut -c1-16
