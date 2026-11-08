"""docs/447 probe: how does the feeding chain break?

docs/440 measured trailing (steps after the last meal): median 1 for survivors, 90
for deaths. This probe asks what fills those 90 steps:

  * was any KNOWN resource with charge left during the trailing segment?
  * how many of those steps were moves vs rests?
  * what was the tank at the last meal, and at death?

Descriptive only.

output: results/chainbreak_probe_20261112.json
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
    steps = 0
    last_meal = None
    energy_at_last_meal = None
    trail_known = trail_move = trail_rest = trail_len = 0
    for _ in range(HORIZON):
        if not obs.alive:
            break
        known = any(m["rem"] > 0 for eid, m in agent.ents.items()
                    if eid not in agent.depleted)
        a = agent.act(obs)
        r = env.step(a)
        agent.learn_step(a, r.info, r.observation)
        obs = r.observation
        steps += 1
        if a.kind.value == "forage":
            last_meal = steps
            energy_at_last_meal = obs.energy
            trail_known = trail_move = trail_rest = trail_len = 0
            continue
        if last_meal is not None:
            trail_len += 1
            if known:
                trail_known += 1
            if a.kind.value == "move":
                trail_move += 1
            elif a.kind.value == "rest":
                trail_rest += 1
    return {"block": tag, "seed": seed, "scale": scale, "steps": steps,
            "alive": int(steps >= HORIZON), "last_meal": last_meal or 0,
            "trail_len": trail_len, "trail_known": trail_known,
            "trail_move": trail_move, "trail_rest": trail_rest,
            "energy_at_last_meal": energy_at_last_meal or 0.0,
            "final_energy": obs.energy}


def med(xs):
    xs = sorted(xs)
    return xs[len(xs) // 2] if xs else None


def main() -> int:
    out_path = os.path.join(ROOT, "results", "chainbreak_probe_20261112.json")
    if os.path.exists(out_path):
        print("REFUSING to overwrite", out_path)
        return 2
    t0 = time.time()
    tasks = [(tag, base + i, sc) for tag, base in BLOCKS.items()
             for i in range(N) for sc in SCALES]
    with Pool(int(os.environ.get("AXIS_WORKERS", "6"))) as pool:
        rows = pool.map(life, tasks, chunksize=8)

    def prof(g):
        if not g:
            return None
        tl = sum(r["trail_len"] for r in g)
        return {"n": len(g),
                "median_trail": med([r["trail_len"] for r in g]),
                "median_last_meal_step": med([r["last_meal"] for r in g]),
                "share_trail_with_known_food": (sum(r["trail_known"] for r in g) / tl) if tl else None,
                "median_energy_at_last_meal": med([r["energy_at_last_meal"] for r in g]),
                "median_final_energy": med([r["final_energy"] for r in g]),
                "trail_move_share": (sum(r["trail_move"] for r in g) / tl) if tl else None,
                "trail_rest_share": (sum(r["trail_rest"] for r in g) / tl) if tl else None}

    surv = [r for r in rows if r["alive"]]
    dead = [r for r in rows if not r["alive"]]
    out = {"registry": "docs/447", "family": FAMILY, "lives": len(rows),
           "seconds": round(time.time() - t0, 1),
           "survivors": prof(surv), "deaths": prof(dead), "rows": rows,
           "note": "condition: steps after the last forage, of 384 lives"}
    json.dump(out, open(out_path, "w", encoding="utf-8"), ensure_ascii=False, indent=1)

    for name in ("survivors", "deaths"):
        p = out[name]
        if p:
            print("%-9s n=%d | median trail %s | last meal at %s | food-known share %.2f | "
                  "move %.2f rest %.2f | E@meal %s -> E_end %s"
                  % (name, p["n"], p["median_trail"], p["median_last_meal_step"],
                     p["share_trail_with_known_food"] or 0, p["trail_move_share"] or 0,
                     p["trail_rest_share"] or 0, p["median_energy_at_last_meal"],
                     p["median_final_energy"]))
    print("seconds", out["seconds"])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
