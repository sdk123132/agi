"""docs/473 runner: delayed-trigger rule A/B (deployable form of the docs/469 rule).

Arm base : plan_full_lo = False for the whole life.
Arm rule : same until the end of step 10; if the agent then knows no stocked resource,
           plan_full_lo is switched on for the rest of the life (the attribute is read
           per decision, so no engine change is needed).

Population: all lives (no n10 preselect) - the rule selects, so the block-level delta is
the deployable net effect, not a conditional effect.

output: results/rule_ab_rows_20261113.json  (refuses to overwrite)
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
BLOCKS = [1005000, 1005100, 1005200, 1005300, 1005400, 1005500, 1005600, 1005700,
          1005800, 1005900, 1006000, 1006100, 1006200, 1006300, 1006400, 1006500,
          1006600, 1006700, 1006800, 1006900, 1007000, 1007100, 1007200, 1007300,
          1007400, 1007500, 1007600, 1007700, 1007800, 1007900, 1008000]
N, SCALES = 32, [0.6, 0.8, 1.0, 1.2]
TRIGGER_STEP = 10


def known_stocked(agent):
    n = 0
    for eid, m in agent.ents.items():
        if eid in agent.depleted or m["rem"] <= 0:
            continue
        if agent.t < m.get("cool", 0):
            continue
        n += 1
    return n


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
                           plan=True, plan_min_lo=True, plan_full_lo=False)
    agent.reset()
    env = ViabilityEnv(cfg)
    obs = env.reset()
    sigs = []
    steps = 0
    triggered = 0
    for _ in range(HORIZON):
        if not obs.alive:
            break
        if arm == "rule" and steps == TRIGGER_STEP and not triggered:
            if known_stocked(agent) == 0:
                agent.plan_full_lo = True
                triggered = 1
            else:
                triggered = -1          # evaluated, did not fire
        a = agent.act(obs)
        sigs.append(signature(a))
        r = env.step(a)
        agent.learn_step(a, r.info, r.observation)
        obs = r.observation
        steps += 1
    return {"steps": steps, "alive": int(steps >= HORIZON), "sigs": sigs,
            "triggered": max(0, triggered)}


def life(args):
    blk, seed, scale = args
    base = run_arm("base", seed, scale)
    rule = run_arm("rule", seed, scale)
    n = min(len(base["sigs"]), len(rule["sigs"]))
    diff = sum(1 for i in range(n) if base["sigs"][i] != rule["sigs"][i])
    return {"block": blk, "seed": seed, "scale": scale,
            "base_alive": base["alive"], "rule_alive": rule["alive"],
            "triggered": rule["triggered"], "compared": n, "diff": diff}


def main() -> int:
    out_path = os.path.join(ROOT, "results", "rule_ab_rows_20261113.json")
    if os.path.exists(out_path):
        print("REFUSING to overwrite", out_path)
        return 2
    t0 = time.time()
    tasks = [(blk, blk + i, sc) for blk in BLOCKS for i in range(N) for sc in SCALES]
    with Pool(int(os.environ.get("AXIS_WORKERS", "6"))) as pool:
        rows = pool.map(life, tasks, chunksize=8)
    out = {"registry": "docs/473", "family": FAMILY, "blocks": len(BLOCKS),
           "pairs": len(rows), "seconds": round(time.time() - t0, 1), "rows": rows}
    json.dump(out, open(out_path, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    b = sum(r["base_alive"] for r in rows) / len(rows)
    ru = sum(r["rule_alive"] for r in rows) / len(rows)
    trig = [r for r in rows if r["triggered"] == 1]
    print("pairs %d blocks %d seconds %.1f" % (len(rows), len(BLOCKS), out["seconds"]))
    print("survival base %.4f rule %.4f delta %+.4f" % (b, ru, ru - b))
    print("triggered %d/%d = %.4f" % (len(trig), len(rows), len(trig) / len(rows)))
    if trig:
        cs = sum(r["compared"] for r in trig)
        ds = sum(r["diff"] for r in trig)
        print("action diff among triggered %d/%d = %.4f" % (ds, cs, ds / max(1, cs)))
    print("action diff overall %d/%d = %.4f"
          % (sum(r["diff"] for r in rows), sum(r["compared"] for r in rows),
             sum(r["diff"] for r in rows) / max(1, sum(r["compared"] for r in rows))))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
