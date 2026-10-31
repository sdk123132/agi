#!/bin/bash
# v4.1 formal confirmation (docs/superpowers/specs/2026-10-31-episodic-v41-formal-preregistration.md).
# 50 shards x 100 pairs, training 962000-964999, target 967000-969999.
set -u
cd /tmp/episodic_v3
OUT=results/episodic_v41_formal_shards
if [ -e "$OUT" ]; then
  echo "REFUSING_EXISTING_OUTPUT=$OUT"
  exit 2
fi
mkdir -p "$OUT"
echo "V41_START=$(date -Is)"
pids=""
for i in $(seq 0 49); do
  train=$((962000 + i * 100))
  target=$((967000 + i * 100))
  OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 /home/debian/venv1cat/bin/python scripts/episodic_cross_world_v4_ablation.py \
    --ablate action_key --ablation-mode formal --mode formal \
    --training-seed-start "$train" --target-seed-start "$target" \
    --n 100 --horizon 300 --out "$OUT/shard_$i" > "$OUT/shard_$i.log" 2>&1 &
  pids="$pids $!"
done
rc=0
for pid in $pids; do
  wait "$pid" || rc=1
done
echo "V41_END=$(date -Is)"
echo "V41_RC=$rc"
exit "$rc"
