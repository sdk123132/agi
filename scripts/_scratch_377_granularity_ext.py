"""docs/377 remote: three extra blocks for the granularity test (power).

Blocks M1=949500, M2=949540, M3=949800; 3 x 32 seeds x 4 scales x 2 arms = 768 lives.

output: results/entity_granularity_ext_20261109.json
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
BLOCKS = {"M1": 949_500, "M2": 949_540, "M3": 949_800}
N = 32
SCALES = [0.6, 0.8, 1.0, 1.2]
ARMS = {"exact": 0, "coarse3": 3}


def life(args):
    arm, seed, scale = args
    cfg = transfer_world(FAMILY, seed)
    cfg = dataclasses.replace(cfg, initial_energy=cfg.initial_energy * scale)
    agent = CuriosityAgent(cfg, theta=dict(THETA), sense_prior=4.0, mark_mode="lo",
                           plan=True, plan_min_lo=True, entity_rem_buckets=ARMS[arm])
    agent.reset()
    env = ViabilityEnv(cfg)
    obs = env.reset()
    steps = 0
    acts = []
    for _ in range(HORIZON):
        if not obs.alive:
            break
        a = agent.act(obs)
        acts.append((a.kind.value, round(a.dx, 4), round(a.dy, 4)))
        r = env.step(a)
        agent.learn_step(a, r.info, r.observation)
        obs = r.observation
        steps += 1
    return {"arm": arm, "seed": seed, "scale": scale, "alive": int(steps >= HORIZON), "acts": acts}


def main() -> int:
    out_path = os.path.join(ROOT, "results", "entity_granularity_ext_20261109.json")
    if os.path.exists(out_path):
        print("REFUSING to overwrite", out_path)
        return 2
    t0 = time.time()
    tasks = [(arm, base + i, sc) for base in BLOCKS.values()
             for i in range(N) for sc in SCALES for arm in ARMS]
    print("lives", len(tasks), flush=True)
    with Pool(int(os.environ.get("AXIS_WORKERS", "6"))) as pool:
        rows = pool.map(life, tasks, chunksize=16)

    idx = {(r["arm"], r["seed"], r["scale"]): r for r in rows}
    out = {"registry": "docs/377", "family": FAMILY, "blocks": {}, "lives": len(tasks)}
    for tag, base in BLOCKS.items():
        ex = [idx[("exact", base + i, sc)] for i in range(N) for sc in SCALES]
        co = [idx[("coarse3", base + i, sc)] for i in range(N) for sc in SCALES]
        sat = float(np.mean([r["alive"] for r in ex]))
        diff = sum(1 for a, b in zip(ex, co) if a["acts"] != b["acts"]) / len(ex)
        pairs = [b["alive"] - a["alive"] for a, b in zip(ex, co)]
        out["blocks"][tag] = {"exact": sat, "coarse3": float(np.mean([r["alive"] for r in co])),
                              "delta": float(np.mean(pairs)), "action_diff_rate": diff,
                              "device_ok": bool(diff >= 0.10), "saturated": bool(sat >= 0.95)}
    out["seconds"] = round(time.time() - t0, 1)
    json.dump(out, open(out_path, "w", encoding="utf-8"))
    for tag, v in out["blocks"].items():
        print(tag, "exact %.3f coarse %.3f delta %.4f actdiff %.3f" % (
            v["exact"], v["coarse3"], v["delta"], v["action_diff_rate"]))
    print("seconds", out["seconds"])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
