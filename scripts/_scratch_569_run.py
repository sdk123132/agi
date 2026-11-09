"""docs/569 runner: grid over drift period x amplitude (world regimes).

P in {6,12,24}, A in {0.10,0.25}; n_b = round(24*(1-A+A*sin(2*pi*b/P))).
Arms: default k=3, memory k_{b-1}, truth k_b.

output: results/l3_regime_grid_20261117.json
"""
from __future__ import annotations

import dataclasses
import json
import math
import os
import sys
import time
from multiprocessing import Pool

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, "scripts"))
sys.path.insert(0, os.path.join(ROOT, "src"))

from scripts.curiosity_exploration import CuriosityAgent
from scripts.l2real_neural_transfer import HORIZON, THETA
from viability_agi.environment import ViabilityEnv
from viability_agi.perturbations import transfer_world

BANDS = {"sparse_mid6": 1148400, "sense_long": 1150800}
BLOCKS, SEEDS = 12, 8
PERIODS, AMPS = (6, 12, 24), (0.10, 0.25)
ARMS = ("default", "memory", "truth")
T_CRIT = 2.201


def n_of(b, period, amp):
    f = (1.0 - amp) + amp * math.sin(2.0 * math.pi * b / period)
    return max(6, int(round(24 * f)))


def k_of(n):
    return 50.0 * n / 400.0


def run(family, seed, arm, b, period, amp):
    cfg = transfer_world(family, seed)
    cfg = dataclasses.replace(cfg, resources=tuple(cfg.resources[:n_of(b, period, amp)]))
    kb = {"default": 3.0,
          "memory": k_of(n_of(b - 1, period, amp) if b > 0 else 24),
          "truth": k_of(n_of(b, period, amp))}[arm]
    agent = CuriosityAgent(cfg, theta=dict(THETA), sense_prior=4.0, mark_mode="lo",
                           plan=True, plan_min_lo=True, rho_prior_counts=kb)
    agent.reset()
    env = ViabilityEnv(cfg)
    obs = env.reset()
    seq, steps = [], 0
    while steps < HORIZON and obs.alive:
        a = agent.act(obs)
        seq.append((a.kind.value, round(a.dx, 4), round(a.dy, 4)))
        r = env.step(a)
        agent.learn_step(a, r.info, r.observation)
        obs = r.observation
        steps += 1
    return int(steps >= HORIZON), seq


def cell(args):
    family, b, seed, period, amp = args
    out = {a: run(family, seed, a, b, period, amp) for a in ARMS}
    return {"family": family, "block": b, "seed": seed, "period": period, "amp": amp,
            "alive": {a: out[a][0] for a in ARMS}, "seq": {a: out[a][1] for a in ARMS}}


def stat(d, label):
    n = len(d)
    mean = sum(d) / n
    sd = (sum((x - mean) ** 2 for x in d) / (n - 1)) ** 0.5
    se = sd / (n ** 0.5)
    return {"label": label, "n": n, "mean": round(mean, 5), "sd": round(sd, 5),
            "t": round(mean / se, 2) if se else None,
            "ci95": [round(mean - T_CRIT * se, 5), round(mean + T_CRIT * se, 5)] if se else [round(mean, 5)] * 2,
            "mde": round(T_CRIT * sd / (n ** 0.5), 5),
            "positive": sum(x > 0 for x in d), "negative": sum(x < 0 for x in d),
            "tie": sum(x == 0 for x in d)}


def diffrate(a, b):
    n = min(len(a), len(b))
    return (sum(1 for i in range(n) if a[i] != b[i]) / n if n else 0.0)


def main() -> int:
    out_path = os.path.join(ROOT, "results", "l3_regime_grid_20261117.json")
    if os.path.exists(out_path):
        print("REFUSING to overwrite", out_path)
        return 2
    tasks = [(fam, b, BANDS[fam] + 100 * b + s, p, a)
             for fam in BANDS for p in PERIODS for a in AMPS
             for b in range(BLOCKS) for s in range(SEEDS)]
    t0 = time.time()
    with Pool(int(os.environ.get("AXIS_WORKERS", "6"))) as pool:
        rows = pool.map(cell, tasks, chunksize=2)
    out = {"registry": "docs/569", "bands": BANDS, "periods": PERIODS, "amps": AMPS,
           "seconds": round(time.time() - t0, 1), "lives": len(rows) * 3, "cells": []}
    for fam in BANDS:
        for p in PERIODS:
            for a in AMPS:
                sub = [r for r in rows if r["family"] == fam and r["period"] == p and r["amp"] == a]
                blocks = sorted({r["block"] for r in sub})
                per = {b: {x: sum(r["alive"][x] for r in sub if r["block"] == b)
                           / max(1, len([r for r in sub if r["block"] == b])) for x in ARMS}
                       for b in blocks}
                d_m = [per[b]["memory"] - per[b]["default"] for b in blocks]
                d_t = [per[b]["truth"] - per[b]["default"] for b in blocks]
                dev = sum(diffrate(r["seq"]["default"], r["seq"]["memory"]) for r in sub) / len(sub)
                out["cells"].append({
                    "family": fam, "period": p, "amp": a, "blocks": len(blocks),
                    "survival": {x: round(sum(per[b][x] for b in blocks) / len(blocks), 4) for x in ARMS},
                    "d_memory": stat(d_m, "mem-def"), "d_truth": stat(d_t, "tru-def"),
                    "device": {"diff": round(dev, 4)},
                    "seed_rows": [{"block": r["block"], "seed": r["seed"],
                                   **{"alive_" + x: r["alive"][x] for x in ARMS}} for r in sub]})
    json.dump(out, open(out_path, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    for c in out["cells"]:
        print("%-13s P%02d A%.2f | def %.3f mem %.3f tru %.3f | M %+.4f %s | T %+.4f | dev %.2f"
              % (c["family"], c["period"], c["amp"], c["survival"]["default"],
                 c["survival"]["memory"], c["survival"]["truth"],
                 c["d_memory"]["mean"], c["d_memory"]["ci95"],
                 c["d_truth"]["mean"], c["device"]["diff"]))
    print("seconds", out["seconds"])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
