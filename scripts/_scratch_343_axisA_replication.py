"""docs/343 remote: axis A replication - P0 vs P3, independent seed block, 8 lives/cell.

512 lives = 2 policies x 8 segments x 4 scales x 8 lives (seeds base+30..+37).

output: results/axisA_replication_20261109.json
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
LIVES = 8
SEED_OFFSET = 30

POLICIES = {
    "P0_baseline": dict(plan_min_lo=True, plan_full_lo=False),
    "P3_plan_full_lo": dict(plan_min_lo=True, plan_full_lo=True),
}


def life(args):
    name, seg, scale, seed = args
    flags = POLICIES[name]
    cfg = transfer_world(FAMILY, seed)
    cfg = dataclasses.replace(cfg, initial_energy=cfg.initial_energy * scale)
    agent = CuriosityAgent(cfg, theta=dict(THETA), sense_prior=4.0, mark_mode="lo",
                           plan=True, plan_min_lo=flags["plan_min_lo"],
                           plan_full_lo=flags["plan_full_lo"])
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
    out_path = os.path.join(ROOT, "results", "axisA_replication_20261109.json")
    if os.path.exists(out_path):
        print("REFUSING to overwrite", out_path)
        return 2
    t0 = time.time()
    tasks = [(nm, si, sc, base + SEED_OFFSET + j) for nm in POLICIES
             for si, (base, n) in enumerate(SEGMENTS)
             for sc in SCALES for j in range(LIVES)]
    print("lives", len(tasks), flush=True)
    with Pool(int(os.environ.get("AXIS_WORKERS", "6"))) as pool:
        rows = pool.map(life, tasks, chunksize=8)

    out = {"registry": "docs/343", "family": FAMILY, "seed_offset": SEED_OFFSET,
           "lives_per_cell": LIVES, "policies": {}}
    for nm in POLICIES:
        sub = [r for r in rows if r["policy"] == nm]
        per_seg = {si: float(np.mean([r["alive"] for r in sub if r["segment"] == si]))
                   for si in range(8)}
        train = float(np.mean([per_seg[i] for i in range(4)]))
        held = float(np.mean([per_seg[i] for i in range(4, 8)]))
        out["policies"][nm] = {"per_segment": {str(k): v for k, v in per_seg.items()},
                               "train": train, "heldout": held}
    p0, p3 = out["policies"]["P0_baseline"], out["policies"]["P3_plan_full_lo"]
    d_all = [p3["per_segment"][str(i)] - p0["per_segment"][str(i)] for i in range(8)]
    d_train = d_all[:4]
    tot = sum(d_train)
    out["delta_train"] = sum(d_train) / 4
    out["delta_segments"] = d_all
    out["verdict"] = {
        "R1_same_direction": bool(out["delta_train"] > 0),
        "A1p_absolute_0.05": bool(out["delta_train"] >= 0.05),
        "B1_distribution": bool(sum(1 for x in d_train if x > 0) >= 3
                                and max(abs(x) for x in d_train) <= 0.5 * abs(tot) if tot else False),
        "A2_heldout_non_inferior": bool(p3["heldout"] >= p0["heldout"]),
        "A3_spread": bool(abs(p3["train"] - p0["train"]) >= 0.02),
    }
    out["seconds"] = round(time.time() - t0, 1)
    with open(out_path, "w", encoding="utf-8") as fh:
        json.dump(out, fh)
    print("P0 train %.3f held %.3f" % (p0["train"], p0["heldout"]))
    print("P3 train %.3f held %.3f" % (p3["train"], p3["heldout"]))
    print("delta_train %.3f segs %s" % (out["delta_train"], [round(x, 3) for x in d_all]))
    print("verdict", out["verdict"], "seconds", out["seconds"])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
