"""docs/306: which carrier wiring can actually change the action in sense_long?

Same trained snapshot, three wirings, each against its own neutral (z == 0, which is
bit-identical to the hand-written frontier term):
  W1 additive   : predict
  W2 mult-tanh  : new_cells*rho_hat*(1+tanh(z))
  W3 mult-exp   : new_cells*rho_hat*exp(z)

Frozen: sense_long, 2 bands x 40 seeds, 6 arms = 480 lives. A wiring is ACTIVE iff
on-vs-neutral divergence >= 0.10 in BOTH bands.

output: results/wiring_engagement_20261108.json  (refuses to overwrite)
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

FAMILY = "sense_long"
BANDS = {"A": 949_100, "B": 949_600}
N = 40
WIRINGS = ["W1_additive", "W2_mult_tanh", "W3_mult_exp"]


def raw_output(carrier: NeuralCarrier, x) -> float:
    w1, b1, w2, b2, w3, b3 = _unpack(carrier.theta)
    h1 = np.tanh(w1 @ x + b1)
    h2 = np.tanh(w2 @ h1 + b2)
    return float(w3 @ h2 + b3[0])


def make_hook(wiring: str, carrier, neutral: bool, box):
    def hook(new_cells, steps, dist, agent, energy):
        x = features(new_cells, steps, dist, agent, energy)
        box["x"] = x
        box["hit"] = True
        z = 0.0 if neutral else raw_output(carrier, x)
        if wiring == "W1_additive":
            return z
        h = float(new_cells) * float(agent.rho_hat())
        if wiring == "W2_mult_tanh":
            return h * (1.0 + math.tanh(z))
        return h * math.exp(z)

    return hook


def _act_key(a):
    return (a.kind.value, round(float(getattr(a, "x", getattr(a, "tx", 0.0))), 4),
            round(float(getattr(a, "y", getattr(a, "ty", 0.0))), 4))


def run_life(wiring: str, carrier, cfg, neutral: bool):
    box = {}
    hook = make_hook(wiring, carrier, neutral, box)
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
            if not neutral:
                carrier.train_step(pending[0], meals - pending[2], W)
            pending = None
        if steps == 50:
            meals50 = meals
    return {"steps": steps,
            "meals_first50": float(meals50 if meals50 is not None else agent.census.get("forage", 0)),
            "actions": actions,
            "plan_frontier": int(agent.census.get("plan_frontier", 0))}


def run_task(task):
    wiring, neutral, seed, snapshot, lr = task
    carrier = NeuralCarrier.from_snapshot(snapshot, lr=lr)
    return run_life(wiring, carrier, transfer_world(FAMILY, seed), neutral)


def first_div(a, b):
    for i, (x, y) in enumerate(zip(a, b)):
        if x != y:
            return i
    if len(a) != len(b):
        return min(len(a), len(b))
    return None


def main() -> int:
    out_path = "results/wiring_engagement_20261108.json"
    if os.path.exists(out_path):
        print("REFUSING to overwrite", out_path)
        return 2

    t0 = time.time()
    snapshot = train_source().snapshot()
    tasks, index = [], []
    for band, base in BANDS.items():
        for wiring in WIRINGS:
            for neutral in (False, True):
                start = len(tasks)
                lr = 0.0 if neutral else 0.01
                tasks += [(wiring, neutral, base + i, snapshot, lr) for i in range(N)]
                index.append((band, wiring, neutral, start))
    print("lives", len(tasks), flush=True)
    with Pool(int(os.environ.get("WIRING_WORKERS", "6"))) as pool:
        res = pool.map(run_task, tasks, chunksize=16)

    cells = {}
    for band, wiring, neutral, start in index:
        cells.setdefault(band, {}).setdefault(wiring, {})["neutral" if neutral else "on"] = \
            res[start:start + N]

    out_cells, verdict = {}, {}
    for band, wirings in cells.items():
        out_cells[band] = {}
        for wiring, arms in wirings.items():
            on, neu = arms["on"], arms["neutral"]
            divs = [first_div(a["actions"], b["actions"]) for a, b in zip(on, neu)]
            rate = sum(x is not None for x in divs) / N
            out_cells[band][wiring] = {
                "n": N,
                "divergence_rate": rate,
                "diverged": sum(x is not None for x in divs),
                "first_div_median": float(np.median([x for x in divs if x is not None]))
                if any(x is not None for x in divs) else None,
                "plan_frontier_positive_on": sum(r["plan_frontier"] > 0 for r in on) / N,
                "plan_frontier_positive_neutral": sum(r["plan_frontier"] > 0 for r in neu) / N,
                "delta_meals_on_minus_neutral": float(np.mean([r["meals_first50"] for r in on])
                                                      - np.mean([r["meals_first50"] for r in neu])),
            }

    for wiring in WIRINGS:
        rates = [out_cells[b][wiring]["divergence_rate"] for b in BANDS]
        verdict[wiring] = {"active": all(r >= 0.10 for r in rates),
                           "rates": rates,
                           "mean_rate": float(np.mean(rates))}

    out = {
        "registry": "docs/306",
        "design": {"family": FAMILY, "bands": list(BANDS.values()), "n": N,
                   "wirings": WIRINGS, "lives": len(tasks), "horizon": HORIZON},
        "cells": out_cells,
        "verdict": verdict,
        "seconds": round(time.time() - t0, 1),
    }
    with open(out_path, "w", encoding="utf-8") as fh:
        json.dump(out, fh, indent=1)

    for band, w in out_cells.items():
        for wiring, c in w.items():
            print(band, wiring, "div", round(c["divergence_rate"], 3),
                  "dmeals", round(c["delta_meals_on_minus_neutral"], 3),
                  "pf(on/neu)", round(c["plan_frontier_positive_on"], 2),
                  round(c["plan_frontier_positive_neutral"], 2))
    print("verdict", verdict, "seconds", out["seconds"])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
