#!/bin/bash
# docs/62 §6 rework item ④ -- re-run ONLY the six non-p_hazard A' conditions into
# a FRESH tree, preserving the canonical results/ (and C-TR) untouched.
#
# Non-destructive by construction: every episode dir lives under
# results/h1v2gen_areflect_rerun6/ yet keeps the ``h1v2gen_aprime_<condition>``
# basename, so the runner's new directory-condition assertion
# (scripts/aprime_assertions.py) still resolves the registered condition.
#
# p_scarcity uses the ACTUAL consumed segment 420000-421099 (docs/62 §6: the
# offset column slipped; 370500-371599 was never consumed by C-TR).
# p_hazard is NOT rerun -- it was the only same-condition pairing in §5 and is
# retained.
#
# Shards only. The merge pass is a SEPARATE driver
# (h1v2gen_areflect_rerun6_merge_driver.sh) so it can pass --mode formal.
set -u
cd /home/debian/agi_viability

LOG=results/h1v2gen_areflect_rerun6_driver.log
BASE=results/h1v2gen_areflect_rerun6
CONDITIONS="clean p_resource_layout p_dynamics p_vision p_body p_scarcity"
declare -A SEG_START=(
  [clean]=300000
  [p_resource_layout]=310500
  [p_dynamics]=320600
  [p_vision]=330700
  [p_body]=350900
  [p_scarcity]=420000
)
export PYTHONPATH=/home/debian/venv1cat/lib/python3.11/site-packages
export LD_LIBRARY_PATH=/home/debian/1cat-deps/lib:/usr/lib/llvm-14/lib

echo "AREFLECT_RERUN6_SHARDS_START=$(date -Is)" >> "$LOG"
for c in $CONDITIONS; do
  mkdir -p "$BASE/h1v2gen_aprime_$c" \
           "$BASE/h1v2gen_aprime_${c}_records" \
           "$BASE/h1v2gen_aprime_${c}_logs"
done

# Resume-safe: skip shards whose record already exists.
for c in $CONDITIONS; do
  start=${SEG_START[$c]}
  for i in $(seq 0 10); do
    rec="$BASE/h1v2gen_aprime_${c}_records/shard_${i}.jsonl"
    if [ -f "$rec" ]; then continue; fi
    echo "$c $i $((start + i * 100))"
  done
done | xargs -P 6 -I{} bash -c '
  set -- {}
  c=$1; i=$2; seed_start=$3
  OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 \
  ./venv_std/bin/python scripts/areflect_h1v2gen_eval.py \
    --mode formal \
    --condition "$c" \
    --target-seed-start "$seed_start" \
    --n 100 --horizon 300 \
    --out "results/h1v2gen_areflect_rerun6/h1v2gen_aprime_$c" \
    --record "results/h1v2gen_areflect_rerun6/h1v2gen_aprime_${c}_records/shard_$i.jsonl" \
    > "results/h1v2gen_areflect_rerun6/h1v2gen_aprime_${c}_logs/areflect_shard_$i.log" 2>&1
  rc=$?
  echo "RERUN6_SHARD_${c}_${i}_RC=$rc $(date -Is)" >> results/h1v2gen_areflect_rerun6_driver.log
'
rc=$?
echo "AREFLECT_RERUN6_SHARDS_END=$(date -Is) rc=$rc" >> "$LOG"
exit "$rc"
