#!/bin/bash
# Memory tau calibration scan driver (docs/32 registered step 3).
# Calibration only: scan numbers never enter verdicts (docs/32 section 4).
set -u
cd ~/agi_viability
export PYTHONPATH=/home/debian/venv1cat/lib/python3.11/site-packages
export LD_LIBRARY_PATH=/home/debian/1cat-deps/lib:/usr/lib/llvm-14/lib
echo "TAU_SCAN_START=$(date -Is)"
for tau in 150 400 800; do
  out=results/neval_h1retest_tauscan_${tau}
  if [ -e "$out" ]; then
    echo "REFUSING_EXISTING_OUTPUT=$out"
    continue
  fi
  nice -n 19 ./venv_std/bin/python scripts/neural_eval.py \
    --checkpoint results/neural_train_mlp_v5/life.json \
    --n 80 --seed-offset 0 --horizon 300 --device cpu --policy constraint \
    --memory-tau "$tau" --out "$out" > "results/tauscan_${tau}.log" 2>&1
  echo "TAU_${tau}_RC=$? $(date -Is)"
done
echo "TAU_SCAN_END=$(date -Is)"
