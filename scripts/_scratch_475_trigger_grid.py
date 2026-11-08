"""docs/475 probe: make the trigger density-independent and check it is stable across blocks.

docs/474: the delayed trigger (known_stocked == 0 at t=10) fired 0.124 overall but 0.000-0.219
per block - it tracks world density, not the agent's situation.

Candidate fix: add a second condition on what the AGENT has covered, not on the world:
    trigger = (known stocked == 0) AND (observed cells <= c)
Coverage is the agent's own bookkeeping, so it should carry across densities.

This probe runs 12 fresh blocks x 16 seeds x 4 scales = 768 lives, snapshots at t=10
(known stocked, observed cells, truth n10), then sweeps c and reports per-block trigger
rate, cross-block SD, mean rate and precision against truth n10=0.

Choosing c by minimising SD here is FITTING: the chosen c must be confirmed on fresh
bands before any A/B (docs/475 搂5 says so).

output: results/trigger_grid_20261113.json  (refuses to overwrite)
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

FAMILY = "sparse_short6"
BLOCKS = [1008100, 1008200, 1008300, 1008400, 1008500, 1008600,
          1008700, 1008800, 1008900, 1009000, 1009100, 1009200]
N, SCALES = 16, [0.6, 0.8, 1.0, 1.2]
SNAP = 10
GRID = [0, 1, 2, 3, 4, 6, 8, 10, 12, 16, 20, 25, 30, 40]


def known_stocked(agent):
    return sum(1 for eid, m in agent.ents.items()
               if eid not in agent.depleted and m["rem"] > 0 and agent.t >= m.get("cool", 0))


def life(args):
    tag, seed, scale = args
    cfg = transfer_world(FAMILY, seed)
    cfg = dataclasses.replace(cfg, initial_energy=cfg.initial_energy * scale)
    agent = CuriosityAgent(cfg, theta=dict(THETA), sense_prior=4.0, mark_mode="lo",
                           plan=True, plan_min_lo=True, plan_full_lo=False)
    agent.reset()
    env = ViabilityEnv(cfg)
    obs = env.reset()
    pos0 = obs.position
    n10 = sum(1 for r in cfg.resources
              if env.resource_remaining(r.entity_id) > 0
              and math.ceil(math.hypot(r.x - pos0[0], r.y - pos0[1])) <= 10)
    steps = 0
    snap = None
    for _ in range(HORIZON):
        if not obs.alive:
            break
        if steps == SNAP:
            snap = {"known": known_stocked(agent), "cells": len(agent.obs_cells)}
        a = agent.act(obs)
        r = env.step(a)
        agent.learn_step(a, r.info, r.observation)
        obs = r.observation
        steps += 1
    return {"block": tag, "seed": seed, "scale": scale, "n10": n10,
            "steps": steps, "snap": snap}


def main() -> int:
    out_path = os.path.join(ROOT, "results", "trigger_grid_20261113.json")
    if os.path.exists(out_path):
        print("REFUSING to overwrite", out_path)
        return 2
    t0 = time.time()
    tasks = [(blk, blk + i, sc) for blk in BLOCKS for i in range(N) for sc in SCALES]
    with Pool(int(os.environ.get("AXIS_WORKERS", "6"))) as pool:
        rows = pool.map(life, tasks, chunksize=8)
    live = [r for r in rows if r["snap"] is not None]
    grid = []
    for c in GRID:
        per_block, tp, total = [], 0, 0
        for blk in BLOCKS:
            g = [r for r in live if r["block"] == blk]
            fired = [r for r in g if r["snap"]["known"] == 0 and r["snap"]["cells"] <= c]
            per_block.append(len(fired) / len(g) if g else 0.0)
            tp += sum(1 for r in fired if r["n10"] == 0)
            total += len(fired)
        mean = sum(per_block) / len(per_block)
        sd = math.sqrt(sum((x - mean) ** 2 for x in per_block) / (len(per_block) - 1))
        grid.append({"c": c, "mean_rate": round(mean, 4), "block_sd": round(sd, 4),
                     "min_rate": round(min(per_block), 4), "max_rate": round(max(per_block), 4),
                     "precision": round(tp / total, 4) if total else None,
                     "fired": total})
    out = {"registry": "docs/475", "family": FAMILY, "blocks": len(BLOCKS),
           "lives_with_snap": len(live), "seconds": round(time.time() - t0, 1),
           "grid": grid, "rows": rows,
           "note": "trigger = known_stocked==0 AND observed_cells<=c at t=10"}
    json.dump(out, open(out_path, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print("lives %d | seconds %.1f" % (len(live), out["seconds"]))
    for g in grid:
        print("c=%2d | mean %.3f | sd %.3f | range %.3f-%.3f | precision %s | fired %d"
              % (g["c"], g["mean_rate"], g["block_sd"], g["min_rate"], g["max_rate"],
                 g["precision"], g["fired"]))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
