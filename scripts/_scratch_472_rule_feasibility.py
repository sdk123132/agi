"""docs/472 probe: is the docs/469 conditional rule even deployable?

The rule was defined on the TRUTH bucket n10=0 (no stocked resource within 10 steps at
spawn). The agent cannot see 10 steps: sensor_r = 4.0. So the deployable version has to
use what the agent knows.

Two questions:
  Q1  at t=0, how often does the "nothing known" trigger fire, and how well does it
      separate the true n10 buckets? (a trigger that fires on 90% of worlds is a
      global default, which docs/371 forbids)
  Q2  does waiting help? measure the same separation at t = 10 / 20 / 50.

Per life: truth n10 at spawn, and at each checkpoint the number of KNOWN stocked
entities (agent.ents with rem>0, not depleted, not cooling).

output: results/rule_feasibility_20261113.json  (refuses to overwrite)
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
CHECKS = (0, 10, 20, 50)


def known_stocked(agent):
    n = 0
    for eid, m in agent.ents.items():
        if eid in agent.depleted or m["rem"] <= 0:
            continue
        if agent.t < m.get("cool", 0):
            continue
        n += 1
    return n


def life(args):
    tag, seed, scale = args
    cfg = transfer_world(FAMILY, seed)
    cfg = dataclasses.replace(cfg, initial_energy=cfg.initial_energy * scale)
    agent = CuriosityAgent(cfg, theta=dict(THETA), sense_prior=4.0, mark_mode="lo",
                           plan=True, plan_min_lo=True)
    agent.reset()
    env = ViabilityEnv(cfg)
    obs = env.reset()
    pos0 = obs.position
    n10 = sum(1 for r in cfg.resources
              if env.resource_remaining(r.entity_id) > 0
              and math.ceil(math.hypot(r.x - pos0[0], r.y - pos0[1])) <= 10)
    steps = 0
    snap = {}
    for _ in range(HORIZON):
        if not obs.alive:
            break
        if steps in CHECKS:
            snap[str(steps)] = known_stocked(agent)
        a = agent.act(obs)
        r = env.step(a)
        agent.learn_step(a, r.info, r.observation)
        obs = r.observation
        steps += 1
    return {"block": tag, "seed": seed, "scale": scale, "steps": steps,
            "alive": int(steps >= HORIZON), "n10": n10, "known": snap}


def main() -> int:
    out_path = os.path.join(ROOT, "results", "rule_feasibility_20261113.json")
    if os.path.exists(out_path):
        print("REFUSING to overwrite", out_path)
        return 2
    t0 = time.time()
    tasks = [(tag, base + i, sc) for tag, base in BLOCKS.items()
             for i in range(N) for sc in SCALES]
    with Pool(int(os.environ.get("AXIS_WORKERS", "6"))) as pool:
        rows = pool.map(life, tasks, chunksize=8)
    buckets = {}
    for r in rows:
        b = min(3, r["n10"])
        buckets.setdefault(b, []).append(r)
    out = {"registry": "docs/472", "family": FAMILY, "lives": len(rows),
           "seconds": round(time.time() - t0, 1), "by_n10": {}, "rows": rows}
    for b in sorted(buckets):
        g = buckets[b]
        per_t = {}
        for t in CHECKS:
            vals = [r["known"].get(str(t), None) for r in g if r["steps"] > t]
            vals = [v for v in vals if v is not None]
            if not vals:
                continue
            blind = sum(1 for v in vals if v == 0)
            per_t[str(t)] = {"n": len(vals), "blind_share": round(blind / len(vals), 3),
                             "mean_known": round(sum(vals) / len(vals), 2)}
        out["by_n10"][str(b)] = {"lives": len(g), "by_t": per_t}
    json.dump(out, open(out_path, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print("lives %d | seconds %.1f" % (len(rows), out["seconds"]))
    print("n10 bucket -> blind share at t=0/10/20/50 (mean known at t=20)")
    for b, v in out["by_n10"].items():
        bt = v["by_t"]
        print(" n10=%s n=%3d | %s | mean_known@20 %s"
              % (b, v["lives"],
                 " ".join(bt[str(t)]["blind_share"] if str(t) in bt else "-" for t in CHECKS),
                 bt.get("20", {}).get("mean_known")))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
