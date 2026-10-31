"""All-reduce bandwidth vs message size, to explain DDP scaling on this box."""
import argparse
import os
import time

import torch
import torch.distributed as dist

ap = argparse.ArgumentParser()
ap.add_argument("--sizes", default="4,16,64,256")
ap.add_argument("--iters", type=int, default=10)
a = ap.parse_args()

rank = int(os.environ.get("RANK", "0"))
local = int(os.environ.get("LOCAL_RANK", "0"))
world = int(os.environ.get("WORLD_SIZE", "1"))
torch.cuda.set_device(local)
dist.init_process_group("nccl")

for mib in [int(s) for s in a.sizes.split(",")]:
    n = mib * 2 ** 20 // 4
    t = torch.ones(n, dtype=torch.float32, device="cuda")
    for _ in range(3):
        dist.all_reduce(t)
    torch.cuda.synchronize()
    t0 = time.time()
    for _ in range(a.iters):
        dist.all_reduce(t)
    torch.cuda.synchronize()
    ms = (time.time() - t0) * 1000 / a.iters
    if rank == 0:
        eff = mib * 2.0 * (world - 1) / world
        print("@@ " + '{"mib": %d, "world": %d, "ms": %.3f, "gbps": %.2f, "nccl": "%s"}'
              % (mib, world, ms, eff / (ms / 1000) / 1024, torch.cuda.nccl.version()), flush=True)
    dist.barrier()

if rank == 0:
    print("AR_DONE world=%d" % world, flush=True)
dist.destroy_process_group()
