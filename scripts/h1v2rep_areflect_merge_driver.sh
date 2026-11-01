#!/bin/bash
# docs/61 A' merge pass: folds the 15 shard records into
# results/areflect_p2250/summary.json. Hard-gates on 100% chain verification
# + replay before writing. --paired-summary records the C-TR summary (the
# other arm of the docs/61 pairing); pass "none" only if C-TR failed.
set -u
cd /home/debian/agi_viability
export PYTHONPATH=/home/debian/venv1cat/lib/python3.11/site-packages
export LD_LIBRARY_PATH=/home/debian/1cat-deps/lib:/usr/lib/llvm-14/lib
PAIRED=${1:-results/neval_h1v2rep_ctr/summary.json}
echo "AREFLECT_P2250_MERGE_START=$(date -Is) paired=$PAIRED" >> results/h1v2rep_areflect_driver.log
./venv_std/bin/python scripts/areflect_cross_world_eval.py \
  --merge \
  --target-seed-start 210800 \
  --n 2250 --horizon 300 \
  --out results/areflect_p2250 \
  --records results/areflect_p2250_records \
  --prereg "docs/61_H1v2超越七条件正式复现预注册.md" \
  --condition-label "cross_world_p_hazard_offset210000_replication" \
  --paired-summary "$PAIRED" > results/h1v2rep_areflect_merge.log 2>&1
rc=$?
echo "AREFLECT_P2250_MERGE_END=$(date -Is) rc=$rc" >> results/h1v2rep_areflect_driver.log
exit "$rc"
