"""docs/648: is there any shared spatial structure across worlds at all?

Before building any "remember where the food was" transplant, check that food layouts are
not independent across worlds.  Six worlds per family, three lives per world, meals
binned into a 16x16 grid; then same-family map correlations are compared with a
cross-family control and with a cell-shuffling null.

output: results/selfloop_spatial_prior_20261118.json  (refuses to overwrite)
"""
from __future__ import annotations

import json
import os
import random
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

BASES = {"sparse_short6": 1444000, "sparse_mid6": 1449000, "sparse_8": 1454000,
         "sparse_short": 1459000, "sparse_mid": 1464000, "sense_long": 1469000}
FAMILIES = list(BASES)
WORLDS, LIVES, GRID = 6, 3, 16
PERM = 200


def run(family, seed):
    cfg = transfer_world(family, seed)
    agent = CuriosityAgent(cfg, theta=dict(THETA), sense_prior=4.0, mark_mode="lo",
                           plan=True, plan_min_lo=True)
    agent.reset()
    env = ViabilityEnv(cfg)
    obs = env.reset()
    meals = []
    steps = 0
    while steps < HORIZON and obs.alive:
        a = agent.act(obs)
        r = env.step(a)
        agent.learn_step(a, r.info, r.observation)
        if float(r.info.get("energy_gained", 0.0) or 0.0) > 0:
            meals.append((obs.position[0], obs.position[1]))
        obs = r.observation
        steps += 1
    return {"alive": int(steps >= HORIZON), "meals": meals,
            "width": cfg.width, "height": cfg.height}


def cell(args):
    family, k, life = args
    seed = BASES[family] + 200 * k + life
    return {"family": family, "world": k, "life": life, **run(family, seed)}


def grid_of(points, w, h):
    g = [0.0] * (GRID * GRID)
    for x, y in points:
        i = min(GRID - 1, int(GRID * x / max(1e-9, w)))
        j = min(GRID - 1, int(GRID * y / max(1e-9, h)))
        g[j * GRID + i] += 1.0
    return g


def pearson(a, b):
    n = len(a)
    ma, mb = sum(a) / n, sum(b) / n
    va = sum((x - ma) ** 2 for x in a)
    vb = sum((x - mb) ** 2 for x in b)
    if va <= 0 or vb <= 0:
        return 0.0
    cov = sum((x - ma) * (y - mb) for x, y in zip(a, b))
    return cov / (va ** 0.5 * vb ** 0.5)


def main() -> int:
    out_path = os.path.join(ROOT, "results", "selfloop_spatial_prior_20261118.json")
    if os.path.exists(out_path):
        print("REFUSING to overwrite", out_path)
        return 2
    t0 = time.time()
    tasks = [(f, k, l) for f in FAMILIES for k in range(WORLDS) for l in range(LIVES)]
    with Pool(int(os.environ.get("AXIS_WORKERS", "6"))) as pool:
        rows = pool.map(cell, tasks, chunksize=2)

    maps, sizes = {}, {}
    for fam in FAMILIES:
        maps[fam] = []
        for k in range(WORLDS):
            pts = [p for r in rows if r["family"] == fam and r["world"] == k for p in r["meals"]]
            fr = next(r for r in rows if r["family"] == fam and r["world"] == k)
            sizes[fam] = (fr["width"], fr["height"])
            maps[fam].append(grid_of(pts, fr["width"], fr["height"]))

    rng = random.Random(648)
    out = {"registry": "docs/648", "bases": BASES, "worlds": WORLDS, "lives": LIVES,
           "grid": GRID, "permutations": PERM, "families": {}, "seconds": None}
    passed = 0
    for fam in FAMILIES:
        ms = maps[fam]
        pairs = [pearson(ms[i], ms[j]) for i in range(WORLDS) for j in range(i + 1, WORLDS)]
        r_same = sum(pairs) / len(pairs)
        other = FAMILIES[(FAMILIES.index(fam) + 1) % len(FAMILIES)]
        cross = [pearson(ms[i], maps[other][j]) for i in range(WORLDS) for j in range(WORLDS)]
        r_cross = sum(cross) / len(cross)
        null = []
        for _ in range(PERM):
            shuf = []
            for m in ms:
                m2 = m[:]
                rng.shuffle(m2)
                shuf.append(m2)
            p = [pearson(shuf[i], shuf[j]) for i in range(WORLDS) for j in range(i + 1, WORLDS)]
            null.append(sum(p) / len(p))
        null.sort()
        r95 = null[int(0.95 * PERM)]
        ok = bool(r_same >= 0.3 and r_same > r_cross and r_same > r95)
        passed += int(ok)
        out["families"][fam] = {"r_same": round(r_same, 4), "r_cross": round(r_cross, 4),
                                "r_null95": round(r95, 4), "shared": ok,
                                "nonzero_cells": int(sum(1 for c in ms[0] if c > 0)),
                                "meal_points": int(sum(sum(m) for m in ms))}
    out["passed"] = passed
    out["decision"] = "shared_structure" if passed >= 4 else "no_shared_structure"
    out["rule"] = "r_same >= 0.3 and r_same > r_cross and r_same > permutation 95th pct, >=4/6"
    out["seconds"] = round(time.time() - t0, 1)
    out["maps"] = {f: [[int(x) for x in m] for m in maps[f]] for f in FAMILIES}
    out["seed_rows"] = [{"family": r["family"], "world": r["world"], "life": r["life"],
                         "alive": r["alive"], "n_meals": len(r["meals"])} for r in rows]
    json.dump(out, open(out_path, "w", encoding="utf-8"), ensure_ascii=False, indent=1)

    for fam, e in out["families"].items():
        print("%-13s r_same %+.3f | r_cross %+.3f | null95 %+.3f | meals %d -> %s"
              % (fam, e["r_same"], e["r_cross"], e["r_null95"], e["meal_points"],
                 "shared" if e["shared"] else "no"))
    print("passed %d/6 -> %s | %s s" % (passed, out["decision"], out["seconds"]))
    print("written", out_path)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
