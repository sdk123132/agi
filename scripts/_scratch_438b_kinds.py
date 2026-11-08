"""docs/438 (v2): count every action kind, so the step budget closes by construction.

The previous probe only counted move / rest_hold / rest, so any step from another
branch (rest_floor, self_pred_follow, sense, a failed forage, ...) fell out of the
ledger and the residual looked mysterious. Here every step is assigned exactly one
kind, and the identity is checked as:

    steps == sum(kind_counts)

Then the open question from docs/436 - what fills the gap between "steps" and
"steps inside inter-meal intervals" - is answered by listing the kinds.

output: results/interval_probe3_20261112.json
"""
from __future__ import annotations

import dataclasses
import json
import os
import sys
import time
from multiprocessing import Pool
from collections import Counter

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, "scripts"))
sys.path.insert(0, os.path.join(ROOT, "src"))

from scripts.curiosity_exploration import CuriosityAgent
from scripts.l2real_neural_transfer import HORIZON, THETA
from viability_agi.environment import ViabilityEnv
from viability_agi.perturbations import transfer_world

FAMILY = os.environ.get("ES_FAMILY", "sparse_short6")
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
    kinds: Counter = Counter()
    first_forage = None
    for _ in range(HORIZON):
        if not obs.alive:
            break
        a = agent.act(obs)
        r = env.step(a)
        agent.learn_step(a, r.info, r.observation)
        obs = r.observation
        steps += 1
        kinds[a.kind.value] += 1
        if a.kind.value == "forage" and first_forage is None:
            first_forage = steps
    return {"block": tag, "seed": seed, "scale": scale, "steps": steps,
            "alive": int(steps >= HORIZON), "kinds": dict(kinds),
            "sum_kinds": sum(kinds.values()),
            "first_forage": first_forage or 0}


def main() -> int:
    out_path = os.path.join(ROOT, "results", "interval_probe3_20261112.json")
    if os.path.exists(out_path):
        print("REFUSING to overwrite", out_path)
        return 2
    t0 = time.time()
    tasks = [(tag, base + i, sc) for tag, base in BLOCKS.items()
             for i in range(N) for sc in SCALES]
    with Pool(int(os.environ.get("AXIS_WORKERS", "6"))) as pool:
        rows = pool.map(life, tasks, chunksize=8)

    bad = [r for r in rows if r["sum_kinds"] != r["steps"]]
    tot = Counter()
    for r in rows:
        tot.update(r["kinds"])
    steps = sum(r["steps"] for r in rows)

    out = {"registry": "docs/438", "family": FAMILY, "lives": len(rows),
           "steps": steps, "seconds": round(time.time() - t0, 1),
           "kind_totals": dict(tot),
           "kind_shares": {k: v / steps for k, v in tot.items()},
           "identity_violations": len(bad),
           "rows": rows,
           "identity": "steps == sum(kind_counts) by construction"}
    json.dump(out, open(out_path, "w", encoding="utf-8"), ensure_ascii=False, indent=1)

    print("lives %d steps %d | identity violations %d" % (len(rows), steps, len(bad)))
    for k, v in sorted(out["kind_shares"].items(), key=lambda kv: -kv[1]):
        print("  %-6s %7d  %.3f" % (k, tot[k], v))
    print("seconds", out["seconds"])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
