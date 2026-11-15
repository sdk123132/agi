#!/bin/bash
# Second worker process on NUMA node 8 (CPU 88-175) for the independent band only.
# The node-0 process keeps doing the registered band; the two touch different
# npz files, so nothing races.
set -u
cd /home/debian/curiosity_v03/v013check

echo "== node8 before =="
grep -E 'MemFree' /sys/devices/system/node/node8/meminfo

nohup numactl --cpunodebind=8 --preferred=8 \
  python3 scripts/l2real_exhaustive.py --workers 84 --stages ind:source,ind:same_density \
  > results/exp_exhaustive_n8.log 2>&1 &
echo "pid=$!"
sleep 45
tail -n 4 results/exp_exhaustive_n8.log
echo "== affinity (psr should be 88-175 for n8 workers) =="
ps -eo pid,psr,pcpu,cmd | grep l2real_exhaustive | grep -v grep | head -5
echo "== machine =="
uptime; free -m | sed -n 2p
