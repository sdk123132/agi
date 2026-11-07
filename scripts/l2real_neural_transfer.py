"""docs/193 judge: transfer the 1825-param carrier from a source family to targets.

Supersedes docs/180 section 2 on two points only (docs/192 Q1/Q2 approved 2026-11-07):
  * the training window is established only when `pending` is empty, so the
    carrier is actually trained (docs/187 found train_step fired 0 times);
  * the window is W=5 instead of 20, so a life yields ~30-55 updates instead of ~7.
Everything else (horizon, arms, families, bands, theta, lr, criteria) is unchanged.

Enforces the docs/121 §4 cooling rule in code: refuses to run before
2026-11-08 09:00 (docs/193 registration + 24h) unless L2_FORCE=1 is set.
"""
from __future__ import annotations

import json
import os
import sys
import time
from datetime import datetime
from multiprocessing import Pool

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "src"))

from scripts.curiosity_exploration import CuriosityAgent, N_CELLS
from scripts.neural_carrier import NeuralCarrier, n_params
from viability_agi.environment import ViabilityEnv
from viability_agi.perturbations import transfer_world

HORIZON = 300
W = 5                       # training window (docs/193: was 20)
THETA = {"sweep_cutoff": 0.95, "top_k_frontier": 12,
         "field_ratio_cap": 5.0, "cal_prior_w": 30.0, "forage_est": 1.05}
SOURCE_FAMILY = "sparse_mid6"
SOURCE_BASE = 950_100
SOURCE_LIVES = 60
TARGET_FAMILIES = ["sense_long", "sparse_short6"]
BANDS = {"A": 949_100, "B": 949_600}
N = 200
ARMS = ["transfer", "scratch", "null"]
EARLIEST = datetime(2026, 11, 8, 9, 0)


def features(new_cells, steps, dist, agent, energy) -> np.ndarray:
    n_res = max(1, getattr(agent, "n_resources", 1))
    return np.array([
        (HORIZON - agent.t) / HORIZON,
        max(0.0, energy) / 100.0,
        np.log1p(len(agent.frontier)),
        agent.rho_hat() * 100.0,
        new_cells / 50.0,
        steps / 20.0,
        agent.discovered / n_res,
        agent.meal / max(1e-6, agent.step_cost),
        agent.sigma,
        agent.sense_lo / 8.0,
        len(agent.obs_cells) / N_CELLS,
        1.0,
    ], dtype=float)


def make_hook(carrier: NeuralCarrier, box: dict):
    def hook(new_cells, steps, dist, agent, energy):
        x = features(new_cells, steps, dist, agent, energy)
        box["x"] = x
        box["hit"] = True
        return carrier.predict(x)
    return hook


def run_life(carrier: NeuralCarrier, cfg, learn: bool):
    box = {}
    hook = make_hook(carrier, box)
    agent = CuriosityAgent(cfg, plan=True, theta=dict(THETA), sense_prior=4.0,
                           mark_mode="lo", plan_min_lo=True, frontier_value_hook=hook)
    agent.reset()
    env = ViabilityEnv(cfg)
    obs = env.reset()
    steps = 0
    pending = None
    meals_first50 = None
    for t in range(HORIZON):
        if not obs.alive:
            break
        a = agent.act(obs)
        r = env.step(a)
        agent.learn_step(a, r.info, r.observation)
        obs = r.observation
        steps += 1
        meals = agent.census.get("forage", 0)
        if box.pop("hit", False) and pending is None:      # docs/193: only open a window when empty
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
            "meals_total": float(agent.census.get("forage", 0))}


def train_source():
    carrier = NeuralCarrier(seed=11, lr=0.01)
    for i in range(SOURCE_LIVES):
        cfg = transfer_world(SOURCE_FAMILY, SOURCE_BASE + i)
        run_life(carrier, cfg, learn=True)
    return carrier


def run_target(task):
    arm, family, seed, snapshot = task
    if arm == "transfer":
        carrier = NeuralCarrier.from_snapshot(snapshot, lr=0.01)
        learn = True
    elif arm == "scratch":
        carrier = NeuralCarrier(seed=7, lr=0.01)
        learn = True
    else:
        carrier = NeuralCarrier(seed=7, lr=0.0)
        learn = False
    cfg = transfer_world(family, seed)
    return run_life(carrier, cfg, learn=learn)


