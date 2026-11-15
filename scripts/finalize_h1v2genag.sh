#!/bin/bash
# Wait for the docs/64 AG run to finish (AG_END sentinel), then compute the
# registered paired comparison. Runs detatched via systemd-run.
set -u
cd /home/debian/agi_viability || exit 2
export PYTHONPATH=/home/debian/venv1cat/lib/python3.11/site-packages
export LD_LIBRARY_PATH=/home/debian/1cat-deps/lib:/usr/lib/llvm-14/lib
LOG=results/h1v2genag_driver.log
while ! grep -q '^AG_END=' "$LOG" 2>/dev/null; do sleep 30; done
echo "AG_WAIT_DONE=$(date -Is)" >> results/h1v2genag_compare.log
./venv_std/bin/python scripts/compare_h1v2genag.py >> results/h1v2genag_compare.log 2>&1
echo "COMPARE_RC=$?" >> results/h1v2genag_compare.log
