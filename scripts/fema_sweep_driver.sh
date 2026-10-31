#!/bin/bash
# FEMA k / veto-rule dev sweep (docs/49 §3 pilot queue, first item).
# Pure dev seed diagnostics: pilot mode, training 902000-902019, target 902500-902519.
# Registration band (990000+) and formal band: zero consumption by construction.
# Five configs, max 3 concurrent python processes (wave 1: base,k1,k2 / wave 2: k5,rule_gt).
set -u
cd /tmp/episodic_v3
PY=/home/debian/venv1cat/bin/python
LOGS=results/fema_sweep_logs
mkdir -p "$LOGS"
echo "FEMA_SWEEP_START=$(date -Is)"

run() {
  name=$1; shift
  if [ -e "results/fema_sweep_$name" ]; then
    echo "SKIP_EXISTING=$name"
    return
  fi
  OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 \
  $PY scripts/episodic_cross_world_v4_ablation.py \
    --fema-baseline --mode pilot \
    --training-seed-start 902000 --target-seed-start 902500 \
    --n 20 --horizon 300 "$@" \
    --out "results/fema_sweep_$name" > "$LOGS/$name.log" 2>&1
  echo "DONE=$name rc=$?"
}

run base &
run k1 --fema-k 1 &
run k2 --fema-k 2 &
wait
run k5 --fema-k 5 &
run rule_gt --fema-veto-rule damage_gt_safe &
wait
echo "FEMA_SWEEP_END=$(date -Is)"
