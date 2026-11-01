#!/bin/bash
# docs/61 A' arm: the zero-learning reflex on the p_hazard offset-210000
# replication worlds. 15 shards x 150 seeds (210800-213049), at most 6
# concurrent CPU workers. Launched via nohup; writes
# results/h1v2rep_areflect_driver.log so a poller can see start/end/rc.
# The merge pass is a SEPARATE step (h1v2rep_areflect_merge_driver.sh) so it
# can record the C-TR pairing summary once both arms are on disk.
set -u
cd /home/debian/agi_viability
OUT=results/areflect_p2250
RECS=results/areflect_p2250_records
LOGS=results/areflect_p2250_logs
if [ -e "$OUT" ]; then
  echo "REFUSING_EXISTING_OUTPUT=$OUT"
  exit 2
fi
mkdir -p "$OUT" "$RECS" "$LOGS"
export PYTHONPATH=/home/debian/venv1cat/lib/python3.11/site-packages
export LD_LIBRARY_PATH=/home/debian/1cat-deps/lib:/usr/lib/llvm-14/lib
echo "AREFLECT_P2250_SHARDS_START=$(date -Is)" >> results/h1v2rep_areflect_driver.log
seq 0 14 | xargs -P 6 -I{} bash -c '
  i={}
  target=$((210800 + i * 150))
  OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 ./venv_std/bin/python scripts/areflect_cross_world_eval.py \
    --mode formal \
    --target-seed-start "$target" \
    --n 150 --horizon 300 \
    --out results/areflect_p2250 \
    --record results/areflect_p2250_records/shard_"$i".jsonl \
    > results/areflect_p2250_logs/areflect_shard_"$i".log 2>&1
'
rc=$?
echo "AREFLECT_P2250_SHARDS_END=$(date -Is) rc=$rc" >> results/h1v2rep_areflect_driver.log
exit "$rc"
