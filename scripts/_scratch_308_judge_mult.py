"""docs/308: C judgment - transfer test on the two ACTIVE multiplicative wirings.

Wiring W2: h*(1+tanh(z));  W3: h*exp(z);  h = new_cells*rho_hat.
Arms: transfer (snapshot, lr .01), scratch (seed 7, lr .01), neutral (z==0, hand-written, no training).
Frozen: 2 wirings x 2 families x 2 bands x 200 seeds; E1/E2/E3 exactly as docs/193.
A cell is VOID if transfer-vs-neutral action divergence < 0.10.

output: results/l2_mult_wiring_judge_20261108.json  (refuses to overwrite)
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

WIRINGS = ["W2", "W3"]
FAMILIES = ["sense_long", "sparse_short6"]
BANDS = {"A": 949_100, "B": 949_600}
N = 200


def raw_output(theta, x) -> float:
    w1, b1, w2, b2, w3, b3 = _unpack(theta)
    h1 = np.tanh(w1 @ x + b1)
    h2 = np.tanh(w2 @ h1 + b2)
    return float(w3 @ h2 + b3[0])


def make_hook(wiring, carrier, neutral, box):
    def hook(new_cells, steps, dist, agent, energy):
        x = features(new_cells, steps, dist, agent, energy)
        box["x"] = x
        box["hit"] = True
        z = 0.0 if neutral else raw_output(carrier.theta, x)
        h = float(new_cells) * float(agent.rho_hat())
        return h * (1.0 + math.tanh(z)) if wiring == "W2" else h * math.exp(z)

    return hook


def _act_key(a):
    return (a.kind.value, round(float(getattr(a, "x", getattr(a, "tx", 0.0))), 4),
            round(float(getattr(a, "y", getattr(a, "ty", 0.0))), 4))


def run_life(wiring, carrier, cfg, neutral=False, learn=True, want_actions=False):
    box = {}
    hook = make_hook(wiring, carrier, neutral, box)
    agent = CuriosityAgent(cfg, plan=True, theta=dict(THETA), sense_prior=4.0,
                           mark_mode="lo", plan_min_lo=True, frontier_value_hook=hook)
    agent.reset()
    env = ViabilityEnv(cfg)
    obs = env.reset()
    steps, pending, meals50 = 0, None, None
    acts = [] if want_actions else None
    for _ in range(HORIZON):
        if not obs.alive:
            break
        a = agent.act(obs)
        if want_actions:
            acts.append(_act_key(a))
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
            "meals50": float(meals50 if meals50 is not None else agent.census.get("forage", 0)),
            "actions": acts}


def first_div(a, b):
    for i, (x, y) in enumerate(zip(a, b)):
        if x != y:
            return i
    if len(a) != len(b):
        return min(len(a), len(b))
    return None


def task_pair(args):
    wiring, family, seed, snapshot = args
    cfg_tr = transfer_world(family, seed)
    cfg_ne = transfer_world(family, seed)
    tr = run_life(wiring, NeuralCarrier.from_snapshot(snapshot, lr=0.01), cfg_tr,
                  neutral=False, learn=True, want_actions=True)
    ne = run_life(wiring, NeuralCarrier.from_snapshot(snapshot, lr=0.0), cfg_ne,
                  neutral=True, learn=False, want_actions=True)
    d = first_div(tr["actions"], ne["actions"])
    return {"tr_steps": tr["steps"], "tr_meals50": tr["meals50"], "tr_alive": tr["steps"] >= HORIZON,
            "ne_steps": ne["steps"], "ne_meals50": ne["meals50"], "ne_alive": ne["steps"] >= HORIZON,
            "div": d is not None}


def task_scratch(args):
    wiring, family, seed = args
    r = run_life(wiring, NeuralCarrier(seed=7, lr=0.01), transfer_world(family, seed),
                 neutral=False, learn=True)
    return {"sc_steps": r["steps"], "sc_meals50": r["meals50"], "sc_alive": r["steps"] >= HORIZON}


def paired_ci(a, b):
    d = np.asarray(a, float) - np.asarray(b, float)
    rng = np.random.default_rng(20261108)
    idx = rng.integers(0, len(d), size=(20000, len(d)))
    means = d[idx].mean(axis=1)
    return {"delta": float(d.mean()),
            "ci": [float(np.quantile(means, 0.025)), float(np.quantile(means, 0.975))]}


def main() -> int:
    out_path = "results/l2_mult_wiring_judge_20261108.json"
    if os.path.exists(out_path):
        print("REFUSING to overwrite", out_path)
        return 2
    t0 = time.time()
    snapshot = train_source().snapshot()
    print("source trained", flush=True)

    pair_tasks, pair_idx = [], []
    scratch_tasks, scratch_idx = [], []
    for wiring in WIRINGS:
        for family in FAMILIES:
            for band, base in BANDS.items():
                s = len(pair_tasks)
                pair_tasks += [(wiring, family, base + i, snapshot) for i in range(N)]
                pair_idx.append((wiring, family, band, s))
                s2 = len(scratch_tasks)
                scratch_tasks += [(wiring, family, base + i) for i in range(N)]
                scratch_idx.append((wiring, family, band, s2))
    total = 2 * len(pair_tasks) + len(scratch_tasks)
    print("lives", total, flush=True)

    with Pool(int(os.environ.get("JUDGE_WORKERS", "6"))) as pool:
        pr = pool.map(task_pair, pair_tasks, chunksize=8)
        sr = pool.map(task_scratch, scratch_tasks, chunksize=16)

    cells = {}
    for (wiring, family, band, start), (_, _, _, sstart) in zip(pair_idx, scratch_idx):
        p = pr[start:start + N]
        s = sr[sstart:sstart + N]
        e1 = (np.mean([x["tr_alive"] for x in p]) - np.mean([x["sc_alive"] for x in s])) * 100
        e2 = paired_ci([x["tr_meals50"] for x in p], [x["sc_meals50"] for x in s])
        e3 = (np.mean([x["tr_alive"] for x in p]) - np.mean([x["ne_alive"] for x in p])) * 100
        div = float(np.mean([x["div"] for x in p]))
        cells[f"{wiring}|{family}|{band}"] = {
            "n": N, "E1_pp": float(e1), "E2": e2, "E3_pp": float(e3),
            "divergence_transfer_vs_neutral": div,
            "void": div < 0.10,
            "alive_transfer": float(np.mean([x["tr_alive"] for x in p])),
            "alive_scratch": float(np.mean([x["sc_alive"] for x in s])),
            "alive_neutral": float(np.mean([x["ne_alive"] for x in p])),
        }

    verdict = {}
    for wiring in WIRINGS:
        ks = [k for k in cells if k.startswith(wiring + "|") and not cells[k]["void"]]
        e1_all_neg = all(cells[k]["E1_pp"] < 0 for k in ks)
        e2_all_lt1 = all(cells[k]["E2"]["delta"] < 1.0 for k in ks)
        verdict[wiring] = {"cells_used": len(ks), "E1_all_neg": e1_all_neg,
                           "E2_all_lt_1": e2_all_lt1,
                           "close": bool(e1_all_neg and e2_all_lt1)}

    out = {"registry": "docs/308",
           "design": {"wirings": WIRINGS, "families": FAMILIES, "bands": list(BANDS.values()),
                      "n": N, "arms": ["transfer", "scratch", "neutral"],
                      "lives": total, "horizon": HORIZON, "window": W},
           "criteria": {"E2_threshold": 1.0, "E3_threshold": 2.0, "void_divergence": 0.10},
           "cells": cells, "verdict": verdict, "seconds": round(time.time() - t0, 1)}
    with open(out_path, "w", encoding="utf-8") as fh:
        json.dump(out, fh, indent=1)

    for k, c in cells.items():
        print(k, "E1", round(c["E1_pp"], 2), "E2", round(c["E2"]["delta"], 3),
              "E3", round(c["E3_pp"], 2), "div", round(c["divergence_transfer_vs_neutral"], 3),
              "VOID" if c["void"] else "")
    print("verdict", verdict, "seconds", out["seconds"])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
