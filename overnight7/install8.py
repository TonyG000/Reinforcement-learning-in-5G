#!/usr/bin/env python3
"""Load the eight-class scheduler (scripts/rl/bpfsched, PS_NCLS 8) into the UPF pod with the runner's own install routine
(copies loader, psctl and the object; registers the qdisc type; any earlier pktsched is detached first), then set and
read back an eight-class configuration to prove the verifier accepted the program and psctl parses eight-entry arrays.
Usage: python3 overnight7/install8.py"""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, os.path.join(ROOT, "scripts", "rl"))
import ps_testbed as P                                             # noqa: E402

upf = P.pod("open5gs-upf2")
print("pod", upf)
print(P.install(upf))
PIN = P.PIN
script = (f"/tmp/psctl {PIN} reset\n"
          f"/tmp/psctl {PIN} cfg rate_bps=20000000 pdb_ns=15000000,20000000,20000000,30000000,60000000,60000000,20000000,300000000 "
          f"nq=1,1,1,1,1,1,1,1 sp_order=0,1,2,3,4,5,6,7 wfq_w=100,50,40,30,20,10,10,5 qlimit=8,8,8,8,8,8,8,8 latency_mask=127\n"
          f"/tmp/psctl {PIN} flow 7 6 500000\n"
          f"/tmp/psctl {PIN} cfgshow\n"
          f"/tmp/psctl {PIN} stats | head -c 600\n")
print(P.upf_sh(upf, script)[:2500])
