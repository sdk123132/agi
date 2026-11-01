#!/bin/bash
# docs/62 A' merge pass, seven-condition generalization: folds each condition's
# 11 shard records into results/h1v2gen_aprime_<condition>/summary.json.
# Hard-gates on 100% chain verification + replay before writing.
# *** --mode formal is MANDATORY here (docs/61 §6-2 lesson: a merge without it
# writes protocol.mode=pilot even though the shards ran formal). ***
# --paired-summary records each condition's C-TR summary (the other arm of the
# docs/62 pairing). Launched via nohup/setsid; writes
# results/h1v2gen_areflect_driver.log.
set -u
cd /home/debian/agi_viability
export PYTHONPATH=/home/debian/venv1cat/lib/python3.11/site-packages
export LD_LIBRARY_PATH=/home/debian/1cat-deps/lib:/usr/lib/llvm-14/lib
LOG=results/h1v2gen_areflect_driver.log
CONDITIONS="clean p_resource_layout p_dynamics p_vision p_hazard p_body p_scarcity"
declare -A SEG_START=(
  [clean]=300000
  [p_resource_layout]=310500
  [p_dynamics]=320600
  [p_vision]=330700
  [p_hazard]=340800
  [p_body]=350900
  [p_scarcity]=370500
)
echo "AREFLECT_H1V2GEN_MERGE_START=$(date -Is)" >> "$LOG"
for c in $CONDITIONS; do
  start=${SEG_START[$c]}
  if [ -f "results/h1v2gen_aprime_${c}/summary.json" ]; then
    echo "MERGE_SKIP_${c}: summary exists" >> "$LOG"
    continue
  fi
  ./venv_std/bin/python scripts/areflect_h1v2gen_eval.py \
    --merge \
    --mode formal \
    --condition "$c" \
    --target-seed-start "$start" \
    --n 1100 --horizon 300 \
    --out "results/h1v2gen_aprime_$c" \
    --records "results/h1v2gen_aprime_${c}_records" \
    --prereg "docs/62_H1v2超越七条件推广预注册.md" \
    --condition-label "h1v2gen_${c}_seg${start}-$((start + 1099))" \
    --paired-summary "results/h1v2gen_ctr_${c}/summary.json" \
    > "results/h1v2gen_aprime_${c}_logs/merge.log" 2>&1
  echo "MERGE_${c}_RC=$? $(date -Is)" >> "$LOG"
done
echo "AREFLECT_H1V2GEN_MERGE_END=$(date -Is)" >> "$LOG"
