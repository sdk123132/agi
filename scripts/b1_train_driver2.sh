#!/bin/bash
# B1 recovery driver: m2/m3 restart from zero on the SAME registered seeds
# (docs/32 section 3.4), serialized onto GPU2/GPU5 to avoid transient
# update-block spikes colliding with preexisting tenants (m3 OOM lesson).
set -u
cd ~/agi_viability
export PYTORCH_CUDA_ALLOC_CONF=expandable_segments:True
export PYTHONPATH=/home/debian/venv1cat/lib/python3.11/site-packages
export LD_LIBRARY_PATH=/home/debian/1cat-deps/lib:/usr/lib/llvm-14/lib
OUT=results
rc=0
echo "B1_RECOVERY_START=$(date -Is)"

# Failed partials: restart from zero on the same registered seeds.
rm -rf "$OUT/neural_train_b1_m2" "$OUT/neural_train_b1_m3"

wait_gpu_free() {  # $1 = seed-base of member currently on the GPU, $2 = its out dir
  while true; do
    if [ -e "$2/summary.json" ]; then return 0; fi
    if ! pgrep -f "seed-base $1" > /dev/null 2>&1; then return 0; fi
    sleep 30
  done
}

train_one() {
  local idx=$1 gpu=$2 seed=$3
  if [ -e "$OUT/neural_train_b1_m$idx" ]; then
    echo "REFUSE=m$idx"
    return 2
  fi
  CUDA_VISIBLE_DEVICES=$gpu ./venv_std/bin/python scripts/neural_train.py \
    --core mlp --steps 2000000 --worlds 96 \
    --seed-base "$seed" --device cuda \
    --out "$OUT/neural_train_b1_m$idx" > "$OUT/b1_m${idx}_v2.log" 2>&1
  echo "M${idx}_RC=$? $(date -Is)"
}

( wait_gpu_free 480001 "$OUT/neural_train_b1_m1"; train_one 2 2 480002 ) &
A=$!
( wait_gpu_free 480004 "$OUT/neural_train_b1_m4"; train_one 3 5 480003 ) &
B=$!
wait $A || rc=1
wait $B || rc=1
if [ -e "$OUT/neural_train_b1_m2/summary.json" ]; then
  train_one 5 2 480005 || rc=1
else
  echo "M2_MISSING_SUMMARY_SKIP_M5"
  rc=1
fi
echo "B1_RECOVERY_END=$(date -Is)"
echo "B1_RECOVERY_RC=$rc"
exit "$rc"
