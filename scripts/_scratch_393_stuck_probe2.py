"""docs/393 probe v2: WHY does the frontier branch never fire at a fallback rest?

Recomputes the frontier valuation exactly as curiosity_exploration._act does and
puts every fallback-rest step into one of four mutually exclusive buckets:

  energy_all : every candidate fails `steps*step_cost < energy - 0.5`
  zero_new   : a candidate passes the energy test but new_cells == 0 for all
  value_le0  : new_cells > 0 yet new_cells*rho*meal - steps*step_cost <= 0
  would_move : some candidate has value > 0 (the branch SHOULD have fired)

Rates only, no arm. Output: results/stuck_probe2_20261110.json
"""
from __future__ import annotations

import dataclasses
import json
import math
import os
import sys
import time
from multiprocessing import Pool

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


def probe(args):
    tag, seed, scale = args
    cfg = transfer_world(FAMILY, seed)
    cfg = dataclasses.replace(cfg, initial_energy=cfg.initial_energy * scale)
    agent = CuriosityAgent(cfg, theta=dict(THETA), sense_prior=4.0, mark_mode="lo",
                           plan=True, plan_min_lo=True)
    agent.reset()
    env = ViabilityEnv(cfg)
    obs = env.reset()
    steps = 0
    n_rest = 0
    buckets = {"energy_all": 0, "zero_new": 0, "value_le0": 0, "would_move": 0}
    min_steps_sum = 0.0
    rho_sum = 0.0
    dist_ok = 0
    for _ in range(HORIZON):
        if not obs.alive:
            break
        before = agent.census.get("rest", 0)
        a = agent.act(obs)
        r = env.step(a)
        agent.learn_step(a, r.info, r.observation)
        obs = r.observation
        steps += 1
        if agent.census.get("rest", 0) == before:
            continue
        n_rest += 1
        pos, energy = obs.position, obs.energy
        rho = agent.rho_hat()
        r = agent.sensor_r
        top = sorted(agent.frontier,
                     key=lambda c: math.hypot(c[0] + 0.5 - pos[0], c[1] + 0.5 - pos[1]))[:agent.top_k_frontier]
        min_steps_sum += (math.ceil(math.hypot(top[0][0] + 0.5 - pos[0], top[0][1] + 0.5 - pos[1])
                                    / agent.stride_plan) if top else 0)
        rho_sum += rho
        best_value = -1e9
        best_new = 0
        any_ok = False
        for (i, j) in top:
            cx, cy = i + 0.5, j + 0.5
            d = math.hypot(cx - pos[0], cy - pos[1])
            st = math.ceil(d / agent.stride_plan)
            if st * agent.step_cost < energy - 0.5:
                any_ok = True
            new_cells = sum(
                1 for ii in range(max(0, int(cx - r)), min(19, int(cx + r)) + 1)
                for jj in range(max(0, int(cy - r)), min(19, int(cy + r)) + 1)
                if (ii, jj) not in agent.obs_cells
                and math.hypot(ii + 0.5 - cx, jj + 0.5 - cy) <= r
            )
            value = new_cells * rho * agent.meal - st * agent.step_cost
            if value > best_value:
                best_value, best_new = value, new_cells
        if not any_ok:
            buckets["energy_all"] += 1
        elif best_new == 0:
            buckets["zero_new"] += 1
        elif best_value <= 0:
            buckets["value_le0"] += 1
        else:
            buckets["would_move"] += 1
        if any_ok:
            dist_ok += 1
    return {"block": tag, "seed": seed, "scale": scale, "steps": steps,
            "alive": int(steps >= HORIZON), "rest": n_rest, "buckets": buckets,
            "min_steps_sum": min_steps_sum, "rho_sum": rho_sum, "any_ok": dist_ok,
            "obs_cells": len(agent.obs_cells), "discovered": agent.discovered,
            "n_resources": agent.n_resources}


def main() -> int:
    out_path = os.path.join(ROOT, "results", "stuck_probe2_20261110.json")
    if os.path.exists(out_path):
        print("REFUSING to overwrite", out_path)
        return 2
    t0 = time.time()
    tasks = [(tag, base + i, sc) for tag, base in BLOCKS.items()
             for i in range(N) for sc in SCALES]
    with Pool(int(os.environ.get("AXIS_WORKERS", "6"))) as pool:
        rows = pool.map(probe, tasks, chunksize=8)
    tot = {k: sum(r["buckets"][k] for r in rows) for k in
           ("energy_all", "zero_new", "value_le0", "would_move")}
    rest = max(1, sum(r["rest"] for r in rows))
    out = {"registry": "docs/393", "family": FAMILY, "lives": len(rows),
           "seconds": round(time.time() - t0, 1), "rows": rows,
           "fallback_steps": rest, "buckets": tot,
           "share": {k: v / rest for k, v in tot.items()},
           "mean_min_steps_to_frontier": sum(r["min_steps_sum"] for r in rows) / rest,
           "mean_rho": sum(r["rho_sum"] for r in rows) / rest,
           "share_with_affordable_candidate": sum(r["any_ok"] for r in rows) / rest,
           "note": "condition for every share: fallback-rest steps only"}
    json.dump(out, open(out_path, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print("fallback steps", rest)
    for k, v in out["share"].items():
        print("  %-11s %.3f" % (k, v))
    print("mean rho %.4f | mean min steps to frontier %.1f | affordable cand %.3f"
          % (out["mean_rho"], out["mean_min_steps_to_frontier"],
             out["share_with_affordable_candidate"]))
    print("seconds", out["seconds"])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
