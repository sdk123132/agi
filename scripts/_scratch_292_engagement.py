"""docs/292: is the L2 comparison alive in each cell? (pre-registered)

For each (family, band) cell: train the same source carrier as docs/193, then run a
paired `transfer` vs `null` life on the same seed and compare the ACTION SEQUENCE.
A cell where the two arms never differ is an empty comparison: the carrier's output
did not reach the decision, so a "no transfer advantage" reading there measures
nothing about transfer.

Criterion frozen in docs/292 §3: LIVE iff divergence_rate >= 0.10.

usage: python scripts/_scratch_292_engagement.py
output: results/carrier_engagement_20261108.json  (refuses to overwrite)
"""
from __future__ import annotations

import json
import os
import sys
import time
from multiprocessing import Pool
from statistics import median

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "src"))

from scripts.curiosity_exploration import CuriosityAgent
from scripts.l2real_neural_transfer import (HORIZON, THETA, W, features, train_source)
from scripts.neural_carrier import NeuralCarrier, n_params
from viability_agi.environment import ViabilityEnv
from viability_agi.perturbations import transfer_world

FAMILIES = ["sense_long", "sparse_short6"]
BANDS = {"A": 949_100, "B": 949_600}
N = 200
LIVE_THRESHOLD = 0.10


def _act_key(a):
    return (a.kind.value, round(float(getattr(a, "x", getattr(a, "tx", 0.0))), 4),
            round(float(getattr(a, "y", getattr(a, "ty", 0.0))), 4))


def run_life(carrier: NeuralCarrier, cfg, learn: bool):
    calls = [0]
    positives = [0]
    box = {}

    def hook(new_cells, steps, dist, agent, energy):
        x = features(new_cells, steps, dist, agent, energy)
        box["x"] = x
        box["hit"] = True
        v = carrier.predict(x)
        calls[0] += 1
        if v > 0.0:
            positives[0] += 1
        return v

    agent = CuriosityAgent(cfg, plan=True, theta=dict(THETA), sense_prior=4.0,
                           mark_mode="lo", plan_min_lo=True, frontier_value_hook=hook)
    agent.reset()
    env = ViabilityEnv(cfg)
    obs = env.reset()
    steps = 0
    pending = None
    meals_first50 = None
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
            meals_first50 = meals
    if meals_first50 is None:
        meals_first50 = agent.census.get("forage", 0)
    return {"steps": steps, "meals_first50": float(meals_first50),
            "meals_total": float(agent.census.get("forage", 0)),
            "calls": calls[0], "positives": positives[0],
            "actions": actions}


def run_task(task):
    arm, family, seed, snapshot = task
    if arm == "transfer":
        carrier, learn = NeuralCarrier.from_snapshot(snapshot, lr=0.01), True
    else:
        carrier, learn = NeuralCarrier(seed=7, lr=0.0), False
    return run_life(carrier, transfer_world(family, seed), learn=learn)


def first_div(a, b):
    for i, (x, y) in enumerate(zip(a, b)):
        if x != y:
            return i
    if len(a) != len(b):
        return min(len(a), len(b))
    return None


def paired_ci(a, b, seed=20261108):
    d = np.asarray(a, float) - np.asarray(b, float)
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, len(d), size=(20000, len(d)))
    means = d[idx].mean(axis=1)
    return {"delta": float(d.mean()),
            "ci": [float(np.quantile(means, 0.025)), float(np.quantile(means, 0.975))]}


def main() -> int:
    out_path = "results/carrier_engagement_20261108.json"
    if os.path.exists(out_path):
        print("REFUSING to overwrite", out_path)
        return 2

    t0 = time.time()
    carrier = train_source()
    snapshot = carrier.snapshot()
    print("source trained: params=%d" % n_params(), flush=True)

    tasks, index = [], []
    for band, base in BANDS.items():
        for family in FAMILIES:
            for arm in ("transfer", "null"):
                start = len(tasks)
                tasks += [(arm, family, base + i, snapshot) for i in range(N)]
                index.append((band, family, arm, start))
    print("lives", len(tasks), flush=True)
    with Pool(int(os.environ.get("ENGAGEMENT_WORKERS", "6"))) as pool:
        res = pool.map(run_task, tasks, chunksize=16)

    cells, verdict = {}, {}
    for band, family, arm, start in index:
        rows = res[start:start + N]
        cells.setdefault(f"{family}|{band}", {})[arm] = rows

    for key, arms in cells.items():
        tr, nu = arms["transfer"], arms["null"]
        div, firsts = 0, []
        for a, b in zip(tr, nu):
            fd = first_div(a["actions"], b["actions"])
            if fd is not None:
                div += 1
                firsts.append(fd)
        rate = div / len(tr)
        fam_stats = {
            "n": len(tr),
            "diverged": div,
            "divergence_rate": rate,
            "first_divergence_median": median(firsts) if firsts else None,
            "delta_meals_first50": paired_ci([r["meals_first50"] for r in tr],
                                             [r["meals_first50"] for r in nu]),
            "positive_call_share_median": median(
                [r["positives"] / r["calls"] if r["calls"] else 0.0 for r in tr]),
            "hook_calls_median": median([r["calls"] for r in tr]),
            "alive_rate_transfer": float(np.mean([r["steps"] >= HORIZON for r in tr])),
            "alive_rate_null": float(np.mean([r["steps"] >= HORIZON for r in nu])),
            "label": "LIVE" if rate >= LIVE_THRESHOLD else "DEAD",
        }
        cells[key] = fam_stats
        verdict[key] = fam_stats["label"]

    out = {
        "registry": "docs/292",
        "design": {"families": FAMILIES, "bands": list(BANDS.values()), "n": N,
                   "arms": ["transfer", "null"], "horizon": HORIZON, "window": W,
                   "theta": THETA, "lives": len(tasks)},
        "criterion": {"live_threshold": LIVE_THRESHOLD,
                      "metric": "share of paired lives whose action sequence differs at any step"},
        "cells": {k: v for k, v in cells.items()},
        "verdict": verdict,
        "seconds": round(time.time() - t0, 1),
    }
    with open(out_path, "w", encoding="utf-8") as fh:
        json.dump(out, fh, indent=1)

    for k, v in cells.items():
        print(f"{k}: {v['label']} rate={v['divergence_rate']:.4f} "
              f"div={v['diverged']}/{v['n']} pos_share={v['positive_call_share_median']:.3f} "
              f"d50={v['delta_meals_first50']['delta']:+.3f} "
              f"ci=[{v['delta_meals_first50']['ci'][0]:+.3f},{v['delta_meals_first50']['ci'][1]:+.3f}]")
    print("seconds", out["seconds"], "wrote", out_path)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
