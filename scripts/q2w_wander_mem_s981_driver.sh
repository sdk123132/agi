#!/bin/bash
# docs/58 (charter queue 2) wander-memory pilot: BASE (registered memory arm,
# flag off) vs MEMWANDER (same + --wander-memory), eval-only on the v0.5
# mlp_v5 checkpoint, condition p_dynamics, n=80, horizon 300, policy
# constraint, seed-offset 981000 (dev band 981600-981679; zero registered-band
# consumption; disjoint from the consumed 977000/978000/979000 dev bands and
# from the superseded draft's never-consumed 980000 registration).
# Everything sequential (one process at a time, docs/45 computation
# discipline), one log line per step with its RC and end timestamp.
set -u
cd ~/agi_viability
export PYTHONPATH=/home/debian/venv1cat/lib/python3.11/site-packages
export LD_LIBRARY_PATH=/home/debian/1cat-deps/lib:/usr/lib/llvm-14/lib
PY=./venv_std/bin/python
CKPT=results/neural_train_mlp_v5/life.json
COMMON="--checkpoint $CKPT --conditions p_dynamics --n 80 --horizon 300 --policy constraint --seed-offset 981000 --device cuda:2"
LOG=results/q2w_s981_driver.log
echo "Q2W_S981_START=$(date -Iseconds)" >> "$LOG"
run() {
  name=$1; shift
  if [ -d "results/$name" ] && [ -n "$(ls -A "results/$name" 2>/dev/null)" ]; then
    echo "SKIP_$name: output dir non-empty" >> "$LOG"
    return
  fi
  "$PY" scripts/neural_eval.py $COMMON "$@" --out "results/$name" > "results/q2ws981_$name.log" 2>&1
  echo "EVAL_${name}_RC=$? $(date -Iseconds)" >> "$LOG"
}
census() {
  evaldir=$1; out=$2
  if [ -f "$out" ]; then
    echo "SKIP_census_$out: file exists" >> "$LOG"
    return
  fi
  "$PY" scripts/replay_branch_census.py --eval-dir "results/$evaldir" \
    --device cuda:2 --out "$out" > "results/q2ws981_census_$(basename "$out" .json).log" 2>&1
  echo "CENSUS_$(basename "$out" .json)_RC=$? $(date -Iseconds)" >> "$LOG"
}
run neval_q2w_base_s981000      --proposal-source memory
run neval_q2w_memwander_s981000 --proposal-source memory --wander-memory
census neval_q2w_base_s981000      results/q2w_census_base_s981000.json
census neval_q2w_memwander_s981000 results/q2w_census_memwander_s981000.json
"$PY" scripts/analyze_wander_mem_pilot.py > results/q2ws981_analysis.log 2>&1
echo "ANALYSIS_RC=$? $(date -Iseconds)" >> "$LOG"
echo "Q2W_S981_END=$(date -Iseconds)" >> "$LOG"
