#!/bin/bash
# Charter 7.2 item 4 driver: 36-minute DDP run on the NVLink group (GPU 0,1,2).
# Waits for any leftover b6 process first so the throughput samples are clean.
set -u
cd /tmp/plat_bench
. /home/debian/1cat-env.sh 2>/dev/null
while ps -ef | grep -q "[b]6_resume.py"; do sleep 2; done
echo "B4_START $(date -Is)"
CUDA_VISIBLE_DEVICES=0,1,2 timeout 3000 /home/debian/venv1cat/bin/python -m torch.distributed.run \
  --nproc_per_node=3 --master_port=29591 b4_long.py --minutes 36 --batch 8 \
  --log-every 40 --sample-sec 30 --probe-sec 300 > b4.log 2>&1
echo "B4_RC=$? $(date -Is)"
echo "--- xid/nvrm since boot ---"
dmesg 2>/dev/null | grep -iE "xid|nvrm" | tail -5
echo "--- ecc/retired/temp after run ---"
nvidia-smi --query-gpu=index,ecc.errors.uncorrected.aggregate.total,retired_pages.pending,temperature.gpu,power.draw --format=csv,noheader
echo B4_DONE
