"""docs/340 remote: axis A round 1 - five discrete policies on the robust-survival score.

No scalar sweeps (mainline rule); only existing engine flags. 5 policies x 8 segments x
4 scales x 4 lives = 640 lives.

output: results/axisA_policy_set_20261109.json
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
SEGMENTS = [(949100 + 50 * i, 50) for i in range(4)] + [(949600 + 50 * i, 50) for i in range(4)]
SCALES = [0.6, 0.8, 1.0, 1.2]
LIVES = 4

POLICIES = {
    "P0_baseline": dict(plan=True, plan_min_lo=True, rest_floor=False),
    "P1_no_minlo": dict(plan=True, plan_min_lo=False, rest_floor=False),
    "P2_restfloor": dict(plan=True, plan_min_lo=True, rest_floor=True),
    "P3_plan_full_lo": dict(plan=True, plan_min_lo=True, rest_floor=False, plan_full_lo=True),
    "P4_no_plan": dict(plan=False, plan_min_lo=False, rest_floor=False),
}


def life(args):
    name, seg, scale, seed = args
    flags = POLICIES[name]
    cfg = transfer_world(FAMILY, seed)
    cfg = dataclasses.replace(cfg, initial_energy=cfg.initial_energy * scale)
    agent = CuriosityAgent(cfg, theta=dict(THETA), sense_prior=4.0, mark_mode="lo",
                           plan=flags.get("plan", True),
                           plan_min_lo=flags.get("plan_min_lo", True),
                           rest_floor=flags.get("rest_floor", False),
                           plan_full_lo=flags.get("plan_full_lo", False))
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
    return {"policy": name, "segment": seg, "scale": scale, "seed": seed,
            "alive": int(steps >= HORIZON)}


def main() -> int:
    out_path = os.path.join(ROOT, "results", "axisA_policy_set_20261109.json")
    if os.path.exists(out_path):
        print("REFUSING to overwrite", out_path)
        return 2
    t0 = time.time()
    tasks = [(nm, si, sc, base + 20 + j) for nm in POLICIES
             for si, (base, n) in enumerate(SEGMENTS)
             for sc in SCALES for j in range(LIVES)]
    print("lives", len(tasks), flush=True)
    with Pool(int(os.environ.get("AXIS_WORKERS", "6"))) as pool:
        rows = pool.map(life, tasks, chunksize=8)

    out = {"registry": "docs/340", "family": FAMILY, "policies": {}, "lives": len(tasks)}
    for nm in POLICIES:
        sub = [r for r in rows if r["policy"] == nm]
        per_seg = {si: float(np.mean([r["alive"] for r in sub if r["segment"] == si]))
                   for si in range(8)}
        train = float(np.mean([per_seg[i] for i in range(4)]))
        held = float(np.mean([per_seg[i] for i in range(4, 8)]))
        out["policies"][nm] = {"flags": POLICIES[nm], "per_segment": {str(k): v for k, v in per_seg.items()},
                               "train": train, "heldout": held}
    trains = {k: v["train"] for k, v in out["policies"].items()}
    best = max(trains, key=trains.get)
    out["best_policy"] = best
    out["verdict"] = {
        "A1_gain": bool(trains[best] >= 0.361),
        "A2_non_inferior": bool(out["policies"][best]["heldout"] >= 0.281),
        "A3_structure_spread": bool((max(trains.values()) - min(trains.values())) >= 0.02),
    }
    out["seconds"] = round(time.time() - t0, 1)
    with open(out_path, "w", encoding="utf-8") as fh:
        json.dump(out, fh)
    for nm, v in out["policies"].items():
        print(nm, "train %.3f held %.3f" % (v["train"], v["heldout"]))
    print("best", best, "verdict", out["verdict"], "seconds", out["seconds"])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
