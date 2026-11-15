#!/bin/bash
# docs/69: C-TR+AG+ (persistent approach + hazard guard) on p_dynamics/clean/p_hazard,
# paired on the docs/62 seeds. Only the AG+ arm is newly run (3 x 1100).
set -u
cd /home/debian/agi_viability || exit 2
export PYTHONPATH=/home/debian/venv1cat/lib/python3.11/site-packages
export LD_LIBRARY_PATH=/home/debian/1cat-deps/lib:/usr/lib/llvm-14/lib
LOG=results/h1v2genagplus_driver.log
declare -A OFF=( [clean]=300000 [p_dynamics]=320000 [p_hazard]=340000 )
echo "AGP_START=$(date -Is)" >> "$LOG"
for c in p_dynamics clean p_hazard; do
  out="results/h1v2genagplus_$c"
  mkdir -p "$out"
  CUDA_VISIBLE_DEVICES=2 ./venv_std/bin/python scripts/neural_eval.py \
    --checkpoint results/neural_train_mlp_v5/life.json \
    --conditions "$c" --n 1100 --seed-offset "${OFF[$c]}" --horizon 300 --device cuda \
    --policy constraint --proposal-source table_reflex --memory-tau 150 --trip-gate 2.0 \
    --approach-gate --approach-gate-mode always \
    --out "$out" > "results/h1v2genagplus_${c}.log" 2>&1
  echo "AGP_${c}_RC=$? $(date -Is)" >> "$LOG"
done
echo "AGP_END=$(date -Is)" >> "$LOG"
