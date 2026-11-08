"""docs/464 probe: is the survival split a supply split?

docs/463 showed the survivors are not better at switching sources; at equal exposure
both groups eat from ~2 sources. That leaves the world: maybe the survivors simply
live in the stocked part of the map.

This measures, from GROUND TRUTH (cfg.resources + env.resource_remaining), how much
food is within k steps of the agent at sampled steps, and compares the groups at the
same step numbers (exposure-matched: only lives still alive at that step count).

Sparse world: 6 resources per world, so "within 5 steps" is a meaningful fraction.

output: results/supply_census_20261113.json  (refuses to overwrite)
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
N, SCALES = 32, [0.6, 0.8, 1.0, 1.2]
SAMPLE_EVERY = 5
KS = (1, 2, 3, 5, 10)


def life(args):
    tag, seed, scale = args
    cfg = transfer_world(FAMILY, seed)
    cfg = dataclasses.replace(cfg, initial_energy=cfg.initial_energy * scale)
    agent = CuriosityAgent(cfg, theta=dict(THETA), sense_prior=4.0, mark_mode="lo",
                           plan=True, plan_min_lo=True)
    agent.reset()
    env = ViabilityEnv(cfg)
    obs = env.reset()
    stride = max(1e-9, agent.stride_plan)
    series = []
    steps = 0
    for _ in range(HORIZON):
        if not obs.alive:
            break
        if steps % SAMPLE_EVERY == 0:
            pos = obs.position
            rows = []
            for r in cfg.resources:
                rem = env.resource_remaining(r.entity_id)
                if rem <= 0:
                    continue
                d = math.hypot(r.x - pos[0], r.y - pos[1])
                rows.append((math.ceil(d / stride), rem))
            rec = {"t": steps, "energy": round(obs.energy, 2), "n_stocked_world": len(rows)}
            for k in KS:
                ins = [x for x in rows if x[0] <= k]
                rec["n%d" % k] = len(ins)
                rec["rem%d" % k] = round(sum(x[1] for x in ins), 1)
            series.append(rec)
        a = agent.act(obs)
        r = env.step(a)
        agent.learn_step(a, r.info, r.observation)
        obs = r.observation
        steps += 1
    return {"block": tag, "seed": seed, "scale": scale, "steps": steps,
            "alive": int(steps >= HORIZON), "series": series}


def med(xs):
    if not xs:
        return None
    xs = sorted(xs)
    return xs[len(xs) // 2]


def at_step(rows, t, key):
    vals = [rec[key] for r in rows for rec in r["series"] if rec["t"] == t]
    return {"n": len(vals), "median": med(vals),
            "mean": round(sum(vals) / len(vals), 2) if vals else None,
            "zero_share": round(sum(1 for v in vals if v == 0) / len(vals), 3) if vals else None}


def main() -> int:
    out_path = os.path.join(ROOT, "results", "supply_census_20261113.json")
    if os.path.exists(out_path):
        print("REFUSING to overwrite", out_path)
        return 2
    t0 = time.time()
    tasks = [(tag, base + i, sc) for tag, base in BLOCKS.items()
             for i in range(N) for sc in SCALES]
    with Pool(int(os.environ.get("AXIS_WORKERS", "6"))) as pool:
        rows = pool.map(life, tasks, chunksize=8)
    alive = [r for r in rows if r["alive"]]
    dead = [r for r in rows if not r["alive"]]
    steps_grid = [50, 100, 150, 200, 250]
    out = {"registry": "docs/464", "family": FAMILY, "lives": len(rows),
           "seconds": round(time.time() - t0, 1),
           "resources_per_world": len(transfer_world(FAMILY, 949220).resources),
           "grid": {}}
    for t in steps_grid:
        out["grid"][str(t)] = {
            "survivors": {k: at_step(alive, t, k) for k in ("n1", "n3", "n5", "rem5", "energy")},
            "deaths": {k: at_step(dead, t, k) for k in ("n1", "n3", "n5", "rem5", "energy")},
        }
    # whole-life exposure-normalised measure
    for name, g in (("survivors", alive), ("deaths", dead)):
        per = []
        for r in g:
            seq = r["series"]
            if not seq:
                continue
            per.append(sum(rec["n5"] for rec in seq) / len(seq))
        out[name + "_mean_n5_over_life"] = round(sum(per) / len(per), 3) if per else None
    out["rows"] = rows
    json.dump(out, open(out_path, "w", encoding="utf-8"), ensure_ascii=False, indent=1)

    print("lives %d | resources/world %d | seconds %.1f"
          % (len(rows), out["resources_per_world"], out["seconds"]))
    for t in steps_grid:
        g = out["grid"][str(t)]
        s, d = g["survivors"], g["deaths"]
        print("t=%3d | survivors n=%3d n5 %.2f rem5 %s | deaths n=%3d n5 %.2f rem5 %s"
              % (t, s["n5"]["n"], s["n5"]["mean"], s["rem5"]["mean"],
                 d["n5"]["n"], d["n5"]["mean"], d["rem5"]["mean"]))
    print("life-mean n5: survivors %.3f | deaths %.3f"
          % (out["survivors_mean_n5_over_life"], out["deaths_mean_n5_over_life"]))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
