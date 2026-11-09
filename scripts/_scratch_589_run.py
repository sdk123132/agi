"""docs/589: decompose the meal count into rates - acquisition vs survival length."""
from __future__ import annotations

import json
import math
import os
import sys
import time
from multiprocessing import Pool

import numpy as np

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, "scripts"))
sys.path.insert(0, os.path.join(ROOT, "src"))

from scripts.curiosity_exploration import CuriosityAgent
from scripts.l2real_neural_transfer import HORIZON, THETA
from viability_agi.environment import ViabilityEnv
from viability_agi.perturbations import transfer_world

BANDS = {"sparse_mid6": 1190400, "sparse_short6": 1191600}
BLOCKS, SEEDS = 12, 8
ARMS = ("value", "cells")


def run(family, seed, pick):
    cfg = transfer_world(family, seed)
    kw = dict(theta=dict(THETA), sense_prior=4.0, mark_mode="lo",
              plan=True, plan_min_lo=True)
    if pick != "value":
        kw.update(frontier_pick=pick)
    agent = CuriosityAgent(cfg, **kw)
    agent.reset()
    env = ViabilityEnv(cfg)
    obs = env.reset()
    steps = 0
    dist = 0.0
    gain = 0.0
    while steps < HORIZON and obs.alive:
        a = agent.act(obs)
        e0 = obs.energy
        r = env.step(a)
        agent.learn_step(a, r.info, r.observation)
        obs = r.observation
        if a.kind.value == "move":
            dist += math.hypot(a.dx, a.dy)
        gain += max(0.0, obs.energy - e0 + (1.0 if a.kind.value == "forage" else 0.0))
        steps += 1
    meals = int(agent.census.get("forage", 0))
    return {"steps": steps, "meals": meals, "dist": dist, "gain": gain,
            "meals_per100": meals / max(1, steps) * 100.0,
            "gain_per_meal": gain / meals if meals else 0.0,
            "dist_per100": dist / max(1, steps) * 100.0}


def cell(args):
    fam, b, s = args
    return {"family": fam, "block": b, "seed": s,
            **{k: run(fam, BANDS[fam] + 100 * b + s, k) for k in ARMS}}


def stat(d, label):
    n = len(d)
    mean = float(sum(d) / n)
    sd = float((sum((x - mean) ** 2 for x in d) / (n - 1)) ** 0.5)
    se = sd / (n ** 0.5)
    return {"label": label, "n": n, "mean": round(mean, 4), "sd": round(sd, 4),
            "t": round(mean / se, 2) if se else None,
            "ci95": [round(mean - 2.201 * se, 4), round(mean + 2.201 * se, 4)] if se else [round(mean, 4)] * 2,
            "positive": int(sum(x > 0 for x in d)), "negative": int(sum(x < 0 for x in d))}


def main() -> int:
    out_path = os.path.join(ROOT, "results", "pick_rates_20261117.json")
    if os.path.exists(out_path):
        print("REFUSING to overwrite", out_path)
        return 2
    tasks = [(f, b, s) for f in BANDS for b in range(BLOCKS) for s in range(SEEDS)]
    t0 = time.time()
    with Pool(int(os.environ.get("AXIS_WORKERS", "6"))) as pool:
        rows = pool.map(cell, tasks, chunksize=2)
    out = {"registry": "docs/589", "bands": BANDS, "blocks": BLOCKS,
           "seconds": round(time.time() - t0, 1), "families": {}}
    for fam in BANDS:
        sub = [r for r in rows if r["family"] == fam]
        blocks = sorted({r["block"] for r in sub})
        per = {b: {k: {m: float(np.mean([x[k][m] for x in sub if x["block"] == b]))
                       for m in ("steps", "meals", "meals_per100", "gain_per_meal", "dist_per100")}
                    for k in ARMS} for b in blocks}
        def d(m, a="cells", b2="value"):
            return [per[blk][a][m] - per[blk][b2][m] for blk in blocks]
        out["families"][fam] = {
            "means": {k: {m: round(float(np.mean([per[blk][k][m] for blk in blocks])), 3)
                          for m in ("steps", "meals", "meals_per100", "gain_per_meal", "dist_per100")}
                      for k in ARMS},
            "d_meals_per100": stat(d("meals_per100"), "meals/100(cells)-value"),
            "d_gain_per_meal": stat(d("gain_per_meal"), "gain/meal(cells)-value"),
            "d_dist_per100": stat(d("dist_per100"), "dist/100(cells)-value"),
            "seed_rows": [{"block": r["block"], "seed": r["seed"],
                           **{k + "_" + m: round(float(r[k][m]), 4)
                              for k in ARMS for m in ("meals_per100", "gain_per_meal", "dist_per100")}}
                          for r in sub]}
    json.dump(out, open(out_path, "w", encoding="utf-8"), ensure_ascii=False, indent=1, default=float)
    for fam, v in out["families"].items():
        print("%-13s meals/100 %.2f→%.2f | gain/meal %.2f→%.2f | dist/100 %.2f→%.2f | d_meals %+.3f %s | d_gain %+.2f | d_dist %+.2f"
              % (fam, v["means"]["value"]["meals_per100"], v["means"]["cells"]["meals_per100"],
                 v["means"]["value"]["gain_per_meal"], v["means"]["cells"]["gain_per_meal"],
                 v["means"]["value"]["dist_per100"], v["means"]["cells"]["dist_per100"],
                 v["d_meals_per100"]["mean"], v["d_meals_per100"]["ci95"],
                 v["d_gain_per_meal"]["mean"], v["d_dist_per100"]["mean"]))
    print("seconds", out["seconds"])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
