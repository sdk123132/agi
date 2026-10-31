"""Charter 7.2 item 6: resume training after a hard kill, from the newest checkpoint.

Data is a deterministic function of (step), so an exact resume must reproduce the
same loss curve: any gap between run1 and run2 at the same step is real loss of
continuity, not sampling noise. Saves model + optimizer + AMP scaler + step.
"""
import argparse
import glob
import json
import os
import re
import time

import torch
import torch.nn as nn

from toylib import ToyGPT, amp_ctx, count_params, jlog, make_batch, make_scaler


def lossfile(d, tag):
    return os.path.join(d, "%s_loss.jsonl" % tag)


def run(a):
    os.makedirs(a.dir, exist_ok=True)
    dev = torch.device("cuda:%d" % a.dev)
    torch.cuda.set_device(a.dev)
    torch.manual_seed(0)
    model = ToyGPT(a.vocab, a.d, a.layers, a.heads, seq=a.seq).to(dev)
    opt = torch.optim.AdamW(model.parameters(), lr=1e-4)
    scaler = make_scaler()
    start = 0
    ck = None
    fallback = False
    if a.resume:
        cands = sorted(glob.glob(os.path.join(a.dir, "ck_step*.pt")), reverse=True)
        if not cands:
            raise SystemExit("no checkpoint to resume from in %s" % a.dir)
        path = None
        for c in cands:
            try:
                ck = torch.load(c, map_location=dev, weights_only=False)
                path = c
                break
            except Exception as e:
                # a SIGKILL during torch.save leaves a truncated file: skip it
                print("CKPT_LOAD_FAILED %s %s %s" % (c, type(e).__name__, str(e)[:120]),
                      flush=True)
        if path is None:
            raise SystemExit("no loadable checkpoint in %s" % a.dir)
        fallback = path != cands[0]
        model.load_state_dict(ck["model"])
        opt.load_state_dict(ck["optim"])
        scaler.load_state_dict(ck["scaler"])
        start = int(ck["step"])
        jlog("resume", path=path, step=start, loss_at_save=round(float(ck["loss"]), 6),
             scale=round(float(ck["scale"]), 1), size_mib=round(os.path.getsize(path) / 2 ** 20, 2),
             load_ok=True, candidates=len(cands), fell_back=fallback)
    else:
        jlog("fresh", params=count_params(model), steps=a.steps, ckpt_every=a.ckpt_every)

    f = open(lossfile(a.dir, a.tag), "w", buffering=1)
    for step in range(start + 1, a.steps + 1):
        x, y = make_batch(step, a.batch, a.seq, a.vocab, dev)
        opt.zero_grad(set_to_none=True)
        with amp_ctx():
            out = model(x)
        loss = nn.functional.cross_entropy(out.view(-1, a.vocab), y.reshape(-1))
        del out
        scaler.scale(loss).backward()
        scaler.step(opt)
        scaler.update()
        lv = float(loss.detach())
        f.write(json.dumps({"step": step, "loss": lv,
                            "scale": float(scaler.get_scale())}) + "\n")
        if step % a.ckpt_every == 0 or step == a.steps:
            p = os.path.join(a.dir, "ck_step%06d.pt" % step)
            torch.save({"model": model.state_dict(), "optim": opt.state_dict(),
                        "scaler": scaler.state_dict(), "step": step, "loss": lv,
                        "scale": float(scaler.get_scale())}, p)
            print("SAVED", p, "step", step, "loss %.6f" % lv, flush=True)
    f.close()
    print("RUN_END", a.tag, "last_step", a.steps, flush=True)


def compare(a):
    def load(tag):
        out = {}
        for line in open(lossfile(a.dir, tag)):
            r = json.loads(line)
            out[r["step"]] = r["loss"]
        return out

    r1 = load("run1")
    r2 = load("run2")
    common = sorted(set(r1) & set(r2))
    if not common:
        print("COMPARE no overlapping steps")
        return
    diffs = [abs(r1[s] - r2[s]) for s in common]
    rel = [diffs[i] / max(abs(r1[s]), 1e-9) for i, s in enumerate(common)]
    jlog("compare", overlap=len(common), first=common[0], last=common[-1],
         max_abs_diff=round(max(diffs), 8), mean_abs_diff=round(sum(diffs) / len(diffs), 8),
         max_rel_diff=round(max(rel), 8),
         run1_steps=len(r1), run2_steps=len(r2),
         run1_min_step=min(r1), run2_min_step=min(r2))
    mono = all(r2[s] <= 1e9 for s in common)
    print("COMPARE_OK" if max(diffs) < 1e-3 else "COMPARE_DRIFT", "max_abs_diff", max(diffs),
          "overlap_steps", len(common), mono, flush=True)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--steps", type=int, default=400)
    ap.add_argument("--ckpt-every", type=int, default=50)
    ap.add_argument("--dir", default="/tmp/plat_bench/b6")
    ap.add_argument("--tag", default="run1")
    ap.add_argument("--resume", default="")
    ap.add_argument("--compare", action="store_true")
    ap.add_argument("--d", type=int, default=512)
    ap.add_argument("--layers", type=int, default=6)
    ap.add_argument("--heads", type=int, default=8)
    ap.add_argument("--vocab", type=int, default=32000)
    ap.add_argument("--seq", type=int, default=256)
    ap.add_argument("--batch", type=int, default=4)
    ap.add_argument("--dev", type=int, default=0)
    a = ap.parse_args()
    if a.compare:
        compare(a)
    else:
        run(a)


if __name__ == "__main__":
    main()
