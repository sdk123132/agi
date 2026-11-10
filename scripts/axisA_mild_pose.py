"""docs/724: is the four-times-spacing loss specific to the aggressive pose?

A milder pose (narrow band, no horizon stretch) is run against cells in the two 4x families
and, as a reference, in sparse_8 where the aggressive pose is the only known winner.  If the
mild pose also fails in both 4x families the loss belongs to the tier, not to the pose.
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

BLOCKS, SEEDS = 48, 8
WORLDS = [("sparse_mid4", 1785000, 12, "4x"), ("sparse_short4", 1795000, 6, "4x"),
          ("sparse_8", 1805000, 8, "1x")]
ARMS = {"cells": dict(frontier_pick="cells"),
        "mild": dict(frontier_pick="nearest", pick_margin=0.10, frontier_horizon_mult=1.0)}
T23 = 2.011


def play(family, seed, kw_extra):
    cfg = transfer_world(family, seed)
    kw = dict(theta=dict(THETA), sense_prior=4.0, mark_mode="lo",
              plan=True, plan_min_lo=True)
    kw.update(kw_extra)
    agent = CuriosityAgent(cfg, **kw)
    agent.reset()
    env = ViabilityEnv(cfg)
    obs = env.reset()
    steps = 0
    while steps < HORIZON and obs.alive:
        a = agent.act(obs)
        r = env.step(a)
        agent.learn_step(a, r.info, r.observation)
        obs = r.observation
        steps += 1
    return int(steps >= HORIZON and obs.alive)


def cell(args):
    family, band, b, s = args
    return {"family": family, "block": b, "seed": s,
            "arms": {k: play(family, band + 100 * b + s, v) for k, v in ARMS.items()}}


def stat(d):
    n = len(d)
    m = sum(d) / n
    sd = (sum((x - m) ** 2 for x in d) / (n - 1)) ** 0.5
    se = sd / n ** 0.5
    nz = [x for x in d if x != 0]
    p = 1.0
    if nz:
        k = sum(1 for x in nz if x > 0)
        nn = len(nz)
        tail = sum(math.comb(nn, i) for i in range(0, min(k, nn - k) + 1)) / 2 ** nn
        p = min(1.0, 2 * tail)
    return {"n": n, "mean": round(m, 4), "sd": round(sd, 4),
            "ci95": [round(m - T23 * se, 4), round(m + T23 * se, 4)],
            "mde": round(T23 * se, 4),
            "positive": sum(1 for x in d if x > 0),
            "negative": sum(1 for x in d if x < 0),
            "sign_p": round(p, 4)}


def main() -> int:
    out_path = os.path.join(ROOT, "results", "axisA_mild_pose_20261119.json")
    if os.path.exists(out_path):
        print("REFUSING to overwrite", out_path)
        return 2
    t0 = time.time()
    jobs = [(f, band, b, s) for (f, band, _, _) in WORLDS
            for b in range(BLOCKS) for s in range(SEEDS)]
    with Pool(int(os.environ.get("AXIS_WORKERS", "6"))) as pool:
        rows = pool.map(cell, jobs, chunksize=2)

    out = {"registry": "docs/724", "blocks": BLOCKS, "seeds": SEEDS,
           "lives": len(rows) * len(ARMS), "families": {}, "seconds": None}
    tier_pass = []
    for fam, band, resources, spacing in WORLDS:
        rs = [r for r in rows if r["family"] == fam]
        blocks = sorted({r["block"] for r in rs})

        def bm(arm):
            per = {}
            for r in rs:
                per.setdefault(r["block"], []).append(float(r["arms"][arm]))
            return [sum(per[b]) / len(per[b]) for b in blocks]

        base, mild = bm("cells"), bm("mild")
        d = stat([x - y for x, y in zip(mild, base)])
        ok = bool(d["ci95"][0] > 0 and d["mean"] >= d["mde"])
        if spacing == "4x" and ok:
            tier_pass.append(fam)
        out["families"][fam] = {"band": band, "resources": resources, "spacing": spacing,
                                "survival": {"cells": round(sum(base) / len(base), 4),
                                             "mild": round(sum(mild) / len(mild), 4)},
                                "delta": d, "pass": ok}

    out["tier_pass"] = tier_pass
    out["verdict"] = ("harm_is_pose_specific" if tier_pass else "harm_is_tier_general")
    out["seconds"] = round(time.time() - t0, 1)
    out["seed_rows"] = [{"family": r["family"], "block": r["block"], "seed": r["seed"],
                         "cells": r["arms"]["cells"], "mild": r["arms"]["mild"]}
                        for r in rows]
    json.dump(out, open(out_path, "w", encoding="utf-8"), ensure_ascii=False, indent=1)

    for fam, e in out["families"].items():
        d = e["delta"]
        print("%-14s res %2d %s | cells %.4f mild %.4f | d %+.4f [%+.4f,%+.4f] mde %.4f "
              "sign_p %.4f -> %s"
              % (fam, e["resources"], e["spacing"], e["survival"]["cells"],
                 e["survival"]["mild"], d["mean"], d["ci95"][0], d["ci95"][1], d["mde"],
                 d["sign_p"], "PASS" if e["pass"] else "no"))
    print("verdict", out["verdict"], "| tier_pass:", tier_pass or "none",
          "|", out["seconds"], "s")
    print("json", out_path)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
