#!/bin/bash
set -u
cd /home/debian/agi_viability || exit 2
export PYTHONPATH=/home/debian/venv1cat/lib/python3.11/site-packages
export LD_LIBRARY_PATH=/home/debian/1cat-deps/lib:/usr/lib/llvm-14/lib
while ! grep -q '^REP3_END=' results/rep3_driver.log 2>/dev/null; do sleep 30; done
./venv_std/bin/python scripts/compare_rep3.py > results/rep3_compare.log 2>&1
echo "REP3_COMPARE_RC=$?" >> results/rep3_compare.log
