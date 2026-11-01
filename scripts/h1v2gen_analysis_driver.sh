#!/bin/bash
# docs/62 seven-condition generalization, post-run driver: A' merge pass
# (mode formal, per-condition paired C-TR summaries) THEN the mechanical
# analysis. Refuses to merge a condition whose C-TR summary is missing.
# Detached launch; writes results/h1v2gen_analysis_driver.log.
set -u
cd /home/debian/agi_viability
export PYTHONPATH=/home/debian/venv1cat/lib/python3.11/site-packages
export LD_LIBRARY_PATH=/home/debian/1cat-deps/lib:/usr/lib/llvm-14/lib
LOG=results/h1v2gen_analysis_driver.log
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
echo "ANALYSIS_DRIVER_START=$(date -Is)" >> "$LOG"

# 1. A' merges (idempotent per condition; --mode formal MANDATORY, docs/61 §6-2)
for c in $CONDITIONS; do
  if [ -f "results/h1v2gen_aprime_${c}/summary.json" ]; then
    echo "MERGE_SKIP_${c}" >> "$LOG"
    continue
  fi
  if [ ! -f "results/h1v2gen_ctr_${c}/summary.json" ]; then
    echo "MERGE_ABORT_${c}: C-TR summary missing" >> "$LOG"
    exit 3
  fi
  ./venv_std/bin/python scripts/areflect_h1v2gen_eval.py \
    --merge \
    --mode formal \
    --condition "$c" \
    --target-seed-start "${SEG_START[$c]}" \
    --n 1100 --horizon 300 \
    --out "results/h1v2gen_aprime_$c" \
    --records "results/h1v2gen_aprime_${c}_records" \
    --prereg "docs/62_H1v2超越七条件推广预注册.md" \
    --condition-label "h1v2gen_${c}_seg${SEG_START[$c]}-$((SEG_START[$c] + 1099))" \
    --paired-summary "results/h1v2gen_ctr_${c}/summary.json" \
    > "results/h1v2gen_aprime_${c}_logs/merge.log" 2>&1
  echo "MERGE_${c}_RC=$? $(date -Is)" >> "$LOG"
done

# 2. mechanical analysis (all-or-nothing; writes
#    results/h1v2gen_comparisons.json only if every assertion passes)
./venv_std/bin/python scripts/analyze_h1v2gen.py \
  --ctr-base results --a-base results \
  --out results/h1v2gen_comparisons.json \
  > results/h1v2gen_analysis.log 2>&1
echo "ANALYZE_RC=$? $(date -Is)" >> "$LOG"
echo "ANALYSIS_DRIVER_END=$(date -Is)" >> "$LOG"
