"""Shared toy transformer + measurement helpers for AC922 charter-7.2 benchmarks.

ASCII only (the only channel to the host is the BMC serial console).
Run with /home/debian/venv1cat/bin/python after `. /home/debian/1cat-env.sh`.
"""
import json

import torch
import torch.nn as nn


def jlog(tag, **kw):
    """One machine-readable line per measurement."""
    kw["tag"] = tag
    print("@@ " + json.dumps(kw, sort_keys=True), flush=True)


def count_params(module):
    return sum(p.numel() for p in module.parameters())


def nbytes(tensors):
    return sum(t.numel() * t.element_size() for t in tensors)


def amp_ctx(dtype=torch.float16):
    return torch.autocast(device_type="cuda", dtype=dtype)


def make_scaler(enabled=True):
    try:
        return torch.amp.GradScaler("cuda", enabled=enabled)
    except Exception:
        return torch.cuda.amp.GradScaler(enabled=enabled)


class Block(nn.Module):
    def __init__(self, d, heads, ff):
        super().__init__()
        self.ln1 = nn.LayerNorm(d)
        self.attn = nn.MultiheadAttention(d, heads, batch_first=True)
        self.ln2 = nn.LayerNorm(d)
        self.mlp = nn.Sequential(nn.Linear(d, ff), nn.GELU(), nn.Linear(ff, d))

    def forward(self, x):
        h = self.ln1(x)
        a, _ = self.attn(h, h, h, need_weights=False)
        x = x + a
        return x + self.mlp(self.ln2(x))


class ToyGPT(nn.Module):
    """Pre-LN decoder-only transformer, no KV cache. Only cost shape matters here."""

    def __init__(self, vocab=32000, d=768, layers=8, heads=12, ff=None, seq=512):
        super().__init__()
        ff = ff or 4 * d
        self.seq = seq
        self.tok = nn.Embedding(vocab, d)
        self.pos = nn.Embedding(seq, d)
        self.blocks = nn.ModuleList([Block(d, heads, ff) for _ in range(layers)])
        self.lnf = nn.LayerNorm(d)
        self.head = nn.Linear(d, vocab, bias=False)

    def forward(self, idx):
        s = idx.shape[1]
        x = self.tok(idx) + self.pos(torch.arange(s, device=idx.device))[None]
        for blk in self.blocks:
            x = blk(x)
        return self.head(self.lnf(x))


def make_batch(step, batch, seq, vocab, device, seed=1234):
    """Deterministic batch: (seed, step) fixes the data, so two runs can be compared."""
    g = torch.Generator()
    g.manual_seed(seed * 1000003 + step)
    x = torch.randint(0, vocab, (batch, seq + 1), generator=g).to(device)
    return x[:, :-1].contiguous(), x[:, 1:].contiguous()
