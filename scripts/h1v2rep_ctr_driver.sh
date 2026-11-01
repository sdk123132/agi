#!/bin/bash
# docs/61 C-TR arm: p_hazard only, seed-offset 210000, n 2250
# (seeds 210800-213049), GPU2 single card. Launched via nohup; this driver
# writes results/h1v2rep_ctr_driver.log so a poller can see start/end/rc.
set -u
cd /home/debian/agi_viability
OUT=results/neval_h1v2rep_ctr
if [ -e "$OUT" ]; then
  echo "REFUSING_EXISTING_OUTPUT=$OUT"
  exit 2
fi
export CUDA_VISIBLE_DEVICES=2
export PYTHONPATH=/home/debian/venv1cat/lib/python3.11/site-packages
export LD_LIBRARY_PATH=/home/debian/1cat-deps/lib:/usr/lib/llvm-14/lib
echo "CTR_START=$(date -Is)" >> results/h1v2rep_ctr_driver.log
./venv_std/bin/python scripts/neural_eval.py \
  --checkpoint results/neural_train_mlp_v5/life.json \
  --conditions p_hazard \
  --n 2250 \
  --seed-offset 210000 \
  --horizon 300 \
  --device cuda \
  --policy constraint \
  --proposal-source table_reflex \
  --memory-tau 150 \
  --trip-gate 2.0 \
  --out "$OUT" > results/h1v2rep_ctr_launch.log 2>&1
rc=$?
echo "CTR_END=$(date -Is) rc=$rc" >> results/h1v2rep_ctr_driver.log
exit "$rc"
