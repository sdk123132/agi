"""docs/587: energy-path probe - death time, final energy, depletion slope."""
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

BANDS = {"sparse_mid6": 1188000, "sparse_short6": 1189200}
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
    energies, dist, steps = [], 0.0, 0
    prev = obs.position
    while steps < HORIZON and obs.alive:
        a = agent.act(obs)
        r = env.step(a)
        agent.learn_step(a, r.info, r.observation)
        obs = r.observation
        energies.append(float(obs.energy))
        if a.kind.value == "move":
            dist += math.hypot(a.dx, a.dy)
        steps += 1
    e = np.array(energies) if energies else np.array([0.0])
    k = min(20, max(1, len(e) - 1))
    slope = float((e[-1] - e[-1 - k]) / k) if len(e) > 1 else 0.0
    return {"steps_alive": steps, "e_final": float(e[-1]), "slope20": slope,
            "meals": int(agent.census.get("forage", 0)), "dist": float(dist),
            "e_mean": float(e.mean())}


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
    out_path = os.path.join(ROOT, "results", "pick_energy_path_20261117.json")
    if os.path.exists(out_path):
        print("REFUSING to overwrite", out_path)
        return 2
    tasks = [(f, b, s) for f in BANDS for b in range(BLOCKS) for s in range(SEEDS)]
    t0 = time.time()
    with Pool(int(os.environ.get("AXIS_WORKERS", "6"))) as pool:
        rows = pool.map(cell, tasks, chunksize=2)
    out = {"registry": "docs/587", "bands": BANDS, "blocks": BLOCKS,
           "seconds": round(time.time() - t0, 1), "families": {}}
    for fam in BANDS:
        sub = [r for r in rows if r["family"] == fam]
        blocks = sorted({r["block"] for r in sub})
        per = {b: {k: {m: float(np.mean([x[k][m] for x in sub if x["block"] == b]))
                       for m in ("steps_alive", "e_final", "slope20", "meals", "dist", "e_mean")}
                    for k in ARMS} for b in blocks}
        def d(m, a="cells", b2="value"):
            return [per[blk][a][m] - per[blk][b2][m] for blk in blocks]
        out["families"][fam] = {
            "means": {k: {m: round(float(np.mean([per[blk][k][m] for blk in blocks])), 3)
                          for m in ("steps_alive", "e_final", "slope20", "meals", "dist", "e_mean")}
                      for k in ARMS},
            "d_steps": stat(d("steps_alive"), "steps(cells)-steps(value)"),
            "d_efinal": stat(d("e_final"), "efinal(cells)-efinal(value)"),
            "d_slope": stat(d("slope20"), "slope(cells)-slope(value)"),
            "d_meals": stat(d("meals"), "meals(cells)-meals(value)"),
            "d_dist": stat(d("dist"), "dist(cells)-dist(value)")}
    json.dump(out, open(out_path, "w", encoding="utf-8"), ensure_ascii=False, indent=1, default=float)
    for fam, v in out["families"].items():
        print("%-13s steps v/c %.0f/%.0f | efinal %.1f/%.1f | slope %.3f/%.3f | meals %.1f/%.1f | dsteps %+.1f %s | definal %+.2f %s | dslope %+.3f %s"
              % (fam, v["means"]["value"]["steps_alive"], v["means"]["cells"]["steps_alive"],
                 v["means"]["value"]["e_final"], v["means"]["cells"]["e_final"],
                 v["means"]["value"]["slope20"], v["means"]["cells"]["slope20"],
                 v["means"]["value"]["meals"], v["means"]["cells"]["meals"],
                 v["d_steps"]["mean"], v["d_steps"]["ci95"],
                 v["d_efinal"]["mean"], v["d_efinal"]["ci95"],
                 v["d_slope"]["mean"], v["d_slope"]["ci95"]))
    print("seconds", out["seconds"])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
