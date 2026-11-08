"""docs/463 (v2): do the survivors' meals come from many resources or from one they sit on?

Adds to the v1 probe (results/meal_source_20261113.json) the identity of the eaten
resource, so "122 meals" can be read as "122 sources" or "one source 122 times".

output: results/meal_source_v2_20261113.json  (refuses to overwrite)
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
    tag, seed, scale = args
    cfg = transfer_world(FAMILY, seed)
    cfg = dataclasses.replace(cfg, initial_energy=cfg.initial_energy * scale)
    agent = CuriosityAgent(cfg, theta=dict(THETA), sense_prior=4.0, mark_mode="lo",
                           plan=True, plan_min_lo=True)
    agent.reset()
    env = ViabilityEnv(cfg)
    obs = env.reset()
    passive = cfg.passive_energy_cost
    steps = 0
    meals = []
    for _ in range(HORIZON):
        if not obs.alive:
            break
        before = obs.energy
        a = agent.act(obs)
        kind = a.kind.value
        eid = agent._last_forage_id
        r = env.step(a)
        agent.learn_step(a, r.info, r.observation)
        after = r.observation.energy
        steps += 1
        if kind == "forage":
            meals.append({"t": steps, "eid": eid,
                          "gain": round(after - before + passive, 2)})
        obs = r.observation
    from collections import Counter
    c = Counter(m["eid"] for m in meals)
    top = c.most_common(1)[0] if c else (None, 0)
    return {"block": tag, "seed": seed, "scale": scale, "steps": steps,
            "alive": int(steps >= HORIZON), "n_meals": len(meals),
            "n_sources": len(c), "top_source": top[0], "top_source_meals": top[1],
            "share_from_top": round(top[1] / len(meals), 4) if meals else 0.0,
            "meals": meals}


def q(xs, p):
    if not xs:
        return None
    xs = sorted(xs)
    return xs[min(len(xs) - 1, max(0, int(round(p * (len(xs) - 1)))))]


def main() -> int:
    out_path = os.path.join(ROOT, "results", "meal_source_v2_20261113.json")
    if os.path.exists(out_path):
        print("REFUSING to overwrite", out_path)
        return 2
    t0 = time.time()
    tasks = [(tag, base + i, sc) for tag, base in BLOCKS.items()
             for i in range(N) for sc in SCALES]
    with Pool(int(os.environ.get("AXIS_WORKERS", "6"))) as pool:
        rows = pool.map(life, tasks, chunksize=8)
    out = {"registry": "docs/463", "family": FAMILY, "lives": len(rows),
           "seconds": round(time.time() - t0, 1), "rows": rows,
           "summary": {}}
    for name, g in (("survivors", [r for r in rows if r["alive"]]),
                    ("deaths", [r for r in rows if not r["alive"]])):
        out["summary"][name] = {
            "lives": len(g),
            "n_meals_median": q([r["n_meals"] for r in g], 0.5),
            "n_sources_median": q([r["n_sources"] for r in g], 0.5),
            "n_sources_mean": round(sum(r["n_sources"] for r in g) / len(g), 2),
            "top_source_meals_median": q([r["top_source_meals"] for r in g], 0.5),
            "share_from_top_median": round(q([r["share_from_top"] for r in g], 0.5), 4),
            "lives_with_single_source": sum(1 for r in g if r["n_sources"] == 1),
            "meals_per_source_median": round(q(
                [r["n_meals"] / r["n_sources"] for r in g if r["n_sources"]], 0.5), 2),
        }
    json.dump(out, open(out_path, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    for name, s in out["summary"].items():
        print("%-9s n=%3d meals %s sources %s (mean %.2f) top-source meals %s share %.2f "
              "single-source lives %d meals/source %.2f"
              % (name, s["lives"], s["n_meals_median"], s["n_sources_median"],
                 s["n_sources_mean"], s["top_source_meals_median"], s["share_from_top_median"],
                 s["lives_with_single_source"], s["meals_per_source_median"]))
    print("seconds", out["seconds"])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
