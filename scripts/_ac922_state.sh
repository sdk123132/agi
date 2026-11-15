#!/bin/bash
# read-only: what does the machine actually have? (CUDA vs torch) + aux service states
echo "== driver / toolkit =="
nvidia-smi --query-gpu=driver_version --format=csv,noheader | head -1
nvcc --version | tail -2
ls /usr/local/cuda*/lib64/libcudart.so* 2>/dev/null | head -3
python3 - <<'PY'
try:
    import torch
    print("torch", torch.__version__, "cuda_build", torch.version.cuda, "avail", torch.cuda.is_available())
except Exception as exc:
    print("torch import failed:", exc)
PY
echo "== aux services =="
for s in ac922-qqvm-tunnel ac922-qqbridge llm-gateway ac922-novnc ac922-qqvm; do
  printf '%-22s active=%-9s enabled=%s\n' "$s" "$(systemctl is-active "$s")" "$(systemctl is-enabled "$s" 2>/dev/null)"
done
echo "== my run =="
tail -n 1 /home/debian/curiosity_v03/v013check/results/l2real_exhaustive_progress.log
