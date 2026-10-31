#!/bin/bash
# B1 ensemble member training driver (docs/32 registered step 4).
# m1-m4 in parallel on GPU2-5, m5 queued on GPU2 after m1 finishes.
set -u
cd ~/agi_viability
export PYTORCH_CUDA_ALLOC_CONF=expandable_segments:True
export PYTHONPATH=/home/debian/venv1cat/lib/python3.11/site-packages
export LD_LIBRARY_PATH=/home/debian/1cat-deps/lib:/usr/lib/llvm-14/lib
OUT=results
echo "B1_TRAIN_START=$(date -Is)"

train_one() {
  local idx=$1 gpu=$2 seed=$3
  if [ -e "$OUT/neural_train_b1_m$idx" ]; then
    echo "REFUSING_EXISTING_OUTPUT=neural_train_b1_m$idx"
    return 2
  fi
  CUDA_VISIBLE_DEVICES=$gpu ./venv_std/bin/python scripts/neural_train.py \
    --core mlp --steps 2000000 --worlds 96 \
    --seed-base "$seed" --device cuda \
    --out "$OUT/neural_train_b1_m$idx" > "$OUT/b1_m$idx.log" 2>&1
}

train_one 1 2 480001 &
P1=$!
train_one 2 3 480002 &
P2=$!
train_one 3 4 480003 &
P3=$!
train_one 4 5 480004 &
P4=$!
rc=0
wait $P1 || rc=1
M1_DONE=$(date -Is)
echo "M1_DONE=$M1_DONE"
wait $P2 || rc=1
wait $P3 || rc=1
wait $P4 || rc=1
train_one 5 2 480005 || rc=1
echo "B1_TRAIN_END=$(date -Is)"
echo "B1_TRAIN_RC=$rc"
exit "$rc"
