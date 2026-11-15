#!/bin/bash
# Wait for the docs/67 AG4 run to finish, then compute the 7-condition comparison.
set -u
cd /home/debian/agi_viability || exit 2
export PYTHONPATH=/home/debian/venv1cat/lib/python3.11/site-packages
export LD_LIBRARY_PATH=/home/debian/1cat-deps/lib:/usr/lib/llvm-14/lib
while ! grep -q '^AG4_END=' results/h1v2genag4_driver.log 2>/dev/null; do sleep 30; done
./venv_std/bin/python scripts/compare_h1v2genag.py > results/h1v2genag_compare_all.log 2>&1
echo "COMPARE_ALL_RC=$?" >> results/h1v2genag_compare_all.log
