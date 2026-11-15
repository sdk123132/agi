#!/bin/bash
for n in 0 8; do
  node=/sys/devices/system/node/node$n/meminfo
  total=$(awk '/MemTotal/ {print int($4/1024)}' "$node")
  free=$(awk '/MemFree/ {print int($4/1024)}' "$node")
  echo "node$n total=${total}MB free=${free}MB"
done
ps -eo rss -C python3 | awk '{s+=$1;n++} END {if(n>0) printf "python procs=%d avgRSS=%dMB total=%.1fGB\n", n, s/n/1024, s/1048576}'
free -m | head -3
echo "--- my run ---"
tail -n 2 /home/debian/curiosity_v03/v013check/results/exp_exhaustive_stdout_n0.log
