"""Charter 7.2 item 5: environment interaction + experience replay + training concurrency.

One script, three roles, so the same code path can be run alone or concurrently:
  env    - 2D partially observable toy environment loop, appends JSONL event log
  replay - reads that JSONL back through a multi-worker DataLoader (ppc64le risk item)
  train  - FP16 training step on cuda:0
Each role reports achieved rate and its own CPU utilisation, so contention is visible.
"""
import argparse
import json
import os
import resource
import time

MIB = 2 ** 20


def cpu_pct(wall, cpu0, wall0):
    r = resource.getrusage(resource.RUSAGE_SELF)
    used = (r.ru_utime + r.ru_stime) - cpu0
    return round(100.0 * used / max(wall - wall0, 1e-9), 1)


def role_env(a):
    import numpy as np
    rng = np.random.default_rng(0)
    n = a.agents
    pos = rng.random((n, 2))
    vel = np.zeros((n, 2))
    energy = np.ones(n)
    danger = rng.random((16, 2))
    os.makedirs(a.eventdir, exist_ok=True)
    path = os.path.join(a.eventdir, "events_%s.jsonl" % a.tag)
    f = open(path, "w", buffering=1)
    per = 1.0 / a.hz
    t0 = time.time()
    r0 = resource.getrusage(resource.RUSAGE_SELF)
    cpu0 = r0.ru_utime + r0.ru_stime
    steps = 0
    events = 0
    next_log = t0 + 10
    while time.time() - t0 < a.seconds:
        act = rng.standard_normal((n, 2)) * 0.08
        vel = 0.85 * vel + act
        pos = np.clip(pos + vel, 0.0, 1.0)
        d = np.linalg.norm(pos[:, None, :] - danger[None, :, :], axis=2).min(axis=1)
        hurt = d < 0.05
        energy = np.clip(energy - 0.0008 - 0.004 * hurt, 0.0, 1.0)
        ts = time.time()
        for i in range(n):
            f.write('{"eid":%d,"ag":%d,"t":%.4f,"obs":[%.4f,%.4f],"act":[%.4f,%.4f],'
                    '"energy":%.4f,"hurt":%s}\n'
                    % (steps * n + i, i, ts, pos[i, 0], pos[i, 1], vel[i, 0],
                       vel[i, 1], energy[i], "true" if hurt[i] else "false"))
        events += n
        steps += 1
        now = time.time()
        if now >= next_log:
            w = now - t0
            r = resource.getrusage(resource.RUSAGE_SELF)
            print("@@ " + json.dumps({"tag": "role", "role": "env", "steps": steps,
                                      "events": events, "wall_s": round(w, 1),
                                      "env_steps_per_s": round(steps / w, 1),
                                      "events_per_s": round(events / w, 1),
                                      "mb_written": round(f.tell() / MIB, 2),
                                      "cpu_pct": round(100.0 * ((r.ru_utime + r.ru_stime) - cpu0) / w, 1)}), flush=True)
            next_log = now + 10
        el = time.time() - ts
        if el < per:
            time.sleep(per - el)
    f.close()
    w = time.time() - t0
    print("@@ " + json.dumps({"tag": "role_final", "role": "env", "steps": steps,
                              "events": events, "wall_s": round(w, 1),
                              "env_steps_per_s": round(steps / w, 1),
                              "events_per_s": round(events / w, 1),
                              "file_mib": round(os.path.getsize(path) / MIB, 2)}), flush=True)


