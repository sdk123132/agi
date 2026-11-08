"""docs/338 remote: axis A baseline saturation check (128 lives).

Robust survival score = mean survival over 8 segments x 4 initial-energy scales
(0.6/0.8/1.0/1.2) x 4 lives each. Segments 0-3 train, 4-7 held out. Hand-written
planner only; no search.

output: results/axisA_baseline_20261109.json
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
SEGMENTS = [(949100 + 50 * i, 50) for i in range(4)] + [(949600 + 50 * i, 50) for i in range(4)]
SCALES = [0.6, 0.8, 1.0, 1.2]
LIVES_PER_CELL = 4


def life(args):
    seg, scale, seed = args
    cfg = transfer_world(FAMILY, seed)
    cfg = dataclasses.replace(cfg, initial_energy=cfg.initial_energy * scale)
    agent = CuriosityAgent(cfg, plan=True, theta=dict(THETA), sense_prior=4.0,
                           mark_mode="lo", plan_min_lo=True)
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
    return {"segment": seg, "scale": scale, "seed": seed,
            "alive": int(steps >= HORIZON), "steps": steps}


def main() -> int:
    out_path = os.path.join(ROOT, "results", "axisA_baseline_20261109.json")
    if os.path.exists(out_path):
        print("REFUSING to overwrite", out_path)
        return 2
    t0 = time.time()
    tasks = [(si, sc, base + 10 + j) for si, (base, n) in enumerate(SEGMENTS)
             for sc in SCALES for j in range(LIVES_PER_CELL)]
    print("lives", len(tasks), flush=True)
    with Pool(int(os.environ.get("AXIS_WORKERS", "6"))) as pool:
        rows = pool.map(life, tasks, chunksize=4)

    per_seg = {}
    for si in range(len(SEGMENTS)):
        sub = [r for r in rows if r["segment"] == si]
        per_seg[si] = float(np.mean([r["alive"] for r in sub]))
    train = float(np.mean([per_seg[i] for i in range(4)]))
    held = float(np.mean([per_seg[i] for i in range(4, 8)]))
    per_scale = {str(sc): float(np.mean([r["alive"] for r in rows if r["scale"] == sc]))
                 for sc in SCALES}

    verdict = {"B1_saturated": bool(train >= 0.90),
               "B2_has_room": bool(train < 0.90 and abs(train - held) <= 0.15),
               "B3_generalisation_gap": bool(abs(train - held) > 0.15)}
    out = {"registry": "docs/338", "family": FAMILY, "scales": SCALES,
           "lives_per_cell": LIVES_PER_CELL, "lives": len(rows),
           "train_score": train, "heldout_score": held,
           "per_segment": {str(k): v for k, v in per_seg.items()},
           "per_scale": per_scale, "verdict": verdict,
           "seed_rows": rows, "seconds": round(time.time() - t0, 1)}
    with open(out_path, "w", encoding="utf-8") as fh:
        json.dump(out, fh)
    print("train %.3f heldout %.3f" % (train, held))
    print("per_scale", {k: round(v, 3) for k, v in per_scale.items()})
    print("per_segment", {k: round(v, 3) for k, v in per_seg.items()})
    print("verdict", verdict, "seconds", out["seconds"])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
