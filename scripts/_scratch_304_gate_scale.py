"""docs/304: H4 - are the carrier's predictions anywhere near the threshold that would
let the frontier option be selected at all?

value = predict*meal - steps*step_cost > 0  =>  predict > steps*step_cost/meal = tau
Measured per hook call on real lives, not estimated from constants.

Frozen: sense_long, 2 bands x 30 seeds = 60 lives. H4 holds iff median(max_ratio) < 0.25
and share(max_ratio >= 1) < 0.10.

output: results/predict_scale_gate_20261108.json  (refuses to overwrite)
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
N = 30


def run_life(carrier, cfg, learn: bool):
    box = {}
    rec = []

    def hook(new_cells, steps, dist, agent, energy):
        x = features(new_cells, steps, dist, agent, energy)
        box["x"] = x
        box["hit"] = True
        v = carrier.predict(x)
        meal = float(agent.meal)
        cost = float(agent.step_cost)
        if meal > 1e-12:
            tau = float(steps) * cost / meal
            rec.append((v, tau, v / tau if tau > 1e-12 else None))
        else:
            rec.append((v, None, None))
        return v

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
    ratios = [r for (_v, tau, r) in rec if r is not None]
    preds = [v for (v, _tau, _r) in rec]
    taus = [tau for (_v, tau, r) in rec if tau is not None]
    undefined = sum(1 for (_v, tau, _r) in rec if tau is None)
    return {"steps": steps, "meals_first50": float(meals50 or 0),
            "n_calls": len(rec), "n_undefined_tau": undefined,
            "max_ratio": max(ratios) if ratios else None,
            "median_ratio": float(np.median(ratios)) if ratios else None,
            "n_ratio_ge_1": sum(1 for r in ratios if r >= 1.0),
            "max_predict": max(preds) if preds else None,
            "median_tau": float(np.median(taus)) if taus else None}


def run_task(task):
    seed, snapshot = task
    return run_life(NeuralCarrier.from_snapshot(snapshot, lr=0.01),
                    transfer_world(FAMILY, seed), learn=True)


def main() -> int:
    out_path = "results/predict_scale_gate_20261108.json"
    if os.path.exists(out_path):
        print("REFUSING to overwrite", out_path)
        return 2

    t0 = time.time()
    snapshot = train_source().snapshot()
    tasks = [(base + i, snapshot) for base in BANDS.values() for i in range(N)]
    print("lives", len(tasks), flush=True)
    with Pool(int(os.environ.get("GATE_WORKERS", "6"))) as pool:
        res = pool.map(run_task, tasks, chunksize=4)

    cells = {}
    for bi, (band, base) in enumerate(BANDS.items()):
        rows = res[bi * N:(bi + 1) * N]
        ratios = [r["max_ratio"] for r in rows if r["max_ratio"] is not None]
        cells[band] = {
            "n": N,
            "max_ratio_median": float(np.median(ratios)) if ratios else None,
            "max_ratio_p10_p50_p90": [float(np.quantile(ratios, q)) for q in (0.1, 0.5, 0.9)]
            if ratios else None,
            "share_max_ratio_ge_1": sum(1 for r in ratios if r >= 1.0) / len(ratios) if ratios else None,
            "median_ratio_median": float(np.median([r["median_ratio"] for r in rows
                                                    if r["median_ratio"] is not None])),
            "max_predict_median": float(np.median([r["max_predict"] for r in rows])),
            "median_tau_median": float(np.median([r["median_tau"] for r in rows
                                                  if r["median_tau"] is not None])),
            "n_ratio_ge_1_total": sum(r["n_ratio_ge_1"] for r in rows),
            "n_calls_total": sum(r["n_calls"] for r in rows),
            "n_undefined_tau_total": sum(r["n_undefined_tau"] for r in rows),
        }

    all_ratios = [r["max_ratio"] for r in res if r["max_ratio"] is not None]
    med = float(np.median(all_ratios))
    share_ge1 = sum(1 for r in all_ratios if r >= 1.0) / len(all_ratios)
    h4 = med < 0.25 and share_ge1 < 0.10
    out = {
        "registry": "docs/304",
        "design": {"family": FAMILY, "bands": list(BANDS.values()), "n": N,
                   "lives": len(tasks), "horizon": HORIZON,
                   "arms": ["carrier"], "threshold": "predict > steps*step_cost/meal"},
        "cells": cells,
        "pooled": {"max_ratio_median": med, "share_max_ratio_ge_1": share_ge1,
                   "n_lives": len(res)},
        "verdict": {"H4": bool(h4)},
        "seconds": round(time.time() - t0, 1),
    }
    with open(out_path, "w", encoding="utf-8") as fh:
        json.dump(out, fh, indent=1)

    for band, c in cells.items():
        print(band, "max_ratio_med", round(c["max_ratio_median"], 4),
              "p10/50/90", [round(x, 3) for x in c["max_ratio_p10_p50_p90"]],
              "share>=1", round(c["share_max_ratio_ge_1"], 4),
              "maxpred_med", round(c["max_predict_median"], 4),
              "tau_med", round(c["median_tau_median"], 3),
              "undefined", c["n_undefined_tau_total"])
    print("pooled", out["pooled"], out["verdict"], "seconds", out["seconds"])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
