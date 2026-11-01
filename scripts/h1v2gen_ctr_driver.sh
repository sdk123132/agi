#!/bin/bash
# docs/62 C-TR arm, seven-condition generalization: neural_eval per condition,
# n 1100, docs/62 §2 offsets (SEGMENT COLUMN AUTHORITATIVE -- p_scarcity uses
# 320500 = 370500 - 50000 so the consumed seeds are the registered
# 370500-371599; see results/h1v2gen_seed_check.json), GPU2 single card,
# sequential. Launched via nohup/setsid; writes results/h1v2gen_ctr_driver.log.
set -u
cd /home/debian/agi_viability
OUTBASE=results
LOG=results/h1v2gen_ctr_driver.log
declare -A OFFSET=(
  [clean]=300000
  [p_resource_layout]=310000
  [p_dynamics]=320000
  [p_vision]=330000
  [p_hazard]=340000
  [p_body]=350000
  [p_scarcity]=320500
)
export CUDA_VISIBLE_DEVICES=2
export PYTHONPATH=/home/debian/venv1cat/lib/python3.11/site-packages
export LD_LIBRARY_PATH=/home/debian/1cat-deps/lib:/usr/lib/llvm-14/lib
echo "CTR_H1V2GEN_START=$(date -Is)" >> "$LOG"
for c in clean p_resource_layout p_dynamics p_vision p_hazard p_body p_scarcity; do
  OUT="results/h1v2gen_ctr_${c}"
  if [ -f "$OUT/summary.json" ]; then
    echo "CTR_SKIP_${c}: summary exists" >> "$LOG"
    continue
  fi
  mkdir -p "$OUT"
  ./venv_std/bin/python scripts/neural_eval.py \
    --checkpoint results/neural_train_mlp_v5/life.json \
    --conditions "$c" \
    --n 1100 \
    --seed-offset "${OFFSET[$c]}" \
    --horizon 300 \
    --device cuda \
    --policy constraint \
    --proposal-source table_reflex \
    --memory-tau 150 \
    --trip-gate 2.0 \
    --out "$OUT" > "results/h1v2gen_ctr_${c}_launch.log" 2>&1
  echo "CTR_${c}_RC=$? $(date -Is)" >> "$LOG"
done
echo "CTR_H1V2GEN_END=$(date -Is)" >> "$LOG"
