#!/bin/bash
# docs/80: clean (996000-997099) + p_hazard (998800-999899) replication, three arms.
set -u
cd /home/debian/agi_viability || exit 2
export PYTHONPATH=/home/debian/venv1cat/lib/python3.11/site-packages
export LD_LIBRARY_PATH=/home/debian/1cat-deps/lib:/usr/lib/llvm-14/lib
PY=./venv_std/bin/python
CK=results/neural_train_mlp_v5/life.json
LOG=results/rep2_driver.log
echo "REP2_START=$(date -Is)" >> "$LOG"

run_ctr() { # cond offset
  CUDA_VISIBLE_DEVICES=2 $PY scripts/neural_eval.py --checkpoint $CK --conditions "$1" --n 1100 --seed-offset "$2" --horizon 300 --device cuda --policy constraint --proposal-source table_reflex --memory-tau 150 --trip-gate 2.0 --out "results/rep2_ctr_$1" > "results/rep2_ctr_$1.log" 2>&1
  echo "REP2_CTR_${1}_RC=$? $(date -Is)" >> "$LOG"
}
run_path() { # cond offset
  CUDA_VISIBLE_DEVICES=2 $PY scripts/neural_eval.py --checkpoint $CK --conditions "$1" --n 1100 --seed-offset "$2" --horizon 300 --device cuda --policy constraint --proposal-source table_reflex --memory-tau 150 --trip-gate 2.0 --approach-gate --approach-gate-mode path --out "results/rep2_path_$1" > "results/rep2_path_$1.log" 2>&1
  echo "REP2_PATH_${1}_RC=$? $(date -Is)" >> "$LOG"
}
run_ap() { # cond segstart
  CUDA_VISIBLE_DEVICES=2 $PY scripts/areflect_h1v2gen_eval.py --mode formal --condition "$1" --target-seed-start "$2" --n 1100 --horizon 300 --out "results/rep2_aprime_$1" --record "results/rep2_aprime_${1}_record.jsonl" > "results/rep2_aprime_$1.log" 2>&1
  echo "REP2_AP_${1}_RC=$? $(date -Is)" >> "$LOG"
}

run_ctr clean 996000
run_ap  clean 996000
run_path clean 996000
run_ctr p_hazard 998000
run_ap  p_hazard 998800
run_path p_hazard 998000

echo "REP2_END=$(date -Is)" >> "$LOG"
