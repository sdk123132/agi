#!/bin/bash
# Factor-combination interaction pilot formal shards (docs/54 preregistration).
# Four combination arms x 10 shards = 40 jobs in parallel; every arm shares the
# same seed block as the five-factor decomposition: training 998000-998999,
# target 999000-999999 (10 shards x 100 pairs each; docs/54 §2 -- zero new seed
# consumption, the BASE/A0 paired products of that block already exist in
# results/factor_decomp). Every arm keeps the registered FEMA-akoff alignment
# configuration (--fema-baseline --fema-ablate-action-key) and adds a subset of
# the composable factor switches; F_DECISION is excluded (docs/54 §1: provably
# equivalent to MDS at k=3).
set -u
cd /tmp/episodic_v3
ROOT=results/factor_combo
LOGS=results/factor_combo_logs
if [ -e "$ROOT" ]; then
  echo "REFUSING_EXISTING_OUTPUT=$ROOT"
  exit 2
fi
if [ -e "$LOGS" ]; then
  echo "REFUSING_EXISTING_OUTPUT=$LOGS"
  exit 2
fi
mkdir -p "$ROOT" "$LOGS"
echo "FACTOR_COMBO_START=$(date -Is)"
for arm in ce_mds clock_recall ce_recall four; do
  case "$arm" in
    ce_mds)       flags="--fema-ce --fema-mds 2" ;;
    clock_recall) flags="--fema-clock --fema-recall-v41" ;;
    ce_recall)    flags="--fema-ce --fema-recall-v41" ;;
    four)         flags="--fema-ce --fema-mds 2 --fema-clock --fema-recall-v41" ;;
  esac
  for i in $(seq 0 9); do
    train=$((998000 + i * 100))
    target=$((999000 + i * 100))
    OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 /home/debian/venv1cat/bin/python scripts/episodic_cross_world_v4_ablation.py \
      --fema-baseline --fema-ablate-action-key $flags --mode formal \
      --training-seed-start "$train" --target-seed-start "$target" \
      --n 100 --horizon 300 --out "results/factor_combo_${arm}_shards/shard_$i" > "$LOGS/${arm}_shard_$i.log" 2>&1 &
  done
done
pids=$(jobs -p)
rc=0
for pid in $pids; do
  wait "$pid" || rc=1
done
echo "FACTOR_COMBO_END=$(date -Is)"
echo "FACTOR_COMBO_RC=$rc"
exit "$rc"
