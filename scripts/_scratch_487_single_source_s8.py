"""docs/487 probe: is the two-family divergence a BEHAVIOUR difference or a PAYOFF difference?

docs/480 (sparse_short6, n10=1) showed P3 does not use the single source better - it leaves:
total meals 65.96 -> 92.27 (+40%), moves 18.1 -> 29.0 (+60%), while meals from that source fell.
docs/482 says the same bucket in sparse_8 gains only +1.7pp (undecidable).

This repeats 480's measurement in sparse_8 / n10=1 (same 30 blocks as docs/481):
if P3 also expands there but survival does not follow, the families differ in what the SAME
behaviour is worth - i.e. the constraint is the world's energy economics, not the policy.

output: results/single_source_sparse8_20261113.json  (refuses to overwrite)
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

FAMILY = "sparse_8"
SCALES = [0.6, 0.8, 1.0, 1.2]


def single_source(cfg, env, pos, stride):
    near = [(r.entity_id, math.ceil(math.hypot(r.x - pos[0], r.y - pos[1]) / stride))
            for r in cfg.resources
            if env.resource_remaining(r.entity_id) > 0
            and math.ceil(math.hypot(r.x - pos[0], r.y - pos[1]) / stride) <= 10]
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
    sid = src[0]
    pos_by_id = {r.entity_id: (r.x, r.y) for r in cfg.resources}
    steps = meals = meals_src = moves = reached = 0
    first_src_meal = None
    for _ in range(HORIZON):
        if not obs.alive:
            break
        pos = obs.position
        sx, sy = pos_by_id[sid]
        if math.hypot(sx - pos[0], sy - pos[1]) <= 1.0:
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
        elif kind == "forage":
            meals += 1
            if eid == sid:
                meals_src += 1
                if first_src_meal is None:
                    first_src_meal = steps
    return {"arm": arm, "alive": int(steps >= HORIZON), "meals": meals,
            "meals_src": meals_src, "moves": moves, "reached": reached,
            "first_src_meal": first_src_meal, "steps": steps}


def task(args):
    seed, scale = args
    out = {"seed": seed, "scale": scale}
    for arm in ("base", "p3"):
        r = run_arm(arm, seed, scale)
        if r is None:
            return None
        out[arm] = r
    return out


def main() -> int:
    out_path = os.path.join(ROOT, "results", "single_source_sparse8_20261113.json")
    if os.path.exists(out_path):
        print("REFUSING to overwrite", out_path)
        return 2
    plan = json.load(open(os.path.join(ROOT, "results", "n10_eq1_sparse8_plan_20261113.json"),
                          encoding="utf-8"))
    tasks = [(seed, sc) for b in plan["blocks"] for seed in b["seeds"] for sc in SCALES]
    t0 = time.time()
    with Pool(int(os.environ.get("AXIS_WORKERS", "6"))) as pool:
        rows = [r for r in pool.map(task, tasks, chunksize=8) if r]

    def agg(arm):
        g = [r[arm] for r in rows]
        n = len(g)
        fm = sorted(x["first_src_meal"] for x in g if x["first_src_meal"])
        return {"n": n,
                "survival": round(sum(x["alive"] for x in g) / n, 4),
                "reached_src": round(sum(x["reached"] for x in g) / n, 4),
                "any_meal_from_src": round(sum(1 for x in g if x["meals_src"] > 0) / n, 4),
                "meals_mean": round(sum(x["meals"] for x in g) / n, 2),
                "meals_src_mean": round(sum(x["meals_src"] for x in g) / n, 2),
                "first_src_meal_median": fm[len(fm) // 2] if fm else None,
                "moves_mean": round(sum(x["moves"] for x in g) / n, 1)}

    out = {"registry": "docs/487", "family": FAMILY, "subgroup": "n10=1",
           "pairs": len(rows), "seconds": round(time.time() - t0, 1),
           "summary": {"base": agg("base"), "p3": agg("p3")}, "rows": rows}
    json.dump(out, open(out_path, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    for k, v in out["summary"].items():
        print("%-4s n=%d surv %.3f | reached %.3f | ate from src %.3f | meals %.2f (src %.2f) | moves %.1f"
              % (k, v["n"], v["survival"], v["reached_src"], v["any_meal_from_src"],
                 v["meals_mean"], v["meals_src_mean"], v["moves_mean"]))
    print("pairs %d seconds %.1f" % (len(rows), out["seconds"]))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
