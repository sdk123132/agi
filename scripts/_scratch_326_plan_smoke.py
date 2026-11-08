"""docs/326: is the new plan slot actually live? (docs/303 lesson: check before judging)

Legacy (no hook) vs always-chain logit (-1) vs always-frontier logit (+1), same seeds,
action-sequence divergence.

output: results/plan_slot_smoke_20261108.json  (refuses to overwrite)
"""
from __future__ import annotations

import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "src"))

from scripts.curiosity_exploration import CuriosityAgent
from scripts.l2real_neural_transfer import HORIZON, THETA
from viability_agi.environment import ViabilityEnv
from viability_agi.perturbations import transfer_world

FAMILIES = ["sense_long", "sparse_short6"]
SEEDS = range(949_100, 949_130)


def life(family, seed, hook):
    cfg = transfer_world(family, seed)
    agent = CuriosityAgent(cfg, plan=True, theta=dict(THETA), sense_prior=4.0,
                           mark_mode="lo", plan_min_lo=True, plan_hook=hook)
    agent.reset()
    env = ViabilityEnv(cfg)
    obs = env.reset()
    acts = []
    for _ in range(HORIZON):
        if not obs.alive:
            break
        a = agent.act(obs)
        acts.append((a.kind.value, round(a.dx, 4), round(a.dy, 4)))
        r = env.step(a)
        agent.learn_step(a, r.info, r.observation)
        obs = r.observation
    return acts, agent.census.get("plan_hook_chain", 0) + agent.census.get("plan_hook_frontier", 0)


def first_div(a, b):
    for i, (x, y) in enumerate(zip(a, b)):
        if x != y:
            return i
    return None if len(a) == len(b) else min(len(a), len(b))


def main() -> int:
    out_path = "results/plan_slot_smoke_20261108.json"
    if os.path.exists(out_path):
        print("REFUSING to overwrite", out_path)
        return 2
    hooks = {"legacy": None,
             "always_chain": (lambda c, f, ag: -1.0),
             "always_frontier": (lambda c, f, ag: 1.0)}
    res = {}
    for family in FAMILIES:
        arms = {k: {} for k in hooks}
        for seed in SEEDS:
            for name, hook in hooks.items():
                acts, hook_calls = life(family, seed, hook)
                arms[name][seed] = (acts, hook_calls)
        row = {"n": len(list(SEEDS))}
        for name in ("always_chain", "always_frontier"):
            divs = [first_div(arms[name][s][0], arms["legacy"][s][0]) for s in SEEDS]
            row[name] = {"divergence_rate": sum(d is not None for d in divs) / len(divs),
                         "first_div_median": (sorted(d for d in divs if d is not None)[
                             len([d for d in divs if d is not None]) // 2]
                             if any(d is not None for d in divs) else None)}
        row["hook_calls_median"] = sorted(arms["always_chain"][s][1] for s in SEEDS)[len(list(SEEDS)) // 2]
        res[family] = row

    out = {"registry": "docs/326", "design": {"families": FAMILIES,
                                              "seeds": [SEEDS.start, SEEDS.stop - 1],
                                              "arms": list(hooks)},
           "cells": res,
           "verdict": {"slot_live": all(max(res[f]["always_chain"]["divergence_rate"],
                                            res[f]["always_frontier"]["divergence_rate"]) >= 0.10
                                        for f in FAMILIES)}}
    with open(out_path, "w", encoding="utf-8") as fh:
        json.dump(out, fh, indent=1)
    for f, r in res.items():
        print(f, "chain", round(r["always_chain"]["divergence_rate"], 3),
              "front", round(r["always_frontier"]["divergence_rate"], 3),
              "hook_calls_med", r["hook_calls_median"])
    print("slot_live", out["verdict"]["slot_live"])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
