"""Numerical check of NCCL all_reduce: every rank contributes rank+1, sum must be w(w+1)/2."""
import os

import torch
import torch.distributed as dist

dist.init_process_group("nccl")
r = int(os.environ.get("RANK", "0"))
w = int(os.environ.get("WORLD_SIZE", "1"))
torch.cuda.set_device(int(os.environ.get("LOCAL_RANK", "0")))
t = torch.full((4,), float(r + 1), device="cuda")
dist.all_reduce(t)
exp = w * (w + 1) / 2.0
ok = abs(float(t[0]) - exp) < 1e-6
if r == 0:
    print("AR_VALUE %s EXPECT %.1f OK %s WORLD %d" % (t.tolist(), exp, ok, w), flush=True)
dist.barrier()
dist.destroy_process_group()
