#!/bin/bash
# docs/64 (registered 2026-11-02T10:15): C-TR+AG arm, paired on the docs/62
# registered seeds. Runs ONLY the new AG arm for clean / p_dynamics / p_hazard
# (3 x 1100). Baselines C-TR / A' are reused from docs/62 §7.5.
set -u
cd /home/debian/agi_viability || exit 2
export PYTHONPATH=/home/debian/venv1cat/lib/python3.11/site-packages
export LD_LIBRARY_PATH=/home/debian/1cat-deps/lib:/usr/lib/llvm-14/lib
LOG=results/h1v2genag_driver.log
declare -A OFF=( [clean]=300000 [p_dynamics]=320000 [p_hazard]=340000 )

echo "AG_START=$(date -Is)" >> "$LOG"
for c in clean p_dynamics p_hazard; do
  out="results/h1v2genag_ctrag_$c"
  mkdir -p "$out"
  CUDA_VISIBLE_DEVICES=2 ./venv_std/bin/python scripts/neural_eval.py \
    --checkpoint results/neural_train_mlp_v5/life.json \
    --conditions "$c" --n 1100 --seed-offset "${OFF[$c]}" --horizon 300 --device cuda \
    --policy constraint --proposal-source table_reflex --memory-tau 150 --trip-gate 2.0 \
    --approach-gate --out "$out" > "results/h1v2genag_ctrag_${c}.log" 2>&1
  echo "AG_${c}_RC=$? $(date -Is)" >> "$LOG"
done
echo "AG_END=$(date -Is)" >> "$LOG"
