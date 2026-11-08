"""docs/489 probe: is a frontier decision worth the same in both families?

docs/488: under P3 both families shift the same way (plan_chain down, plan_frontier up,
rest down) but lifetimes move opposite (short6 +17.5% steps/life, sparse_8 -17.2%).
The obvious remaining channel is the QUALITY of a frontier decision: does walking to a
frontier cell pay a meal, and how soon?

Per frontier decision (a step where census['plan_frontier'] increments) we look ahead K
steps and record whether a meal happened, and after how many steps. Same 16 blocks per
family, same two arms as docs/488.

output: results/frontier_yield_20261113.json  (refuses to overwrite)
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

SCALES = [0.6, 0.8, 1.0, 1.2]
NB = 16
K = 10


def run_arm(family, arm, seed, scale):
    cfg = transfer_world(family, seed)
    cfg = dataclasses.replace(cfg, initial_energy=cfg.initial_energy * scale)
    agent = CuriosityAgent(cfg, theta=dict(THETA), sense_prior=4.0, mark_mode="lo",
                           plan=True, plan_min_lo=True,
                           plan_full_lo=(arm == "p3"))
    agent.reset()
    env = ViabilityEnv(cfg)
    obs = env.reset()
    steps = 0
    prev_front = 0
    pending = []          # front-decision indices awaiting a meal
    events = []           # {"t":..., "meal_after": n or None}
    for _ in range(HORIZON):
        if not obs.alive:
            break
        a = agent.act(obs)
        kind = a.kind.value
        r = env.step(a)
        agent.learn_step(a, r.info, r.observation)
        obs = r.observation
        steps += 1
        cur = agent.census.get("plan_frontier", 0)
        if cur > prev_front:
            for _ in range(cur - prev_front):
                events.append({"t": steps, "meal_after": None})
            prev_front = cur
        if kind == "forage":
            for e in events:
                if e["meal_after"] is None and steps - e["t"] <= K:
                    e["meal_after"] = steps - e["t"]
    n = len(events)
    hit = sum(1 for e in events if e["meal_after"] is not None)
    lat = [e["meal_after"] for e in events if e["meal_after"] is not None]
    return {"alive": int(steps >= HORIZON), "steps": steps, "front_decisions": n,
            "front_with_meal": hit,
            "mean_latency": round(sum(lat) / len(lat), 2) if lat else None}


def task(args):
    family, blk, seed, scale = args
    return {"family": family, "block": blk, "seed": seed, "scale": scale,
            "base": run_arm(family, "base", seed, scale),
            "p3": run_arm(family, "p3", seed, scale)}


def main() -> int:
    out_path = os.path.join(ROOT, "results", "frontier_yield_20261113.json")
    if os.path.exists(out_path):
        print("REFUSING to overwrite", out_path)
        return 2
    plans = {"sparse_short6": "n10_eq1_seed_plan_20261113.json",
             "sparse_8": "n10_eq1_sparse8_plan_20261113.json"}
    tasks = []
    for fam, fname in plans.items():
        plan = json.load(open(os.path.join(ROOT, "results", fname), encoding="utf-8"))
        for b in plan["blocks"][:NB]:
            for seed in b["seeds"]:
                for sc in SCALES:
                    tasks.append((fam, b["id"], seed, sc))
    t0 = time.time()
    with Pool(int(os.environ.get("AXIS_WORKERS", "6"))) as pool:
        rows = pool.map(task, tasks, chunksize=8)

    agg = {}
    for fam in plans:
        for arm in ("base", "p3"):
            g = [r[arm] for r in rows if r["family"] == fam]
            dec = sum(x["front_decisions"] for x in g)
            hit = sum(x["front_with_meal"] for x in g)
            lat = [x["mean_latency"] for x in g if x["mean_latency"] is not None]
            agg["%s|%s" % (fam, arm)] = {
                "lives": len(g),
                "survival": round(sum(x["alive"] for x in g) / len(g), 4),
                "front_decisions": dec,
                "hit_rate": round(hit / dec, 4) if dec else None,
                "front_per_life": round(dec / len(g), 1),
                "mean_latency_over_lives": round(sum(lat) / len(lat), 2) if lat else None}
    out = {"registry": "docs/489", "window": K, "blocks_per_family": NB,
           "runs": len(rows) * 2, "seconds": round(time.time() - t0, 1),
           "aggregate": agg, "rows": rows}
    json.dump(out, open(out_path, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    for k, v in agg.items():
        print("%-22s surv %.3f | front/life %5.1f | hit@%d %.3f | latency %s"
              % (k, v["survival"], v["front_per_life"], K, v["hit_rate"],
                 v["mean_latency_over_lives"]))
    print("runs %d seconds %.1f" % (out["runs"], out["seconds"]))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
