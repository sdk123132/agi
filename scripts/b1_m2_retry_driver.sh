#!/bin/bash
# m2 retry driver: wait for m5 (480005) to exit GPU2 cleanly, then restart
# m2 from zero on the SAME registered seed (docs/32 section 3.4 + addendum 2).
set -u
cd ~/agi_viability
export PYTORCH_CUDA_ALLOC_CONF=expandable_segments:True
export PYTHONPATH=/home/debian/venv1cat/lib/python3.11/site-packages
export LD_LIBRARY_PATH=/home/debian/1cat-deps/lib:/usr/lib/llvm-14/lib
OUT=results
echo "M2_RETRY_START=$(date -Is)"
while pgrep -f "seed-base 480005" > /dev/null 2>&1; do
  sleep 30
done
if [ ! -e "$OUT/neural_train_b1_m5/summary.json" ]; then
  echo "M5_NO_SUMMARY_ABORT"
  exit 1
fi
sleep 20  # driver-level grace for memory release
rm -rf "$OUT/neural_train_b1_m2"
CUDA_VISIBLE_DEVICES=2 ./venv_std/bin/python scripts/neural_train.py \
  --core mlp --steps 2000000 --worlds 96 \
  --seed-base 480002 --device cuda \
  --out "$OUT/neural_train_b1_m2" > "$OUT/b1_m2_v3.log" 2>&1
echo "M2V3_RC=$? $(date -Is)"
