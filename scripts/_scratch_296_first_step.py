"""docs/296: what is step 14 - the first step the carrier CAN change the decision,
or the first step it happens to?

Per life: t_hook_first (first hook call), t_pos_first (first candidate value > 0,
i.e. first step a sweep could beat the zero baseline), t_div (first action divergence
against the null arm on the same seed).

Frozen: 2 bands x 20 seeds = 40 lives/arm; Q1 (t_div == t_pos_first among divergent
lives) >= 0.80; Q2 (t_pos_first == t_hook_first) >= 0.80.

output: results/first_step_diagnostic_20261108.json  (refuses to overwrite)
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
N = 20


def _act_key(a):
    return (a.kind.value, round(float(getattr(a, "x", getattr(a, "tx", 0.0))), 4),
            round(float(getattr(a, "y", getattr(a, "ty", 0.0))), 4))


def run_life(carrier, cfg, learn: bool):
    box = {"t_hook_first": None, "t_pos_first": None, "maxv": {}}

    def hook(new_cells, steps, dist, agent, energy):
        x = features(new_cells, steps, dist, agent, energy)
        box["x"] = x
        box["hit"] = True
        v = carrier.predict(x)
        t = agent.t
        if box["t_hook_first"] is None:
            box["t_hook_first"] = t
        if v > 0.0 and box["t_pos_first"] is None:
            box["t_pos_first"] = t
        if v > box["maxv"].get(t, -1e9):
            box["maxv"][t] = v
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
    return {"steps": steps, "actions": actions,
            "t_hook_first": box["t_hook_first"], "t_pos_first": box["t_pos_first"],
            "n_steps_with_positive": sum(1 for v in box["maxv"].values() if v > 0.0)}


def first_div(a, b):
    for i, (x, y) in enumerate(zip(a, b)):
        if x != y:
            return i
    if len(a) != len(b):
        return min(len(a), len(b))
    return None


def run_task(task):
    arm, seed, snapshot = task
    if arm == "transfer":
        carrier, learn = NeuralCarrier.from_snapshot(snapshot, lr=0.01), True
    else:
        carrier, learn = NeuralCarrier(seed=7, lr=0.0), False
    return run_life(carrier, transfer_world(FAMILY, seed), learn=learn)


def main() -> int:
    out_path = "results/first_step_diagnostic_20261108.json"
    if os.path.exists(out_path):
        print("REFUSING to overwrite", out_path)
        return 2

    t0 = time.time()
    snapshot = train_source().snapshot()
    tasks, index = [], []
    for band, base in BANDS.items():
        for arm in ("transfer", "null"):
            start = len(tasks)
            tasks += [(arm, base + i, snapshot) for i in range(N)]
            index.append((band, arm, start))
    print("lives", len(tasks), flush=True)
    with Pool(int(os.environ.get("DIAG_WORKERS", "6"))) as pool:
        res = pool.map(run_task, tasks, chunksize=4)

    cells = {}
    for band, arm, start in index:
        cells.setdefault(band, {})[arm] = res[start:start + N]

    out_cells, pooled_div, same_q1, same_q2 = {}, [], [], []
    for band, arms in cells.items():
        rows = []
        for a, b in zip(arms["transfer"], arms["null"]):
            d = first_div(a["actions"], b["actions"])
            rows.append({"t_div": d, "t_hook_first": a["t_hook_first"],
                         "t_pos_first": a["t_pos_first"],
                         "n_steps_with_positive": a["n_steps_with_positive"]})
        diverged = [r for r in rows if r["t_div"] is not None]
        q1 = [r for r in diverged if r["t_pos_first"] is not None and r["t_div"] == r["t_pos_first"]]
        q2 = [r for r in rows if r["t_hook_first"] is not None
              and r["t_pos_first"] == r["t_hook_first"]]
        pooled_div += diverged
        same_q1 += q1
        same_q2 += q2
        out_cells[band] = {
            "n": N, "diverged": len(diverged),
            "t_hook_first_counts": dict(Counter(r["t_hook_first"] for r in rows)),
            "t_pos_first_counts": dict(Counter(r["t_pos_first"] for r in rows)),
            "t_div_counts": dict(Counter(r["t_div"] for r in diverged)),
            "Q1_same_step_rate": (len(q1) / len(diverged)) if diverged else None,
            "Q2_pos_equals_hook_rate": len(q2) / len(rows),
            "median_steps_with_positive": float(np.median([r["n_steps_with_positive"] for r in rows])),
        }

    q1_rate = (len(same_q1) / len(pooled_div)) if pooled_div else None
    q2_rate = len(same_q2) / sum(c["n"] for c in out_cells.values())
    pos_mode = Counter()
    for c in out_cells.values():
        for k, v in c["t_pos_first_counts"].items():
            pos_mode[str(k)] += v
    out = {
        "registry": "docs/296",
        "design": {"family": FAMILY, "bands": list(BANDS.values()), "n": N,
                   "arms": ["transfer", "null"], "lives": len(tasks), "horizon": HORIZON},
        "cells": out_cells,
        "pooled": {"diverged": len(pooled_div), "Q1_same_step_rate": q1_rate,
                   "Q2_pos_equals_hook_rate": q2_rate,
                   "t_pos_first_mode": pos_mode.most_common(3)},
        "seconds": round(time.time() - t0, 1),
    }
    out["verdict"] = {"Q1": q1_rate is not None and q1_rate >= 0.80,
                      "Q2": q2_rate >= 0.80}
    with open(out_path, "w", encoding="utf-8") as fh:
        json.dump(out, fh, indent=1)

    for band, c in out_cells.items():
        print(band, "div", c["diverged"], "/", c["n"], "Q1", c["Q1_same_step_rate"],
              "Q2", round(c["Q2_pos_equals_hook_rate"], 3))
        print("   hook_first", c["t_hook_first_counts"], "pos_first", c["t_pos_first_counts"],
              "div", c["t_div_counts"])
    print("pooled", out["pooled"], out["verdict"], "seconds", out["seconds"])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
