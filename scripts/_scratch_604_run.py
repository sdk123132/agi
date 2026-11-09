"""docs/604: nearest mechanism in sparse_mid + liveness in sense_long."""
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

BANDS = {"sparse_mid": 1212000, "sense_long": 1213200}
BLOCKS, SEEDS = 12, 8
ARMS = {"value": ("value", 0.0), "nearest": ("nearest", 0.10)}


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
    seq, steps, dist, gain = [], 0, 0.0, 0.0
    while steps < HORIZON and obs.alive:
        a = agent.act(obs)
        seq.append((a.kind.value, round(a.dx, 4), round(a.dy, 4)))
        e0 = obs.energy
        r = env.step(a)
        agent.learn_step(a, r.info, r.observation)
        obs = r.observation
        if a.kind.value == "move":
            dist += math.hypot(a.dx, a.dy)
        gain += max(0.0, obs.energy - e0 + (1.0 if a.kind.value == "forage" else 0.0))
        steps += 1
    meals = int(agent.census.get("forage", 0))
    return {"alive": int(steps >= HORIZON), "seq": seq,
            "meals_per100": meals / max(1, steps) * 100.0,
            "gain_per_meal": gain / meals if meals else 0.0,
            "dist_per100": dist / max(1, steps) * 100.0}


def cell(args):
    fam, b, s = args
    out = {k: run(fam, BANDS[fam] + 100 * b + s, p, m) for k, (p, m) in ARMS.items()}
    return {"family": fam, "block": b, "seed": s, "arms": out}


def stat(d, label):
    n = len(d)
    mean = float(sum(d) / n)
    sd = float((sum((x - mean) ** 2 for x in d) / (n - 1)) ** 0.5)
    se = sd / (n ** 0.5)
    return {"label": label, "n": n, "mean": round(mean, 4), "sd": round(sd, 4),
            "ci95": [round(mean - 2.201 * se, 4), round(mean + 2.201 * se, 4)] if se else [round(mean, 4)] * 2,
            "positive": int(sum(x > 0 for x in d)), "negative": int(sum(x < 0 for x in d))}


def diffrate(a, b):
    n = min(len(a), len(b))
    return (sum(1 for i in range(n) if a[i] != b[i]) / n if n else 0.0)


def main() -> int:
    out_path = os.path.join(ROOT, "results", "nearest_mechanism_sense_20261117.json")
    if os.path.exists(out_path):
        print("REFUSING to overwrite", out_path)
        return 2
    tasks = [(f, b, s) for f in BANDS for b in range(BLOCKS) for s in range(SEEDS)]
    t0 = time.time()
    with Pool(int(os.environ.get("AXIS_WORKERS", "6"))) as pool:
        rows = pool.map(cell, tasks, chunksize=2)
    out = {"registry": "docs/604", "bands": BANDS, "blocks": BLOCKS,
           "seconds": round(time.time() - t0, 1), "families": {}}
    for fam in BANDS:
        sub = [r for r in rows if r["family"] == fam]
        blocks = sorted({r["block"] for r in sub})
        per = {b: {k: {m: float(np.mean([x["arms"][k][m] for x in sub if x["block"] == b]))
                       for m in ("alive", "meals_per100", "gain_per_meal", "dist_per100")}
                    for k in ARMS} for b in blocks}
        d_rate = [per[b]["nearest"]["meals_per100"] - per[b]["value"]["meals_per100"] for b in blocks]
        d_surv = [per[b]["nearest"]["alive"] - per[b]["value"]["alive"] for b in blocks]
        dev = sum(diffrate(r["arms"]["value"]["seq"], r["arms"]["nearest"]["seq"])
                  for r in sub) / len(sub)
        out["families"][fam] = {
            "survival": {k: round(float(np.mean([per[b][k]["alive"] for b in blocks])), 4) for k in ARMS},
            "rates": {k: {m: round(float(np.mean([per[b][k][m] for b in blocks])), 3)
                          for m in ("meals_per100", "gain_per_meal", "dist_per100")} for k in ARMS},
            "d_meals_per100": stat(d_rate, "meals/100(nearest)-value"),
            "d_survival": stat(d_surv, "surv(nearest)-value"),
            "device": {"diff": round(dev, 4)}}
    json.dump(out, open(out_path, "w", encoding="utf-8"), ensure_ascii=False, indent=1, default=float)
    for fam, v in out["families"].items():
        print("%-12s surv %.3f→%.3f | meals/100 %.1f→%.1f (%+.2f %s) | dev %.3f"
              % (fam, v["survival"]["value"], v["survival"]["nearest"],
                 v["rates"]["value"]["meals_per100"], v["rates"]["nearest"]["meals_per100"],
                 v["d_meals_per100"]["mean"], v["d_meals_per100"]["ci95"], v["device"]["diff"]))
    print("seconds", out["seconds"])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
