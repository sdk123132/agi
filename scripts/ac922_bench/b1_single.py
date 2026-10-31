"""Charter 7.2 item 1: single-GPU FP16 forward / backward / checkpoint round-trip.

Reports per-phase time, memory at each phase, throughput, and ckpt save/load cost.
"""
import argparse
import os
import time

import torch
import torch.nn as nn

from toylib import ToyGPT, amp_ctx, count_params, jlog, make_batch, make_scaler


def mib(x):
    return round(x / 2 ** 20, 1)


def snap():
    return dict(alloc_mib=mib(torch.cuda.memory_allocated()),
                peak_mib=mib(torch.cuda.max_memory_allocated()),
                reserved_mib=mib(torch.cuda.memory_reserved()))


def tensor_mib(tensors):
    return mib(sum(t.numel() * t.element_size() for t in tensors if t is not None))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--mode", default="amp", choices=["amp", "fp16", "fp32"])
    ap.add_argument("--d", type=int, default=768)
    ap.add_argument("--layers", type=int, default=8)
    ap.add_argument("--heads", type=int, default=12)
    ap.add_argument("--vocab", type=int, default=32000)
    ap.add_argument("--seq", type=int, default=512)
    ap.add_argument("--batch", type=int, default=8)
    ap.add_argument("--warmup", type=int, default=3)
    ap.add_argument("--steps", type=int, default=20)
    ap.add_argument("--dev", type=int, default=0)
    ap.add_argument("--ckpt", default="/tmp/plat_bench/b1_ckpt.pt")
    a = ap.parse_args()

    dev = torch.device("cuda:%d" % a.dev)
    torch.cuda.set_device(a.dev)
    torch.manual_seed(0)

    model = ToyGPT(a.vocab, a.d, a.layers, a.heads, seq=a.seq).to(dev)
    npar = count_params(model)
    jlog("model", params=npar, bill=round(npar / 1e9, 4), mode=a.mode, batch=a.batch,
         seq=a.seq, d=a.d, layers=a.layers, vocab=a.vocab,
         torch=torch.__version__, cuda=torch.version.cuda,
         gpu=torch.cuda.get_device_name(a.dev))
    if a.mode == "fp16":
        model = model.half()
    torch.cuda.empty_cache()
    torch.cuda.reset_peak_memory_stats()
    jlog("mem_build", **snap())

    opt = torch.optim.AdamW(model.parameters(), lr=1e-4)
    scaler = make_scaler(enabled=(a.mode == "amp"))

    def fwd_bwd(step_i):
        x, y = make_batch(step_i, a.batch, a.seq, a.vocab, dev)
        opt.zero_grad(set_to_none=True)
        if a.mode == "fp32":
            out = model(x)
        else:
            with amp_ctx():
                out = model(x)
        loss = nn.functional.cross_entropy(out.view(-1, a.vocab), y.reshape(-1))
        del out
        scaler.scale(loss).backward()
        return loss

    # ---- one instrumented step: component-wise memory ----
    torch.cuda.reset_peak_memory_stats()
    loss = fwd_bwd(0)
    params_mib = tensor_mib(list(model.parameters()))
    s_fwd = snap()
    acts_mib = round(s_fwd["alloc_mib"] - params_mib, 1)
    grads_mib = tensor_mib([p.grad for p in model.parameters()])
    s_bwd = snap()
    n_grad = 0
    n_finite = 0
    for p in model.parameters():
        if p.grad is not None:
            n_grad += p.grad.numel()
            n_finite += int(torch.isfinite(p.grad).sum())
    scale_before = float(scaler.get_scale())
    scaler.step(opt)
    scaler.update()
    skipped = 1 if (a.mode == "amp" and not opt.state) else 0
    if not opt.state:  # first step can be skipped on inf grads; force one more
        loss = fwd_bwd(1)
        scaler.step(opt)
        scaler.update()
    opt_mib = tensor_mib([t for st in opt.state.values() for t in st.values() if torch.is_tensor(t)])
    s_opt = snap()
    jlog("mem_components", params_mib=params_mib, grads_mib=grads_mib, optim_mib=opt_mib,
         act_after_fwd_mib=acts_mib, alloc_after_fwd=s_fwd["alloc_mib"],
         alloc_after_bwd=s_bwd["alloc_mib"], alloc_after_step=s_opt["alloc_mib"],
         peak_mib=s_opt["peak_mib"],
         peak_minus_static_mib=round(s_opt["peak_mib"] - params_mib - grads_mib - opt_mib, 1),
         bytes_per_param=round((params_mib + grads_mib + opt_mib) * 2 ** 20 / npar, 2),
         logits_mib=round(a.batch * a.seq * a.vocab * (2 if a.mode != "fp32" else 4) / 2 ** 20, 1),
         grad_finite_frac=round(n_finite / max(n_grad, 1), 6),
         scale_before=scale_before, scale_after=float(scaler.get_scale()),
         first_step_skipped_inf=skipped)
    loss0 = float(loss.detach())

    # ---- timed steady-state loop ----
    ev = [torch.cuda.Event(enable_timing=True) for _ in range(4)]
    tf = tb = to = 0.0
    total = a.warmup + a.steps
    losses = []
    for i in range(total):
        timing = i >= a.warmup
        x, y = make_batch(i + 1, a.batch, a.seq, a.vocab, dev)
        opt.zero_grad(set_to_none=True)
        if timing:
            torch.cuda.synchronize()
            ev[0].record()
        if a.mode == "fp32":
            out = model(x)
        else:
            with amp_ctx():
                out = model(x)
        loss = nn.functional.cross_entropy(out.view(-1, a.vocab), y.reshape(-1))
        if timing:
            ev[1].record()
        del out
        scaler.scale(loss).backward()
        if timing:
            ev[2].record()
        scaler.step(opt)
        scaler.update()
        if timing:
            ev[3].record()
            torch.cuda.synchronize()
            tf += ev[0].elapsed_time(ev[1])
            tb += ev[1].elapsed_time(ev[2])
            to += ev[2].elapsed_time(ev[3])
            losses.append(float(loss.detach()))

    tok = a.batch * a.seq
    fwd_ms = tf / a.steps
    bwd_ms = tb / a.steps
    opt_ms = to / a.steps
    step_s = (tf + tb + to) / 1000.0 / a.steps
    jlog("timing", mode=a.mode, steps=a.steps, step_ms=round((fwd_ms + bwd_ms + opt_ms), 2),
         fwd_ms=round(fwd_ms, 2), bwd_ms=round(bwd_ms, 2), opt_ms=round(opt_ms, 3),
         tok_per_s=round(tok / step_s, 1),
         samples_per_s=round(a.batch / step_s, 2),
         tflops_6N=round(6.0 * npar * tok / step_s / 1e12, 2),
         loss_first=round(losses[0], 4), loss_last=round(losses[-1], 4),
         loss_span=round(losses[0] - losses[-1], 4), **snap())

    # ---- checkpoint save / load round-trip ----
    os.makedirs(os.path.dirname(a.ckpt), exist_ok=True)
    state = {"model": model.state_dict(), "optim": opt.state_dict(), "step": total,
             "loss": float(loss.detach())}
    t0 = time.time()
    torch.save(state, a.ckpt)
    save_ms = (time.time() - t0) * 1000
    size = os.path.getsize(a.ckpt)

    fresh = ToyGPT(a.vocab, a.d, a.layers, a.heads, seq=a.seq).to(dev)
    if a.mode == "fp16":
        fresh = fresh.half()
    fresh_opt = torch.optim.AdamW(fresh.parameters(), lr=1e-4)
    t0 = time.time()
    ck = torch.load(a.ckpt, map_location=dev, weights_only=False)
    load_ms = (time.time() - t0) * 1000
    fresh.load_state_dict(ck["model"])
    fresh_opt.load_state_dict(ck["optim"])
    worst = 0.0
    for p0, p1 in zip(model.parameters(), fresh.parameters()):
        worst = max(worst, float((p0.detach() - p1.detach()).abs().max()))
    jlog("ckpt", path=a.ckpt, size_mib=mib(size), save_ms=round(save_ms, 1),
         load_ms=round(load_ms, 1), byte_identical_max_abs_diff=worst,
         step=ck["step"], dtype=str(next(model.parameters()).dtype),
         ok=bool(worst == 0.0), loss0=round(loss0, 4))
    print("B1_DONE", a.mode, flush=True)


if __name__ == "__main__":
    main()
