"""docs/298: test H3 - is step 14 the first step the frontier term actually wins?

Pair, on the same seed: front_on (transfer carrier) vs front_off (same carrier but
predict always -1e9, so no candidate can beat the zero baseline and no sweep can win).
The first step the two action sequences differ is the first step the frontier term
decided anything.

Frozen: sense_long, 2 bands x 40 seeds, 160 lives; H3 holds iff median t_front == 14
AND share(t_front == 14) >= 0.60; if >= 50% of lives never differ, H3 is undecidable.

output: results/frontier_first_use_20261108.json  (refuses to overwrite)
"""
from __future__ import annotations

import json
import os
import sys
import time
from collections import Counter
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


class OffCarrier:
    """Same surface as NeuralCarrier, but never offers a selectable value."""

    def __init__(self):
        self.lr = 0.0

    def predict(self, x) -> float:
        return -1e9

    def train_step(self, x, y, w=20.0) -> float:
        return 0.0


def _act_key(a):
    return (a.kind.value, round(float(getattr(a, "x", getattr(a, "tx", 0.0))), 4),
            round(float(getattr(a, "y", getattr(a, "ty", 0.0))), 4))


def run_life(carrier, cfg, learn: bool):
    box = {"hook_first": None, "pos_steps": set()}
    calls = [0]

    def hook(new_cells, steps, dist, agent, energy):
        x = features(new_cells, steps, dist, agent, energy)
        box["x"] = x
        box["hit"] = True
        v = carrier.predict(x)
        calls[0] += 1
        if box["hook_first"] is None:
            box["hook_first"] = agent.t
        if v > 0.0:
            box["pos_steps"].add(agent.t)
        return v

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
    return {"steps": steps, "meals_first50": float(meals50 if meals50 is not None
                                                  else agent.census.get("forage", 0)),
            "actions": actions, "hook_first": box["hook_first"],
            "n_positive_steps": len(box["pos_steps"]), "calls": calls[0]}


def run_task(task):
    arm, seed, snapshot = task
    if arm == "front_on":
        return run_life(NeuralCarrier.from_snapshot(snapshot, lr=0.01),
                        transfer_world(FAMILY, seed), learn=True)
    return run_life(OffCarrier(), transfer_world(FAMILY, seed), learn=False)


def first_div(a, b):
    for i, (x, y) in enumerate(zip(a, b)):
        if x != y:
            return i
    if len(a) != len(b):
        return min(len(a), len(b))
    return None


def main() -> int:
    out_path = "results/frontier_first_use_20261108.json"
    if os.path.exists(out_path):
        print("REFUSING to overwrite", out_path)
        return 2

    t0 = time.time()
    snapshot = train_source().snapshot()
    tasks, index = [], []
    for band, base in BANDS.items():
        for arm in ("front_on", "front_off"):
            start = len(tasks)
            tasks += [(arm, base + i, snapshot) for i in range(N)]
            index.append((band, arm, start))
    print("lives", len(tasks), flush=True)
    with Pool(int(os.environ.get("H3_WORKERS", "6"))) as pool:
        res = pool.map(run_task, tasks, chunksize=8)

    cells = {}
    for band, arm, start in index:
        cells.setdefault(band, {})[arm] = res[start:start + N]

    out_cells, all_t = {}, []
    for band, arms in cells.items():
        rows = []
        for a, b in zip(arms["front_on"], arms["front_off"]):
            t = first_div(a["actions"], b["actions"])
            rows.append({"t_front": t, "meals_on": a["meals_first50"],
                         "meals_off": b["meals_first50"],
                         "n_positive_steps": a["n_positive_steps"],
                         "hook_first": a["hook_first"]})
        have = [r for r in rows if r["t_front"] is not None]
        all_t += have
        out_cells[band] = {
            "n": N,
            "diverged": len(have),
            "never_frontier": len(rows) - len(have),
            "t_front_counts": dict(Counter(r["t_front"] for r in have)),
            "t_front_median": float(np.median([r["t_front"] for r in have])) if have else None,
            "share_at_14": (sum(1 for r in have if r["t_front"] == 14) / len(have)) if have else None,
            "delta_meals_on_minus_off": float(np.mean([r["meals_on"] for r in rows])
                                              - np.mean([r["meals_off"] for r in rows])),
            "n_positive_steps_median": float(np.median([r["n_positive_steps"] for r in rows])),
        }

    t_vals = [r["t_front"] for r in all_t]
    pooled = {
        "diverged": len(t_vals),
        "n_lives": sum(c["n"] for c in out_cells.values()),
        "t_front_median": float(np.median(t_vals)) if t_vals else None,
        "share_at_14": (sum(1 for t in t_vals if t == 14) / len(t_vals)) if t_vals else None,
        "never_frontier_share": 1.0 - len(t_vals) / sum(c["n"] for c in out_cells.values()),
    }
    undecidable = pooled["never_frontier_share"] >= 0.5
    h3 = (not undecidable and pooled["t_front_median"] == 14
          and pooled["share_at_14"] is not None and pooled["share_at_14"] >= 0.60)
    out = {
        "registry": "docs/298",
        "design": {"family": FAMILY, "bands": list(BANDS.values()), "n": N,
                   "arms": ["front_on", "front_off"], "lives": len(tasks),
                   "horizon": HORIZON, "window": W},
        "cells": out_cells,
        "pooled": pooled,
        "verdict": {"H3": bool(h3), "undecidable": bool(undecidable)},
        "seconds": round(time.time() - t0, 1),
    }
    with open(out_path, "w", encoding="utf-8") as fh:
        json.dump(out, fh, indent=1)

    for band, c in out_cells.items():
        print(band, "div", c["diverged"], "/", c["n"], "never", c["never_frontier"],
              "med", c["t_front_median"], "at14", c["share_at_14"],
              "dmeals", round(c["delta_meals_on_minus_off"], 3),
              "pos_steps_med", c["n_positive_steps_median"])
        print("   counts", c["t_front_counts"])
    print("pooled", pooled, out["verdict"], "seconds", out["seconds"])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
