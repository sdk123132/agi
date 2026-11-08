"""docs/381 remote: action-mix census (no behaviour change).

3 blocks x 32 seeds x 4 scales = 384 lives, baseline planner, records agent.census.

output: results/action_mix_20261110.json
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
BLOCKS = {"N1": 949_220, "N2": 949_300, "N3": 949_400}
N = 32
SCALES = [0.6, 0.8, 1.0, 1.2]


def life(args):
    seed, scale = args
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
    return {"seed": seed, "scale": scale, "steps": steps,
            "alive": int(steps >= HORIZON), "census": dict(agent.census)}


def main() -> int:
    out_path = os.path.join(ROOT, "results", "action_mix_20261110.json")
    if os.path.exists(out_path):
        print("REFUSING to overwrite", out_path)
        return 2
    t0 = time.time()
    tasks = [(base + i, sc) for base in BLOCKS.values() for i in range(N) for sc in SCALES]
    print("lives", len(tasks), flush=True)
    with Pool(int(os.environ.get("AXIS_WORKERS", "6"))) as pool:
        rows = pool.map(life, tasks, chunksize=16)

    keys = sorted({k for r in rows for k in r["census"]})
    totals = {k: sum(r["census"].get(k, 0) for r in rows) for k in keys}
    steps_total = sum(r["steps"] for r in rows)
    out = {"registry": "docs/381", "lives": len(rows), "steps_total": steps_total,
           "census_totals": totals,
           "shares": {k: (v / steps_total if steps_total else 0.0) for k, v in totals.items()}}

    rest_keys = [k for k in keys if "rest" in k.lower()]
    rest_total = sum(totals[k] for k in rest_keys)
    out["rest_total"] = rest_total
    out["rest_share"] = rest_total / steps_total if steps_total else 0.0

    # observational split by rest share
    for r in rows:
        r["rest"] = sum(r["census"].get(k, 0) for k in rest_keys)
        r["rest_share"] = r["rest"] / r["steps"] if r["steps"] else 0.0
    rows_sorted = sorted(rows, key=lambda r: r["rest_share"])
    half = len(rows_sorted) // 2
    lo, hi = rows_sorted[:half], rows_sorted[half:]
    out["split"] = {"low_rest_alive": float(np.mean([r["alive"] for r in lo])),
                    "high_rest_alive": float(np.mean([r["alive"] for r in hi])),
                    "n_per_group": half}
    out["seconds"] = round(time.time() - t0, 1)
    json.dump(out, open(out_path, "w", encoding="utf-8"))
    print("rest share %.4f (keys %s)" % (out["rest_share"], rest_keys))
    print("top census", dict(sorted(totals.items(), key=lambda kv: -kv[1])[:8]))
    print("split", out["split"], "seconds", out["seconds"])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
