#!/bin/bash
# launch the exhaustive audit on ac922 (176 cores), detached
set -euo pipefail
cd /home/debian/curiosity_v03/v013check
mkdir -p results
rm -f results/l2real_exhaustive_progress.log
nohup python3 scripts/l2real_exhaustive.py --workers 160 \
  > results/exp_exhaustive_stdout.log 2>&1 &
echo "pid=$!"
sleep 45
tail -n 5 results/exp_exhaustive_stdout.log
ps -o pid,etime,pcpu,cmd -p "$!" | tail -n 2
