"""docs/650: at low energy, can the agent even see food?

Three families, two arms, one band.  Every life counts the steps spent under 35 energy and,
among those, the steps where no resource was visible at all.  That fraction decides
whether "eat early" is expressible in this sensor model or only possible with a memory of
where food used to be.

output: results/axisA_visibility_20261118.json  (refuses to overwrite)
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

BAND, BLOCKS, SEEDS = 1486200, 24, 8
FAMILIES = ["sparse_mid6", "sparse_8", "sparse_mid"]
ARMS = {"value": ("value", 0.0), "cells": ("cells", 0.0)}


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
    lo35 = blind35 = lo20 = blind20 = steps = 0
    while steps < HORIZON and obs.alive:
        if obs.energy < 35:
            lo35 += 1
            if len(obs.visible_resources) == 0:
                blind35 += 1
        if obs.energy < 20:
            lo20 += 1
            if len(obs.visible_resources) == 0:
                blind20 += 1
        a = agent.act(obs)
        r = env.step(a)
        agent.learn_step(a, r.info, r.observation)
        obs = r.observation
        steps += 1
    return {"alive": int(steps >= HORIZON), "steps": steps, "lo35": lo35,
            "blind35": blind35, "lo20": lo20, "blind20": blind20}


def cell(args):
    fam, band, b, s = args
    return {"family": fam, "block": b, "seed": s,
            "arms": {k: run(fam, band + 100 * b + s, p, m) for k, (p, m) in ARMS.items()}}


def main() -> int:
    global BAND, BLOCKS
    import argparse
    ap = argparse.ArgumentParser()
    ap.add_argument("--band", type=int, default=BAND)
    ap.add_argument("--blocks", type=int, default=BLOCKS)
    ap.add_argument("--out", default="axisA_visibility_20261118.json")
    args = ap.parse_args()
    BAND, BLOCKS = int(args.band), int(args.blocks)
    out_path = os.path.join(ROOT, "results", args.out)
    if os.path.exists(out_path):
        print("REFUSING to overwrite", out_path)
        return 2
    t0 = time.time()
    with Pool(int(os.environ.get("AXIS_WORKERS", "6"))) as pool:
        rows = pool.map(cell, [(f, BAND, b, s) for f in FAMILIES
                              for b in range(BLOCKS) for s in range(SEEDS)],
                        chunksize=4)
    out = {"registry": "docs/650", "band": BAND, "blocks": BLOCKS, "seeds": SEEDS,
           "arms": list(ARMS), "lives": len(rows) * len(ARMS), "families": {}, "seconds": None}
    meds = []
    for fam in FAMILIES:
        frows = [r for r in rows if r["family"] == fam]
        entry = {}
        for arm in ARMS:
            lo = sum(r["arms"][arm]["lo35"] for r in frows)
            bl = sum(r["arms"][arm]["blind35"] for r in frows)
            lo2 = sum(r["arms"][arm]["lo20"] for r in frows)
            bl2 = sum(r["arms"][arm]["blind20"] for r in frows)
            entry[arm] = {"p0_35": round(bl / lo, 4) if lo else None,
                          "p0_20": round(bl2 / lo2, 4) if lo2 else None,
                          "steps_low35": lo, "steps_low20": lo2,
                          "survival": round(sum(r["arms"][arm]["alive"] for r in frows)
                                            / len(frows), 4)}
            if entry[arm]["p0_35"] is not None:
                meds.append(entry[arm]["p0_35"])
        out["families"][fam] = entry
    meds.sort()
    med = meds[len(meds) // 2] if meds else None
    out["median_p0_35"] = med
    out["decision"] = ("inexpressible" if (med is not None and med >= 0.8) else
                       "expressible" if (med is not None and med <= 0.5) else "unjudgeable")
    out["rule"] = ("median of per-family per-arm P(no visible resource | E<35): >=0.8 "
                  "inexpressible, <=0.5 expressible, else unjudgeable")
    out["seconds"] = round(time.time() - t0, 1)
    out["seed_rows"] = [{"family": r["family"], "block": r["block"], "seed": r["seed"],
                         **{"lo35_" + a: r["arms"][a]["lo35"] for a in ARMS},
                         **{"blind35_" + a: r["arms"][a]["blind35"] for a in ARMS}}
                        for r in rows]
    json.dump(out, open(out_path, "w", encoding="utf-8"), ensure_ascii=False, indent=1)

    for fam, e in out["families"].items():
        print("%-13s value p0=%.3f (low %d) | cells p0=%.3f (low %d)"
              % (fam, e["value"]["p0_35"] or 0, e["value"]["steps_low35"],
                 e["cells"]["p0_35"] or 0, e["cells"]["steps_low35"]))
    print("median p0 %.3f -> %s | %s s" % (med or 0, out["decision"], out["seconds"]))
    print("written", out_path)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
