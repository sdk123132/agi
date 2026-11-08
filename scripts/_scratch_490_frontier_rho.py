"""docs/490 probe: is the frontier over-valued in sparse_8?

docs/489: under P3 the frontier hit@10 rises in sparse_short6 (0.822 -> 0.863) but falls
in sparse_8 (0.732 -> 0.610). Hypothesis: the frontier value uses rho_hat, the agent's
learned density, and that estimate is too high in the denser family.

Per frontier decision (census['plan_frontier'] increments) record rho_hat and the
evidence behind it, then whether a meal occurs within K=10 steps. Zero engine change.

Calibration index (crude, labelled as such): hit_rate / rho_hat - if the estimate were
perfect and one frontier cell yielded one meal, this would sit near a constant.

output: results/frontier_rho_20261113.json  (refuses to overwrite)
"""
from __future__ import annotations

import dataclasses
import json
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

SCALES = [0.6, 0.8, 1.0, 1.2]
NB = 16
K = 10


def run_arm(family, arm, seed, scale):
    cfg = transfer_world(family, seed)
    cfg = dataclasses.replace(cfg, initial_energy=cfg.initial_energy * scale)
    agent = CuriosityAgent(cfg, theta=dict(THETA), sense_prior=4.0, mark_mode="lo",
                           plan=True, plan_min_lo=True,
                           plan_full_lo=(arm == "p3"))
    agent.reset()
    env = ViabilityEnv(cfg)
    obs = env.reset()
    steps = 0
    prev = 0
    events = []
    for _ in range(HORIZON):
        if not obs.alive:
            break
        a = agent.act(obs)
        kind = a.kind.value
        r = env.step(a)
        agent.learn_step(a, r.info, r.observation)
        obs = r.observation
        steps += 1
        cur = agent.census.get("plan_frontier", 0)
        if cur > prev:
            for _ in range(cur - prev):
                events.append({"t": steps, "rho": round(agent.rho_hat(), 4),
                               "cells": agent.new_cells_seen, "disc": agent.discovered,
                               "meal": None})
            prev = cur
        if kind == "forage":
            for e in events:
                if e["meal"] is None and steps - e["t"] <= K:
                    e["meal"] = steps - e["t"]
    n = len(events)
    hits = [e for e in events if e["meal"] is not None]
    return {"alive": int(steps >= HORIZON), "steps": steps, "events": n,
            "hits": len(hits),
            "rho_mean": round(sum(e["rho"] for e in events) / n, 4) if n else None,
            "rho_first": events[0]["rho"] if events else None}


def task(args):
    family, blk, seed, scale = args
    return {"family": family, "block": blk, "seed": seed, "scale": scale,
            "base": run_arm(family, "base", seed, scale),
            "p3": run_arm(family, "p3", seed, scale)}


def main() -> int:
    out_path = os.path.join(ROOT, "results", "frontier_rho_20261113.json")
    if os.path.exists(out_path):
        print("REFUSING to overwrite", out_path)
        return 2
    plans = {"sparse_short6": "n10_eq1_seed_plan_20261113.json",
             "sparse_8": "n10_eq1_sparse8_plan_20261113.json"}
    tasks = []
    for fam, fname in plans.items():
        plan = json.load(open(os.path.join(ROOT, "results", fname), encoding="utf-8"))
        for b in plan["blocks"][:NB]:
            for seed in b["seeds"]:
                for sc in SCALES:
                    tasks.append((fam, b["id"], seed, sc))
    t0 = time.time()
    with Pool(int(os.environ.get("AXIS_WORKERS", "6"))) as pool:
        rows = pool.map(task, tasks, chunksize=8)

    agg = {}
    for fam in plans:
        for arm in ("base", "p3"):
            g = [r[arm] for r in rows if r["family"] == fam]
            ev = sum(x["events"] for x in g)
            hit = sum(x["hits"] for x in g)
            rhos = [x["rho_mean"] for x in g if x["rho_mean"] is not None]
            agg["%s|%s" % (fam, arm)] = {
                "lives": len(g), "events": ev,
                "hit_rate": round(hit / ev, 4) if ev else None,
                "rho_mean": round(sum(rhos) / len(rhos), 4) if rhos else None,
                "hit_over_rho": round((hit / ev) / (sum(rhos) / len(rhos)), 3)
                if ev and rhos and sum(rhos) else None}
    out = {"registry": "docs/490", "window": K, "blocks_per_family": NB,
           "runs": len(rows) * 2, "seconds": round(time.time() - t0, 1),
           "aggregate": agg, "rows": rows}
    json.dump(out, open(out_path, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    for k, v in agg.items():
        print("%-22s events %6d hit@%d %.3f | rho_hat %.4f | hit/rho %s"
              % (k, v["events"], K, v["hit_rate"], v["rho_mean"], v["hit_over_rho"]))
    print("runs %d seconds %.1f" % (out["runs"], out["seconds"]))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
