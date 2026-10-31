"""Charter 7.2 item 3: real activation / gradient / optimizer-state memory.

Builds one ~0.5B toy model, then sweeps (batch, seq) measuring the memory actually
taken by each component. OOM is recorded as data, not as a crash.
"""
import argparse
import gc
import json

import torch
import torch.nn as nn

from toylib import ToyGPT, amp_ctx, count_params, jlog, make_batch, make_scaler

MIB = 2 ** 20


def mib(x):
    return round(x / MIB, 1)


def tensor_bytes(tensors):
    return sum(t.numel() * t.element_size() for t in tensors if t is not None)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--d", type=int, default=1280)
    ap.add_argument("--layers", type=int, default=20)
    ap.add_argument("--heads", type=int, default=16)
    ap.add_argument("--vocab", type=int, default=32000)
    ap.add_argument("--maxseq", type=int, default=512)
    ap.add_argument("--configs", default="1x128,1x256,1x512,2x256,2x512,4x512")
    ap.add_argument("--dev", type=int, default=0)
    ap.add_argument("--noamp", action="store_true")
    a = ap.parse_args()

    dev = torch.device("cuda:%d" % a.dev)
    torch.cuda.set_device(a.dev)
    torch.manual_seed(0)

    model = ToyGPT(a.vocab, a.d, a.layers, a.heads, seq=a.maxseq).to(dev)
    npar = count_params(model)
    pbytes = tensor_bytes(list(model.parameters()))
    opt = torch.optim.AdamW(model.parameters(), lr=1e-4)
    scaler = make_scaler(enabled=not a.noamp)
    gpu_total = torch.cuda.get_device_properties(a.dev).total_memory
    jlog("model", params=npar, bill=round(npar / 1e9, 4), d=a.d, layers=a.layers,
         heads=a.heads, vocab=a.vocab, maxseq=a.maxseq, amp=not a.noamp,
         param_mib=mib(pbytes), param_bytes_per_param=round(pbytes / npar, 3),
         gpu=torch.cuda.get_device_name(a.dev), gpu_total_mib=mib(gpu_total),
         gpu_free_mib=mib(torch.cuda.mem_get_info(a.dev)[0]))

    rows = []
    for cfg in a.configs.split(","):
        b, s = [int(v) for v in cfg.lower().split("x")]
        torch.cuda.empty_cache()
        gc.collect()
        row = dict(batch=b, seq=s, ok=False)
        try:
            grads_bytes = 0
            for p in model.parameters():
                p.grad = None
            opt.state.clear()
            torch.cuda.reset_peak_memory_stats()
            x, y = make_batch(0, b, s, a.vocab, dev)
            if a.noamp:
                out = model(x)
            else:
                with amp_ctx():
                    out = model(x)
            loss = nn.functional.cross_entropy(out.view(-1, a.vocab), y.reshape(-1))
            logits_mib = mib(out.numel() * out.element_size())
            del out
            alloc_fwd = torch.cuda.memory_allocated()
            scaler.scale(loss).backward()
            grads_bytes = tensor_bytes([p.grad for p in model.parameters()])
            alloc_bwd = torch.cuda.memory_allocated()
            scaler.step(opt)
            scaler.update()
            if not opt.state:  # first step can be skipped on inf grads
                x, y = make_batch(1, b, s, a.vocab, dev)
                opt.zero_grad(set_to_none=True)
                with amp_ctx():
                    out = model(x)
                loss = nn.functional.cross_entropy(out.view(-1, a.vocab), y.reshape(-1))
                del out
                scaler.scale(loss).backward()
                scaler.step(opt)
                scaler.update()
            alloc_step = torch.cuda.memory_allocated()
            peak = torch.cuda.max_memory_allocated()
            obs_bytes = tensor_bytes([t for st in opt.state.values()
                                      for t in st.values() if torch.is_tensor(t)])
            static = pbytes + grads_bytes + obs_bytes
            row.update(ok=True,
                       param_mib=mib(pbytes), grad_mib=mib(grads_bytes),
                       optim_mib=mib(obs_bytes), static_mib=mib(static),
                       act_fwd_mib=mib(alloc_fwd - pbytes - logits_mib),
                       logits_mib=logits_mib,
                       alloc_fwd_mib=mib(alloc_fwd), alloc_bwd_mib=mib(alloc_bwd),
                       alloc_step_mib=mib(alloc_step), peak_mib=mib(peak),
                       transient_mib=mib(peak - static),
                       reserved_mib=mib(torch.cuda.memory_reserved()),
                       grad_bytes_per_param=round(grads_bytes / npar, 3),
                       optim_bytes_per_param=round(obs_bytes / npar, 3),
                       total_bytes_per_param=round(static / npar, 3),
                       peak_bytes_per_param=round(peak / npar, 3),
                       headroom_mib=mib(gpu_total - peak))
            del loss, x, y
            for p in model.parameters():
                p.grad = None
        except RuntimeError as e:
            msg = str(e).replace("\n", " ")[:160]
            row["error"] = msg
            row["oom"] = "out of memory" in msg.lower()
            for p in model.parameters():
                p.grad = None
            opt.state.clear()
            torch.cuda.empty_cache()
        rows.append(row)
        jlog("scan", **row)
    print("B3_ROWS " + json.dumps(rows), flush=True)
    print("B3_DONE", flush=True)


if __name__ == "__main__":
    main()
