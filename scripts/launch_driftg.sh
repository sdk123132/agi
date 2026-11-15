#!/bin/bash
# docs/102 gentle drift: 3 conditions in parallel, 12 lives, -1 resource/gen.
cd /home/debian/curiosity_v03
for c in clean p_vision p_hazard; do
  nohup python3 scripts/curiosity_drift.py --mode full \
    --condition "$c" --lives 12 --drop 1 --tag _gentle \
    > "results/driftg_$c.log" 2>&1 &
  echo "LAUNCHED driftg $c pid=$!"
done
wait
echo DRIFTG_ALL_DONE
