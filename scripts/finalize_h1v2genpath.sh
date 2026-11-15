#!/bin/bash
# Wait for the docs/71 AG-path run, then compute the path comparison.
set -u
cd /home/debian/agi_viability || exit 2
export PYTHONPATH=/home/debian/venv1cat/lib/python3.11/site-packages
export LD_LIBRARY_PATH=/home/debian/1cat-deps/lib:/usr/lib/llvm-14/lib
while ! grep -q '^PATH_END=' results/h1v2genpath_driver.log 2>/dev/null; do sleep 30; done
./venv_std/bin/python scripts/compare_path.py > results/h1v2genpath_compare.log 2>&1
echo "COMPARE_RC=$?" >> results/h1v2genpath_compare.log
