"""docs/491: capture the frontier's predicted value without changing behaviour.

`front_value` is a local variable, so it cannot be read from outside - but the engine
already exposes `frontier_value_hook(new_cells, steps, d, agent, energy)`, and the default
path computes `new_cells * rho_hat()`. A recorder that returns exactly that value must be
bit-identical to the default.

Part A  drift check: 40 lives with vs without the recorder, action digests must match.
Part B  measurement: same 16 blocks per family as docs/489/490, both arms, record every
        frontier candidate's predicted value, then whether a meal follows within K=10.

output: results/frontier_value_20261113.json  (refuses to overwrite)
"""
from __future__ import annotations

import dataclasses
import hashlib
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

FAMILY = "sparse_short6"
SCALES = [0.6, 0.8, 1.0, 1.2]
NB = 16
K = 10


def make_agent(cfg, arm, trace=None):
    def hook(new_cells, steps, d, agent, energy):
        v = new_cells * agent.rho_hat()
        if trace is not None:
            trace.append({"t": agent.t, "cells": new_cells, "steps": steps,
                          "pred": round(v * agent.meal - steps * agent.step_cost, 3)})
        return v

    return CuriosityAgent(cfg, theta=dict(THETA), sense_prior=4.0, mark_mode="lo",
                          plan=True, plan_min_lo=True,
                          plan_full_lo=(arm == "p3"),
                          frontier_value_hook=hook if trace is not None else None)


def run(seed, scale, arm, trace=None):
    cfg = transfer_world(FAMILY, seed)
    cfg = dataclasses.replace(cfg, initial_energy=cfg.initial_energy * scale)
    agent = make_agent(cfg, arm, trace)
    agent.reset()
    env = ViabilityEnv(cfg)
    obs = env.reset()
    dig = hashlib.sha256()
    steps = 0
    meals_after = []
    for _ in range(HORIZON):
        if not obs.alive:
            break
        a = agent.act(obs)
        dig.update(repr((a.kind.value, getattr(a, "target", None))).encode())
        r = env.step(a)
        agent.learn_step(a, r.info, r.observation)
        obs = r.observation
        steps += 1
    return {"digest": dig.hexdigest()[:16], "steps": steps, "alive": int(steps >= HORIZON)}


def drift(args):
    seed, scale = args
    a = run(seed, scale, "base", trace=None)
    b = run(seed, scale, "base", trace=[])
    return {"seed": seed, "scale": scale, "same": int(a["digest"] == b["digest"]),
            "digest": a["digest"]}


def measured(args):
    family, blk, seed, scale = args
    out = {"family": family, "block": blk, "seed": seed, "scale": scale}
    for arm in ("base", "p3"):
        trace = []
        cfg = transfer_world(family, seed)
        cfg = dataclasses.replace(cfg, initial_energy=cfg.initial_energy * scale)
        agent = make_agent(cfg, arm, trace)
        agent.reset()
        env = ViabilityEnv(cfg)
        obs = env.reset()
        steps = 0
        prev_front = 0
        events = []
        for _ in range(HORIZON):
            if not obs.alive:
                break
            before = len(trace)
            a = agent.act(obs)
            kind = a.kind.value
            r = env.step(a)
            agent.learn_step(a, r.info, r.observation)
            obs = r.observation
            steps += 1
            cur = agent.census.get("plan_frontier", 0)
            if cur > prev_front:
                # the chosen frontier's predicted value is the max recorded this act()
                cand = trace[before:] or trace
                best = max((c["pred"] for c in cand), default=None)
                for _ in range(cur - prev_front):
                    events.append({"t": steps, "pred": best, "meal": None})
                prev_front = cur
            if kind == "forage":
                for e in events:
                    if e["meal"] is None and steps - e["t"] <= K:
                        e["meal"] = steps - e["t"]
        ev = [e for e in events if e["pred"] is not None]
        hit = [e for e in ev if e["meal"] is not None]
        out[arm] = {"events": len(ev), "hits": len(hit),
                    "pred_mean": round(sum(e["pred"] for e in ev) / len(ev), 3) if ev else None,
                    "pred_hit_mean": round(sum(e["pred"] for e in hit) / len(hit), 3) if hit else None,
                    "pred_miss_mean": round(sum(e["pred"] for e in ev if e["meal"] is None)
                                            / max(1, len(ev) - len(hit)), 3) if ev else None}
    return out


def main() -> int:
    out_path = os.path.join(ROOT, "results", "frontier_value_20261113.json")
    if os.path.exists(out_path):
        print("REFUSING to overwrite", out_path)
        return 2
    t0 = time.time()
    drift_tasks = [(949220 + i, 1.0) for i in range(40)]
    with Pool(6) as pool:
        drift_rows = pool.map(drift, drift_tasks)
    same = sum(r["same"] for r in drift_rows)

    plans = {"sparse_short6": "n10_eq1_seed_plan_20261113.json",
             "sparse_8": "n10_eq1_sparse8_plan_20261113.json"}
    tasks = []
    for fam, fname in plans.items():
        plan = json.load(open(os.path.join(ROOT, "results", fname), encoding="utf-8"))
        for b in plan["blocks"][:NB]:
            for seed in b["seeds"]:
                for sc in SCALES:
                    tasks.append((fam, b["id"], seed, sc))
    with Pool(6) as pool:
        rows = pool.map(measured, tasks, chunksize=8)

    agg = {}
    for fam in plans:
        for arm in ("base", "p3"):
            g = [r[arm] for r in rows if r["family"] == fam]
            ev = sum(x["events"] for x in g)
            hit = sum(x["hits"] for x in g)
            agg["%s|%s" % (fam, arm)] = {
                "events": ev, "hit_rate": round(hit / ev, 4) if ev else None,
                "pred_mean": round(sum(x["pred_mean"] * x["events"] for x in g
                                       if x["pred_mean"] is not None) / max(1, ev), 3),
                "pred_hit": round(sum((x["pred_hit_mean"] or 0) * x["hits"] for x in g)
                                  / max(1, hit), 3) if hit else None,
                "pred_miss": round(sum((x["pred_miss_mean"] or 0) * (x["events"] - x["hits"])
                                       for x in g) / max(1, ev - hit), 3)}
    out = {"registry": "docs/491", "drift": {"lives": len(drift_rows), "identical": same},
           "window": K, "runs": len(rows) * 2,
           "seconds": round(time.time() - t0, 1), "aggregate": agg, "rows": rows}
    json.dump(out, open(out_path, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print("drift: %d/%d identical" % (same, len(drift_rows)))
    for k, v in agg.items():
        print("%-22s events %6d hit %.3f | pred mean %s | hit %s | miss %s"
              % (k, v["events"], v["hit_rate"], v["pred_mean"], v["pred_hit"], v["pred_miss"]))
    print("seconds %.1f" % out["seconds"])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
