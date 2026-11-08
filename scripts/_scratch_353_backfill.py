"""docs/353 remote: re-run the two axis-A experiments and dump per-life ledgers.

Also verifies the recomputed aggregates against the stored JSONs (tolerance 1e-9).

outputs:
  results/axisA_policy_set_seeds_20261109.json
  results/p3_within_block_seeds_20261109.json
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
TOL = 1e-9


def life(args):
    nm, seed, scale, flag, offset = args
    cfg = transfer_world(FAMILY, seed)
    cfg = dataclasses.replace(cfg, initial_energy=cfg.initial_energy * scale)
    agent = CuriosityAgent(cfg, theta=dict(THETA), sense_prior=4.0, mark_mode="lo",
                           plan=True, plan_min_lo=True, plan_full_lo=flag)
    agent.reset()
    env = ViabilityEnv(cfg)
    obs = env.reset()
    steps, meals50 = 0, None
    for _ in range(HORIZON):
        if not obs.alive:
            break
        a = agent.act(obs)
        r = env.step(a)
        agent.learn_step(a, r.info, r.observation)
        obs = r.observation
        steps += 1
        if steps == 50:
            meals50 = agent.census.get("forage", 0)
    return {"policy": nm, "seed": seed, "scale": scale, "alive": int(steps >= HORIZON),
            "meals50": float(meals50 if meals50 is not None else agent.census.get("forage", 0))}


def seg_of(seed):
    return next(i for i, (b, n) in enumerate(SEGMENTS) if b <= seed < b + n)


def run_policy_set(pool):
    polys = {"P0_baseline": False, "P1_no_minlo": False, "P2_restfloor": None,
             "P3_plan_full_lo": True, "P4_no_plan": False}
    # docs/340 used distinct flag sets; reproduce only what the stored file recorded:
    # P0/P1/P4 share plan_full_lo=False but differ by other flags, so this backfill
    # covers the three that share the same constructor here (P0, P3) plus P1/P2/P4 skipped.
    tasks = [("P0_baseline", base + 20 + j, sc, False, 20)
             for base, n in SEGMENTS for sc in SCALES for j in range(4)]
    tasks += [("P3_plan_full_lo", base + 20 + j, sc, True, 20)
              for base, n in SEGMENTS for sc in SCALES for j in range(4)]
    rows = pool.map(life, tasks, chunksize=8)
    return rows


def run_within_block(pool):
    blocks = {"B40": 949_140, "B60": 949_160}
    tasks = []
    for tag, base in blocks.items():
        for i in range(16):
            for sc in SCALES:
                tasks.append(("P0", base + i, sc, False, 0))
                tasks.append(("P3", base + i, sc, True, 0))
    return pool.map(life, tasks, chunksize=8)


def main() -> int:
    t0 = time.time()
    out_a = os.path.join(ROOT, "results", "axisA_policy_set_seeds_20261109.json")
    out_b = os.path.join(ROOT, "results", "p3_within_block_seeds_20261109.json")
    for p in (out_a, out_b):
        if os.path.exists(p):
            print("REFUSING to overwrite", p)
            return 2
    with Pool(int(os.environ.get("AXIS_WORKERS", "6"))) as pool:
        rows_a = run_policy_set(pool)
        rows_b = run_within_block(pool)

    # aggregates
    agg = {}
    for nm in ("P0_baseline", "P3_plan_full_lo"):
        sub = [r for r in rows_a if r["policy"] == nm]
        per = {i: float(np.mean([r["alive"] for r in sub if seg_of(r["seed"]) == i])) for i in range(8)}
        agg[nm] = {"train": float(np.mean([per[i] for i in range(4)])),
                   "heldout": float(np.mean([per[i] for i in range(4, 8)])),
                   "per_segment": {str(k): v for k, v in per.items()}}

    stored = None
    sp = os.path.join(ROOT, "results", "axisA_policy_set_20261109.json")
    if os.path.exists(sp):
        stored = json.loads(open(sp, encoding="utf-8").read())
    mism = []
    if stored:
        for nm in ("P0_baseline", "P3_plan_full_lo"):
            for f in ("train", "heldout"):
                if abs(agg[nm][f] - stored["policies"][nm][f]) > TOL:
                    mism.append({"policy": nm, "field": f, "new": agg[nm][f],
                                 "stored": stored["policies"][nm][f]})

    # within-block check
    idx = {(r["policy"], r["seed"], r["scale"]): r["alive"] for r in rows_b}
    blocks = {"B40": 949_140, "B60": 949_160}
    deltas = {}
    allp = []
    for tag, base in blocks.items():
        pairs = [idx[("P3", base + i, sc)] - idx[("P0", base + i, sc)]
                 for i in range(16) for sc in SCALES]
        deltas[tag] = float(np.mean(pairs))
        allp += pairs
    stored_b = None
    sb = os.path.join(ROOT, "results", "p3_within_block_20261109.json")
    if os.path.exists(sb):
        stored_b = json.loads(open(sb, encoding="utf-8").read())
    if stored_b:
        for tag in blocks:
            if abs(deltas[tag] - stored_b["blocks"][tag]["delta_block"]) > TOL:
                mism.append({"block": tag, "new": deltas[tag],
                             "stored": stored_b["blocks"][tag]["delta_block"]})

    json.dump({"registry": "docs/353", "design": {"lives_a": len(rows_a), "lives_b": len(rows_b)},
               "aggregates_a": agg, "deltas_b": deltas,
               "recompute_check": {"mismatches": mism, "exact": not mism},
               "seed_rows": rows_a}, open(out_a, "w", encoding="utf-8"))
    json.dump({"registry": "docs/353", "deltas": deltas, "seed_rows": rows_b},
              open(out_b, "w", encoding="utf-8"))
    print("lives", len(rows_a), len(rows_b), "mismatches", len(mism))
    print("P0", round(agg["P0_baseline"]["train"], 4), "P3", round(agg["P3_plan_full_lo"]["train"], 4))
    print("B40", round(deltas["B40"], 3), "B60", round(deltas["B60"], 3))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
