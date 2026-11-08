"""docs/314 (F97): per-seed ledger for the 8-segment run, so a third party can
recompute docs/313 from raw rows instead of trusting aggregates.

Re-runs the exact docs/312 design and asserts the recomputed segment aggregates equal
the ones stored in results/segment_random_effect_20261108.json.

output: results/segment_seed_ledger_20261108.json  (refuses to overwrite)
"""
from __future__ import annotations

import json
import math
import os
import sys
import time
from multiprocessing import Pool

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "src"))

from scripts.curiosity_exploration import CuriosityAgent
from scripts.l2real_neural_transfer import HORIZON, THETA, W, features, train_source
from scripts.neural_carrier import NeuralCarrier, _unpack
from viability_agi.environment import ViabilityEnv
from viability_agi.perturbations import transfer_world

FAMILY = "sparse_short6"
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
    return {"steps": steps, "alive": int(steps >= HORIZON),
            "meals50": float(meals50 if meals50 is not None else agent.census.get("forage", 0))}


def task(args):
    seed, arm, snapshot = args
    cfg = transfer_world(FAMILY, seed)
    if arm == "transfer":
        r = run_life(NeuralCarrier.from_snapshot(snapshot, lr=0.01), cfg, False, True)
    elif arm == "scratch":
        r = run_life(NeuralCarrier(seed=7, lr=0.01), cfg, False, True)
    else:
        r = run_life(NeuralCarrier.from_snapshot(snapshot, lr=0.0), cfg, True, False)
    r.update({"seed": seed, "arm": arm})
    return r


def main() -> int:
    out_path = "results/segment_seed_ledger_20261108.json"
    if os.path.exists(out_path):
        print("REFUSING to overwrite", out_path)
        return 2
    t0 = time.time()
    snapshot = train_source().snapshot()
    tasks = [(base + i, arm, snapshot) for base, n in SEGMENTS for i in range(n)
             for arm in ("transfer", "scratch", "neutral")]
    print("lives", len(tasks), flush=True)
    with Pool(int(os.environ.get("LEDGER_WORKERS", "6"))) as pool:
        rows = pool.map(task, tasks, chunksize=32)

    # recompute segment aggregates and compare with docs/313
    prior = json.loads(open("results/segment_random_effect_20261108.json", encoding="utf-8").read())
    by_seg = {}
    for r in rows:
        seg = max(i for i, (b, n) in enumerate(SEGMENTS) if b <= r["seed"] < b + n)
        by_seg.setdefault(seg, {}).setdefault(r["arm"], []).append(r)

    mismatches = []
    for i, (base, n) in enumerate(SEGMENTS):
        arms = by_seg[i]
        e1 = (np.mean([x["alive"] for x in arms["transfer"]])
              - np.mean([x["alive"] for x in arms["scratch"]])) * 100
        e2 = (np.mean([x["meals50"] for x in arms["transfer"]])
              - np.mean([x["meals50"] for x in arms["scratch"]]))
        old = prior["segments"][i]
        if abs(e1 - old["E1_pp"]) > 1e-9 or abs(e2 - old["E2"]) > 1e-9:
            mismatches.append({"segment": i, "E1_new": e1, "E1_old": old["E1_pp"],
                               "E2_new": e2, "E2_old": old["E2"]})

    out = {"registry": "docs/314 (F97 ledger)",
           "design": {"family": FAMILY, "wiring": "W3", "segments": [list(s) for s in SEGMENTS],
                      "arms": ["transfer", "scratch", "neutral"], "horizon": HORIZON,
                      "lives": len(tasks)},
           "seed_rows": sorted(rows, key=lambda r: (r["seed"], r["arm"])),
           "recompute_check": {"segments_compared": len(SEGMENTS),
                               "mismatches": mismatches,
                               "exact": not mismatches},
           "seconds": round(time.time() - t0, 1)}
    with open(out_path, "w", encoding="utf-8") as fh:
        json.dump(out, fh)
    print("rows", len(rows), "mismatches", len(mismatches), "seconds", out["seconds"])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
