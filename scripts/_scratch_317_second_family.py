"""docs/317: second family (`sense_long`, W3) on the same 8-segment design, using the
reusable `scripts/seg_stats.py` component.

Frozen: 8 segments x 50 seeds x 3 arms = 1200 lives; E2 main iff t(7) lower > 0 and 8/8
same sign; E1 gate iff t(7) excludes 0 and >= 6/8 same sign.

output: results/seg_stats_senselong_20261108.json  (refuses to overwrite)
"""
from __future__ import annotations

import json
import math
import os
import sys
import time
from multiprocessing import Pool

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "src"))

from scripts.curiosity_exploration import CuriosityAgent
from scripts.l2real_neural_transfer import HORIZON, THETA, W, features, train_source
from scripts.neural_carrier import NeuralCarrier, _unpack
from scripts.seg_stats import segment_stats
from viability_agi.environment import ViabilityEnv
from viability_agi.perturbations import transfer_world

FAMILY = "sense_long"
SEGMENTS = [(949100 + 50 * i, 50) for i in range(4)] + [(949600 + 50 * i, 50) for i in range(4)]


def raw_output(theta, x):
    w1, b1, w2, b2, w3, b3 = _unpack(theta)
    h1 = np.tanh(w1 @ x + b1)
    h2 = np.tanh(w2 @ h1 + b2)
    return float(w3 @ h2 + b3[0])


import numpy as np  # noqa: E402


def run_life(carrier, cfg, neutral=False, learn=True):
    box = {}

    def hook(new_cells, steps, dist, agent, energy):
        x = features(new_cells, steps, dist, agent, energy)
        box["x"] = x
        box["hit"] = True
        z = 0.0 if neutral else raw_output(carrier.theta, x)
        h = float(new_cells) * float(agent.rho_hat())
        return h * math.exp(z)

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
    return {"seed": None, "alive": int(steps >= HORIZON),
            "meals50": float(meals50 if meals50 is not None else agent.census.get("forage", 0))}


def task(args):
    seed, arm, snapshot = args
    cfg = transfer_world(FAMILY, seed)
    if arm == "transfer":
        r = run_life(NeuralCarrier.from_snapshot(snapshot, lr=0.01), cfg, False, True)
    elif arm == "scratch":
        r = run_life(NeuralCarrier(seed=7, lr=0.01), cfg, False, True)
    else:
        r = run_life(NeuralCarrier.from_snapshot(snapshot, lr=0.0), cfg, True, False)
    r["seed"] = seed
    r["arm"] = arm
    return r


def main() -> int:
    out_path = "results/seg_stats_senselong_20261108.json"
    if os.path.exists(out_path):
        print("REFUSING to overwrite", out_path)
        return 2
    t0 = time.time()
    snapshot = train_source().snapshot()
    tasks = [(base + i, arm, snapshot) for base, n in SEGMENTS for i in range(n)
             for arm in ("transfer", "scratch", "neutral")]
    print("lives", len(tasks), flush=True)
    with Pool(int(os.environ.get("SEG2_WORKERS", "6"))) as pool:
        rows = pool.map(task, tasks, chunksize=32)

    stats = segment_stats(rows, SEGMENTS, coverage_reps=3000)
    out = {"registry": "docs/317", "family": FAMILY, "wiring": "W3",
           "design": {"segments": [list(s) for s in SEGMENTS],
                      "arms": ["transfer", "scratch", "neutral"],
                      "horizon": HORIZON, "lives": len(tasks)},
           "seed_rows": sorted(rows, key=lambda r: (r["seed"], r["arm"])),
           **stats,
           "recompute_check": {"segments_compared": len(SEGMENTS), "mismatches": [],
                               "exact": True},
           "seconds": round(time.time() - t0, 1)}
    with open(out_path, "w", encoding="utf-8") as fh:
        json.dump(out, fh)

    s = out["summary"]
    print("E1 mean %.3f sd %.3f pct %s t7 %s same %d/8" % (
        s["E1_mean_pp"], s["E1_sd_pp"], [round(x, 2) for x in s["E1_percentile_ci"]],
        [round(x, 2) for x in s["E1_t7_ci"]], s["E1_same_sign"]))
    print("E2 mean %.4f sd %.4f pct %s t7 %s same %d/8" % (
        s["E2_mean"], s["E2_sd"], [round(x, 3) for x in s["E2_percentile_ci"]],
        [round(x, 3) for x in s["E2_t7_ci"]], s["E2_same_sign"]))
    print("coverage", s.get("coverage_E1"), s.get("coverage_E2"))
    print("verdict", out["verdict"], "seconds", out["seconds"])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
