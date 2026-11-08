"""docs/468 runner: does plan_full_lo (the adopted in-family policy) help the n10=0 subgroup?

Paired within (block, seed, scale): both arms run in the same process so the action
sequences can be compared step by step (G1) and the survival difference is within-world.

Seed plan: results/n10_seed_plan_v2_20261113.json (31 blocks x 16 seeds, n10=0 at spawn).

output: results/p3_worst_spawn_rows_20261113.json  (refuses to overwrite)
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

FAMILY = "sparse_short6"
SCALES = [0.6, 0.8, 1.0, 1.2]


def signature(a):
    kind = getattr(a, "kind", None)
    parts = [str(getattr(kind, "value", kind))]
    for f in ("target", "tx", "ty", "x", "y", "entity", "eid"):
        if hasattr(a, f):
            v = getattr(a, f)
            parts.append("%s=%s" % (f, round(v, 4) if isinstance(v, float) else v))
    return "|".join(parts)


def run_arm(arm, seed, scale):
    cfg = transfer_world(FAMILY, seed)
    cfg = dataclasses.replace(cfg, initial_energy=cfg.initial_energy * scale)
    agent = CuriosityAgent(cfg, theta=dict(THETA), sense_prior=4.0, mark_mode="lo",
                           plan=True, plan_min_lo=True,
                           plan_full_lo=(arm == "p3"))
    agent.reset()
    env = ViabilityEnv(cfg)
    obs = env.reset()
    sigs = []
    steps = 0
    for _ in range(HORIZON):
        if not obs.alive:
            break
        a = agent.act(obs)
        sigs.append(signature(a))
        r = env.step(a)
        agent.learn_step(a, r.info, r.observation)
        obs = r.observation
        steps += 1
    return {"steps": steps, "alive": int(steps >= HORIZON), "sigs": sigs}


def life(args):
    blk, seed, scale, bands = args
    base = run_arm("base", seed, scale)
    p3 = run_arm("p3", seed, scale)
    n = min(len(base["sigs"]), len(p3["sigs"]))
    diff = sum(1 for i in range(n) if base["sigs"][i] != p3["sigs"][i])
    return {"block": blk, "bands": bands, "seed": seed, "scale": scale,
            "base_alive": base["alive"], "p3_alive": p3["alive"],
            "base_steps": base["steps"], "p3_steps": p3["steps"],
            "compared": n, "diff": diff}


def main() -> int:
    out_path = os.path.join(ROOT, "results", "p3_worst_spawn_rows_20261113.json")
    if os.path.exists(out_path):
        print("REFUSING to overwrite", out_path)
        return 2
    plan = json.load(open(os.path.join(ROOT, "results", "n10_seed_plan_v2_20261113.json"),
                          encoding="utf-8"))
    blocks = plan["blocks"]
    t0 = time.time()
    tasks = [(b["id"], seed, sc, b["bands"]) for b in blocks
             for seed in b["seeds"] for sc in SCALES]
    with Pool(int(os.environ.get("AXIS_WORKERS", "6"))) as pool:
        rows = pool.map(life, tasks, chunksize=8)
    out = {"registry": "docs/468", "family": FAMILY, "subgroup": "n10=0",
           "blocks": len(blocks), "lives": len(rows),
           "seconds": round(time.time() - t0, 1), "rows": rows}
    json.dump(out, open(out_path, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    b = sum(r["base_alive"] for r in rows) / len(rows)
    p = sum(r["p3_alive"] for r in rows) / len(rows)
    cmp_steps = sum(r["compared"] for r in rows)
    diff = sum(r["diff"] for r in rows)
    print("lives %d blocks %d seconds %.1f" % (len(rows), len(blocks), out["seconds"]))
    print("survival base %.4f p3 %.4f delta %+.4f" % (b, p, p - b))
    print("actions differ %d/%d = %.4f" % (diff, cmp_steps, diff / max(1, cmp_steps)))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
