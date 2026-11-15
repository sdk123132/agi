#!/bin/bash
# docs/78: p_dynamics independent-band replication (994600-995699), three arms.
set -u
cd /home/debian/agi_viability || exit 2
export PYTHONPATH=/home/debian/venv1cat/lib/python3.11/site-packages
export LD_LIBRARY_PATH=/home/debian/1cat-deps/lib:/usr/lib/llvm-14/lib
PY=./venv_std/bin/python
CK=results/neural_train_mlp_v5/life.json
LOG=results/rep_driver.log
echo "REP_START=$(date -Is)" >> "$LOG"

echo "run C-TR" >> "$LOG"
CUDA_VISIBLE_DEVICES=2 $PY scripts/neural_eval.py --checkpoint $CK --conditions p_dynamics --n 1100 --seed-offset 994000 --horizon 300 --device cuda --policy constraint --proposal-source table_reflex --memory-tau 150 --trip-gate 2.0 --out results/rep_ctr_p_dynamics > results/rep_ctr.log 2>&1
echo "REP_CTR_RC=$? $(date -Is)" >> "$LOG"

echo "run A-prime" >> "$LOG"
CUDA_VISIBLE_DEVICES=2 $PY scripts/areflect_h1v2gen_eval.py --mode formal --condition p_dynamics --target-seed-start 994600 --n 1100 --horizon 300 --out results/rep_aprime_p_dynamics --record results/rep_aprime_p_dynamics_record.jsonl > results/rep_aprime.log 2>&1
echo "REP_AP_RC=$? $(date -Is)" >> "$LOG"

echo "run path" >> "$LOG"
CUDA_VISIBLE_DEVICES=2 $PY scripts/neural_eval.py --checkpoint $CK --conditions p_dynamics --n 1100 --seed-offset 994000 --horizon 300 --device cuda --policy constraint --proposal-source table_reflex --memory-tau 150 --trip-gate 2.0 --approach-gate --approach-gate-mode path --out results/rep_path_p_dynamics > results/rep_path.log 2>&1
echo "REP_PATH_RC=$? $(date -Is)" >> "$LOG"

echo "REP_END=$(date -Is)" >> "$LOG"
