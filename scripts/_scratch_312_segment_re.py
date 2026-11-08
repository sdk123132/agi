"""docs/312: does W3|sparse_short6's E2 survive when bands are split into 8 segments?

8 segments x 50 seeds (4 inside 949100-949299, 4 inside 949600-949799), 3 arms.
Frozen: R1 = at least 5/8 segments with E2 > 0; R2 = segment-mean E2 >= +1.0 and the
cluster-bootstrap 95% CI lower bound > 0 (2000 resamples of the 8 segments).

output: results/segment_random_effect_20261108.json  (refuses to overwrite)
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

WIRING = "W3"
FAMILY = "sparse_short6"
SEGMENTS = [(949100 + 50 * i, 50) for i in range(4)] + [(949600 + 50 * i, 50) for i in range(4)]


def raw_output(theta, x):
    w1, b1, w2, b2, w3, b3 = _unpack(theta)
    h1 = np.tanh(w1 @ x + b1)
    h2 = np.tanh(w2 @ h1 + b2)
    return float(w3 @ h2 + b3[0])


def make_hook(carrier, neutral, box):
    def hook(new_cells, steps, dist, agent, energy):
        x = features(new_cells, steps, dist, agent, energy)
        box["x"] = x
        box["hit"] = True
        z = 0.0 if neutral else raw_output(carrier.theta, x)
        h = float(new_cells) * float(agent.rho_hat())
        return h * math.exp(z)

    return hook


def run_life(carrier, cfg, neutral=False, learn=True):
    box = {}
    hook = make_hook(carrier, neutral, box)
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
    return {"alive": 1 if steps >= HORIZON else 0,
            "meals50": float(meals50 if meals50 is not None else agent.census.get("forage", 0))}


def task(args):
    seed, arm, snapshot = args
    cfg = transfer_world(FAMILY, seed)
    if arm == "transfer":
        return run_life(NeuralCarrier.from_snapshot(snapshot, lr=0.01), cfg, False, True)
    if arm == "scratch":
        return run_life(NeuralCarrier(seed=7, lr=0.01), cfg, False, True)
    return run_life(NeuralCarrier.from_snapshot(snapshot, lr=0.0), cfg, True, False)


def main() -> int:
    out_path = "results/segment_random_effect_20261108.json"
    if os.path.exists(out_path):
        print("REFUSING to overwrite", out_path)
        return 2
    t0 = time.time()
    snapshot = train_source().snapshot()
    print("source trained", flush=True)

    tasks, idx = [], []
    for si, (base, n) in enumerate(SEGMENTS):
        for arm in ("transfer", "scratch", "neutral"):
            s = len(tasks)
            tasks += [(base + i, arm, snapshot) for i in range(n)]
            idx.append((si, arm, s))
    print("lives", len(tasks), flush=True)
    with Pool(int(os.environ.get("SEG_WORKERS", "6"))) as pool:
        res = pool.map(task, tasks, chunksize=32)

    seg = {}
    for si, arm, s in idx:
        base, n = SEGMENTS[si]
        seg.setdefault(si, {})[arm] = res[s:s + n]

    rows = []
    for si, arms in sorted(seg.items()):
        tr, sc, ne = arms["transfer"], arms["scratch"], arms["neutral"]
        e1 = (np.mean([r["alive"] for r in tr]) - np.mean([r["alive"] for r in sc])) * 100
        e2 = float(np.mean([r["meals50"] for r in tr]) - np.mean([r["meals50"] for r in sc]))
        e3 = (np.mean([r["alive"] for r in tr]) - np.mean([r["alive"] for r in ne])) * 100
        rows.append({"segment": si, "base": SEGMENTS[si][0], "n": SEGMENTS[si][1],
                     "E1_pp": float(e1), "E2": e2, "E3_pp": float(e3)})

    e2s = np.array([r["E2"] for r in rows])
    rng = np.random.default_rng(20261108)
    boots = e2s[rng.integers(0, len(e2s), size=(2000, len(e2s)))].mean(axis=1)
    ci = [float(np.quantile(boots, 0.025)), float(np.quantile(boots, 0.975))]
    r1 = int((e2s > 0).sum()) >= 5
    r2 = bool(e2s.mean() >= 1.0 and ci[0] > 0)

    out = {"registry": "docs/312",
           "design": {"wiring": WIRING, "family": FAMILY,
                      "segments": [[b, n] for b, n in SEGMENTS], "arms": ["transfer", "scratch", "neutral"],
                      "lives": len(tasks), "horizon": HORIZON},
           "segments": rows,
           "summary": {"E2_mean": float(e2s.mean()), "E2_seg_ci": ci,
                       "segments_positive": int((e2s > 0).sum()), "n_segments": len(e2s),
                       "E1_mean_pp": float(np.mean([r["E1_pp"] for r in rows])),
                       "E3_mean_pp": float(np.mean([r["E3_pp"] for r in rows]))},
           "verdict": {"R1": bool(r1), "R2": r2, "survives": bool(r1 and r2)},
           "seconds": round(time.time() - t0, 1)}
    with open(out_path, "w", encoding="utf-8") as fh:
        json.dump(out, fh, indent=1)

    for r in rows:
        print("seg", r["segment"], r["base"], "n", r["n"], "E1", round(r["E1_pp"], 2),
              "E2", round(r["E2"], 3), "E3", round(r["E3_pp"], 2))
    print("summary", out["summary"], out["verdict"], "seconds", out["seconds"])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
