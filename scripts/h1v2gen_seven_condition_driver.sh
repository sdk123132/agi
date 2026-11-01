#!/bin/bash
# H1-v2 seven-condition generalization (docs/62 registered offsets).
# A' arm: 7 conditions x 1100 lives, CPU parallel <=6.
# C-TR arm: neural_eval per condition, GPU2 sequential.
set -u
cd ~/agi_viability
export PYTHONPATH=/home/debian/venv1cat/lib/python3.11/site-packages
export LD_LIBRARY_PATH=/home/debian/1cat-deps/lib:/usr/lib/llvm-14/lib

CONDS="clean p_resource_layout p_dynamics p_vision p_hazard p_body p_scarcity"
declare -A OFF=( [clean]=300000 [p_resource_layout]=310000 [p_dynamics]=320000 [p_vision]=330000 [p_hazard]=340000 [p_body]=350000 [p_scarcity]=370000 )
declare -A BB=( [clean]=0 [p_resource_layout]=500 [p_dynamics]=600 [p_vision]=700 [p_hazard]=800 [p_body]=900 [p_scarcity]=50000 )
N=1100

echo "H1V2GEN_START=$(date -Is)"

# --- A' arm (CPU, <=6 parallel) ---
run_aprime() {
  local c=$1 off=$2 flag=$3
  local seedstart=$((off + 500))  # band base offset within condition: clean 0, others 500+
  local extra=""
  if [ "$c" != "clean" ]; then extra="--perturbation $c"; fi
  CUDA_VISIBLE_DEVICES="" ./venv_std/bin/python scripts/areflect_cross_world_eval.py \
    --target-seed-start "$seedstart" --n $N --horizon 300 --mode formal \
    $extra --out "results/h1v2gen_aprime_$c" \
    > "results/h1v2gen_aprime_$c.log" 2>&1
  echo "APRIME_${c}_RC=$? $(date -Is)"
}
pids=""
for c in $CONDS; do
  while [ "$(jobs -r | wc -l)" -ge 6 ]; do sleep 5; done
  o=${OFF[$c]}
  if [ "$c" = "clean" ]; then ss=$o; else ss=$((o + ${BB[$c]} + 500)); fi
  ( CUDA_VISIBLE_DEVICES="" ./venv_std/bin/python scripts/areflect_cross_world_eval.py \
      --target-seed-start "$ss" --n $N --horizon 300 --mode formal \
      $( [ "$c" != "clean" ] && echo "--perturbation $c" ) \
      --out "results/h1v2gen_aprime_$c" > "results/h1v2gen_aprime_$c.log" 2>&1
    echo "APRIME_${c}_RC=$? $(date -Is)" ) &
  pids="$pids $!"
done
for p in $pids; do wait "$p" || echo "APRIME_MEMBER_FAILED"; done
echo "APRIME_ALL_DONE=$(date -Is)"

# --- C-TR arm (GPU2, sequential) ---
for c in $CONDS; do
  o=${OFF[$c]}
  if [ "$c" = "clean" ]; then ss=$o; else ss=$((o + ${BB[$c]} + 500)); fi
  CUDA_VISIBLE_DEVICES=2 ./venv_std/bin/python scripts/neural_eval.py \
    --conditions "$c" --n $N --seed-offset "$o" --horizon 300 --device cuda \
    --policy constraint --proposal-source table_reflex --memory-tau 150 --trip-gate 2.0 \
    --out "results/h1v2gen_ctr_$c" > "results/h1v2gen_ctr_$c.log" 2>&1
  echo "CTR_${c}_RC=$? $(date -Is)"
done
echo "H1V2GEN_END=$(date -Is)"
