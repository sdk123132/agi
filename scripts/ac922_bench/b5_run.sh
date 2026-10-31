#!/bin/bash
# Charter 7.2 item 5 driver: measure each phase-0 segment alone, then all three at once.
set -u
cd /tmp/plat_bench
. /home/debian/1cat-env.sh 2>/dev/null
PY=/home/debian/venv1cat/bin/python
rm -rf b5_events b5logs
mkdir -p b5_events b5logs
C="--d 512 --layers 6 --heads 8 --vocab 32000 --seq 256 --batch 8 --eventdir /tmp/plat_bench/b5_events"
echo "PHASE solo_train $(date -Is)"
timeout 200 $PY b5_role.py --role train --seconds 90 $C > b5logs/solo_train.log 2>&1
echo "PHASE solo_env $(date -Is)"
timeout 200 $PY b5_role.py --role env --seconds 60 --tag env $C > b5logs/solo_env.log 2>&1
echo "PHASE solo_replay $(date -Is)"
timeout 200 $PY b5_role.py --role replay --seconds 60 --workers 4 $C > b5logs/solo_replay.log 2>&1
echo "PHASE concurrent $(date -Is)"
timeout 200 $PY b5_role.py --role env --seconds 150 --tag conc $C > b5logs/conc_env.log 2>&1 &
EPID=$!
timeout 200 $PY b5_role.py --role replay --seconds 140 --workers 4 $C > b5logs/conc_replay.log 2>&1 &
RPID=$!
sleep 5
timeout 200 $PY b5_role.py --role train --seconds 135 $C > b5logs/conc_train.log 2>&1
wait $EPID $RPID 2>/dev/null
echo "PHASE done $(date -Is)"
grep -h "role_final" b5logs/*.log
echo B5_DONE
