#!/bin/bash
# docs/71 gate lab (development): enumerate the reflex-fallback energy fraction on
# a DISJOINT pilot band (p_dynamics seeds 992600-992899, n=300). The docs/62
# validation band (320600-321699) is NOT touched here (clean dev/test split).
set -u
cd /home/debian/agi_viability || exit 2
export PYTHONPATH=/home/debian/venv1cat/lib/python3.11/site-packages
export LD_LIBRARY_PATH=/home/debian/1cat-deps/lib:/usr/lib/llvm-14/lib
PY=./venv_std/bin/python
CK=results/neural_train_mlp_v5/life.json
COMMON="--checkpoint $CK --conditions p_dynamics --n 300 --seed-offset 992000 --horizon 300 --device cuda --policy constraint --proposal-source table_reflex --memory-tau 150 --trip-gate 2.0"
LOG=results/gatelab_driver.log
echo "GATELAB_START=$(date -Is)" >> "$LOG"

echo "run AG baseline" >> "$LOG"
CUDA_VISIBLE_DEVICES=2 $PY scripts/neural_eval.py $COMMON --approach-gate --approach-gate-mode forage --out results/gatelab_ag > results/gatelab_ag.log 2>&1
echo "AG_RC=$? $(date -Is)" >> "$LOG"

for f in 0.2 0.3 0.4 0.5; do
  echo "run reflex_fallback frac $f" >> "$LOG"
  CUDA_VISIBLE_DEVICES=2 $PY scripts/neural_eval.py $COMMON --approach-gate --approach-gate-mode reflex_fallback --approach-gate-energy-frac "$f" --out "results/gatelab_rf_$f" > "results/gatelab_rf_$f.log" 2>&1
  echo "RF_${f}_RC=$? $(date -Is)" >> "$LOG"
done
echo "GATELAB_END=$(date -Is)" >> "$LOG"
