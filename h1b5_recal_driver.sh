#!/bin/bash
# docs/48 §5 next-testable-hypothesis pilot (H1c candidate): trip-economics
# recalibration of memory-guided foraging. 5 memory-source recal arms
# (walk_cost_per_unit x trip_gate) + A'/B table_reflex references, all
# eval-only on the v0.5 mlp_v5 checkpoint, condition p_dynamics, n=80,
# horizon 300, policy constraint, seed-offset 978000 (dev band 978600-978679;
# zero registered-band consumption; disjoint from the consumed 977000 band).
# Sequential runs, one log line per eval with its RC and end timestamp.
set -u
cd ~/agi_viability
export PYTHONPATH=/home/debian/venv1cat/lib/python3.11/site-packages
export LD_LIBRARY_PATH=/home/debian/1cat-deps/lib:/usr/lib/llvm-14/lib
PY=./venv_std/bin/python
CKPT=results/neural_train_mlp_v5/life.json
COMMON="--checkpoint $CKPT --conditions p_dynamics --n 80 --horizon 300 --policy constraint --seed-offset 978000 --device cuda:2"
LOG=results/h1b5_recal_driver.log
echo "H1B5_RECAL_START=$(date -Iseconds)" >> "$LOG"
run() {
  name=$1; shift
  if [ -d "results/$name" ] && [ -n "$(ls -A "results/$name" 2>/dev/null)" ]; then
    echo "SKIP_$name: output dir non-empty" >> "$LOG"
    return
  fi
  "$PY" scripts/neural_eval.py $COMMON "$@" --out "results/$name" > "results/h1b5_$name.log" 2>&1
  echo "EVAL_${name}_RC=$? $(date -Iseconds)" >> "$LOG"
}
run neval_h1b5_w5_g2  --proposal-source memory --walk-cost-per-unit 5.0  --trip-gate 2.0
run neval_h1b5_w75_g2 --proposal-source memory --walk-cost-per-unit 7.5  --trip-gate 2.0
run neval_h1b5_w5_g4  --proposal-source memory --walk-cost-per-unit 5.0  --trip-gate 4.0
run neval_h1b5_w75_g4 --proposal-source memory --walk-cost-per-unit 7.5  --trip-gate 4.0
run neval_h1b5_w10_g2 --proposal-source memory --walk-cost-per-unit 10.0 --trip-gate 2.0
run neval_h1b5_wA     --proposal-source table_reflex
run neval_h1b5_wB     --proposal-source table_reflex --no-veto
echo "H1B5_RECAL_END=$(date -Iseconds)" >> "$LOG"
