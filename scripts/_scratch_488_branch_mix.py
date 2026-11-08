"""docs/488 probe: which branch decides the action, in each family, under base vs p3?

docs/487: P3 expands in sparse_short6 (meals +40%) but contracts in sparse_8 (meals -12%,
nearby source use halved). Same switch, opposite behaviour. This counts the decision
branches (the agent's own `census`) per life so the divergence can be located:

  plan_chain / plan_frontier  planning picks a chain target or a frontier target
  target_chain / target_frontier  movement toward such a target
  gamble_entity               a priced gamble on a known entity
  deep_sweep                  exploration sweep
  rest / rest_hold / rest_floor / move_full   waiting and room handling
  flee / escape / forage / probe

Population: the n10=1 worlds already used by docs/478 (short6) and docs/481 (sparse_8);
16 blocks per family to keep it cheap. No engine change: census already exists.

output: results/branch_mix_20261113.json  (refuses to overwrite)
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
KEYS = ("plan_chain", "plan_frontier", "target_chain", "target_frontier",
        "gamble_entity", "deep_sweep", "move_full", "rest_hold", "rest",
        "rest_floor", "flee", "probe", "forage")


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
    for _ in range(HORIZON):
        if not obs.alive:
            break
        a = agent.act(obs)
        r = env.step(a)
        agent.learn_step(a, r.info, r.observation)
        obs = r.observation
        steps += 1
    return {"family": family, "arm": arm, "seed": seed, "scale": scale,
            "steps": steps, "alive": int(steps >= HORIZON),
            "census": {k: agent.census.get(k, 0) for k in KEYS}}


def task(args):
    family, plan_key, blk, seed, scale = args
    out = {"family": family, "block": blk}
    for arm in ("base", "p3"):
        out[arm] = run_arm(family, arm, seed, scale)
    return out


def main() -> int:
    out_path = os.path.join(ROOT, "results", "branch_mix_20261113.json")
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
                    tasks.append((fam, fname, b["id"], seed, sc))
    t0 = time.time()
    with Pool(int(os.environ.get("AXIS_WORKERS", "6"))) as pool:
        rows = pool.map(task, tasks, chunksize=8)

    agg = {}
    for fam in plans:
        for arm in ("base", "p3"):
            g = [r[arm] for r in rows if r["family"] == fam]
            steps = sum(x["steps"] for x in g)
            tot = {k: sum(x["census"][k] for x in g) for k in KEYS}
            agg["%s|%s" % (fam, arm)] = {
                "lives": len(g),
                "survival": round(sum(x["alive"] for x in g) / len(g), 4),
                "steps": steps,
                "per_step": {k: round(tot[k] / max(1, steps), 4) for k in KEYS},
                "counts": tot}
    out = {"registry": "docs/488", "blocks_per_family": NB, "lives": len(rows) * 2,
           "seconds": round(time.time() - t0, 1), "aggregate": agg, "rows": rows}
    json.dump(out, open(out_path, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    for k, v in agg.items():
        top = sorted(v["per_step"].items(), key=lambda kv: -kv[1])[:5]
        print("%-22s surv %.3f steps %6d | %s"
              % (k, v["survival"], v["steps"],
                 "  ".join("%s %.3f" % (a, b) for a, b in top)))
    print("lives %d seconds %.1f" % (out["lives"], out["seconds"]))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
