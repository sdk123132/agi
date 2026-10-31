#!/bin/bash
# FEMA nearest-neighbour baseline formal comparison
# (docs/superpowers/specs/2026-11-01-episodic-fema-preregistration.md, registered 2026-11-01).
# Two arms x 30 shards = 60 jobs in parallel; both arms share the same seed block:
# training 990000-992999, target 995000-997999 (30 shards x 100 pairs each).
set -u
cd /tmp/episodic_v3
V41=results/episodic_v41_femacomp_v41_shards
FEMA=results/episodic_v41_femacomp_fema_shards
LOGS=results/episodic_v41_femacomp_logs
if [ -e "$V41" ] || [ -e "$FEMA" ]; then
  echo "REFUSING_EXISTING_OUTPUT=$V41|$FEMA"
  exit 2
fi
mkdir -p "$V41" "$FEMA" "$LOGS"
echo "FEMA_COMP_START=$(date -Is)"

launch_v41() {
  for i in $(seq 0 29); do
    train=$((990000 + i * 100))
    target=$((995000 + i * 100))
    OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 /home/debian/venv1cat/bin/python scripts/episodic_cross_world_v4_ablation.py \
      --ablate action_key --ablation-mode formal --mode formal \
      --training-seed-start "$train" --target-seed-start "$target" \
      --n 100 --horizon 300 --out "$V41/shard_$i" > "$LOGS/v41_shard_$i.log" 2>&1 &
  done
}

launch_fema() {
  for i in $(seq 0 29); do
    train=$((990000 + i * 100))
    target=$((995000 + i * 100))
    OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 /home/debian/venv1cat/bin/python scripts/episodic_cross_world_v4_ablation.py \
      --fema-baseline --mode formal \
      --training-seed-start "$train" --target-seed-start "$target" \
      --n 100 --horizon 300 --out "$FEMA/shard_$i" > "$LOGS/fema_shard_$i.log" 2>&1 &
  done
}

launch_v41
launch_fema

pids=$(jobs -p)
rc=0
for pid in $pids; do
  wait "$pid" || rc=1
done
echo "FEMA_COMP_END=$(date -Is)"
echo "FEMA_COMP_RC=$rc"
exit "$rc"
