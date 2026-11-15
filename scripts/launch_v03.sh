#!/bin/bash
# docs/101 v0.3 verdict sweep: 7 conditions in parallel, curiosity arm only
# (reflex/mem_scan/oracle arms are version-independent and already recorded
#  in the local v0.2 full run). Each job = 80 registered seeds.
cd /home/debian/curiosity_v03
for c in clean p_resource_layout p_dynamics p_vision p_hazard p_body p_scarcity; do
  nohup python3 scripts/curiosity_exploration.py --mode full \
    --conditions "$c" --arms curiosity --tag "v03_$c" \
    > "results/v03_$c.log" 2>&1 &
  echo "LAUNCHED $c pid=$!"
done
wait
echo ALL_DONE
