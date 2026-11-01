#!/bin/bash
# docs/59 formal reproduction driver (wander-mem, 18 slices x 50 pairs per arm):
# BASE (registered memory arm, flag off) vs MEMWANDER (same + --wander-memory),
# eval-only on the v0.5 mlp_v5 checkpoint, condition p_dynamics, horizon 300,
# policy constraint, always-veto. Same implementation as the docs/58 pilot
# (zero code changes, "同一实现、只加样本").
#
# Seed mechanics: seeds = seed_offset + seed_band("p_dynamics")[:50]; the
# registered p_dynamics band is range(600, 680) (perturbations.py), so slice i
# (i = 0..17) uses:
#   target seeds 985000+50i .. 985000+50i+49  -> --seed-offset $((984400 + 50*i))
#   train  seeds 983000+50i .. 983000+50i+49  -> --seed-offset $((982400 + 50*i))
# (docs/59 §2 bands: train 983000-983899, target 985000-985899, zero overlap
# with the consumed/registered 979/980/981/982 segments.)
#
# Per arm: 18 target slices (results/neval_wanderconf_<arm>/sliceXX) + its own
# 18 train slices (results/neval_wanderconf_train_<arm>/sliceXX), each slice
# one neural_eval run of 50 lives with that arm's own flag (docs/58 pilot arm
# construction; train lives are archived, NOT in the target pairing).
# Then the branch census replay per target slice (fire-gate source) and the
# mechanical comparison script. Everything sequential, one process at a time
# (docs/45 computation discipline), one log line per step with RC + timestamp.
set -u
cd ~/agi_viability
export PYTHONPATH=/home/debian/venv1cat/lib/python3.11/site-packages
export LD_LIBRARY_PATH=/home/debian/1cat-deps/lib:/usr/lib/llvm-14/lib
PY=./venv_std/bin/python
CKPT=results/neural_train_mlp_v5/life.json
LOG=results/q2w_wanderconf_s983_driver.log
COMMON="--checkpoint $CKPT --conditions p_dynamics --n 50 --horizon 300 --policy constraint --device cuda:2"
{
  echo "WANDERCONF_START=$(date -Iseconds)"
  echo "LAUNCH_LOAD=$(uptime)"
  echo "LAUNCH_GPU2=$(nvidia-smi --query-gpu=index,temperature.gpu,memory.used --format=csv,noheader -i 2)"
} >> "$LOG"
run_slice() {
  name=$1; offset=$2; extra=$3
  out="results/$name"
  tag=${name//\//_}
  if [ -f "$out/summary.json" ]; then
    echo "SKIP_${tag}: summary exists" >> "$LOG"
    return
  fi
  rm -rf "$out"
  "$PY" scripts/neural_eval.py $COMMON --seed-offset "$offset" $extra --out "$out" \
    > "results/q2wwconf_${tag}.log" 2>&1
  echo "EVAL_${tag}_RC=$? $(date -Iseconds)" >> "$LOG"
}
i=0
while [ "$i" -lt 18 ]; do
  s=$(printf "%02d" "$i")
  toff=$((984400 + 50 * i))
  roff=$((982400 + 50 * i))
  run_slice "neval_wanderconf_base/slice$s"            "$toff" "--proposal-source memory"
  run_slice "neval_wanderconf_memwander/slice$s"       "$toff" "--proposal-source memory --wander-memory"
  run_slice "neval_wanderconf_train_base/slice$s"      "$roff" "--proposal-source memory"
  run_slice "neval_wanderconf_train_memwander/slice$s" "$roff" "--proposal-source memory --wander-memory"
  i=$((i + 1))
done
census() {
  evaldir=$1; out=$2
  if [ -f "$out" ]; then
    echo "SKIP_census_$(basename "$out" .json): file exists" >> "$LOG"
    return
  fi
  "$PY" scripts/replay_branch_census.py --eval-dir "results/$evaldir" \
    --device cuda:2 --out "$out" \
    > "results/q2wwconf_census_$(basename "$out" .json).log" 2>&1
  echo "CENSUS_$(basename "$out" .json)_RC=$? $(date -Iseconds)" >> "$LOG"
}
i=0
while [ "$i" -lt 18 ]; do
  s=$(printf "%02d" "$i")
  census "neval_wanderconf_base/slice$s"      "results/q2w_census_wconf_base_slice$s.json"
  census "neval_wanderconf_memwander/slice$s" "results/q2w_census_wconf_memwander_slice$s.json"
  i=$((i + 1))
done
"$PY" scripts/analyze_wanderconf.py > results/q2wwconf_analysis.log 2>&1
echo "ANALYSIS_RC=$? $(date -Iseconds)" >> "$LOG"
echo "WANDERCONF_END=$(date -Iseconds)" >> "$LOG"
