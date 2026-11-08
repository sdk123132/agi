"""docs/350 remote: paired within-block verdict on P3 vs P0.

Two blocks x 16 seeds x 4 scales x 2 policies = 256 lives, paired at (seed, scale).

output: results/p3_within_block_20261109.json
"""
from __future__ import annotations

import dataclasses
import json
import os
import sys
import time
from multiprocessing import Pool

import numpy as np

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, "scripts"))
sys.path.insert(0, os.path.join(ROOT, "src"))

from scripts.curiosity_exploration import CuriosityAgent
from scripts.l2real_neural_transfer import HORIZON, THETA
from viability_agi.environment import ViabilityEnv
from viability_agi.perturbations import transfer_world

FAMILY = "sparse_short6"
BLOCKS = {"B40": 949_140, "B60": 949_160}
N = 16
SCALES = [0.6, 0.8, 1.0, 1.2]
POL = {"P0": False, "P3": True}


def life(args):
    nm, seed, scale = args
    cfg = transfer_world(FAMILY, seed)
    cfg = dataclasses.replace(cfg, initial_energy=cfg.initial_energy * scale)
    agent = CuriosityAgent(cfg, theta=dict(THETA), sense_prior=4.0, mark_mode="lo",
                           plan=True, plan_min_lo=True, plan_full_lo=POL[nm])
    agent.reset()
    env = ViabilityEnv(cfg)
    obs = env.reset()
    steps = 0
    for _ in range(HORIZON):
        if not obs.alive:
            break
        a = agent.act(obs)
        r = env.step(a)
        agent.learn_step(a, r.info, r.observation)
        obs = r.observation
        steps += 1
    return {"policy": nm, "seed": seed, "scale": scale, "alive": int(steps >= HORIZON)}


def main() -> int:
    out_path = os.path.join(ROOT, "results", "p3_within_block_20261109.json")
    if os.path.exists(out_path):
        print("REFUSING to overwrite", out_path)
        return 2
    t0 = time.time()
    tasks = [(nm, base + i, sc) for base in BLOCKS.values()
             for i in range(N) for sc in SCALES for nm in POL]
    print("lives", len(tasks), flush=True)
    with Pool(int(os.environ.get("AXIS_WORKERS", "6"))) as pool:
        rows = pool.map(life, tasks, chunksize=8)

    idx = {(r["policy"], r["seed"], r["scale"]): r["alive"] for r in rows}
    out = {"registry": "docs/350", "blocks": {}, "lives": len(tasks)}
    all_pairs = []
    for tag, base in BLOCKS.items():
        seeds = [base + i for i in range(N)]
        d_scales = {}
        pairs = []
        for sc in SCALES:
            d = [idx[("P3", s, sc)] - idx[("P0", s, sc)] for s in seeds]
            pairs += d
            d_scales[str(sc)] = float(np.mean(d))
        out["blocks"][tag] = {"delta_scales": d_scales,
                              "delta_block": float(np.mean(pairs)),
                              "pairs": len(pairs)}
        all_pairs += pairs

    all_pairs = np.array(all_pairs)
    rng = np.random.default_rng(20261109)
    boots = all_pairs[rng.integers(0, len(all_pairs), size=(2000, len(all_pairs)))].mean(axis=1)
    ci = [float(np.quantile(boots, 0.025)), float(np.quantile(boots, 0.975))]
    out["delta_all"] = float(all_pairs.mean())
    out["ci"] = ci
    out["verdict"] = {
        "W1_same_direction": bool(out["blocks"]["B40"]["delta_block"] > 0
                                  and out["blocks"]["B60"]["delta_block"] > 0),
        "W2_magnitude": bool(out["delta_all"] >= 0.05),
        "W3_ci_excludes_zero": bool(ci[0] > 0 or ci[1] < 0),
        "W4_scale_majority": bool(all(
            sum(1 for v in b["delta_scales"].values() if v > 0) >= 3
            for b in out["blocks"].values())),
    }
    out["seconds"] = round(time.time() - t0, 1)
    with open(out_path, "w", encoding="utf-8") as fh:
        json.dump(out, fh)
    for tag, b in out["blocks"].items():
        print(tag, "delta %.3f scales %s" % (b["delta_block"],
                                             {k: round(v, 3) for k, v in b["delta_scales"].items()}))
    print("all delta %.3f ci %s" % (out["delta_all"], [round(x, 3) for x in ci]))
    print("verdict", out["verdict"], "seconds", out["seconds"])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
