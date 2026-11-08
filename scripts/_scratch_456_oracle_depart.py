"""docs/456: the real oracle-departure arm.

Trigger (frozen in docs/456): cap = max_energy - energy < meal AND a known resource
with rem > 0 lies farther than one interaction radius -> move to it regardless of
pricing.

The runner also counts TARGET steps (where the condition holds) independently of
whether the agent fired, so coverage = fired / target can be reported.

output: results/oracle_depart_rows_20261113.json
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
BLOCKS = [977600, 977700, 977800, 977900, 978000, 978100, 978200,
          978300, 978400, 978500, 978600, 978700, 978800, 978900, 979000]
N, SCALES = 32, [0.6, 0.8, 1.0, 1.2]


def life(args):
    arm, blk, seed, scale = args
    cfg = transfer_world(FAMILY, seed)
    cfg = dataclasses.replace(cfg, initial_energy=cfg.initial_energy * scale)
    agent = CuriosityAgent(cfg, theta=dict(THETA), sense_prior=4.0, mark_mode="lo",
                           plan=True, plan_min_lo=True, oracle_depart=(arm == "oracle"))
    agent.reset()
    env = ViabilityEnv(cfg)
    obs = env.reset()
    steps = target = 0
    for _ in range(HORIZON):
        if not obs.alive:
            break
        pos, energy = obs.position, obs.energy
        if cfg.max_energy - energy < agent.meal:
            for eid, m in agent.ents.items():
                if m["rem"] <= 0:
                    continue
                if math.hypot(m["x"] - pos[0], m["y"] - pos[1]) <= agent.inter:
                    continue
                target += 1
                break
        a = agent.act(obs)
        r = env.step(a)
        agent.learn_step(a, r.info, r.observation)
        obs = r.observation
        steps += 1
    return {"arm": arm, "block": blk, "seed": seed, "scale": scale,
            "steps": steps, "alive": int(steps >= HORIZON),
            "target_steps": target,
            "fired": agent.census.get("oracle_depart", 0)}


def main() -> int:
    out_path = os.path.join(ROOT, "results", "oracle_depart_rows_20261113.json")
    if os.path.exists(out_path):
        print("REFUSING to overwrite", out_path)
        return 2
    t0 = time.time()
    tasks = [(arm, blk, blk + i, sc) for arm in ("base", "oracle")
             for blk in BLOCKS for i in range(N) for sc in SCALES]
    with Pool(int(os.environ.get("AXIS_WORKERS", "6"))) as pool:
        rows = pool.map(life, tasks, chunksize=8)
    out = {"registry": "docs/456", "family": FAMILY, "blocks": BLOCKS,
           "lives": len(rows), "seconds": round(time.time() - t0, 1), "rows": rows}
    json.dump(out, open(out_path, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    for arm in ("base", "oracle"):
        g = [r for r in rows if r["arm"] == arm]
        print("%-6s lives %d alive %.3f target %d fired %d coverage %.3f"
              % (arm, len(g), sum(r["alive"] for r in g) / len(g),
                 sum(r["target_steps"] for r in g), sum(r["fired"] for r in g),
                 sum(r["fired"] for r in g) / max(1, sum(r["target_steps"] for r in g))))
    print("seconds", out["seconds"])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
