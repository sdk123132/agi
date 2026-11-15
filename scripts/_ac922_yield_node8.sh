#!/bin/bash
# Yield NUMA node 8 (CPU 88-175) + all GPUs to the PCB project.
# Our exhaustive audit is re-pinned to node 0 (CPU 0-87) with 84 workers.
set -u
cd /home/debian/curiosity_v03/v013check

echo "== node0 memory =="
grep -E 'MemFree|MemTotal' /sys/devices/system/node/node0/meminfo
echo "== catboost in the pcb venv =="
/home/debian/.venvs/mbsim_venv/bin/python -c "import catboost,sys;print('catboost', catboost.__version__, sys.version.split()[0])" 2>&1 | tail -2

echo "== stop the current audit =="
pkill -f "l2real_exhaustive.py" && sleep 4
pgrep -fc "l2real_exhaustive.py" || echo "0 processes left"

echo "== relaunch pinned to node 0 =="
nohup numactl --cpunodebind=0 --preferred=0 python3 scripts/l2real_exhaustive.py --workers 84 \
  > results/exp_exhaustive_stdout_n0.log 2>&1 &
echo "pid=$!"
sleep 40
tail -n 3 results/exp_exhaustive_stdout_n0.log
echo "== affinity check of a worker =="
ps -eo pid,psr,cmd | grep l2real_exhaustive | grep -v grep | head -3
echo "== machine =="
uptime
