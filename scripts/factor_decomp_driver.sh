#!/bin/bash
# FEMA five-factor decomposition formal shards
# (docs/superpowers/specs/2026-11-01-episodic-fema-factor-decomposition-preregistration.md).
# Six arms x 10 shards = 60 jobs in parallel; every arm shares the same seed
# block: training 998000-998999, target 999000-999999 (10 shards x 100 pairs
# each; preregistration §3, zero overlap with all registered/consumed segments
# including 990000-997999). BASE = the registered FEMA-akoff alignment
# configuration (--fema-baseline --fema-ablate-action-key); each factor arm
# adds exactly one v4.1 factor add-back switch (preregistration §2).
set -u
cd /tmp/episodic_v3
ROOT=results/factor_decomp
LOGS=results/factor_decomp_logs
if [ -e "$ROOT" ]; then
  echo "REFUSING_EXISTING_OUTPUT=$ROOT"
  exit 2
fi
if [ -e "$LOGS" ]; then
  echo "REFUSING_EXISTING_OUTPUT=$LOGS"
  exit 2
fi
mkdir -p "$ROOT" "$LOGS"
echo "FACTOR_DECOMP_START=$(date -Is)"
for arm in base ce mds clock recall decision; do
  case "$arm" in
    base)     flags="--fema-baseline --fema-ablate-action-key" ;;
    ce)       flags="--fema-baseline --fema-ablate-action-key --fema-ce" ;;
    mds)      flags="--fema-baseline --fema-ablate-action-key --fema-mds 2" ;;
    clock)    flags="--fema-baseline --fema-ablate-action-key --fema-clock" ;;
    recall)   flags="--fema-baseline --fema-ablate-action-key --fema-recall-v41" ;;
    decision) flags="--fema-baseline --fema-ablate-action-key --fema-decision-v41" ;;
  esac
  for i in $(seq 0 9); do
    train=$((998000 + i * 100))
    target=$((999000 + i * 100))
    OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 /home/debian/venv1cat/bin/python scripts/episodic_cross_world_v4_ablation.py \
      $flags --mode formal \
      --training-seed-start "$train" --target-seed-start "$target" \
      --n 100 --horizon 300 --out "$ROOT/${arm}_shards/shard_$i" > "$LOGS/${arm}_shard_$i.log" 2>&1 &
  done
done
pids=$(jobs -p)
rc=0
for pid in $pids; do
  wait "$pid" || rc=1
done
echo "FACTOR_DECOMP_END=$(date -Is)"
echo "FACTOR_DECOMP_RC=$rc"
exit "$rc"
