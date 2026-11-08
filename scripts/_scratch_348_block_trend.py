"""docs/348 remote: is the block trend real? Matched design - 3 blocks x 16 seeds x 4 scales.

192 lives, P0 baseline only.

output: results/block_trend_matched_20261109.json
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
BLOCKS = {"+20": 949_120, "+40": 949_140, "+60": 949_160}
N = 16
SCALES = [0.6, 0.8, 1.0, 1.2]


def life(args):
    tag, seed, scale = args
    cfg = transfer_world(FAMILY, seed)
    cfg = dataclasses.replace(cfg, initial_energy=cfg.initial_energy * scale)
    agent = CuriosityAgent(cfg, theta=dict(THETA), sense_prior=4.0, mark_mode="lo",
                           plan=True, plan_min_lo=True)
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
    return {"block": tag, "seed": seed, "scale": scale, "alive": int(steps >= HORIZON)}


def main() -> int:
    out_path = os.path.join(ROOT, "results", "block_trend_matched_20261109.json")
    if os.path.exists(out_path):
        print("REFUSING to overwrite", out_path)
        return 2
    t0 = time.time()
    tasks = [(tag, base + i, sc) for tag, base in BLOCKS.items()
             for i in range(N) for sc in SCALES]
    print("lives", len(tasks), flush=True)
    with Pool(int(os.environ.get("AXIS_WORKERS", "6"))) as pool:
        rows = pool.map(life, tasks, chunksize=8)

    per = {}
    for tag in BLOCKS:
        sub = [r for r in rows if r["block"] == tag]
        seedy = {}
        for r in sub:
            seedy.setdefault(r["seed"], []).append(r["alive"])
        per[tag] = {"score": float(np.mean([r["alive"] for r in sub])),
                    "n": len(sub),
                    "per_seed": {str(k): float(np.mean(v)) for k, v in sorted(seedy.items())}}
    s = [per[t]["score"] for t in BLOCKS]
    gap = max(s) - min(s)
    mono = (s[0] < s[1] < s[2]) or (s[0] > s[1] > s[2])
    out = {"registry": "docs/348", "blocks": per,
           "scores": s, "gap": gap, "monotone": mono,
           "verdict": {"T1_real_trend": bool(mono and gap >= 0.10),
                       "T2_artefact": bool(gap < 0.05)}}
    out["seconds"] = round(time.time() - t0, 1)
    with open(out_path, "w", encoding="utf-8") as fh:
        json.dump(out, fh)
    print("scores", [round(x, 3) for x in s], "gap", round(gap, 3), "mono", mono)
    print("verdict", out["verdict"], "seconds", out["seconds"])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
