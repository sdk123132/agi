#!/bin/bash
# docs/62 §6 rework -- one-shot finalize on the AC922 host (192.168.214.3).
# Purpose: with the corrected v2 A' data already on disk, (1) rebuild the missing
# p_hazard A' summary from its records with the CORRECT prereg string (so it
# matches the other six and passes the analyzer's A' assertions), then (2) run
# the REGISTERED analyzer to regenerate results/h1v2gen_comparisons.json on the
# correct data (the stored one is the stale 15:33 §5 output).
#
# Idempotent: safe to re-run. Backs up the stale comparisons.json once.
# Run it detached so a flaky PC<->host link cannot kill it:
#   setsid nohup bash ~/agi_viability/scripts/finalize_h1v2gen_remote.sh \
#       > ~/agi_viability/results/finalize_h1v2gen.log 2>&1 < /dev/null & disown
set -u
cd ~/agi_viability || { echo "FATAL: ~/agi_viability not found"; exit 2; }

export PYTHONPATH=/home/debian/venv1cat/lib/python3.11/site-packages
export LD_LIBRARY_PATH=/home/debian/1cat-deps/lib:/usr/lib/llvm-14/lib
PY=./venv_std/bin/python
PREREG="docs/62_H1v2超越七条件推广预注册.md"

echo "=== FINALIZE START $(date -Is) ==="

# --- 1) rebuild p_hazard A' summary (records lack 'condition'; add it) --------
mkdir -p results/h1v2gen_aprime_p_hazard_records
$PY - <<'PY'
import json
src = "results/h1v2gen_aprime_p_hazard_record.jsonl"
dst = "results/h1v2gen_aprime_p_hazard_records/shard_0.jsonl"
n = 0
with open(src) as f, open(dst, "w") as g:
    for line in f:
        if not line.strip():
            continue
        r = json.loads(line)
        r["condition"] = "p_hazard"          # old runner omitted it; seeds+logs confirm p_hazard
        n += 1
        g.write(json.dumps(r, ensure_ascii=False, sort_keys=True) + "\n")
print("p_hazard records patched:", n)
PY
$PY scripts/areflect_h1v2gen_eval.py --merge --mode formal \
  --condition p_hazard --target-seed-start 340800 --n 1100 --horizon 300 \
  --out results/h1v2gen_aprime_p_hazard \
  --records results/h1v2gen_aprime_p_hazard_records \
  --prereg "$PREREG" \
  --condition-label "h1v2gen_p_hazard_seg340800-341899" \
  --paired-summary results/h1v2gen_ctr_p_hazard/summary.json \
  || { echo "FATAL: p_hazard merge failed"; exit 3; }

# --- 2) registered analyzer -> formal comparisons on correct data ------------
if [ ! -f results/h1v2gen_comparisons.json.bak ]; then
  cp results/h1v2gen_comparisons.json results/h1v2gen_comparisons.json.bak 2>/dev/null || true
  echo "backed up stale comparisons -> results/h1v2gen_comparisons.json.bak"
fi
$PY scripts/analyze_h1v2gen.py --out results/h1v2gen_comparisons.json \
  || { echo "FATAL: analyzer failed"; exit 4; }

echo "=== FINALIZE DONE $(date -Is) ==="
echo "--- verdict (mechanically generated) ---"
$PY - <<'PY'
import json
d = json.load(open("results/h1v2gen_comparisons.json"))
print("verdict:", d.get("h1v2_gen_verdict"))
for c, v in d.get("conditions", {}).items():
    print(f"{c:20s} steps {v.get('steps_mean_diff'):+.3f} "
          f"[{v.get('steps_ci95',[None,None])[0]:+.3f},{v.get('steps_ci95',[None,None])[1]:+.3f}] "
          f"{v.get('steps_three_state')}")
PY
