"""docs/327 remote runner: replicate docs/313 + 318 (two families, 8 segments) on ac922.

Runs on the server from the repo root of the uploaded bundle. Writes
results/ac922_replication_20261108.json with per-seed rows and segment stats.
plan_hook stays None (docs/326 default off).
"""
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
from scripts.l2real_neural_transfer import HORIZON, THETA, W, features, train_source
from scripts.neural_carrier import NeuralCarrier, _unpack
from scripts.seg_stats import segment_stats
from viability_agi.environment import ViabilityEnv
from viability_agi.perturbations import transfer_world

FAMILIES = ["sparse_short6", "sense_long"]
SEGMENTS = [(949100 + 50 * i, 50) for i in range(4)] + [(949600 + 50 * i, 50) for i in range(4)]


def raw_output(theta, x):
    w1, b1, w2, b2, w3, b3 = _unpack(theta)
    h1 = np.tanh(w1 @ x + b1)
    h2 = np.tanh(w2 @ h1 + b2)
    return float(w3 @ h2 + b3[0])


def run_life(carrier, cfg, neutral=False, learn=True):
    box = {}

    def hook(new_cells, steps, dist, agent, energy):
        x = features(new_cells, steps, dist, agent, energy)
        box["x"] = x
        box["hit"] = True
        z = 0.0 if neutral else raw_output(carrier.theta, x)
        h = float(new_cells) * float(agent.rho_hat())
        return h * math.exp(z)

    agent = CuriosityAgent(cfg, plan=True, theta=dict(THETA), sense_prior=4.0,
                           mark_mode="lo", plan_min_lo=True, frontier_value_hook=hook)
    agent.reset()
    env = ViabilityEnv(cfg)
    obs = env.reset()
    steps, pending, meals50 = 0, None, None
    for _ in range(HORIZON):
        if not obs.alive:
            break
        a = agent.act(obs)
        r = env.step(a)
        agent.learn_step(a, r.info, r.observation)
        obs = r.observation
        steps += 1
        meals = agent.census.get("forage", 0)
        if box.pop("hit", False) and pending is None:
            pending = (box["x"], steps, meals)
        if pending is not None and steps - pending[1] >= W:
            if learn:
                carrier.train_step(pending[0], meals - pending[2], W)
            pending = None
        if steps == 50:
            meals50 = meals
    return {"alive": int(steps >= HORIZON), "steps": steps,
            "meals50": float(meals50 if meals50 is not None else agent.census.get("forage", 0))}


def task(args):
    family, seed, arm, snapshot = args
    cfg = transfer_world(family, seed)
    if arm == "transfer":
        r = run_life(NeuralCarrier.from_snapshot(snapshot, lr=0.01), cfg, False, True)
    elif arm == "scratch":
        r = run_life(NeuralCarrier(seed=7, lr=0.01), cfg, False, True)
    else:
        r = run_life(NeuralCarrier.from_snapshot(snapshot, lr=0.0), cfg, True, False)
    r.update({"seed": seed, "arm": arm, "family": family})
    return r


def main() -> int:
    out_path = os.path.join(ROOT, "results", "ac922_replication_20261108.json")
    if os.path.exists(out_path):
        print("REFUSING to overwrite", out_path)
        return 2
    t0 = time.time()
    snapshot = train_source().snapshot()
    print("source trained", flush=True)
    tasks = [(fam, base + i, arm, snapshot) for fam in FAMILIES for base, n in SEGMENTS
             for i in range(n) for arm in ("transfer", "scratch", "neutral")]
    print("lives", len(tasks), flush=True)
    with Pool(int(os.environ.get("AC922_WORKERS", "6"))) as pool:
        rows = pool.map(task, tasks, chunksize=32)

    out = {"registry": "docs/327", "design": {"families": FAMILIES,
                                              "segments": [list(s) for s in SEGMENTS],
                                              "horizon": HORIZON, "lives": len(tasks)},
           "families": {}}
    for fam in FAMILIES:
        sub = [r for r in rows if r["family"] == fam]
        out["families"][fam] = segment_stats(sub, SEGMENTS)
        out["families"][fam]["seed_rows"] = sorted(sub, key=lambda r: (r["seed"], r["arm"]))
    out["seconds"] = round(time.time() - t0, 1)
    with open(out_path, "w", encoding="utf-8") as fh:
        json.dump(out, fh)
    for fam in FAMILIES:
        s = out["families"][fam]["summary"]
        print(fam, "E1 %.4f E2 %.4f E2_ci %s" % (s["E1_mean_pp"], s["E2_mean"],
                                                 [round(x, 4) for x in s["E2_t7_ci"]]))
    print("seconds", out["seconds"])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
