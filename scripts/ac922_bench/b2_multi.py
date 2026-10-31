"""Charter 7.2 item 2: multi-GPU small-scale training (DDP, plus a sharded attempt).

Launched with torchrun. Every rank prints its own step time (straggler visibility);
rank 0 additionally microbenchmarks all_reduce so communication cost is separated
from compute cost.
"""
import argparse
import os
import time

import torch
import torch.distributed as dist
import torch.nn as nn
from torch.nn.parallel import DistributedDataParallel as DDP

from toylib import ToyGPT, amp_ctx, count_params, jlog, make_batch, make_scaler


def allreduce_probe(dev, world, mib=16, iters=20):
    n = mib * 2 ** 20 // 2
    t = torch.ones(n, dtype=torch.float16, device=dev)
    for _ in range(3):
        dist.all_reduce(t)
    torch.cuda.synchronize()
    t0 = time.time()
    for _ in range(iters):
        dist.all_reduce(t)
    torch.cuda.synchronize()
    ms = (time.time() - t0) * 1000 / iters
    # algorithm bandwidth: bytes moved per rank = 2*(world-1)/world * nbytes
    eff = mib * 2 * (world - 1) / world
    return dict(ar_mib=mib, ar_ms=round(ms, 3), ar_gbps=round(eff / (ms / 1000) / 1024, 2))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--shard", action="store_true")
    ap.add_argument("--d", type=int, default=768)
    ap.add_argument("--layers", type=int, default=8)
    ap.add_argument("--heads", type=int, default=12)
    ap.add_argument("--vocab", type=int, default=32000)
    ap.add_argument("--seq", type=int, default=512)
    ap.add_argument("--batch", type=int, default=4, help="per-rank micro batch")
    ap.add_argument("--warmup", type=int, default=5)
    ap.add_argument("--steps", type=int, default=40)
    ap.add_argument("--noamp", action="store_true")
    a = ap.parse_args()

    rank = int(os.environ.get("RANK", "0"))
    local = int(os.environ.get("LOCAL_RANK", "0"))
    world = int(os.environ.get("WORLD_SIZE", "1"))
    dev = torch.device("cuda:%d" % local)
    torch.cuda.set_device(local)
    dist.init_process_group("nccl")
    torch.manual_seed(1234 + rank)

    model = ToyGPT(a.vocab, a.d, a.layers, a.heads, seq=a.seq).to(dev)
    npar = count_params(model)
    scaler = make_scaler(enabled=not a.noamp)

    shard_err = None
    if a.shard:
        try:
            from torch.distributed.fsdp import fully_shard, MixedPrecisionPolicy
            pol = MixedPrecisionPolicy(param_dtype=torch.float16,
                                       reduce_dtype=torch.float16,
                                       output_dtype=torch.float16)
            for blk in model.blocks:
                fully_shard(blk, mp_policy=pol)
            fully_shard(model, mp_policy=pol)
            wrapped = model
            mode = "fsdp_fully_shard"
        except Exception as e:
            shard_err = "%s: %s" % (type(e).__name__, e)
            wrapped = None
            mode = "fsdp_failed"
    else:
        wrapped = DDP(model, device_ids=[local], gradient_as_bucket_view=True)
        mode = "ddp"

    if rank == 0:
        jlog("setup", mode=mode, world=world, params=npar, bill=round(npar / 1e9, 4),
             shard_error=shard_err, gpu=torch.cuda.get_device_name(local),
             nparams_torch_dist=str(torch.distributed.is_available()),
             nccl_version=str(torch.cuda.nccl.version()))

    if wrapped is None:
        dist.barrier()
        if rank == 0:
            jlog("result", mode=mode, ok=False, error=shard_err)
            print("B2_FAILED", flush=True)
        dist.destroy_process_group()
        return

    opt = torch.optim.AdamW(wrapped.parameters(), lr=1e-4)
    step_times = []
    losses = []
    total = a.warmup + a.steps
    t_start = time.time()
    for i in range(total):
        x, y = make_batch(i, a.batch, a.seq, a.vocab, dev)
        opt.zero_grad(set_to_none=True)
        torch.cuda.synchronize()
        t0 = time.time()
        if a.noamp:
            out = wrapped(x)
        else:
            with amp_ctx():
                out = wrapped(x)
        loss = nn.functional.cross_entropy(out.view(-1, a.vocab), y.reshape(-1))
        del out
        scaler.scale(loss).backward()
        scaler.step(opt)
        scaler.update()
        torch.cuda.synchronize()
        dt = time.time() - t0
        if i >= a.warmup:
            step_times.append(dt)
            losses.append(float(loss.detach()))
    wall = time.time() - t_start

    st = sorted(step_times)
    tok = a.batch * a.seq
    mean_s = sum(step_times) / len(step_times)
    ar = allreduce_probe(dev, world)
    jlog("rank", rank=rank, mode=mode, steps=len(step_times),
         step_ms_mean=round(mean_s * 1000, 2),
         step_ms_p50=round(st[len(st) // 2] * 1000, 2),
         step_ms_max=round(st[-1] * 1000, 2),
         tok_per_s_rank=round(tok / mean_s, 1),
         peak_mib=round(torch.cuda.max_memory_allocated() / 2 ** 20, 1),
         loss_first=round(losses[0], 4), loss_last=round(losses[-1], 4), **ar)
    dist.barrier()
    if rank == 0:
        jlog("result", mode=mode, ok=True, world=world, params=npar,
             global_batch=a.batch * world, seq=a.seq,
             global_tok_per_s=round(tok * world / mean_s, 1),
             overall_wall_s=round(wall, 2),
             global_tflops_6N=round(6.0 * npar * tok * world / mean_s / 1e12, 2),
             loss_first=round(losses[0], 4), loss_last=round(losses[-1], 4))
        print("B2_DONE", mode, flush=True)
    dist.destroy_process_group()


if __name__ == "__main__":
    main()
