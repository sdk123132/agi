"""docs/361 remote: high-power paired test of the only lever that ever pointed positive.

P3 = plan_full_lo=True. Four earlier runs all positive (+0.203/+0.023/+0.125/+0.039)
but never resolvable at the sample sizes used. This run doubles the pairs:
2 disjoint blocks x 32 seeds x 4 scales x 2 arms = 512 lives (256 pairs/block).

output: results/p3_highpower_20261109.json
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
BLOCKS = {"C1": 949_140, "C2": 949_180}
N = 32
SCALES = [0.6, 0.8, 1.0, 1.2]
ARMS = {"P0": False, "P3": True}


def life(args):
    arm, seed, scale = args
    cfg = transfer_world(FAMILY, seed)
    cfg = dataclasses.replace(cfg, initial_energy=cfg.initial_energy * scale)
    agent = CuriosityAgent(cfg, theta=dict(THETA), sense_prior=4.0, mark_mode="lo",
                           plan=True, plan_min_lo=True, plan_full_lo=ARMS[arm])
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
    return {"arm": arm, "seed": seed, "scale": scale, "block": None,
            "alive": int(steps >= HORIZON)}


def main() -> int:
    out_path = os.path.join(ROOT, "results", "p3_highpower_20261109.json")
    if os.path.exists(out_path):
        print("REFUSING to overwrite", out_path)
        return 2
    t0 = time.time()
    tasks = [(arm, base + i, sc) for base in BLOCKS.values()
             for i in range(N) for sc in SCALES for arm in ARMS]
    print("lives", len(tasks), flush=True)
    with Pool(int(os.environ.get("AXIS_WORKERS", "6"))) as pool:
        rows = pool.map(life, tasks, chunksize=16)

    idx = {(r["arm"], r["seed"], r["scale"]): r["alive"] for r in rows}
    out = {"registry": "docs/361", "blocks": {}, "lives": len(tasks)}
    allp = []
    for tag, base in BLOCKS.items():
        pairs = [idx[("P3", base + i, sc)] - idx[("P0", base + i, sc)]
                 for i in range(N) for sc in SCALES]
        out["blocks"][tag] = {"delta": float(np.mean(pairs)), "pairs": len(pairs),
                              "p0": float(np.mean([idx[("P0", base + i, sc)]
                                                   for i in range(N) for sc in SCALES])),
                              "p3": float(np.mean([idx[("P3", base + i, sc)]
                                                   for i in range(N) for sc in SCALES]))}
        allp += pairs
    a = np.array(allp)
    rng = np.random.default_rng(20261109)
    boots = a[rng.integers(0, len(a), size=(4000, len(a)))].mean(axis=1)
    ci = [float(np.quantile(boots, 0.025)), float(np.quantile(boots, 0.975))]
    out["delta"] = float(a.mean())
    out["ci"] = ci
    out["pairs"] = len(a)
    out["verdict"] = {"same_direction": bool(all(v["delta"] > 0 for v in out["blocks"].values())),
                      "adoptable": bool(a.mean() > 0 and ci[0] > 0),
                      "magnitude_0.05": bool(a.mean() >= 0.05)}
    out["seed_rows"] = sorted(rows, key=lambda r: (r["seed"], r["arm"], r["scale"]))
    out["seconds"] = round(time.time() - t0, 1)
    json.dump(out, open(out_path, "w", encoding="utf-8"))
    for tag, v in out["blocks"].items():
        print(tag, "P0 %.3f P3 %.3f delta %.3f pairs %d" % (v["p0"], v["p3"], v["delta"], v["pairs"]))
    print("pooled delta %.3f ci %s pairs %d" % (out["delta"], [round(x, 3) for x in ci], out["pairs"]))
    print("verdict", out["verdict"], "seconds", out["seconds"])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
