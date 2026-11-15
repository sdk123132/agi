#!/bin/bash
# docs/85: p_dynamics (610000-612999) and p_hazard (620000-622999) large-n three-arm confirmation.
set -u
cd /home/debian/agi_viability || exit 2
export PYTHONPATH=/home/debian/venv1cat/lib/python3.11/site-packages
export LD_LIBRARY_PATH=/home/debian/1cat-deps/lib:/usr/lib/llvm-14/lib
PY=./venv_std/bin/python
CK=results/neural_train_mlp_v5/life.json
LOG=results/rep4_driver.log
echo "REP4_START=$(date -Is)" >> "$LOG"

run_cond () {
  local C=$1 SO=$2
  CUDA_VISIBLE_DEVICES=2 $PY scripts/neural_eval.py --checkpoint $CK --conditions $C --n 3000 --seed-offset $SO --horizon 300 --device cuda --policy constraint --proposal-source table_reflex --memory-tau 150 --trip-gate 2.0 --out results/rep4_ctr_$C > results/rep4_ctr_$C.log 2>&1
  echo "REP4_CTR_${C}_RC=$? $(date -Is)" >> "$LOG"
  CUDA_VISIBLE_DEVICES=2 $PY scripts/areflect_h1v2gen_eval.py --mode formal --condition $C --target-seed-start $SO --n 3000 --horizon 300 --out results/rep4_aprime_$C --record results/rep4_aprime_$C\_record.jsonl > results/rep4_aprime_$C.log 2>&1
  echo "REP4_AP_${C}_RC=$? $(date -Is)" >> "$LOG"
  CUDA_VISIBLE_DEVICES=2 $PY scripts/neural_eval.py --checkpoint $CK --conditions $C --n 3000 --seed-offset $SO --horizon 300 --device cuda --policy constraint --proposal-source table_reflex --memory-tau 150 --trip-gate 2.0 --approach-gate --approach-gate-mode path --out results/rep4_path_$C > results/rep4_path_$C.log 2>&1
  echo "REP4_PATH_${C}_RC=$? $(date -Is)" >> "$LOG"
}

run_cond p_dynamics 610000
run_cond p_hazard 620000

echo "REP4_END=$(date -Is)" >> "$LOG"
