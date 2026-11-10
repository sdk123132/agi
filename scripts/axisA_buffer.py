"""docs/638: the same meals, spread differently - does cells keep a thicker buffer?

Three families, four arms, one band.  Every life records its minimum energy, how many
steps it spent under 10, the longest such run, and the slope over its last thirty steps.
Primary cells are minimum energy and steps under 10, both against value, per block.

output: results/axisA_buffer_20261118.json  (refuses to overwrite)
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

BAND, BLOCKS, SEEDS = 1364700, 24, 8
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
    energies = []
    steps = 0
    while steps < HORIZON and obs.alive:
        a = agent.act(obs)
        r = env.step(a)
        agent.learn_step(a, r.info, r.observation)
        obs = r.observation
        steps += 1
        energies.append(obs.energy)
    alive = int(steps >= HORIZON)
    below = [1 if e < 10 else 0 for e in energies]
    longest = cur = 0
    for f in below:
        cur = cur + 1 if f else 0
        longest = max(longest, cur)
    tail = energies[-30:] if len(energies) >= 30 else energies
    slope = ((tail[-1] - tail[0]) / max(1, len(tail) - 1)) if len(tail) > 1 else 0.0
    return {"alive": alive, "steps": steps,
            "min_E": round(min(energies) if energies else 0.0, 2),
            "steps_below10": int(sum(below)),
            "longest_below10": int(longest),
            "E_at_50": round(energies[49], 2) if len(energies) >= 50 else None,
            "tail_slope": round(slope, 3),
            "E_end": round(obs.energy, 2)}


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
    out_path = os.path.join(ROOT, "results", "axisA_buffer_20261118.json")
    if os.path.exists(out_path):
        print("REFUSING to overwrite", out_path)
        return 2
    t0 = time.time()
    with Pool(int(os.environ.get("AXIS_WORKERS", "6"))) as pool:
        rows = pool.map(cell, [(f, b, s) for f in FAMILIES
                              for b in range(BLOCKS) for s in range(SEEDS)],
                        chunksize=4)
    out = {"registry": "docs/638", "band": BAND, "blocks": BLOCKS, "seeds": SEEDS,
           "arms": list(ARMS), "lives": len(rows) * len(ARMS), "families": {},
           "seconds": None}
    for fam in FAMILIES:
        frows = [r for r in rows if r["family"] == fam]
        blocks = sorted({r["block"] for r in frows})

        def bm(arm, key):
            per = {}
            for r in frows:
                v = r["arms"][arm][key]
                if v is None:
                    continue
                per.setdefault(r["block"], []).append(float(v))
            return [sum(per[b]) / len(per[b]) for b in blocks if b in per]

        entry = {"survival": {a: round(sum(bm(a, "alive")) / len(blocks), 4) for a in ARMS},
                 "min_E": {a: round(sum(bm(a, "min_E")) / len(blocks), 2) for a in ARMS},
                 "steps_below10": {a: round(sum(bm(a, "steps_below10")) / len(blocks), 1)
                                   for a in ARMS},
                 "longest_below10": {a: round(sum(bm(a, "longest_below10")) / len(blocks), 1)
                                     for a in ARMS},
                 "tail_slope": {a: round(sum(bm(a, "tail_slope")) / len(blocks), 3)
                                for a in ARMS},
                 "deltas": {}}
        for a in ("cells", "nearest:0.1", "rate_rt"):
            entry["deltas"][a] = {
                "survival": stat([x - y for x, y in zip(bm(a, "alive"), bm("value", "alive"))]),
                "min_E": stat([x - y for x, y in zip(bm(a, "min_E"), bm("value", "min_E"))]),
                "steps_below10": stat([y - x for x, y in zip(bm(a, "steps_below10"),
                                                            bm("value", "steps_below10"))]),
                "longest_below10": stat([y - x for x, y in zip(bm(a, "longest_below10"),
                                                              bm("value", "longest_below10"))])}
        c = entry["deltas"]["cells"]
        gain = c["survival"]["ci95"][0] > 0
        buf = c["min_E"]["ci95"][0] > 0 and c["steps_below10"]["ci95"][0] > 0
        entry["decision"] = ("buffer" if (gain and buf) else
                             "refuted" if c["min_E"]["ci95"][0] <= 0 else
                             "unjudgeable_partial" if gain else "unjudgeable_no_gain")
        out["families"][fam] = entry
    out["seconds"] = round(time.time() - t0, 1)
    out["seed_rows"] = [{"family": r["family"], "block": r["block"], "seed": r["seed"],
                         **{"alive_" + a: r["arms"][a]["alive"] for a in ARMS},
                         **{"minE_" + a: r["arms"][a]["min_E"] for a in ARMS},
                         **{"below_" + a: r["arms"][a]["steps_below10"] for a in ARMS}}
                        for r in rows]
    json.dump(out, open(out_path, "w", encoding="utf-8"), ensure_ascii=False, indent=1)

    for fam, e in out["families"].items():
        print(fam, "survival", e["survival"], "| min_E", e["min_E"])
        print("   steps<10", e["steps_below10"], "| longest", e["longest_below10"])
        c = e["deltas"]["cells"]
        print("   cells-value: minE %+.2f [%+.2f,%+.2f] mde %.2f | low %+.2f [%+.2f,%+.2f] | surv %+.3f -> %s"
              % (c["min_E"]["mean"], c["min_E"]["ci95"][0], c["min_E"]["ci95"][1],
                 c["min_E"]["mde"], c["steps_below10"]["mean"],
                 c["steps_below10"]["ci95"][0], c["steps_below10"]["ci95"][1],
                 c["survival"]["mean"], e["decision"]))
    print("seconds", out["seconds"], "| written", out_path)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
