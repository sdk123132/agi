"""docs/448 probe: at the break point, was the food absent, unreachable, or just "not worth it"?

docs/447: dying lives take their last meal at median step 42 with 98.5 in the tank,
then rest ~90 steps to zero.

At the first step AFTER the last meal we measure, with GROUND TRUTH:
  d_steps      = ceil(distance / stride) to the nearest resource with true rem > 0
  gain         = min(true_rem, meal, max_energy - energy)
  net_full     = gain - d*step_cost      (the policy's own pricing, 2.5/step)
  net_inc      = gain - d*move_cost      (move-only incremental, 1.5/step)

three buckets, exclusive:
  no_food      no resource with true rem > 0
  unreachable  food exists, but even the incremental price is negative
  mispriced    incremental positive, full price negative  <- the intervention target

output: results/breakpoint_probe_20261112.json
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
    break_info = None
    last_meal = None
    for _ in range(HORIZON):
        if not obs.alive:
            break
        a = agent.act(obs)
        pos, energy = obs.position, obs.energy
        r = env.step(a)
        agent.learn_step(a, r.info, r.observation)
        obs = r.observation
        steps += 1
        if a.kind.value == "forage":
            last_meal = steps
            break_info = None
            continue
        if last_meal is not None and break_info is None and steps == last_meal + 1:
            best = None
            for eid, m in agent.ents.items():
                try:
                    true_rem = env.resource_remaining(eid)
                except Exception:
                    true_rem = m["rem"]
                if true_rem <= 0:
                    continue
                d = math.hypot(m["x"] - pos[0], m["y"] - pos[1])
                st = math.ceil(d / agent.stride_plan)
                gain = min(true_rem, agent.meal, cfg.max_energy - energy)
                if best is None or st < best[0]:
                    best = (st, gain)
            if best is None:
                break_info = {"bucket": "no_food", "d_steps": None, "gain": None,
                              "net_full": None, "net_inc": None}
            else:
                st, gain = best
                net_full = gain - st * agent.step_cost
                net_inc = gain - st * cfg.move_energy_cost
                if net_inc <= 0:
                    bucket = "unreachable"
                elif net_full <= 0:
                    bucket = "mispriced"
                else:
                    bucket = "affordable_full"
                break_info = {"bucket": bucket, "d_steps": st, "gain": round(gain, 1),
                              "net_full": round(net_full, 2), "net_inc": round(net_inc, 2)}
    return {"block": tag, "seed": seed, "scale": scale, "steps": steps,
            "alive": int(steps >= HORIZON), "last_meal": last_meal or 0,
            "break": break_info}


def main() -> int:
    out_path = os.path.join(ROOT, "results", "breakpoint_probe_20261112.json")
    if os.path.exists(out_path):
        print("REFUSING to overwrite", out_path)
        return 2
    t0 = time.time()
    tasks = [(tag, base + i, sc) for tag, base in BLOCKS.items()
             for i in range(N) for sc in SCALES]
    with Pool(int(os.environ.get("AXIS_WORKERS", "6"))) as pool:
        rows = pool.map(life, tasks, chunksize=8)

    dead = [r for r in rows if not r["alive"] and r["break"]]
    surv = [r for r in rows if r["alive"] and r["break"]]

    def tally(g):
        from collections import Counter
        c = Counter(r["break"]["bucket"] for r in g)
        n = len(g)
        ds = sorted(r["break"]["d_steps"] for r in g if r["break"]["d_steps"] is not None)
        return {"n": n, "buckets": dict(c),
                "shares": {k: v / n for k, v in c.items()} if n else {},
                "median_d_steps_when_food": ds[len(ds) // 2] if ds else None}

    out = {"registry": "docs/448", "family": FAMILY, "lives": len(rows),
           "seconds": round(time.time() - t0, 1),
           "deaths": tally(dead), "survivors": tally(surv), "rows": rows,
           "note": "measured at the first step after the last meal, ground-truth rem"}
    json.dump(out, open(out_path, "w", encoding="utf-8"), ensure_ascii=False, indent=1)

    for name, t in (("deaths", out["deaths"]), ("survivors", out["survivors"])):
        print("%-9s n=%d | median d %s | %s"
              % (name, t["n"], t["median_d_steps_when_food"],
                 " ".join("%s=%.2f" % (k, v) for k, v in sorted(t["shares"].items()))))
    print("seconds", out["seconds"])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
