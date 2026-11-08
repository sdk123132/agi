"""docs/300: is "a frontier option exists" itself enough to change the action?

Three arms on the same seeds and worlds: carrier (trained snapshot), const5
(predict == 5.0, no weights at all), off (predict == -1e9, option never set).
If const5 reproduces the carrier's first-step divergence against off, the active
ingredient in this cell is the presence of a frontier target, not the learned weights.

Frozen: sense_long, 2 bands x 40 seeds x 3 arms = 240 lives; Q1 const5-vs-off
divergence >= 0.10; Q2 |rate(const5) - rate(carrier)| <= 0.10.

output: results/frontier_presence_channel_20261108.json  (refuses to overwrite)
"""
from __future__ import annotations

import json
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
from scripts.neural_carrier import NeuralCarrier
from viability_agi.environment import ViabilityEnv
from viability_agi.perturbations import transfer_world

FAMILY = "sense_long"
BANDS = {"A": 949_100, "B": 949_600}
N = 40
CONST_K = 5.0


class ConstCarrier:
    def __init__(self, k):
        self.k = float(k)
        self.lr = 0.0

    def predict(self, x) -> float:
        return self.k

    def train_step(self, x, y, w=20.0) -> float:
        return 0.0


def _act_key(a):
    return (a.kind.value, round(float(getattr(a, "x", getattr(a, "tx", 0.0))), 4),
            round(float(getattr(a, "y", getattr(a, "ty", 0.0))), 4))


def run_life(carrier, cfg, learn: bool):
    box = {}

    def hook(new_cells, steps, dist, agent, energy):
        x = features(new_cells, steps, dist, agent, energy)
        box["x"] = x
        box["hit"] = True
        return carrier.predict(x)

    agent = CuriosityAgent(cfg, plan=True, theta=dict(THETA), sense_prior=4.0,
                           mark_mode="lo", plan_min_lo=True, frontier_value_hook=hook)
    agent.reset()
    env = ViabilityEnv(cfg)
    obs = env.reset()
    steps, pending, meals50 = 0, None, None
    actions = []
    for _ in range(HORIZON):
        if not obs.alive:
            break
        a = agent.act(obs)
        actions.append(_act_key(a))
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
    return {"steps": steps,
            "meals_first50": float(meals50 if meals50 is not None else agent.census.get("forage", 0)),
            "actions": actions,
            "plan_frontier": int(agent.census.get("plan_frontier", 0)),
            "plan_chain": int(agent.census.get("plan_chain", 0)),
            "target_chain": int(agent.census.get("target_chain", 0))}


def run_task(task):
    arm, seed, snapshot = task
    if arm == "carrier":
        return run_life(NeuralCarrier.from_snapshot(snapshot, lr=0.01),
                        transfer_world(FAMILY, seed), learn=True)
    if arm == "const5":
        return run_life(ConstCarrier(CONST_K), transfer_world(FAMILY, seed), learn=False)
    return run_life(ConstCarrier(-1e9), transfer_world(FAMILY, seed), learn=False)


def first_div(a, b):
    for i, (x, y) in enumerate(zip(a, b)):
        if x != y:
            return i
    if len(a) != len(b):
        return min(len(a), len(b))
    return None


def main() -> int:
    out_path = "results/frontier_presence_channel_20261108.json"
    if os.path.exists(out_path):
        print("REFUSING to overwrite", out_path)
        return 2

    t0 = time.time()
    snapshot = train_source().snapshot()
    tasks, index = [], []
    for band, base in BANDS.items():
        for arm in ("carrier", "const5", "off"):
            start = len(tasks)
            tasks += [(arm, base + i, snapshot) for i in range(N)]
            index.append((band, arm, start))
    print("lives", len(tasks), flush=True)
    with Pool(int(os.environ.get("PRESENCE_WORKERS", "6"))) as pool:
        res = pool.map(run_task, tasks, chunksize=8)

    cells = {}
    for band, arm, start in index:
        cells.setdefault(band, {})[arm] = res[start:start + N]

    out_cells, pooled = {}, {"carrier": [], "const5": [], "off": []}
    for band, arms in cells.items():
        car, c5, off = arms["carrier"], arms["const5"], arms["off"]
        r_car = [first_div(a["actions"], b["actions"]) for a, b in zip(car, off)]
        r_c5 = [first_div(a["actions"], b["actions"]) for a, b in zip(c5, off)]
        pooled["carrier"] += r_car
        pooled["const5"] += r_c5
        out_cells[band] = {
            "n": N,
            "carrier_vs_off_rate": sum(x is not None for x in r_car) / N,
            "const5_vs_off_rate": sum(x is not None for x in r_c5) / N,
            "carrier_vs_off_first_div": [x for x in r_car if x is not None],
            "const5_vs_off_first_div": [x for x in r_c5 if x is not None],
            "carrier_plan_frontier_positive": sum(r["plan_frontier"] > 0 for r in car) / N,
            "const5_plan_frontier_positive": sum(r["plan_frontier"] > 0 for r in c5) / N,
            "carrier_plan_frontier_median": float(np.median([r["plan_frontier"] for r in car])),
            "delta_meals_carrier_vs_off": float(np.mean([r["meals_first50"] for r in car])
                                                - np.mean([r["meals_first50"] for r in off])),
            "delta_meals_const5_vs_off": float(np.mean([r["meals_first50"] for r in c5])
                                               - np.mean([r["meals_first50"] for r in off])),
        }

    rate_car = sum(x is not None for x in pooled["carrier"]) / len(pooled["carrier"])
    rate_c5 = sum(x is not None for x in pooled["const5"]) / len(pooled["const5"])
    q1 = rate_c5 >= 0.10
    q2 = abs(rate_c5 - rate_car) <= 0.10
    out = {
        "registry": "docs/300",
        "design": {"family": FAMILY, "bands": list(BANDS.values()), "n": N,
                   "arms": ["carrier", "const5", "off"], "lives": len(tasks),
                   "const_k": CONST_K, "horizon": HORIZON},
        "cells": out_cells,
        "pooled": {"carrier_vs_off_rate": rate_car, "const5_vs_off_rate": rate_c5},
        "verdict": {"Q1": bool(q1), "Q2": bool(q2)},
        "seconds": round(time.time() - t0, 1),
    }
    with open(out_path, "w", encoding="utf-8") as fh:
        json.dump(out, fh, indent=1)

    for band, c in out_cells.items():
        print(band, "carrier_vs_off", round(c["carrier_vs_off_rate"], 3),
              "const5_vs_off", round(c["const5_vs_off_rate"], 3),
              "pf_pos(car)", round(c["carrier_plan_frontier_positive"], 3),
              "pf_pos(c5)", round(c["const5_plan_frontier_positive"], 3),
              "pf_med", c["carrier_plan_frontier_median"],
              "dmeals", round(c["delta_meals_carrier_vs_off"], 3),
              round(c["delta_meals_const5_vs_off"], 3))
    print("pooled", out["pooled"], out["verdict"], "seconds", out["seconds"])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
