#!/bin/bash
# v4 component ablations (docs/superpowers/specs/2026-10-31-episodic-v4-ablation-preregistration.md,
# registered 2026-10-31 with section 11.1 rulings). Three independent experiments,
# 30 shards x 100 pairs each, launched in parallel on 176 threads.
set -u
cd /tmp/episodic_v3
OUT=results/episodic_v4_ablation_shards
if [ -e "$OUT" ]; then
  echo "REFUSING_EXISTING_OUTPUT=$OUT"
  exit 2
fi
mkdir -p "$OUT"
echo "ABLATION_START=$(date -Is)"

launch() {
  local name=$1 train0=$2 target0=$3
  for i in $(seq 0 29); do
    train=$((train0 + i * 100))
    target=$((target0 + i * 100))
    OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 /home/debian/venv1cat/bin/python scripts/episodic_cross_world_v4_ablation.py \
      --ablate "$name" --ablation-mode formal --mode formal \
      --training-seed-start "$train" --target-seed-start "$target" \
      --n 100 --horizon 300 --out "$OUT/${name}_shard_$i" > "$OUT/${name}_shard_$i.log" 2>&1 &
  done
}

launch clock 932000 937000
launch action_key 942000 947000
launch distance_band 952000 957000

pids=$(jobs -p)
rc=0
for pid in $pids; do
  wait "$pid" || rc=1
done
echo "ABLATION_END=$(date -Is)"
echo "ABLATION_RC=$rc"
exit "$rc"