def role_replay(a):
    import numpy as np
    import torch
    from torch.utils.data import Dataset, DataLoader

    class Log(Dataset):
        """JSONL event log with byte offsets indexed once (seek, no rescans)."""

        def __init__(self, path):
            self.path = path
            self.off = []
            pos = 0
            with open(path, "rb") as f:
                for line in f:
                    self.off.append(pos)
                    pos += len(line)

        def __len__(self):
            return len(self.off)

        def __getitem__(self, i):
            with open(self.path, "rb") as f:
                f.seek(self.off[i])
                r = json.loads(f.readline())
            return torch.tensor(r["obs"] + r["act"] + [r["energy"]], dtype=torch.float32)

    path = os.path.join(a.eventdir, "events_env.jsonl")
    ds = Log(path)
    dl = DataLoader(ds, batch_size=a.batch, shuffle=True, num_workers=a.workers,
                    drop_last=True)
    t0 = time.time()
    r0 = resource.getrusage(resource.RUSAGE_SELF)
    cpu0 = r0.ru_utime + r0.ru_stime
    batches = 0
    samples = 0
    next_log = t0 + 10
    while time.time() - t0 < a.seconds:
        for b in dl:
            batches += 1
            samples += b.shape[0]
            now = time.time()
            if now >= next_log:
                w = now - t0
                r = resource.getrusage(resource.RUSAGE_SELF)
                rk = resource.getrusage(resource.RUSAGE_CHILDREN)
                print("@@ " + json.dumps({"tag": "role", "role": "replay", "batches": batches,
                                          "samples": samples, "wall_s": round(w, 1),
                                          "batch_per_s": round(batches / w, 1),
                                          "sample_per_s": round(samples / w, 1),
                                          "self_cpu_pct": round(100.0 * ((r.ru_utime + r.ru_stime) - cpu0) / w, 1),
                                          "worker_cpu_s": round(rk.ru_utime + rk.ru_stime, 1),
                                          "workers": a.workers}), flush=True)
                next_log = now + 10
            if time.time() - t0 >= a.seconds:
                break
    w = time.time() - t0
    print("@@ " + json.dumps({"tag": "role_final", "role": "replay", "batches": batches,
                              "samples": samples, "wall_s": round(w, 1),
                              "batch_per_s": round(batches / w, 1),
                              "sample_per_s": round(samples / w, 1)}), flush=True)


def role_train(a):
    import sys
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    import torch
    import torch.nn as nn
    from toylib import ToyGPT, amp_ctx, count_params, make_batch, make_scaler

    dev = torch.device("cuda:%d" % a.dev)
    torch.cuda.set_device(a.dev)
    torch.manual_seed(0)
    model = ToyGPT(a.vocab, a.d, a.layers, a.heads, seq=a.seq).to(dev)
    npar = count_params(model)
    opt = torch.optim.AdamW(model.parameters(), lr=1e-4)
    scaler = make_scaler()
    tok = a.batch * a.seq
    t0 = time.time()
    r0 = resource.getrusage(resource.RUSAGE_SELF)
    cpu0 = r0.ru_utime + r0.ru_stime
    steps = 0
    next_log = t0 + 10
    while time.time() - t0 < a.seconds:
        x, y = make_batch(steps, a.batch, a.seq, a.vocab, dev)
        opt.zero_grad(set_to_none=True)
        with amp_ctx():
            out = model(x)
        loss = nn.functional.cross_entropy(out.view(-1, a.vocab), y.reshape(-1))
        del out
        scaler.scale(loss).backward()
        scaler.step(opt)
        scaler.update()
        torch.cuda.synchronize()
        steps += 1
        now = time.time()
        if now >= next_log:
            w = now - t0
            r = resource.getrusage(resource.RUSAGE_SELF)
            print("@@ " + json.dumps({"tag": "role", "role": "train", "steps": steps,
                                      "wall_s": round(w, 1),
                                      "step_per_s": round(steps / w, 2),
                                      "tok_per_s": round(tok * steps / w, 1),
                                      "step_ms": round(1000.0 * w / steps, 2),
                                      "loss": round(float(loss.detach()), 4),
                                      "cpu_pct": round(100.0 * ((r.ru_utime + r.ru_stime) - cpu0) / w, 1),
                                      "params": npar,
                                      "peak_mib": round(torch.cuda.max_memory_allocated() / 2 ** 20, 1)}), flush=True)
            next_log = now + 10
    w = time.time() - t0
    print("@@ " + json.dumps({"tag": "role_final", "role": "train", "steps": steps,
                              "wall_s": round(w, 1), "step_per_s": round(steps / w, 2),
                              "tok_per_s": round(tok * steps / w, 1),
                              "step_ms": round(1000.0 * w / steps, 2)}), flush=True)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--role", required=True, choices=["env", "replay", "train"])
    ap.add_argument("--seconds", type=float, default=90.0)
    ap.add_argument("--tag", default="solo")
    ap.add_argument("--eventdir", default="/tmp/plat_bench/b5_events")
    ap.add_argument("--agents", type=int, default=256)
    ap.add_argument("--hz", type=float, default=200.0)
    ap.add_argument("--workers", type=int, default=4)
    ap.add_argument("--batch", type=int, default=8)
    ap.add_argument("--d", type=int, default=512)
    ap.add_argument("--layers", type=int, default=6)
    ap.add_argument("--heads", type=int, default=8)
    ap.add_argument("--vocab", type=int, default=32000)
    ap.add_argument("--seq", type=int, default=256)
    ap.add_argument("--dev", type=int, default=0)
    a = ap.parse_args()
    if a.role == "env":
        role_env(a)
    elif a.role == "replay":
        role_replay(a)
    else:
        role_train(a)


if __name__ == "__main__":
    main()
