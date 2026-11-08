"""docs/452 probe: headroom upper bound - how much is left if the agent departs early?

The deadlock found in docs/447-449: tank 98.5/100 -> gain capped to ~1.5, a step
costs 1.5, so the trip is "break-even" and the agent rests until it starves.

"Depart early" already exists in the engine as `room_walk` (docs/102): while the
tank is too full to price a meal, walk toward the food instead of standing by it.

So the headroom needs no new mechanism:

    headroom = alive(room_walk=True) - alive(room_walk=False)

Both arms run the same 384 lives (3 blocks x 32 seeds x 4 scales).

output: results/headroom_probe_20261112.json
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
BLOCKS = {"N1": 949_220, "N2": 949_300, "N3": 949_400}
N, SCALES = 32, [0.6, 0.8, 1.0, 1.2]


def life(args):
    room_walk, tag, seed, scale = args
    cfg = transfer_world(FAMILY, seed)
    cfg = dataclasses.replace(cfg, initial_energy=cfg.initial_energy * scale)
    agent = CuriosityAgent(cfg, theta=dict(THETA), sense_prior=4.0, mark_mode="lo",
                           plan=True, plan_min_lo=True, room_walk=room_walk)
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
    return {"arm": "room_walk" if room_walk else "base", "block": tag,
            "seed": seed, "scale": scale, "steps": steps,
            "alive": int(steps >= HORIZON),
            "move_full": agent.census.get("move_full", 0),
            "rest_hold": agent.census.get("rest_hold", 0)}


def main() -> int:
    out_path = os.path.join(ROOT, "results", "headroom_probe_20261112.json")
    if os.path.exists(out_path):
        print("REFUSING to overwrite", out_path)
        return 2
    t0 = time.time()
    tasks = [(rw, tag, base + i, sc) for rw in (False, True)
             for tag, base in BLOCKS.items() for i in range(N) for sc in SCALES]
    with Pool(int(os.environ.get("AXIS_WORKERS", "6"))) as pool:
        rows = pool.map(life, tasks, chunksize=8)

    def prof(arm):
        g = [r for r in rows if r["arm"] == arm]
        return {"n": len(g), "alive": sum(r["alive"] for r in g) / len(g),
                "median_steps": sorted(r["steps"] for r in g)[len(g) // 2],
                "move_full": sum(r["move_full"] for r in g),
                "rest_hold": sum(r["rest_hold"] for r in g)}

    base, rw = prof("base"), prof("room_walk")
    out = {"registry": "docs/452", "family": FAMILY, "lives": len(rows),
           "seconds": round(time.time() - t0, 1),
           "base": base, "room_walk": rw,
           "headroom": rw["alive"] - base["alive"],
           "rows": rows,
           "note": "headroom = alive(room_walk) - alive(base); same 384 lives each"}
    json.dump(out, open(out_path, "w", encoding="utf-8"), ensure_ascii=False, indent=1)

    print("base      alive %.3f | median steps %d | move_full %d | rest_hold %d"
          % (base["alive"], base["median_steps"], base["move_full"], base["rest_hold"]))
    print("room_walk alive %.3f | median steps %d | move_full %d | rest_hold %d"
          % (rw["alive"], rw["median_steps"], rw["move_full"], rw["rest_hold"]))
    print("headroom  %+0.3f" % out["headroom"])
    print("seconds", out["seconds"])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
