"""docs/302: whose 22 percent is it? null (random init, lr=0) vs off (frontier never set).

Three arms, same seeds and worlds: carrier (trained), null (random init, never trained),
off (predict == -1e9). If null diverges from off at ~0.22, the divergence docs/292
attributed to transfer-vs-null is largely the null arm's own random policy.

Frozen: sense_long, 2 bands x 200 seeds x 3 arms = 1200 lives.
N1 rate(null vs off) >= 0.18; N2 |rate(null vs off) - rate(carrier vs null)| <= 0.08;
N3 |rate(carrier vs null) - docs/292 (0.22 / 0.21)| <= 0.05 per band.

output: results/null_vs_off_20261108.json  (refuses to overwrite)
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
N = 200
DOC_292_RATE = {"A": 0.220, "B": 0.210}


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
            "plan_frontier": int(agent.census.get("plan_frontier", 0))}


def run_task(task):
    arm, seed, snapshot = task
    cfg = transfer_world(FAMILY, seed)
    if arm == "carrier":
        return run_life(NeuralCarrier.from_snapshot(snapshot, lr=0.01), cfg, learn=True)
    if arm == "null":
        return run_life(NeuralCarrier(seed=7, lr=0.0), cfg, learn=False)
    return run_life(_Off(), cfg, learn=False)


class _Off:
    lr = 0.0

    def predict(self, x) -> float:
        return -1e9

    def train_step(self, x, y, w=20.0) -> float:
        return 0.0


def first_div(a, b):
    for i, (x, y) in enumerate(zip(a, b)):
        if x != y:
            return i
    if len(a) != len(b):
        return min(len(a), len(b))
    return None


def main() -> int:
    out_path = "results/null_vs_off_20261108.json"
    if os.path.exists(out_path):
        print("REFUSING to overwrite", out_path)
        return 2

    t0 = time.time()
    snapshot = train_source().snapshot()
    tasks, index = [], []
    for band, base in BANDS.items():
        for arm in ("carrier", "null", "off"):
            start = len(tasks)
            tasks += [(arm, base + i, snapshot) for i in range(N)]
            index.append((band, arm, start))
    print("lives", len(tasks), flush=True)
    with Pool(int(os.environ.get("NULLOFF_WORKERS", "6"))) as pool:
        res = pool.map(run_task, tasks, chunksize=32)

    cells = {}
    for band, arm, start in index:
        cells.setdefault(band, {})[arm] = res[start:start + N]

    out_cells, pooled = {}, {}
    for band, arms in cells.items():
        car, nl, off = arms["carrier"], arms["null"], arms["off"]
        r_car_null = [first_div(a["actions"], b["actions"]) for a, b in zip(car, nl)]
        r_null_off = [first_div(a["actions"], b["actions"]) for a, b in zip(nl, off)]
        r_car_off = [first_div(a["actions"], b["actions"]) for a, b in zip(car, off)]
        out_cells[band] = {
            "n": N,
            "carrier_vs_null_rate": sum(x is not None for x in r_car_null) / N,
            "null_vs_off_rate": sum(x is not None for x in r_null_off) / N,
            "carrier_vs_off_rate": sum(x is not None for x in r_car_off) / N,
            "doc_292_rate": DOC_292_RATE[band],
            "null_plan_frontier_positive": sum(r["plan_frontier"] > 0 for r in nl) / N,
            "carrier_plan_frontier_positive": sum(r["plan_frontier"] > 0 for r in car) / N,
            "null_plan_frontier_median": float(np.median([r["plan_frontier"] for r in nl])),
            "delta_meals_carrier_minus_null": float(np.mean([r["meals_first50"] for r in car])
                                                    - np.mean([r["meals_first50"] for r in nl])),
            "delta_meals_null_minus_off": float(np.mean([r["meals_first50"] for r in nl])
                                                - np.mean([r["meals_first50"] for r in off])),
        }
        pooled.setdefault("carrier_vs_null", []).extend(r_car_null)
        pooled.setdefault("null_vs_off", []).extend(r_null_off)
        pooled.setdefault("carrier_vs_off", []).extend(r_car_off)

    def rate(key):
        v = pooled[key]
        return sum(x is not None for x in v) / len(v)

    n1 = rate("null_vs_off") >= 0.18
    n2 = abs(rate("null_vs_off") - rate("carrier_vs_null")) <= 0.08
    n3 = all(abs(out_cells[b]["carrier_vs_null_rate"] - DOC_292_RATE[b]) <= 0.05 for b in BANDS)
    out = {
        "registry": "docs/302",
        "design": {"family": FAMILY, "bands": list(BANDS.values()), "n": N,
                   "arms": ["carrier", "null", "off"], "lives": len(tasks),
                   "horizon": HORIZON},
        "cells": out_cells,
        "pooled": {k: rate(k) for k in pooled},
        "verdict": {"N1": bool(n1), "N2": bool(n2), "N3": bool(n3)},
        "seconds": round(time.time() - t0, 1),
    }
    with open(out_path, "w", encoding="utf-8") as fh:
        json.dump(out, fh, indent=1)

    for band, c in out_cells.items():
        print(band, "car_null", round(c["carrier_vs_null_rate"], 3),
              "null_off", round(c["null_vs_off_rate"], 3),
              "car_off", round(c["carrier_vs_off_rate"], 3),
              "pf(null)", round(c["null_plan_frontier_positive"], 3),
              "pf(car)", round(c["carrier_plan_frontier_positive"], 3),
              "dmeals(car-null)", round(c["delta_meals_carrier_minus_null"], 3),
              "dmeals(null-off)", round(c["delta_meals_null_minus_off"], 3))
    print("pooled", out["pooled"], out["verdict"], "seconds", out["seconds"])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
