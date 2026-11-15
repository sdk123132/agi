#!/bin/bash
# probe the PCB project's server-side python environment (read-only)
PY=/home/debian/.venvs/mbsim_venv/bin/python
echo "== interpreter =="
"$PY" -c 'import platform,sys;print("arch",platform.machine(),"py",sys.version.split()[0])'
"$PY" -m pip --version 2>&1 | tail -1
echo "== catboost availability on this platform =="
timeout 150 "$PY" -m pip install --dry-run --no-deps catboost 2>&1 | tail -3
echo "== what IS installed there =="
"$PY" -m pip list 2>/dev/null | head -20