def paired(a, b):
    d = np.asarray(a, dtype=float) - np.asarray(b, dtype=float)
    rng = np.random.default_rng(20261107)
    idx = rng.integers(0, len(d), size=(20000, len(d)))
    means = d[idx].mean(axis=1)
    return {"delta": float(np.mean(a) - np.mean(b)),
            "ci": [float(np.quantile(means, 0.025)), float(np.quantile(means, 0.975))]}


def main() -> int:
    if datetime.now() < EARLIEST and os.environ.get("L2_FORCE") != "1":
        print("cooling: registered 2026-11-07 09:00 (docs/193), earliest execution %s. "
              "Set L2_FORCE=1 only after the cooling period."
              % EARLIEST.isoformat(sep=" "), flush=True)
        return 3

    workers = int(os.environ.get("RADIUS_WORKERS", "6"))
    t0 = time.time()
    carrier = train_source()
    snapshot = carrier.snapshot()
    print("source trained: params=%d lives=%d" % (n_params(), SOURCE_LIVES), flush=True)

    tasks, index = [], []
    for band, base in BANDS.items():
        for family in TARGET_FAMILIES:
            for arm in ARMS:
                start = len(tasks)
                tasks += [(arm, family, base + i, snapshot) for i in range(N)]
                index.append((band, family, arm, start))
    print("target episodes", len(tasks), flush=True)
    with Pool(workers) as pool:
        res = pool.map(run_target, tasks, chunksize=32)

    out = {"horizon": HORIZON, "window": W, "theta": THETA, "n": N,
           "source": {"family": SOURCE_FAMILY, "lives": SOURCE_LIVES,
                      "params": n_params()},
           "targets": {}, "verdict": {}}
    for band, family, arm, start in index:
        rows = res[start:start + N]
        blk = out["targets"].setdefault(family, {}).setdefault(band, {}).setdefault(arm, {})
        blk.update({"alive": float(np.mean([r["steps"] >= HORIZON for r in rows])),
                    "mean_steps": float(np.mean([r["steps"] for r in rows])),
                    "meals_first50": float(np.mean([r["meals_first50"] for r in rows])),
                    "meals_total": float(np.mean([r["meals_total"] for r in rows])),
                    "steps": [r["steps"] for r in rows],
                    "first50": [r["meals_first50"] for r in rows]})

    e1, e2, e3 = {}, {}, {}
    for family in TARGET_FAMILIES:
        for band in BANDS:
            b = out["targets"][family][band]
            e1[f"{family}|{band}"] = {
                "transfer_minus_scratch_pp": (b["transfer"]["alive"] - b["scratch"]["alive"]) * 100}
            d50 = paired(b["transfer"]["first50"], b["scratch"]["first50"])
            e2[f"{family}|{band}"] = {"delta_meals_first50": d50["delta"], "ci": d50["ci"]}
            e3[f"{family}|{band}"] = {
                "transfer_minus_null_pp": (b["transfer"]["alive"] - b["null"]["alive"]) * 100}

    e1_ok = [k for k, v in e1.items() if v["transfer_minus_scratch_pp"] >= 0.0]
    e2_ok = [k for k, v in e2.items() if v["delta_meals_first50"] >= 1.0]
    e3_ok = [k for k, v in e3.items() if v["transfer_minus_null_pp"] >= 2.0]
    out["verdict"] = {"E1_cells_ge_0": e1_ok, "E2_cells_ge_1meal": e2_ok,
                      "E3_cells_ge_2pp": e3_ok,
                      "close_organization": bool(len(e1_ok) == 0 and len(e2_ok) == 0),
                      "wall_seconds": round(time.time() - t0, 1)}
    out["criteria"] = {"E1": e1, "E2": e2, "E3": e3}

    for k in ("E1", "E2", "E3"):
        print(k, json.dumps(out["criteria"][k], ensure_ascii=False)[:600], flush=True)
    print("VERDICT", json.dumps(out["verdict"], ensure_ascii=False), flush=True)

    with open("results/l2real_neural_transfer.json", "w", encoding="utf-8") as fh:
        json.dump(out, fh, indent=1)
    print("wrote results/l2real_neural_transfer.json")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
