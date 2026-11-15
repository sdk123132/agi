#!/bin/bash
# Run the registered docs/62 analyzer on the corrected data, detached-safe.
set -u
cd /home/debian/agi_viability || exit 2
export PYTHONPATH=/home/debian/venv1cat/lib/python3.11/site-packages
export LD_LIBRARY_PATH=/home/debian/1cat-deps/lib:/usr/lib/llvm-14/lib
{
  echo "ANALYZER START $(date -Is)"
  ./venv_std/bin/python scripts/analyze_h1v2gen.py --out results/h1v2gen_comparisons.json
  echo "ANALYZER_EXIT=$?"
  echo "ANALYZER END $(date -Is)"
} > results/analyze_h1v2gen.log 2>&1
