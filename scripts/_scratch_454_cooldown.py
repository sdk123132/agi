"""docs/454: timed cooldown instead of a permanent blacklist (k = 0 / 50 / 100).

A failed forage currently calls depleted.add, which hides the resource from every
branch until it is seen again. With miss_cooldown > 0 the same event becomes
m["cool"] = t + k.

15 blocks x 128 lives x 3 arms = 5760 lives.

output: results/cooldown_rows_20261113.json
"""
from __future__ import annotations

import dataclasses
import json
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
BLOCKS = [976100, 976200, 976300, 976400, 976500, 976600, 976700,
          976800, 976900, 977000, 977100, 977200, 977300, 977400, 977500]
N, SCALES = 32, [0.6, 0.8, 1.0, 1.2]
ARMS = {"k0": 0, "k50": 50, "k100": 100}


def life(args):
    arm, blk, seed, scale = args
    cfg = transfer_world(FAMILY, seed)
    cfg = dataclasses.replace(cfg, initial_energy=cfg.initial_energy * scale)
    agent = CuriosityAgent(cfg, theta=dict(THETA), sense_prior=4.0, mark_mode="lo",
                           plan=True, plan_min_lo=True,
                           miss_cooldown=ARMS[arm])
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
    return {"arm": arm, "block": blk, "seed": seed, "scale": scale,
            "steps": steps, "alive": int(steps >= HORIZON),
            "depleted": len(agent.depleted)}


def main() -> int:
    out_path = os.path.join(ROOT, "results", "cooldown_rows_20261113.json")
    if os.path.exists(out_path):
        print("REFUSING to overwrite", out_path)
        return 2
    t0 = time.time()
    tasks = [(arm, blk, blk + i, sc) for arm in ARMS
             for blk in BLOCKS for i in range(N) for sc in SCALES]
    with Pool(int(os.environ.get("AXIS_WORKERS", "6"))) as pool:
        rows = pool.map(life, tasks, chunksize=8)
    out = {"registry": "docs/454", "family": FAMILY, "lives": len(rows),
           "seconds": round(time.time() - t0, 1), "rows": rows}
    json.dump(out, open(out_path, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    for arm in ARMS:
        g = [r for r in rows if r["arm"] == arm]
        d = sorted(r["depleted"] for r in g)
        print("%-4s alive %.3f | median depleted %d" % (arm,
              sum(r["alive"] for r in g) / len(g), d[len(d) // 2]))
    print("seconds", out["seconds"])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
