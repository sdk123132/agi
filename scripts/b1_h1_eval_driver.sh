#!/bin/bash
# H1 retest formal evaluation driver (docs/32 registered step 5).
# Waits for all five B1 members, then runs C / B1 / liquid formal evals
# in parallel on GPU2/3/5 (registered seed band, seed-offset 0).
set -u
cd ~/agi_viability
export PYTORCH_CUDA_ALLOC_CONF=expandable_segments:True
export PYTHONPATH=/home/debian/venv1cat/lib/python3.11/site-packages
export LD_LIBRARY_PATH=/home/debian/1cat-deps/lib:/usr/lib/llvm-14/lib
OUT=results
echo "H1_EVAL_DRIVER_START=$(date -Is)"

for m in 1 2 3 4 5; do
  while [ ! -e "$OUT/neural_train_b1_m$m/summary.json" ]; do
    sleep 60
  done
  echo "MEMBER_M${m}_READY $(date -Is)"
done

if [ -e "$OUT/neval_b1_ensemble_input" ]; then
  echo "REFUSING_EXISTING_ENSEMBLE_INPUT"
  exit 2
fi
mkdir -p "$OUT/neval_b1_ensemble_input"
for m in 1 2 3 4 5; do
  cp -r "$OUT/neural_train_b1_m$m" "$OUT/neval_b1_ensemble_input/m$m"
done
echo "ENSEMBLE_INPUT_BUILT $(date -Is)"

run_eval() {  # $1 name, $2 gpu, $3.. args
  local name=$1 gpu=$2; shift 2
  if [ -e "$OUT/neval_h1retest_$name" ]; then
    echo "REFUSING_EXISTING_OUTPUT=neval_h1retest_$name"
    return 2
  fi
  CUDA_VISIBLE_DEVICES=$gpu ./venv_std/bin/python scripts/neural_eval.py \
    --n 80 --seed-offset 0 --horizon 300 --device cuda "$@" \
    --out "$OUT/neval_h1retest_$name" > "$OUT/h1retest_$name.log" 2>&1
  echo "EVAL_${name}_RC=$? $(date -Is)"
}

run_eval C 2 --checkpoint "$OUT/neural_train_mlp_v5/life.json" --policy constraint --memory-tau 150 &
P1=$!
run_eval B1 3 --ensemble-dir "$OUT/neval_b1_ensemble_input" --policy b1 &
P2=$!
run_eval liquid 5 --checkpoint "$OUT/neural_train_liquid_v5/life.json" --policy constraint &
P3=$!
rc=0
wait $P1 || rc=1
wait $P2 || rc=1
wait $P3 || rc=1
echo "H1_EVAL_DRIVER_END=$(date -Is)"
echo "H1_EVAL_RC=$rc"
exit "$rc"
