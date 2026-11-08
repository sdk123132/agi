"""docs/480 probe: why is the n10=1 bucket the peak? Does P3 make the agent USE the one source?

docs/479 measured +22.7pp in the middle bucket (exactly one stocked resource within 10 steps
at spawn) versus +13.1pp (none) and +6.1pp (two or more). The obvious mechanism is that the
middle bucket has exactly one reachable source, and plan_full_lo makes the agent use it.

Per life (both arms, same world):
  - identify the unique stocked resource within 10 steps at spawn (the "single source");
  - count meals taken FROM it, and whether the agent ever came within 1 step of it;
  - count total meals, move steps, survival.

output: results/single_source_20261113.json  (refuses to overwrite)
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
BANDS = [1013100, 1013200, 1013300, 1013400, 1013500, 1013600,
         1013700, 1013800, 1013900, 1014000, 1014100, 1014200]
N, SCALES = 16, [0.6, 0.8, 1.0, 1.2]


def single_source(cfg, env, pos, stride):
    near = []
    for r in cfg.resources:
        if env.resource_remaining(r.entity_id) <= 0:
            continue
        d = math.hypot(r.x - pos[0], r.y - pos[1])
        if math.ceil(d / stride) <= 10:
            near.append((r.entity_id, math.ceil(d / stride)))
    return near[0] if len(near) == 1 else None


def run_arm(arm, seed, scale):
    cfg = transfer_world(FAMILY, seed)
    cfg = dataclasses.replace(cfg, initial_energy=cfg.initial_energy * scale)
    agent = CuriosityAgent(cfg, theta=dict(THETA), sense_prior=4.0, mark_mode="lo",
                           plan=True, plan_min_lo=True,
                           plan_full_lo=(arm == "p3"))
    agent.reset()
    env = ViabilityEnv(cfg)
    obs = env.reset()
    src = single_source(cfg, env, obs.position, max(1e-9, agent.stride_plan))
    if src is None:
        return None
    sid, d0 = src
    steps = 0
    meals = meals_src = 0
    first_src_meal = None
    reached = 0
    moves = 0
    for _ in range(HORIZON):
        if not obs.alive:
            break
        pos = obs.position
        r0 = cfg.resources[[r.entity_id for r in cfg.resources].index(sid)]
        if math.hypot(r0.x - pos[0], r0.y - pos[1]) <= 1.0:
            reached = 1
        a = agent.act(obs)
        kind = a.kind.value
        eid = agent._last_forage_id
        r = env.step(a)
        agent.learn_step(a, r.info, r.observation)
        obs = r.observation
        steps += 1
        if kind == "move":
            moves += 1
        if kind == "forage":
            meals += 1
            if eid == sid:
                meals_src += 1
                if first_src_meal is None:
                    first_src_meal = steps
    return {"seed": seed, "scale": scale, "arm": arm, "src": sid, "d0": d0,
            "steps": steps, "alive": int(steps >= HORIZON), "meals": meals,
            "meals_src": meals_src, "first_src_meal": first_src_meal,
            "reached": reached, "moves": moves}


def task(args):
    band, seed, scale = args
    out = {"band": band}
    for arm in ("base", "p3"):
        r = run_arm(arm, seed, scale)
        if r is None:
            return None
        out[arm] = r
    return out


def main() -> int:
    out_path = os.path.join(ROOT, "results", "single_source_20261113.json")
    if os.path.exists(out_path):
        print("REFUSING to overwrite", out_path)
        return 2
    # screen n10==1 seeds inside the bands
    tasks = []
    for band in BANDS:
        picked = 0
        for i in range(100):
            seed = band + i
            cfg = transfer_world(FAMILY, seed)
            env = ViabilityEnv(cfg)
            obs = env.reset()
            if single_source(cfg, env, obs.position, 1.0) is None:
                continue
            for sc in SCALES:
                tasks.append((band, seed, sc))
            picked += 1
            if picked == N:
                break
    t0 = time.time()
    with Pool(int(os.environ.get("AXIS_WORKERS", "6"))) as pool:
        rows = [r for r in pool.map(task, tasks, chunksize=8) if r]
    out = {"registry": "docs/480", "family": FAMILY, "blocks": len(BANDS),
           "pairs": len(rows), "seconds": round(time.time() - t0, 1), "rows": rows}
    json.dump(out, open(out_path, "w", encoding="utf-8"), ensure_ascii=False, indent=1)

    def agg(arm):
        g = [r[arm] for r in rows]
        n = len(g)
        return {"n": n,
                "survival": round(sum(x["alive"] for x in g) / n, 4),
                "reached_src": round(sum(x["reached"] for x in g) / n, 4),
                "any_meal_from_src": round(sum(1 for x in g if x["meals_src"] > 0) / n, 4),
                "meals_mean": round(sum(x["meals"] for x in g) / n, 2),
                "meals_src_mean": round(sum(x["meals_src"] for x in g) / n, 2),
                "first_src_meal_median": sorted(x["first_src_meal"] for x in g
                                                if x["first_src_meal"])[len([x for x in g if x["first_src_meal"]]) // 2]
                if any(x["first_src_meal"] for x in g) else None,
                "moves_mean": round(sum(x["moves"] for x in g) / n, 1)}

    out["summary"] = {"base": agg("base"), "p3": agg("p3")}
    json.dump(out, open(out_path, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    for k, v in out["summary"].items():
        print("%-4s n=%d surv %.3f | reached src %.3f | took from src %.3f | meals %.2f (src %.2f) | first src meal %s | moves %.1f"
              % (k, v["n"], v["survival"], v["reached_src"], v["any_meal_from_src"],
                 v["meals_mean"], v["meals_src_mean"], v["first_src_meal_median"], v["moves_mean"]))
    print("pairs %d seconds %.1f" % (len(rows), out["seconds"]))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
