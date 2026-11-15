#!/bin/bash
# docs/62 §6 rework item ④ -- merge pass for the six-condition rerun tree.
# Folds each condition's 11 shard records into
# results/h1v2gen_areflect_rerun6/h1v2gen_aprime_<c>/summary.json, hard-gating on
# 100% chain verification + replay + reset-perturbation identity before writing.
# *** --mode formal is MANDATORY (docs/61 §6-2 lesson). ***
set -u
cd /home/debian/agi_viability

export PYTHONPATH=/home/debian/venv1cat/lib/python3.11/site-packages
export LD_LIBRARY_PATH=/home/debian/1cat-deps/lib:/usr/lib/llvm-14/lib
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
echo "AREFLECT_RERUN6_MERGE_START=$(date -Is)" >> "$LOG"
for c in $CONDITIONS; do
  start=${SEG_START[$c]}
  out="$BASE/h1v2gen_aprime_$c"
  if [ -f "$out/summary.json" ]; then
    echo "RERUN6_MERGE_SKIP_${c}: summary exists" >> "$LOG"
    continue
  fi
  ./venv_std/bin/python scripts/areflect_h1v2gen_eval.py \
    --merge \
    --mode formal \
    --condition "$c" \
    --target-seed-start "$start" \
    --n 1100 --horizon 300 \
    --out "$out" \
    --records "$BASE/h1v2gen_aprime_${c}_records" \
    --prereg "docs/62_H1v2超越七条件推广预注册.md" \
    --condition-label "h1v2gen_${c}_seg${start}-$((start + 1099))_rerun6" \
    --paired-summary "results/h1v2gen_ctr_${c}/summary.json" \
    > "$BASE/h1v2gen_aprime_${c}_logs/merge.log" 2>&1
  echo "RERUN6_MERGE_${c}_RC=$? $(date -Is)" >> "$LOG"
done
echo "AREFLECT_RERUN6_MERGE_END=$(date -Is)" >> "$LOG"
