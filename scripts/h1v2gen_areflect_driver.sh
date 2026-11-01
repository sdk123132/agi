#!/bin/bash
# docs/62 A' arm, seven-condition generalization: 7 conditions x 1100 seeds
# (docs/62 §2 segment column), 11 shards x 100 seeds per condition, at most 6
# concurrent CPU workers. Shards only -- the merge pass is a SEPARATE driver
# (h1v2gen_areflect_merge_driver.sh) so it can record each condition's C-TR
# paired summary and MUST pass --mode formal (docs/61 §6-2 lesson).
# Launched via nohup/setsid; writes results/h1v2gen_areflect_driver.log.
set -u
cd /home/debian/agi_viability
LOG=results/h1v2gen_areflect_driver.log
CONDITIONS="clean p_resource_layout p_dynamics p_vision p_hazard p_body p_scarcity"
# docs/62 §2 segment starts (SEGMENT COLUMN AUTHORITATIVE -- see
# results/h1v2gen_seed_check.json for the p_scarcity offset-column slip):
declare -A SEG_START=(
  [clean]=300000
  [p_resource_layout]=310500
  [p_dynamics]=320600
  [p_vision]=330700
  [p_hazard]=340800
  [p_body]=350900
  [p_scarcity]=370500
)
export PYTHONPATH=/home/debian/venv1cat/lib/python3.11/site-packages
export LD_LIBRARY_PATH=/home/debian/1cat-deps/lib:/usr/lib/llvm-14/lib

echo "AREFLECT_H1V2GEN_SHARDS_START=$(date -Is)" >> "$LOG"
# Per-condition dirs must exist BEFORE the xargs jobs: the shard-log redirect
# target is created here, and a missing dir would kill every job instantly
# (first launch, 2026-11-01 01:02: all 77 jobs RC=1 for exactly this reason,
# zero episodes consumed).
for c in $CONDITIONS; do
  mkdir -p "results/h1v2gen_aprime_$c" \
           "results/h1v2gen_aprime_${c}_records" \
           "results/h1v2gen_aprime_${c}_logs"
done
# Skip conditions whose 11 shard records already exist (resume-safe).
for c in $CONDITIONS; do
  start=${SEG_START[$c]}
  for i in $(seq 0 10); do
    rec="results/h1v2gen_aprime_${c}_records/shard_${i}.jsonl"
    if [ -f "$rec" ]; then continue; fi
    seed_start=$((start + i * 100))
    echo "$c $i $seed_start"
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
    --out "results/h1v2gen_aprime_$c" \
    --record "results/h1v2gen_aprime_${c}_records/shard_$i.jsonl" \
    > "results/h1v2gen_aprime_${c}_logs/areflect_shard_$i.log" 2>&1
  rc=$?
  echo "SHARD_${c}_${i}_RC=$rc $(date -Is)" >> results/h1v2gen_areflect_driver.log
'
rc=$?
echo "AREFLECT_H1V2GEN_SHARDS_END=$(date -Is) rc=$rc" >> "$LOG"
exit "$rc"
