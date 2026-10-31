#!/bin/bash
# FEMA action-key-off formal shards (docs/50 §A alignment confirmation).
# One arm x 30 shards = 30 jobs in parallel; seeds match the registered femacomp
# blocks: training 990000-992999, target 995000-997999 (30 shards x 100 pairs
# each). The fema arm carries action_aware_stationary_key=False via
# --fema-ablate-action-key; every other fema semantic is the registered baseline.
set -u
cd /tmp/episodic_v3
AKOFF=results/episodic_v41_femacomp_fema_akoff_shards
LOGS=results/episodic_v41_femacomp_akoff_logs
if [ -e "$AKOFF" ]; then
  echo "REFUSING_EXISTING_OUTPUT=$AKOFF"
  exit 2
fi
mkdir -p "$AKOFF" "$LOGS"
echo "AKOFF_START=$(date -Is)"
for i in $(seq 0 29); do
  train=$((990000 + i * 100))
  target=$((995000 + i * 100))
  OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 /home/debian/venv1cat/bin/python scripts/episodic_cross_world_v4_ablation.py \
    --fema-baseline --fema-ablate-action-key --mode formal \
    --training-seed-start "$train" --target-seed-start "$target" \
    --n 100 --horizon 300 --out "$AKOFF/shard_$i" > "$LOGS/akoff_shard_$i.log" 2>&1 &
done
pids=$(jobs -p)
rc=0
for pid in $pids; do
  wait "$pid" || rc=1
done
echo "AKOFF_END=$(date -Is)"
echo "AKOFF_RC=$rc"
exit "$rc"
