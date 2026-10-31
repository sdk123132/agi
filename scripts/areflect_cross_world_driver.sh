#!/bin/bash
# docs/55 A-prime shards: the zero-learning reflex on the femacomp target
# worlds. 30 shards x 100 seeds, seeds 995000-997999 -- the exact target band
# of the registered femacomp run (results/episodic_femacomp_fema_akoff_merged).
# Same driver shape as scripts/episodic_v41_fema_akoff_driver.sh.
set -u
cd /tmp/episodic_v3
OUT=results/areflect_cross_world
RECS=results/areflect_cross_world_records
LOGS=results/areflect_cross_world_logs
if [ -e "$OUT" ]; then
  echo "REFUSING_EXISTING_OUTPUT=$OUT"
  exit 2
fi
mkdir -p "$OUT" "$RECS" "$LOGS"
echo "AREFLECT_START=$(date -Is)"
for i in $(seq 0 29); do
  target=$((995000 + i * 100))
  OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 /home/debian/venv1cat/bin/python scripts/areflect_cross_world_eval.py \
    --mode formal \
    --target-seed-start "$target" \
    --n 100 --horizon 300 \
    --out "$OUT" \
    --record "$RECS/shard_$i.jsonl" > "$LOGS/areflect_shard_$i.log" 2>&1 &
done
pids=$(jobs -p)
rc=0
for pid in $pids; do
  wait "$pid" || rc=1
done
echo "AREFLECT_END=$(date -Is) rc=$rc"
exit "$rc"
