"""docs/467 probe: is the "unknown" channel visible-but-unrecorded, or out of range?

docs/466 split the starvation window into A (truth says worth it, map has nothing) and
B (both say worth it). A was 50% of deaths, 18% in the worst spawn bucket.

A can mean two very different things:
  A1  the profitable resource is already inside the sensor radius, yet the map does not
      hold it  -> bookkeeping / update problem (route 2, pre-registrable as is)
  A2  the profitable resource is outside the sensor radius -> needs active search
      (route 1, changing the action set, needs owner approval)

Per step: profitable target = max over stocked resources of (gain - step_cost*d) > 0;
gain = min(rem, meal, cap); d in steps = ceil(dist/stride); sensor radius = agent.sensor_r
(units, same as distance). A step is A1 if the target is unknown and dist <= sensor_r.

output: results/discovery_feasibility_20261113.json  (refuses to overwrite)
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
    n10 = sum(1 for r in cfg.resources
              if env.resource_remaining(r.entity_id) > 0
              and math.ceil(math.hypot(r.x - pos0[0], r.y - pos0[1]) / stride) <= 10)
    steps = 0
    last_meal = None
    a1 = a2 = 0
    run_a1 = best_run_a1 = 0
    sensor_used = 0.0
    for _ in range(HORIZON):
        if not obs.alive:
            break
        pos, energy = obs.position, obs.energy
        if last_meal is not None:
            best = None
            for r in cfg.resources:
                rem = env.resource_remaining(r.entity_id)
                if rem <= 0:
                    continue
                du = math.hypot(r.x - pos[0], r.y - pos[1])
                d = math.ceil(du / stride)
                gain = min(rem, agent.meal, cfg.max_energy - energy)
                net = gain - d * agent.step_cost
                if best is None or net > best[0]:
                    best = (net, du, r.entity_id)
            if best is not None and best[0] > 0:
                known = best[2] in agent.ents and best[2] not in agent.depleted \
                    and agent.ents[best[2]]["rem"] > 0
                if not known:
                    sr = float(agent.sensor_r)
                    sensor_used = max(sensor_used, sr)
                    if best[1] <= sr:
                        a1 += 1
                        run_a1 += 1
                        best_run_a1 = max(best_run_a1, run_a1)
                    else:
                        a2 += 1
                        run_a1 = 0
                else:
                    run_a1 = 0
            else:
                run_a1 = 0
        a = agent.act(obs)
        kind = a.kind.value
        r = env.step(a)
        agent.learn_step(a, r.info, r.observation)
        obs = r.observation
        steps += 1
        if kind == "forage":
            last_meal = steps
            a1 = a2 = 0
            run_a1 = best_run_a1 = 0
    return {"block": tag, "seed": seed, "scale": scale, "steps": steps,
            "alive": int(steps >= HORIZON), "n10": n10,
            "last_meal": last_meal or 0,
            "a1_steps": a1, "a2_steps": a2,
            "max_run_a1": best_run_a1, "sensor_r": round(sensor_used, 3)}


def main() -> int:
    out_path = os.path.join(ROOT, "results", "discovery_feasibility_20261113.json")
    if os.path.exists(out_path):
        print("REFUSING to overwrite", out_path)
        return 2
    t0 = time.time()
    tasks = [(tag, base + i, sc) for tag, base in BLOCKS.items()
             for i in range(N) for sc in SCALES]
    with Pool(int(os.environ.get("AXIS_WORKERS", "6"))) as pool:
        rows = pool.map(life, tasks, chunksize=8)
    dead = [r for r in rows if not r["alive"]]
    worst = [r for r in dead if r["n10"] == 0]

    def s(g, label):
        n = len(g)
        return {"group": label, "n": n,
                "any_a1": sum(1 for r in g if r["a1_steps"] > 0),
                "any_a2": sum(1 for r in g if r["a2_steps"] > 0),
                "a1_only": sum(1 for r in g if r["a1_steps"] > 0 and r["a2_steps"] == 0),
                "a2_only": sum(1 for r in g if r["a2_steps"] > 0 and r["a1_steps"] == 0),
                "both": sum(1 for r in g if r["a1_steps"] > 0 and r["a2_steps"] > 0),
                "run_a1_ge5": sum(1 for r in g if r["max_run_a1"] >= 5),
                "a1_steps_total": sum(r["a1_steps"] for r in g),
                "a2_steps_total": sum(r["a2_steps"] for r in g)}

    out = {"registry": "docs/467", "family": FAMILY, "lives": len(rows),
           "seconds": round(time.time() - t0, 1),
           "deaths_all": s(dead, "deaths (all)"),
           "deaths_worst": s(worst, "deaths (n10=0)"),
           "rows": rows,
           "note": "A1 = profitable, unknown, inside sensor radius (bookkeeping); "
                   "A2 = profitable, unknown, outside sensor radius (search). "
                   "Window = after the last meal."}
    json.dump(out, open(out_path, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    for k in ("deaths_all", "deaths_worst"):
        v = out[k]
        print("%-14s n=%3d | A1 %3d (only %3d) | A2 %3d (only %3d) | both %3d | run>=5 %3d | a1 steps %d a2 steps %d"
              % (v["group"], v["n"], v["any_a1"], v["a1_only"], v["any_a2"], v["a2_only"],
                 v["both"], v["run_a1_ge5"], v["a1_steps_total"], v["a2_steps_total"]))
    print("seconds", out["seconds"])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
