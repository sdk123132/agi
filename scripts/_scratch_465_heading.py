"""docs/465 probe: inside the worst spawn bucket, are the survivors the ones that
walked toward food?

docs/464 graded survival by initial stock within 10 steps (0.228 / 0.397 / 0.619 /
0.827). If the agent has any headroom left, it must show up in the worst bucket:
92 lives spawn with no stock within 10 steps, and 21 of them survive.

Per life this measures
  - heading: for every move step, cosine between the displacement and the direction
    to the nearest STOCKED resource (ground truth, current step);
  - productivity: moves before the first meal, and whether the life ever came within
    1 step of a stocked resource.
Then compares survivors vs deaths INSIDE the n10=0 bucket (and, for contrast, outside).

output: results/heading_probe_20261113.json  (refuses to overwrite)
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
BLOCKS = {"N1": 949_220, "N2": 949_300, "N3": 949_400}
N, SCALES = 32, [0.6, 0.8, 1.0, 1.2]


def nearest_stocked(cfg, env, pos, stride):
    best = None
    for r in cfg.resources:
        rem = env.resource_remaining(r.entity_id)
        if rem <= 0:
            continue
        dx, dy = r.x - pos[0], r.y - pos[1]
        d = math.hypot(dx, dy)
        if best is None or d < best[0]:
            best = (d, dx / d if d else 0.0, dy / d if d else 0.0, rem)
    return best


def life(args):
    tag, seed, scale = args
    cfg = transfer_world(FAMILY, seed)
    cfg = dataclasses.replace(cfg, initial_energy=cfg.initial_energy * scale)
    agent = CuriosityAgent(cfg, theta=dict(THETA), sense_prior=4.0, mark_mode="lo",
                           plan=True, plan_min_lo=True)
    agent.reset()
    env = ViabilityEnv(cfg)
    obs = env.reset()
    stride = max(1e-9, agent.stride_plan)
    pos0 = obs.position
    near0 = nearest_stocked(cfg, env, pos0, stride)
    n10 = sum(1 for r in cfg.resources
              if env.resource_remaining(r.entity_id) > 0
              and math.ceil(math.hypot(r.x - pos0[0], r.y - pos0[1]) / stride) <= 10)
    n5 = sum(1 for r in cfg.resources
             if env.resource_remaining(r.entity_id) > 0
             and math.ceil(math.hypot(r.x - pos0[0], r.y - pos0[1]) / stride) <= 5)
    steps = 0
    moves = 0
    cos_sum = 0.0
    cos_n = 0
    cos_aligned = 0
    first_meal = None
    moves_before_first_meal = None
    ever_adjacent = 0
    for _ in range(HORIZON):
        if not obs.alive:
            break
        pos = obs.position
        near = nearest_stocked(cfg, env, pos, stride)
        a = agent.act(obs)
        kind = a.kind.value
        r = env.step(a)
        agent.learn_step(a, r.info, r.observation)
        new = r.observation.position
        steps += 1
        if kind == "move":
            moves += 1
            dx, dy = new[0] - pos[0], new[1] - pos[1]
            norm = math.hypot(dx, dy)
            if near is not None and norm > 1e-9:
                c = (dx / norm) * near[1] + (dy / norm) * near[2]
                cos_sum += c
                cos_n += 1
                if c > 0.5:
                    cos_aligned += 1
        if near is not None and near[0] <= 1.0:
            ever_adjacent = 1
        if kind == "forage" and first_meal is None:
            first_meal = steps
            moves_before_first_meal = moves
        obs = r.observation
    return {"block": tag, "seed": seed, "scale": scale, "steps": steps,
            "alive": int(steps >= HORIZON), "n10": n10, "n5": n5,
            "nearest0_steps": math.ceil(near0[0] / stride) if near0 else None,
            "nearest0_rem": round(near0[3], 1) if near0 else None,
            "moves": moves, "cos_n": cos_n,
            "cos_mean": round(cos_sum / cos_n, 3) if cos_n else None,
            "aligned_share": round(cos_aligned / cos_n, 3) if cos_n else None,
            "first_meal": first_meal, "moves_before_first_meal": moves_before_first_meal,
            "ever_adjacent": ever_adjacent}


def agg(rows, label):
    def avg(k):
        xs = [r[k] for r in rows if r[k] is not None]
        return round(sum(xs) / len(xs), 3) if xs else None

    def med(k):
        xs = sorted(r[k] for r in rows if r[k] is not None)
        return xs[len(xs) // 2] if xs else None

    return {"group": label, "n": len(rows),
            "survival": round(sum(r["alive"] for r in rows) / len(rows), 3),
            "cos_mean_avg": avg("cos_mean"), "aligned_share_avg": avg("aligned_share"),
            "moves_median": med("moves"),
            "first_meal_median": med("first_meal"),
            "moves_before_first_meal_median": med("moves_before_first_meal"),
            "share_reached_adjacent": round(sum(r["ever_adjacent"] for r in rows) / len(rows), 3),
            "nearest0_steps_median": med("nearest0_steps")}


def main() -> int:
    out_path = os.path.join(ROOT, "results", "heading_probe_20261113.json")
    if os.path.exists(out_path):
        print("REFUSING to overwrite", out_path)
        return 2
    t0 = time.time()
    tasks = [(tag, base + i, sc) for tag, base in BLOCKS.items()
             for i in range(N) for sc in SCALES]
    with Pool(int(os.environ.get("AXIS_WORKERS", "6"))) as pool:
        rows = pool.map(life, tasks, chunksize=8)
    worst = [r for r in rows if r["n10"] == 0]
    rest = [r for r in rows if r["n10"] > 0]
    out = {"registry": "docs/465", "family": FAMILY, "lives": len(rows),
           "seconds": round(time.time() - t0, 1),
           "groups": {
               "worst_survivors": agg([r for r in worst if r["alive"]], "n10=0 survivors"),
               "worst_deaths": agg([r for r in worst if not r["alive"]], "n10=0 deaths"),
               "rest_survivors": agg([r for r in rest if r["alive"]], "n10>0 survivors"),
               "rest_deaths": agg([r for r in rest if not r["alive"]], "n10>0 deaths"),
           },
           "rows": rows,
           "note": "cos = cosine between a move step's displacement and the direction to the "
                   "nearest stocked resource before the move; ground-truth stock"}
    json.dump(out, open(out_path, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    for k, g in out["groups"].items():
        print("%-15s n=%3d surv %.3f cos %s aligned %s moves %s first_meal %s moves_before %s adjacent %.2f"
              % (k, g["n"], g["survival"], g["cos_mean_avg"], g["aligned_share_avg"],
                 g["moves_median"], g["first_meal_median"],
                 g["moves_before_first_meal_median"], g["share_reached_adjacent"]))
    print("seconds", out["seconds"])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
