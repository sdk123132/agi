#!/bin/bash
# docs/102 v0.10: budget-aware planning (life-in-steps objective). 7 parallel.
cd /home/debian/curiosity_v03
for c in clean p_resource_layout p_dynamics p_vision p_hazard p_body p_scarcity; do
  nohup python3 scripts/curiosity_exploration.py --mode full \
    --conditions "$c" --arms curiosity --plan --tag "v10_$c" \
    > "results/v10_$c.log" 2>&1 &
  echo "LAUNCHED v10 $c pid=$!"
done
wait
echo V10_ALL_DONE
