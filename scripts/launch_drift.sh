#!/bin/bash
# docs/102 drift experiment: 3 conditions in parallel on the server.
cd /home/debian/curiosity_v03
for c in clean p_vision p_hazard; do
  nohup python3 scripts/curiosity_drift.py --mode full \
    --condition "$c" --lives 8 --tag "_v1" \
    > "results/drift_$c.log" 2>&1 &
  echo "LAUNCHED drift $c pid=$!"
done
wait
echo DRIFT_ALL_DONE
