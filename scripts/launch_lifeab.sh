#!/bin/bash
# docs/101 lifelong carry-over ablation: which carried prior helps, which poisons.
# 2 conditions x 4 carry modes = 8 parallel jobs, 10 lives per trajectory.
cd /home/debian/curiosity_v03
for c in p_vision clean p_body p_hazard; do
  for m in full counts sigma cal; do
    nohup python3 scripts/curiosity_lifelong.py --mode full \
      --condition "$c" --lives 10 --carry-mode "$m" --tag "_ab" \
      > "results/lifeab_${c}_${m}.log" 2>&1 &
  done
done
wait
echo LIFEAB_ALL_DONE
