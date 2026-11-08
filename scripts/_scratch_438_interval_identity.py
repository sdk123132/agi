"""docs/438: measure first_forage_step, so the interval identity stops being a subtraction.

AL141/F222: docs/436 explained the 51%/73% coverage gap as "forage steps are not in
any interval, plus the steps before the first meal" - but the second term was
derived by subtraction, so of course it added up. This run records the step index
of the first forage directly, and then checks per life:

    steps == composition_sum + meals + first_forage_step

A free parameter can always close a gap; a measured one can fail.

output: results/interval_probe2_20261112.json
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

FAMILY = os.environ.get("ES_FAMILY", "sparse_short6")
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
    hold = rest = move = 0
    comp = 0
    meals = 0
    first_forage = None
    for _ in range(HORIZON):
        if not obs.alive:
            break
        before = (agent.census.get("rest_hold", 0), agent.census.get("rest", 0))
        a = agent.act(obs)
        r = env.step(a)
        agent.learn_step(a, r.info, r.observation)
        obs = r.observation
        steps += 1
        after = (agent.census.get("rest_hold", 0), agent.census.get("rest", 0))
        if a.kind.value == "forage":
            meals += 1
            if first_forage is None:
                first_forage = steps
            hold = rest = move = 0
            continue
        hold += after[0] - before[0]
        rest += after[1] - before[1]
        if a.kind.value == "move":
            move += 1
        comp += (after[0] - before[0]) + (after[1] - before[1]) + (1 if a.kind.value == "move" else 0)
    # trailing segment after the last meal is also outside the closed intervals
    trailing = hold + rest + move
    return {"block": tag, "seed": seed, "scale": scale, "steps": steps,
            "alive": int(steps >= HORIZON), "meals": meals,
            "first_forage": first_forage if first_forage is not None else 0,
            "comp": comp, "trailing": trailing}


def main() -> int:
    out_path = os.path.join(ROOT, "results", "interval_probe2_20261112.json")
    if os.path.exists(out_path):
        print("REFUSING TO OVERWRITE", out_path)
        return 2
    t0 = time.time()
    tasks = [(tag, base + i, sc) for tag, base in BLOCKS.items()
             for i in range(N) for sc in SCALES]
    with Pool(int(os.environ.get("AXIS_WORKERS", "6"))) as pool:
        rows = pool.map(life, tasks, chunksize=8)

    # the identity now has no free parameter:
    #   steps = comp + meals + first_forage + trailing
    bad = []
    for r in rows:
        lhs = r["steps"]
        rhs = r["comp"] + r["meals"] + r["first_forage"] + r["trailing"]
        if lhs != rhs:
            bad.append((r["block"], r["seed"], r["scale"], lhs, rhs))

    def prof(g):
        ff = [r["first_forage"] for r in g if r["meals"] > 0]
        ff.sort()
        return {"n": len(g), "n_with_meal": len(ff),
                "median_first_forage": ff[len(ff) // 2] if ff else None,
                "mean_first_forage": (sum(ff) / len(ff)) if ff else None}

    surv = [r for r in rows if r["alive"]]
    dead = [r for r in rows if not r["alive"]]
    out = {"registry": "docs/438", "family": FAMILY, "lives": len(rows),
           "seconds": round(time.time() - t0, 1),
           "identity_holds": len(rows) - len(bad), "identity_violations": len(bad),
           "violations": bad[:5],
           "survivors": prof(surv), "deaths": prof(dead), "rows": rows,
           "identity": "steps == comp + meals + first_forage + trailing"}
    json.dump(out, open(out_path, "w", encoding="utf-8"), ensure_ascii=False, indent=1)

    print("lives %d | identity holds %d/%d" % (len(rows), len(rows) - len(bad), len(rows)))
    for name in ("survivors", "deaths"):
        p = out[name]
        print("  %-9s with meal %d/%d | first forage median %s mean %.1f"
              % (name, p["n_with_meal"], p["n"], p["median_first_forage"],
                 p["mean_first_forage"] or 0))
    print("seconds", out["seconds"])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
