"""docs/294: decompose the weak cell (sense_long) - when does divergence happen, and
which hand-written feature does the carrier's output actually depend on at that step?

Pre-registered in docs/294: 2 bands x 200 seeds x 2 arms (800 lives), first-divergence
step d, analytic sensitivity share |g_j x_j| / sum|g_k x_k| averaged over the hook calls
of step d, criteria C1 (>=70% of divergent lives have top-1 share >= 0.50) and C2
(median d <= 20).

output: results/weak_cell_sensitivity_20261108.json  (refuses to overwrite)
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
from scripts.l2real_neural_transfer import HORIZON, THETA, W, features, train_source
from scripts.neural_carrier import NeuralCarrier, _unpack
from viability_agi.environment import ViabilityEnv
from viability_agi.perturbations import transfer_world

FAMILY = "sense_long"
BANDS = {"A": 949_100, "B": 949_600}
N = 200
FEATURE_NAMES = ["time_left", "energy", "log1p_frontier", "rho_hat_x100", "new_cells_50",
                 "steps_20", "discovered_frac", "meal_over_cost", "sigma", "sense_lo_8",
                 "obs_cells_frac", "const_1"]


def sensitivity_shares(theta, x):
    """|g_j x_j| / sum|g_k x_k| for y = w3.tanh(w2.tanh(w1 x + b1) + b2) + b3."""
    w1, b1, w2, b2, w3, b3 = _unpack(theta)
    h1 = np.tanh(w1 @ x + b1)
    h2 = np.tanh(w2 @ h1 + b2)
    d2 = (1.0 - h2 ** 2) * w3
    d1 = (1.0 - h1 ** 2) * (w2.T @ d2)
    g = w1.T @ d1
    s = np.abs(g * x)
    tot = float(s.sum())
    return s / tot if tot > 1e-12 else None


def _act_key(a):
    return (a.kind.value, round(float(getattr(a, "x", getattr(a, "tx", 0.0))), 4),
            round(float(getattr(a, "y", getattr(a, "ty", 0.0))), 4))


def run_life(carrier: NeuralCarrier, cfg, learn: bool):
    rec = []          # (t, shares_or_None)
    box = {}

    def hook(new_cells, steps, dist, agent, energy):
        x = features(new_cells, steps, dist, agent, energy)
        box["x"] = x
        box["hit"] = True
        v = carrier.predict(x)
        rec.append((agent.t, sensitivity_shares(carrier.theta, x)))
        return v

    agent = CuriosityAgent(cfg, plan=True, theta=dict(THETA), sense_prior=4.0,
                           mark_mode="lo", plan_min_lo=True, frontier_value_hook=hook)
    agent.reset()
    env = ViabilityEnv(cfg)
    obs = env.reset()
    steps, pending, meals_first50 = 0, None, None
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
            "actions": actions, "rec": rec}


def run_task(task):
    arm, seed, snapshot = task
    if arm == "transfer":
        carrier, learn = NeuralCarrier.from_snapshot(snapshot, lr=0.01), True
    else:
        carrier, learn = NeuralCarrier(seed=7, lr=0.0), False
    return run_life(carrier, transfer_world(FAMILY, seed), learn=learn)


def first_div(a, b):
    for i, (x, y) in enumerate(zip(a, b)):
        if x != y:
            return i
    if len(a) != len(b):
        return min(len(a), len(b))
    return None


def main() -> int:
    out_path = "results/weak_cell_sensitivity_20261108.json"
    if os.path.exists(out_path):
        print("REFUSING to overwrite", out_path)
        return 2

    t0 = time.time()
    carrier = train_source()
    snapshot = carrier.snapshot()
    print("source trained", flush=True)

    tasks, index = [], []
    for band, base in BANDS.items():
        for arm in ("transfer", "null"):
            start = len(tasks)
            tasks += [(arm, base + i, snapshot) for i in range(N)]
            index.append((band, arm, start))
    print("lives", len(tasks), flush=True)
    with Pool(int(os.environ.get("WEAK_WORKERS", "6"))) as pool:
        res = pool.map(run_task, tasks, chunksize=16)

    cells = {}
    for band, arm, start in index:
        cells.setdefault(band, {})[arm] = res[start:start + N]

    out_cells = {}
    for band, arms in cells.items():
        div_rows = []
        for a, b in zip(arms["transfer"], arms["null"]):
            d = first_div(a["actions"], b["actions"])
            if d is None:
                continue
            shares = [s for (t, s) in a["rec"] if t == d and s is not None]
            m = np.mean(shares, axis=0) if shares else None
            div_rows.append({"d": d, "shares": None if m is None else [float(v) for v in m],
                             "n_calls": len(shares)})

        usable = [r for r in div_rows if r["shares"] is not None]
        top1 = [max(r["shares"]) for r in usable]
        top_idx = [int(np.argmax(r["shares"])) for r in usable]
        per_feature = {FEATURE_NAMES[j]: float(np.median([r["shares"][j] for r in usable]))
                       for j in range(len(FEATURE_NAMES))}
        out_cells[band] = {
            "n": N,
            "diverged": len(div_rows),
            "divergence_rate": len(div_rows) / N,
            "usable_for_sensitivity": len(usable),
            "first_div_median": median([r["d"] for r in div_rows]) if div_rows else None,
            "first_div_deciles": [float(np.quantile([r["d"] for r in div_rows], q))
                                  for q in (0.1, 0.25, 0.5, 0.75, 0.9)] if div_rows else None,
            "share_top1_ge_0.5": float(np.mean([t >= 0.5 for t in top1])) if top1 else None,
            "top1_share_median": median(top1) if top1 else None,
            "top_feature_counts": {FEATURE_NAMES[j]: int(top_idx.count(j))
                                   for j in sorted(set(top_idx))} if top_idx else {},
            "per_feature_median_share": per_feature,
        }

    all_usable = sum(c["usable_for_sensitivity"] for c in out_cells.values())
    all_div = sum(c["diverged"] for c in out_cells.values())
    pooled_top1_ge = [c["share_top1_ge_0.5"] for c in out_cells.values()
                      if c["share_top1_ge_0.5"] is not None]
    out = {
        "registry": "docs/294",
        "design": {"family": FAMILY, "bands": list(BANDS.values()), "n": N,
                   "arms": ["transfer", "null"], "lives": len(tasks),
                   "horizon": HORIZON, "window": W},
        "criteria": {"C1_top1_share_ge_0.5_rate": ">= 0.70",
                     "C2_first_div_median": "<= 20"},
        "cells": out_cells,
        "pooled": {"diverged": all_div, "usable": all_usable,
                   "C1_rate_mean_of_bands": float(np.mean(pooled_top1_ge)) if pooled_top1_ge else None},
        "seconds": round(time.time() - t0, 1),
    }
    out["verdict"] = {
        "C1": (out["pooled"]["C1_rate_mean_of_bands"] is not None
               and out["pooled"]["C1_rate_mean_of_bands"] >= 0.70),
        "C2": all(c["first_div_median"] is not None and c["first_div_median"] <= 20
                  for c in out_cells.values()),
    }
    with open(out_path, "w", encoding="utf-8") as fh:
        json.dump(out, fh, indent=1)

    for band, c in out_cells.items():
        print(band, "div", c["diverged"], "/", c["n"], "usable", c["usable_for_sensitivity"],
              "first_div_med", c["first_div_median"],
              "top1>=0.5", c["share_top1_ge_0.5"], "top1_med", c["top1_share_median"])
        print("   top feature counts", c["top_feature_counts"])
        print("   per-feature median", {k: round(v, 3) for k, v in c["per_feature_median_share"].items()})
    print("verdict", out["verdict"], "seconds", out["seconds"], "wrote", out_path)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
