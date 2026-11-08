"""docs/387 remote: per-life rows for the REST stratification (no behaviour change).

3 blocks x 32 seeds x 4 scales = 384 lives; records rest counts, steps, alive, scale.

output: results/rest_stratified_rows_20261110.json
"""
from __future__ import annotations

import dataclasses
import json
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

FAMILY = "sparse_short6"
BLOCKS = {"N1": 949_220, "N2": 949_300, "N3": 949_400}
N = 32
SCALES = [0.6, 0.8, 1.0, 1.2]


def life(args):
    tag, seed, scale = args
    cfg = transfer_world(FAMILY, seed)
    cfg = dataclasses.replace(cfg, initial_energy=cfg.initial_energy * scale)
    agent = CuriosityAgent(cfg, theta=dict(THETA), sense_prior=4.0, mark_mode="lo",
                           plan=True, plan_min_lo=True)
    agent.reset()
    env = ViabilityEnv(cfg)
    obs = env.reset()
    steps = 0
    for _ in range(HORIZON):
        if not obs.alive:
            break
        a = agent.act(obs)
        r = env.step(a)
        agent.learn_step(a, r.info, r.observation)
        obs = r.observation
        steps += 1
    c = agent.census
    rest = c.get("rest", 0) + c.get("rest_hold", 0) + c.get("rest_floor", 0)
    return {"block": tag, "seed": seed, "scale": scale, "steps": steps,
            "alive": int(steps >= HORIZON), "rest": rest,
            "rest_share": rest / steps if steps else 0.0}


def main() -> int:
    out_path = os.path.join(ROOT, "results", "rest_stratified_rows_20261110.json")
    if os.path.exists(out_path):
        print("REFUSING to overwrite", out_path)
        return 2
    t0 = time.time()
    tasks = [(tag, base + i, sc) for tag, base in BLOCKS.items()
             for i in range(N) for sc in SCALES]
    print("lives", len(tasks), flush=True)
    with Pool(int(os.environ.get("AXIS_WORKERS", "6"))) as pool:
        rows = pool.map(life, tasks, chunksize=16)
    out = {"registry": "docs/387", "family": FAMILY, "lives": len(rows), "rows": rows,
           "seconds": round(time.time() - t0, 1)}
    json.dump(out, open(out_path, "w", encoding="utf-8"))
    print("lives", len(rows), "seconds", out["seconds"])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
