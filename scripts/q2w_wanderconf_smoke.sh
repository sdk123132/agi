#!/bin/bash
# docs/59 (formal reproduction) dev smoke: 4 pairs per arm at the docs/59 §2
# band starts. A "pair" = one train life + one target life (docs/57 §6 usage).
# seed_offset mechanics: seeds = offset + seed_band("p_dynamics")[:n] with the
# registered p_dynamics band starting at 600 (perturbations.py SEED_BANDS), so
# the docs/59 §2 starts are reached with --seed-offset 982400 (train seeds
# 983000-983003) and --seed-offset 984400 (target seeds 985000-985003).
# Arms: BASE = --proposal-source memory (flag off); MEMWANDER = same +
# --wander-memory. Protocol check after the runs: the wander_memory key is
# recorded ONLY in the MEMWANDER arm's summaries. Smoke lives are pipeline
# validation (the formal run re-runs these seeds canonically, docs/58 §3
# precedent); their survival numbers are not interpreted.
set -u
cd ~/agi_viability
export PYTHONPATH=/home/debian/venv1cat/lib/python3.11/site-packages
export LD_LIBRARY_PATH=/home/debian/1cat-deps/lib:/usr/lib/llvm-14/lib
PY=./venv_std/bin/python
CKPT=results/neural_train_mlp_v5/life.json
LOG=results/q2w_wanderconf_smoke.log
COMMON="--checkpoint $CKPT --conditions p_dynamics --n 4 --horizon 300 --policy constraint --device cuda:2"
echo "WANDERCONF_SMOKE_START=$(date -Iseconds)" >> "$LOG"
run() {
  name=$1; offset=$2; extra=$3
  out="results/neval_wanderconf_smoke_$name"
  rm -rf "$out"
  "$PY" scripts/neural_eval.py $COMMON --seed-offset "$offset" $extra --out "$out" \
    > "results/q2wwconf_smoke_$name.log" 2>&1
  echo "SMOKE_${name}_RC=$? $(date -Iseconds)" >> "$LOG"
}
run base_train      982400 "--proposal-source memory"
run base_target     984400 "--proposal-source memory"
run memwander_train 982400 "--proposal-source memory --wander-memory"
run memwander_target 984400 "--proposal-source memory --wander-memory"
# fire-gate measurability check on the MEMWANDER smoke target slice (docs/58
# §3 smoke discipline: the census path is exercised before the formal launch)
rm -f results/q2w_census_wconf_smoke_memwander_target.json
"$PY" scripts/replay_branch_census.py \
  --eval-dir results/neval_wanderconf_smoke_memwander_target \
  --device cuda:2 --out results/q2w_census_wconf_smoke_memwander_target.json \
  > results/q2wwconf_smoke_census.log 2>&1
echo "SMOKE_CENSUS_RC=$? $(date -Iseconds)" >> "$LOG"
echo "WANDERCONF_SMOKE_END=$(date -Iseconds)" >> "$LOG"
