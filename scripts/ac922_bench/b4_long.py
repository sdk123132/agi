"""Charter 7.2 item 4: long-running throughput / communication / fault record.

DDP over the free GPUs for --minutes, logging a windowed throughput sample plus a
periodic GPU telemetry row (temp, power, clocks, util, ECC) and an all_reduce probe.
"""
import argparse
import json
import os
import subprocess
import time

import torch
import torch.distributed as dist
import torch.nn as nn
from torch.nn.parallel import DistributedDataParallel as DDP

from toylib import ToyGPT, amp_ctx, count_params, jlog, make_batch, make_scaler

SMI = ("nvidia-smi --query-gpu=timestamp,index,temperature.gpu,power.draw,"
       "clocks.sm,clocks.mem,utilization.gpu,memory.used,"
       "ecc.errors.uncorrected.aggregate.total,retired_pages.pending "
       "--format=csv,noheader")


def gpu_row(path):
    try:
        out = subprocess.run(SMI.split(), capture_output=True, text=True, timeout=30).stdout
        with open(path, "a") as f:
            for line in out.strip().split("\\n"):
                if line.strip():
                    f.write(line.strip() + "\\n")
    except Exception as e:
        with open(path, "a") as f:
            f.write("SMI_ERROR %s\\n" % e)


def allreduce_probe(dev, world, mib=16, iters=15):
    n = mib * 2 ** 20 // 2
    t = torch.ones(n, dtype=torch.float16, device=dev)
    for _ in range(3):
        dist.all_reduce(t)
    torch.cuda.synchronize()
    t0 = time.time()
    for _ in range(iters):
        dist.all_reduce(t)
    torch.cuda.synchronize()
    return round((time.time() - t0) * 1000 / iters, 3)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--minutes", type=float, default=35.0)
    ap.add_argument("--d", type=int, default=768)
    ap.add_argument("--layers", type=int, default=8)
    ap.add_argument("--heads", type=int, default=12)
    ap.add_argument("--vocab", type=int, default=32000)
    ap.add_argument("--seq", type=int, default=512)
    ap.add_argument("--batch", type=int, default=8)
    ap.add_argument("--log-every", type=int, default=20)
    ap.add_argument("--sample-sec", type=float, default=30.0)
    ap.add_argument("--probe-sec", type=float, default=300.0)
    ap.add_argument("--tag", default="b4")
    a = ap.parse_args()

    rank = int(os.environ.get("RANK", "0"))
    local = int(os.environ.get("LOCAL_RANK", "0"))
    world = int(os.environ.get("WORLD_SIZE", "1"))
    dev = torch.device("cuda:%d" % local)
    torch.cuda.set_device(local)
    dist.init_process_group("nccl")
    torch.manual_seed(1234 + rank)

    model = DDP(ToyGPT(a.vocab, a.d, a.layers, a.heads, seq=a.seq).to(dev),
                device_ids=[local], gradient_as_bucket_view=True)
    npar = count_params(model)
    opt = torch.optim.AdamW(model.parameters(), lr=1e-4)
    scaler = make_scaler()

    csv = "/tmp/plat_bench/%s_gpu.csv" % a.tag
    if rank == 0:
        with open(csv, "w") as f:
            f.write("# " + SMI + "\\n")
    jlog("start", rank=rank, world=world, params=npar, bill=round(npar / 1e9, 4),
         global_batch=a.batch * world, seq=a.seq, minutes=a.minutes,
         gpu=torch.cuda.get_device_name(local), pid=os.getpid(),
         nccl=str(torch.cuda.nccl.version()))

    tok_per_step = a.batch * a.seq
    t_begin = time.time()
    deadline = t_begin + a.minutes * 60
    next_sample = t_begin
    next_probe = t_begin + a.probe_sec
    step = 0
    loss_acc = 0.0
    loss_n = 0
    win_t0 = t_begin
    win_steps = 0
    crash = None
    try:
        while time.time() < deadline:
            x, y = make_batch(step, a.batch, a.seq, a.vocab, dev)
            opt.zero_grad(set_to_none=True)
            with amp_ctx():
                out = model(x)
            loss = nn.functional.cross_entropy(out.view(-1, a.vocab), y.reshape(-1))
            del out
            scaler.scale(loss).backward()
            scaler.step(opt)
            scaler.update()
            loss_acc += float(loss.detach())
            loss_n += 1
            step += 1
            now = time.time()
            win_steps += 1
            if rank == 0 and now >= next_sample:
                gpu_row(csv)
                next_sample = now + a.sample_sec
            if step % a.log_every == 0 and rank == 0:
                wall = now - t_begin
                win_dt = now - win_t0
                jlog("sample", step=step, wall_s=round(wall, 1),
                     win_tok_per_s=round(tok_per_step * world * win_steps / max(win_dt, 1e-9), 1),
                     loss_mean=round(loss_acc / max(loss_n, 1), 4),
                     mean_step_ms=round(1000.0 * wall / max(step, 1), 2),
                     peak_mib=round(torch.cuda.max_memory_allocated() / 2 ** 20, 1))
                win_t0 = now
                win_steps = 0
                loss_acc = 0.0
                loss_n = 0
            if now >= next_probe:
                ms = allreduce_probe(dev, world)
                if rank == 0:
                    jlog("comm", wall_s=round(now - t_begin, 1), ar_ms=ms,
                         ar_gbps=round(16 * 2 * (world - 1) / world / (ms / 1000) / 1024, 2))
                next_probe = now + a.probe_sec
    except Exception as e:
        crash = "%s: %s" % (type(e).__name__, str(e)[:200])
        jlog("crash", rank=rank, error=crash)

    wall = time.time() - t_begin
    dist.barrier()
    jlog("final", rank=rank, step=step, wall_s=round(wall, 1), crash=crash,
         mean_step_ms=round(1000.0 * wall / max(step, 1), 2),
         global_tok_per_s=round(tok_per_step * world * step / wall, 1),
         peak_mib=round(torch.cuda.max_memory_allocated() / 2 ** 20, 1))
    if rank == 0:
        gpu_row(csv)
        print("B4_DONE steps=%d wall_s=%.1f tok_per_s=%.1f" %
              (step, wall, tok_per_step * world * step / wall), flush=True)
    dist.destroy_process_group()


if __name__ == "__main__":
    main()
