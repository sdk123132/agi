"""docs/631: how do lives actually end - starvation or hazard?

Three families, four arms, one band.  Every life records its death cause, the number of
hazard contacts (integrity lost / damage per hit) and meals, so the 628 result ("eating
less, living longer") can be attributed to a channel instead of a story.

output: results/axisA_death_cause_20261118.json  (refuses to overwrite)
"""
from __future__ import annotations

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

BAND, BLOCKS, SEEDS = 1356800, 24, 8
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
    steps = meals = contacts = 0
    while steps < HORIZON and obs.alive:
        before = obs.integrity
        a = agent.act(obs)
        r = env.step(a)
        agent.learn_step(a, r.info, r.observation)
        obs = r.observation
        steps += 1
        drop = before - obs.integrity
        if drop > 0:
            contacts += int(round(drop / max(1e-9, cfg.hazard_damage)))
        if float(r.info.get("energy_gained", 0.0) or 0.0) > 0:
            meals += 1
    alive = int(steps >= HORIZON)
    if alive:
        cause = "survived"
    elif obs.energy <= 0 and obs.integrity <= 0:
        cause = "both"
    elif obs.energy <= 0:
        cause = "energy"
    elif obs.integrity <= 0:
        cause = "integrity"
    else:
        cause = "unknown"
    return {"alive": alive, "steps": steps, "meals": meals, "contacts": contacts,
            "energy_end": round(obs.energy, 3), "integrity_end": round(obs.integrity, 3),
            "cause": cause}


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
    out_path = os.path.join(ROOT, "results", "axisA_death_cause_20261118.json")
    for tag in ("", "_b", "_c", "_d"):
        cand = out_path.replace(".json", tag + ".json")
        if not os.path.exists(cand):
            out_path = cand
            break
    else:
        print("REFUSING to overwrite", out_path)
        return 2
    t0 = time.time()
    with Pool(int(os.environ.get("AXIS_WORKERS", "6"))) as pool:
        rows = pool.map(cell, [(f, b, s) for f in FAMILIES
                              for b in range(BLOCKS) for s in range(SEEDS)],
                        chunksize=4)

    out = {"registry": "docs/631", "band": BAND, "blocks": BLOCKS, "seeds": SEEDS,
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

        def rate(arm):          # hazard contacts per 100 steps
            per = {}
            for r in frows:
                per.setdefault(r["block"], []).append(
                    100.0 * r["arms"][arm]["contacts"] / max(1, r["arms"][arm]["steps"]))
            return [sum(per[b]) / len(per[b]) for b in blocks]

        def meal_rate(arm):
            per = {}
            for r in frows:
                per.setdefault(r["block"], []).append(
                    100.0 * r["arms"][arm]["meals"] / max(1, r["arms"][arm]["steps"]))
            return [sum(per[b]) / len(per[b]) for b in blocks]

        causes = {a: {} for a in ARMS}
        for r in frows:
            for a in ARMS:
                c = r["arms"][a]["cause"]
                causes[a][c] = causes[a].get(c, 0) + 1
        entry = {"survival": {a: round(sum(bm(a, "alive")) / len(blocks), 4) for a in ARMS},
                 "contacts_per_100": {a: round(sum(rate(a)) / len(blocks), 3) for a in ARMS},
                 "meals_per_100": {a: round(sum(meal_rate(a)) / len(blocks), 3) for a in ARMS},
                 "causes": causes, "deltas": {}}
        for a in ("cells", "nearest:0.1", "rate_rt"):
            # direction is explicit: contacts = value - arm (positive = arm safer);
            # survival and meals = arm - value (positive = arm better / eats more)
            entry["deltas"][a] = {
                "contacts": stat([y - x for x, y in zip(rate(a), rate("value"))]),
                "survival": stat([x - y for x, y in zip(bm(a, "alive"), bm("value", "alive"))]),
                "meals": stat([x - y for x, y in zip(meal_rate(a), meal_rate("value"))])}
        c = entry["deltas"]["cells"]
        loc = c["contacts"]["ci95"][0] > 0 and c["survival"]["ci95"][0] > 0
        ene = (c["contacts"]["ci95"][0] <= 0 <= c["contacts"]["ci95"][1]
               and c["meals"]["ci95"][0] > 0)
        entry["channel"] = ("both" if (loc and ene) else
                            "positioning" if loc else "intake" if ene else "unjudgeable")
        out["families"][fam] = entry
    out["seconds"] = round(time.time() - t0, 1)
    out["seed_rows"] = [{"family": r["family"], "block": r["block"], "seed": r["seed"],
                         **{"alive_" + a: r["arms"][a]["alive"] for a in ARMS},
                         **{"contacts_" + a: r["arms"][a]["contacts"] for a in ARMS},
                         **{"meals_" + a: r["arms"][a]["meals"] for a in ARMS},
                         **{"cause_" + a: r["arms"][a]["cause"] for a in ARMS}}
                        for r in rows]
    json.dump(out, open(out_path, "w", encoding="utf-8"), ensure_ascii=False, indent=1)

    for fam, e in out["families"].items():
        print(fam, "survival", e["survival"])
        print("   contacts/100", e["contacts_per_100"], "| meals/100", e["meals_per_100"])
        print("   causes", {a: e["causes"][a] for a in ARMS})
        c = e["deltas"]["cells"]
        print("   cells-value: contacts %+.3f [%+.3f,%+.3f] mde %.3f (value-cells, + = cells safer) | surv %+.3f | meals %+.2f -> %s"
              % (c["contacts"]["mean"], c["contacts"]["ci95"][0], c["contacts"]["ci95"][1],
                 c["contacts"]["mde"], c["survival"]["mean"], c["meals"]["mean"], e["channel"]))
    print("seconds", out["seconds"], "| written", out_path)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
