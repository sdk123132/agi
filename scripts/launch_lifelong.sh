#!/bin/bash
# docs/101 lifelong carry-over: 4 conditions in parallel on the server.
# 10 lives per trajectory -> 8 independent trajectories per condition (band of 80).
cd /home/debian/curiosity_v03
for c in clean p_vision p_resource_layout p_dynamics; do
  nohup python3 scripts/curiosity_lifelong.py --mode full \
    --condition "$c" --lives 10 --tag "_v07" \
    > "results/lifelong_$c.log" 2>&1 &
  echo "LAUNCHED lifelong $c pid=$!"
done
wait
echo LIFELONG_ALL_DONE
