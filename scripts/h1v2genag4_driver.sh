#!/bin/bash
# docs/67 exploratory: C-TR+AG on the remaining four conditions, paired on the
# docs/62 seeds. Only the AG arm is newly run (4 x 1100).
set -u
cd /home/debian/agi_viability || exit 2
export PYTHONPATH=/home/debian/venv1cat/lib/python3.11/site-packages
export LD_LIBRARY_PATH=/home/debian/1cat-deps/lib:/usr/lib/llvm-14/lib
LOG=results/h1v2genag4_driver.log
declare -A OFF=( [p_resource_layout]=310000 [p_vision]=330000 [p_body]=350000 [p_scarcity]=370000 )
echo "AG4_START=$(date -Is)" >> "$LOG"
for c in p_resource_layout p_vision p_body p_scarcity; do
  out="results/h1v2genag_ctrag_$c"
  mkdir -p "$out"
  CUDA_VISIBLE_DEVICES=2 ./venv_std/bin/python scripts/neural_eval.py \
    --checkpoint results/neural_train_mlp_v5/life.json \
    --conditions "$c" --n 1100 --seed-offset "${OFF[$c]}" --horizon 300 --device cuda \
    --policy constraint --proposal-source table_reflex --memory-tau 150 --trip-gate 2.0 \
    --approach-gate --out "$out" > "results/h1v2genag_ctrag_${c}.log" 2>&1
  echo "AG4_${c}_RC=$? $(date -Is)" >> "$LOG"
done
echo "AG4_END=$(date -Is)" >> "$LOG"
