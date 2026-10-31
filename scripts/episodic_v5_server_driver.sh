#!/bin/bash
set -u
cd /tmp/episodic_v3
OUT=results/episodic_v5_formal_shards
if [ -e "$OUT" ]; then
  echo "REFUSING_EXISTING_OUTPUT=$OUT"
  exit 2
fi
mkdir -p "$OUT"
echo "FORMAL_V5_START=$(date -Is)"
pids=""
for i in $(seq 0 199); do
  train=$((680000 + i * 100))
  target=$((701000 + i * 100))
  OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 /home/debian/venv1cat/bin/python scripts/episodic_cross_world_v4_probe.py --mode formal --training-seed-start "$train" --target-seed-start "$target" --n 100 --horizon 300 --out "$OUT/shard_$i" > "$OUT/shard_$i.log" 2>&1 &
  pids="$pids $!"
done
rc=0
for pid in $pids; do
  wait "$pid" || rc=1
done
echo "FORMAL_V5_END=$(date -Is)"
echo "FORMAL_SHARDS_RC=$rc"
exit "$rc"
