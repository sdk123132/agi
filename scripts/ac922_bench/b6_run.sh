#!/bin/bash
# Charter 7.2 item 6 driver: train, SIGKILL the *python* process, then resume.
# NOTE: launching through `timeout` makes $! the timeout wrapper, not python --
# killing it leaves training running. Kill the python pid and also pkill by name.
set -u
cd /tmp/plat_bench
. /home/debian/1cat-env.sh 2>/dev/null
PY=/home/debian/venv1cat/bin/python
rm -rf b6
mkdir -p b6
echo "RUN1_START $(date -Is)"
$PY b6_resume.py --tag run1 --steps 400 --ckpt-every 50 > b6_run1.log 2>&1 &
PID=$!
echo "PY_PID=$PID"
T0=$(date +%s)
while [ ! -f b6/ck_step000150.pt ]; do
  sleep 0.2
  if ! kill -0 $PID 2>/dev/null; then echo "RUN1_EXITED_EARLY"; break; fi
  if [ $(( $(date +%s) - T0 )) -gt 240 ]; then echo "WAIT_CKPT_TIMEOUT"; break; fi
done
sleep 1.0
BEFORE=$(wc -l < b6/run1_loss.jsonl)
kill -9 $PID 2>/dev/null
pkill -9 -f b6_resume.py 2>/dev/null
wait $PID 2>/dev/null
echo "RUN1_KILLED rc=$? loss_lines_at_kill=$BEFORE at $(date -Is)"
sleep 2
AFTER=$(wc -l < b6/run1_loss.jsonl)
echo "loss_lines_after_kill=$AFTER (equal = training really stopped)"
echo -n "survivors: "; ps -ef | grep -c "[b]6_resume.py"
echo "ckpts:"; ls -l b6/ck_step*.pt | tail -3
echo "run1 last 2 loss rows:"; tail -2 b6/run1_loss.jsonl
echo "RUN2_RESUME $(date -Is)"
$PY b6_resume.py --tag run2 --steps 400 --ckpt-every 50 --resume auto > b6_run2.log 2>&1
echo "RUN2_RC=$?"
grep -E "CKPT_LOAD_FAILED|resume|SAVED|RUN_END" b6_run2.log | cut -c1-220
echo "COMPARE"
$PY b6_resume.py --compare
echo B6_DONE
