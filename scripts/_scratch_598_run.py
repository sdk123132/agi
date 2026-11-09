"""docs/598: 24-block rate replication for sparse_short."""
from __future__ import annotations

import json
import math
import os
import sys
import time
from multiprocessing import Pool

import numpy as np

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, "scripts"))
sys.path.insert(0, os.path.join(ROOT, "src"))

from scripts.curiosity_exploration import CuriosityAgent
from scripts.l2real_neural_transfer import HORIZON, THETA
from viability_agi.environment import ViabilityEnv
from viability_agi.perturbations import transfer_world

BAND, BLOCKS, SEEDS = 1204800, 24, 8
ARMS = ("value", "cells")


def run(seed, pick):
    cfg = transfer_world("sparse_short", seed)
    kw = dict(theta=dict(THETA), sense_prior=4.0, mark_mode="lo",
              plan=True, plan_min_lo=True)
    if pick != "value":
        kw.update(frontier_pick=pick)
    agent = CuriosityAgent(cfg, **kw)
    agent.reset()
    env = ViabilityEnv(cfg)
    obs = env.reset()
    steps, dist, gain = 0, 0.0, 0.0
    while steps < HORIZON and obs.alive:
        a = agent.act(obs)
        e0 = obs.energy
        r = env.step(a)
        agent.learn_step(a, r.info, r.observation)
        obs = r.observation
        if a.kind.value == "move":
            dist += math.hypot(a.dx, a.dy)
        gain += max(0.0, obs.energy - e0 + (1.0 if a.kind.value == "forage" else 0.0))
        steps += 1
    meals = int(agent.census.get("forage", 0))
    return {"meals_per100": meals / max(1, steps) * 100.0,
            "gain_per_meal": gain / meals if meals else 0.0,
            "dist_per100": dist / max(1, steps) * 100.0}


def cell(args):
    b, s = args
    return {"block": b, "seed": s,
            **{k: run(BAND + 100 * b + s, k) for k in ARMS}}


def stat(d, label):
    n = len(d)
    mean = float(sum(d) / n)
    sd = float((sum((x - mean) ** 2 for x in d) / (n - 1)) ** 0.5)
    se = sd / (n ** 0.5)
    return {"label": label, "n": n, "mean": round(mean, 4), "sd": round(sd, 4),
            "ci95": [round(mean - 2.069 * se, 4), round(mean + 2.069 * se, 4)] if se else [round(mean, 4)] * 2,
            "positive": int(sum(x > 0 for x in d)), "negative": int(sum(x < 0 for x in d))}


def main() -> int:
    out_path = os.path.join(ROOT, "results", "sparse_short_rates_20261117.json")
    if os.path.exists(out_path):
        print("REFUSING to overwrite", out_path)
        return 2
    tasks = [(b, s) for b in range(BLOCKS) for s in range(SEEDS)]
    t0 = time.time()
    with Pool(int(os.environ.get("AXIS_WORKERS", "6"))) as pool:
        rows = pool.map(cell, tasks, chunksize=2)
    blocks = sorted({r["block"] for r in rows})
    per = {b: {k: {m: float(np.mean([x[k][m] for x in rows if x["block"] == b]))
                   for m in ("meals_per100", "gain_per_meal", "dist_per100")}
                for k in ARMS} for b in blocks}
    d = [per[b]["cells"]["meals_per100"] - per[b]["value"]["meals_per100"] for b in blocks]
    out = {"registry": "docs/598", "band": BAND, "blocks": BLOCKS,
           "seconds": round(time.time() - t0, 1),
           "means": {k: {m: round(float(np.mean([per[b][k][m] for b in blocks])), 3)
                         for m in ("meals_per100", "gain_per_meal", "dist_per100")}
                     for k in ARMS},
           "d_meals_per100": stat(d, "meals/100(cells)-value"),
           "seed_rows": [{"block": r["block"], "seed": r["seed"],
                          **{k + "_" + m: round(float(r[k][m]), 4)
                             for k in ARMS for m in ("meals_per100", "gain_per_meal")}}
                         for r in rows]}
    json.dump(out, open(out_path, "w", encoding="utf-8"), ensure_ascii=False, indent=1, default=float)
    print(json.dumps({k: out[k] for k in ("means", "d_meals_per100", "seconds")},
                     ensure_ascii=False, indent=1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
