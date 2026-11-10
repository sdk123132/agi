"""docs/635: the last channel standing - energy efficiency.

Three families, four arms, one band.  Every life records distance walked, meals, energy
gained, so the question is whether cells gets more meals per unit of distance rather
than more meals per step.  Primary cell is meals per hundred distance, cells minus value.

output: results/axisA_efficiency_20261118.json  (refuses to overwrite)
"""
from __future__ import annotations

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

BAND, BLOCKS, SEEDS = 1360100, 24, 8
FAMILIES = ["sparse_mid6", "sparse_8", "sparse_mid"]
ARMS = {"value": ("value", 0.0), "cells": ("cells", 0.0),
        "nearest:0.1": ("nearest", 0.10), "rate_rt": ("rate_rt", 0.0)}
T23 = 2.069


def run(family, seed, pick, margin):
    cfg = transfer_world(family, seed)
    kw = dict(theta=dict(THETA), sense_prior=4.0, mark_mode="lo",
              plan=True, plan_min_lo=True)
    if pick != "value":
        kw.update(frontier_pick=pick, pick_margin=margin)
    agent = CuriosityAgent(cfg, **kw)
    agent.reset()
    env = ViabilityEnv(cfg)
    obs = env.reset()
    pos = obs.position
    steps = meals = move_steps = idle_moves = 0
    dist = 0.0
    gained = 0.0
    while steps < HORIZON and obs.alive:
        a = agent.act(obs)
        r = env.step(a)
        agent.learn_step(a, r.info, r.observation)
        newpos = r.observation.position
        d = math.hypot(newpos[0] - pos[0], newpos[1] - pos[1])
        dist += d
        pos = newpos
        obs = r.observation
        steps += 1
        g = float(r.info.get("energy_gained", 0.0) or 0.0)
        if a.kind.value == "move":
            move_steps += 1
            if g <= 0:
                idle_moves += 1
        if g > 0:
            meals += 1
            gained += g
    alive = int(steps >= HORIZON)
    return {"alive": alive, "steps": steps, "meals": meals, "dist": round(dist, 3),
            "gained": round(gained, 3), "move_steps": move_steps, "idle_move": idle_moves,
            "meals_per_100dist": round(100.0 * meals / dist, 3) if dist else 0.0,
            "dist_per_meal": round(dist / meals, 3) if meals else 0.0,
            "gain_per_100dist": round(100.0 * gained / dist, 3) if dist else 0.0,
            "idle_frac": round(idle_moves / max(1, move_steps), 3)}


def cell(args):
    family, b, s = args
    return {"family": family, "block": b, "seed": s,
            "arms": {k: run(family, BAND + 100 * b + s, p, m)
                     for k, (p, m) in ARMS.items()}}


def stat(d):
    n = len(d)
    m = sum(d) / n
    sd = (sum((x - m) ** 2 for x in d) / (n - 1)) ** 0.5
    se = sd / n ** 0.5
    return {"n": n, "mean": round(m, 4), "sd": round(sd, 4),
            "ci95": [round(m - T23 * se, 4), round(m + T23 * se, 4)],
            "mde": round(T23 * se, 4),
            "positive": sum(1 for x in d if x > 0),
            "negative": sum(1 for x in d if x < 0)}


def main() -> int:
    out_path = os.path.join(ROOT, "results", "axisA_efficiency_20261118.json")
    if os.path.exists(out_path):
        print("REFUSING to overwrite", out_path)
        return 2
    t0 = time.time()
    with Pool(int(os.environ.get("AXIS_WORKERS", "6"))) as pool:
        rows = pool.map(cell, [(f, b, s) for f in FAMILIES
                              for b in range(BLOCKS) for s in range(SEEDS)],
                        chunksize=4)
    out = {"registry": "docs/635", "band": BAND, "blocks": BLOCKS, "seeds": SEEDS,
           "arms": list(ARMS), "lives": len(rows) * len(ARMS), "families": {},
           "seconds": None}
    for fam in FAMILIES:
        frows = [r for r in rows if r["family"] == fam]
        blocks = sorted({r["block"] for r in frows})

        def bm(arm, key):
            per = {}
            for r in frows:
                per.setdefault(r["block"], []).append(float(r["arms"][arm][key]))
            return [sum(per[b]) / len(per[b]) for b in blocks]

        entry = {"survival": {a: round(sum(bm(a, "alive")) / len(blocks), 4) for a in ARMS},
                 "meals_per_100dist": {a: round(sum(bm(a, "meals_per_100dist")) / len(blocks), 2)
                                       for a in ARMS},
                 "dist_per_meal": {a: round(sum(bm(a, "dist_per_meal")) / len(blocks), 2)
                                   for a in ARMS},
                 "gain_per_100dist": {a: round(sum(bm(a, "gain_per_100dist")) / len(blocks), 2)
                                      for a in ARMS},
                 "idle_frac": {a: round(sum(bm(a, "idle_frac")) / len(blocks), 3) for a in ARMS},
                 "deltas": {}}
        for a in ("cells", "nearest:0.1", "rate_rt"):
            entry["deltas"][a] = {
                "survival": stat([x - y for x, y in zip(bm(a, "alive"), bm("value", "alive"))]),
                **{k: stat([x - y for x, y in zip(bm(a, k), bm("value", k))])
                   for k in ("meals_per_100dist", "dist_per_meal",
                             "gain_per_100dist", "idle_frac")}}
        c = entry["deltas"]["cells"]
        gain_ok = c["survival"]["ci95"][0] > 0
        eff_ok = c["meals_per_100dist"]["ci95"][0] > 0
        entry["decision"] = ("efficiency" if (gain_ok and eff_ok) else
                             "unjudgeable_no_gain" if not gain_ok else "refuted")
        out["families"][fam] = entry
    out["seconds"] = round(time.time() - t0, 1)
    out["seed_rows"] = [{"family": r["family"], "block": r["block"], "seed": r["seed"],
                         **{"alive_" + a: r["arms"][a]["alive"] for a in ARMS},
                         **{"dist_" + a: r["arms"][a]["dist"] for a in ARMS},
                         **{"meals_" + a: r["arms"][a]["meals"] for a in ARMS}} for r in rows]
    json.dump(out, open(out_path, "w", encoding="utf-8"), ensure_ascii=False, indent=1)

    for fam, e in out["families"].items():
        print(fam, "survival", e["survival"])
        print("   meals/100dist", e["meals_per_100dist"], "| dist/meal", e["dist_per_meal"])
        print("   gain/100dist", e["gain_per_100dist"], "| idle", e["idle_frac"])
        c = e["deltas"]["cells"]
        print("   cells-value: meals/100dist %+.2f [%+.2f,%+.2f] mde %.2f | dist/meal %+.2f | surv %+.3f -> %s"
              % (c["meals_per_100dist"]["mean"], c["meals_per_100dist"]["ci95"][0],
                 c["meals_per_100dist"]["ci95"][1], c["meals_per_100dist"]["mde"],
                 c["dist_per_meal"]["mean"], c["survival"]["mean"], e["decision"]))
    print("seconds", out["seconds"], "| written", out_path)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
