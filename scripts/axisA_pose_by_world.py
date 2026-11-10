"""docs/716: does one pose really flip sign between worlds?

The same pose (farthest inside a 0.30 band at horizon 1.5) against cells, same 48-block
design, in two families: sparse_8, where docs/703 found the far end of a band to be the worst
choice, and sparse_mid6, where docs/707 ranked this exact pose first on a 24-block search.

output: results/axisA_pose_by_world_20261119.json  (refuses to overwrite)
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

BLOCKS, SEEDS = 48, 8
WORLDS = [("sparse_8", 1705000), ("sparse_mid6", 1715000)]
ARMS = {
    "cells": dict(frontier_pick="cells"),
    "far": dict(frontier_pick="farthest", pick_margin=0.30, frontier_horizon_mult=1.5),
}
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
    import math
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
    out_path = os.path.join(ROOT, "results", "axisA_pose_by_world_20261119.json")
    if os.path.exists(out_path):
        print("REFUSING to overwrite", out_path)
        return 2
    t0 = time.time()
    jobs = [(f, band, b, s) for (f, band) in WORLDS
            for b in range(BLOCKS) for s in range(SEEDS)]
    with Pool(int(os.environ.get("AXIS_WORKERS", "6"))) as pool:
        rows = pool.map(cell, jobs, chunksize=2)

    out = {"registry": "docs/716", "blocks": BLOCKS, "seeds": SEEDS,
           "lives": len(rows) * len(ARMS), "worlds": {}, "seconds": None}
    for fam, band in WORLDS:
        rs = [r for r in rows if r["family"] == fam]
        blocks = sorted({r["block"] for r in rs})

        def bm(arm):
            per = {}
            for r in rs:
                per.setdefault(r["block"], []).append(float(r["arms"][arm]))
            return [sum(per[b]) / len(per[b]) for b in blocks]

        base, far = bm("cells"), bm("far")
        d = stat([x - y for x, y in zip(far, base)])
        lower_up = bool(d["ci95"][0] > 0)
        upper_down = bool(d["ci95"][1] < 0)
        out["worlds"][fam] = {"band": band,
                              "survival": {"cells": round(sum(base) / len(base), 4),
                                           "far": round(sum(far) / len(far), 4)},
                              "delta": d,
                              "direction": ("far_better" if lower_up else
                                            "far_worse" if upper_down else "indistinguishable")}

    a = out["worlds"]["sparse_8"]["direction"]
    b = out["worlds"]["sparse_mid6"]["direction"]
    if a == "far_worse" and b == "far_better":
        verdict = "flip_confirmed"
    elif a == "far_worse" or b == "far_better":
        verdict = "flip_half"
    else:
        verdict = "flip_refuted"
    out["verdict"] = verdict
    out["seconds"] = round(time.time() - t0, 1)
    out["seed_rows"] = [
        {"family": r["family"], "block": r["block"], "seed": r["seed"],
         "cells": r["arms"]["cells"], "far": r["arms"]["far"]} for r in rows]
    json.dump(out, open(out_path, "w", encoding="utf-8"), ensure_ascii=False, indent=1)

    for fam, e in out["worlds"].items():
        d = e["delta"]
        print("%-13s band %d | cells %.4f far %.4f | d %+.4f [%+.4f,%+.4f] mde %.4f "
              "sign_p %.4f -> %s"
              % (fam, e["band"], e["survival"]["cells"], e["survival"]["far"],
                 d["mean"], d["ci95"][0], d["ci95"][1], d["mde"], d["sign_p"],
                 e["direction"]))
    print("verdict", verdict, "|", out["seconds"], "s")
    print("json", out_path)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
