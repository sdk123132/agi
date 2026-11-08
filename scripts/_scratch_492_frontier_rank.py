"""docs/492 probe: within a life, does a higher predicted frontier value mean a hit?

docs/491 compared predicted values of hits vs misses pooled across lives, which can be
confounded by life-level differences. This repeats it WITHIN each life: split that life's
frontier decisions at the median predicted value, and compare the hit@10 rate of the high
half against the low half. A value that carries information must show high > low.

Same runs/plans as docs/491; recorder hook returns the default formula (zero drift already
verified 40/40 there).

output: results/frontier_rank_20261113.json  (refuses to overwrite)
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
    trace = []

    def hook(new_cells, steps, d, agent, energy):
        v = new_cells * agent.rho_hat()
        trace.append(round(v * agent.meal - steps * agent.step_cost, 3))
        return v

    cfg = transfer_world(family, seed)
    cfg = dataclasses.replace(cfg, initial_energy=cfg.initial_energy * scale)
    agent = CuriosityAgent(cfg, theta=dict(THETA), sense_prior=4.0, mark_mode="lo",
                           plan=True, plan_min_lo=True,
                           plan_full_lo=(arm == "p3"), frontier_value_hook=hook)
    agent.reset()
    env = ViabilityEnv(cfg)
    obs = env.reset()
    steps = 0
    prev = 0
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
        if cur > prev:
            cand = trace[before:] or trace
            best = max(cand) if cand else None
            for _ in range(cur - prev):
                events.append({"pred": best, "meal": None})
            prev = cur
        if kind == "forage":
            for e in events:
                if e["meal"] is None:
                    e["meal"] = 1
                    break
    ev = [e for e in events if e["pred"] is not None]
    if len(ev) < 4:
        return {"alive": int(steps >= HORIZON), "events": len(ev), "usable": 0}
    med = sorted(e["pred"] for e in ev)[len(ev) // 2]
    hi = [e for e in ev if e["pred"] > med]
    lo = [e for e in ev if e["pred"] <= med]
    return {"alive": int(steps >= HORIZON), "events": len(ev), "usable": 1,
            "hi_n": len(hi), "lo_n": len(lo),
            "hi_hit": sum(1 for e in hi if e["meal"]),
            "lo_hit": sum(1 for e in lo if e["meal"])}


def task(args):
    family, blk, seed, scale = args
    return {"family": family, "block": blk,
            "base": run_arm(family, "base", seed, scale),
            "p3": run_arm(family, "p3", seed, scale)}


def main() -> int:
    out_path = os.path.join(ROOT, "results", "frontier_rank_20261113.json")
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
            g = [r[arm] for r in rows if r["family"] == fam and r[arm]["usable"]]
            hi_n = sum(x["hi_n"] for x in g)
            lo_n = sum(x["lo_n"] for x in g)
            hi_h = sum(x["hi_hit"] for x in g)
            lo_h = sum(x["lo_hit"] for x in g)
            diffs = [(x["hi_hit"] / x["hi_n"]) - (x["lo_hit"] / x["lo_n"]) for x in g
                     if x["hi_n"] and x["lo_n"]]
            agg["%s|%s" % (fam, arm)] = {
                "lives_usable": len(g),
                "hi": {"n": hi_n, "hit": round(hi_h / hi_n, 4) if hi_n else None},
                "lo": {"n": lo_n, "hit": round(lo_h / lo_n, 4) if lo_n else None},
                "diff": round((hi_h / hi_n) - (lo_h / lo_n), 4) if hi_n and lo_n else None,
                "lives_hi_better": sum(1 for d in diffs if d > 0),
                "lives_lo_better": sum(1 for d in diffs if d < 0),
                "lives_tie": sum(1 for d in diffs if d == 0)}
    out = {"registry": "docs/492", "window": K, "blocks_per_family": NB,
           "seconds": round(time.time() - t0, 1), "aggregate": agg, "rows": rows}
    json.dump(out, open(out_path, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    for k, v in agg.items():
        print("%-22s usable %4d | hi %.3f (%d) vs lo %.3f (%d) | diff %+.3f | lives hi/lo %d/%d"
              % (k, v["lives_usable"], v["hi"]["hit"], v["hi"]["n"], v["lo"]["hit"],
                 v["lo"]["n"], v["diff"], v["lives_hi_better"], v["lives_lo_better"]))
    print("seconds %.1f" % out["seconds"])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
