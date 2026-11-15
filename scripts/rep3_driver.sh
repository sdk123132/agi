#!/bin/bash
# docs/83: clean large-n (n=3000, seeds 600000-602999) three-arm confirmation.
set -u
cd /home/debian/agi_viability || exit 2
export PYTHONPATH=/home/debian/venv1cat/lib/python3.11/site-packages
export LD_LIBRARY_PATH=/home/debian/1cat-deps/lib:/usr/lib/llvm-14/lib
PY=./venv_std/bin/python
CK=results/neural_train_mlp_v5/life.json
LOG=results/rep3_driver.log
echo "REP3_START=$(date -Is)" >> "$LOG"

CUDA_VISIBLE_DEVICES=2 $PY scripts/neural_eval.py --checkpoint $CK --conditions clean --n 3000 --seed-offset 600000 --horizon 300 --device cuda --policy constraint --proposal-source table_reflex --memory-tau 150 --trip-gate 2.0 --out results/rep3_ctr_clean > results/rep3_ctr.log 2>&1
echo "REP3_CTR_RC=$? $(date -Is)" >> "$LOG"

CUDA_VISIBLE_DEVICES=2 $PY scripts/areflect_h1v2gen_eval.py --mode formal --condition clean --target-seed-start 600000 --n 3000 --horizon 300 --out results/rep3_aprime_clean --record results/rep3_aprime_clean_record.jsonl > results/rep3_aprime.log 2>&1
echo "REP3_AP_RC=$? $(date -Is)" >> "$LOG"

CUDA_VISIBLE_DEVICES=2 $PY scripts/neural_eval.py --checkpoint $CK --conditions clean --n 3000 --seed-offset 600000 --horizon 300 --device cuda --policy constraint --proposal-source table_reflex --memory-tau 150 --trip-gate 2.0 --approach-gate --approach-gate-mode path --out results/rep3_path_clean > results/rep3_path.log 2>&1
echo "REP3_PATH_RC=$? $(date -Is)" >> "$LOG"

echo "REP3_END=$(date -Is)" >> "$LOG"
