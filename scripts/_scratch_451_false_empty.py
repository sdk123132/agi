"""docs/451 probe: does the agent ever mark a resource empty while it still has charge?

docs/449 left one lever: at the break, truth says food is one step away but the
agent's own scan finds nothing worth going to. The candidate explanation is a
"false empty": the entity sits in `depleted` (or its estimate is 0) while the true
remaining charge is still positive, so it is skipped forever.

Per entity-step we record:
  est_zero      m["rem"] <= 0
  in_depleted   eid in agent.depleted
  true_pos      env.resource_remaining(eid) > 0
and count the two "false empty" combinations, plus how much charge was missed.

output: results/false_empty_probe_20261112.json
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
    ent_steps = dep_false = est_zero_false = 0
    missed = 0.0
    worst = None
    for _ in range(HORIZON):
        if not obs.alive:
            break
        for eid, m in agent.ents.items():
            ent_steps += 1
            try:
                true_rem = env.resource_remaining(eid)
            except Exception:
                true_rem = m["rem"]
            if true_rem <= 0:
                continue
            dep = eid in agent.depleted
            est0 = m["rem"] <= 0
            if dep:
                dep_false += 1
            if est0:
                est_zero_false += 1
            if dep or est0:
                missed += true_rem
                if worst is None or true_rem > worst:
                    worst = round(true_rem, 1)
        a = agent.act(obs)
        r = env.step(a)
        agent.learn_step(a, r.info, r.observation)
        obs = r.observation
        steps += 1
    return {"block": tag, "seed": seed, "scale": scale, "steps": steps,
            "alive": int(steps >= HORIZON), "ent_steps": ent_steps,
            "dep_false": dep_false, "est_zero_false": est_zero_false,
            "missed_charge": round(missed, 1), "worst_single": worst}


def main() -> int:
    out_path = os.path.join(ROOT, "results", "false_empty_probe_20261112.json")
    if os.path.exists(out_path):
        print("REFUSING to overwrite", out_path)
        return 2
    t0 = time.time()
    tasks = [(tag, base + i, sc) for tag, base in BLOCKS.items()
             for i in range(N) for sc in SCALES]
    with Pool(int(os.environ.get("AXIS_WORKERS", "6"))) as pool:
        rows = pool.map(life, tasks, chunksize=8)

    tot = {k: sum(r[k] for r in rows) for k in
           ("ent_steps", "dep_false", "est_zero_false", "missed_charge")}
    lives_any = sum(1 for r in rows if r["dep_false"] > 0 or r["est_zero_false"] > 0)
    out = {"registry": "docs/451", "family": FAMILY, "lives": len(rows),
           "seconds": round(time.time() - t0, 1), "totals": tot,
           "lives_with_false_empty": lives_any,
           "worst_single_charge": max((r["worst_single"] or 0) for r in rows),
           "rows": rows,
           "note": "condition: every entity-step of 384 lives; false empty = depleted "
                   "or estimate 0 while true remaining > 0"}
    json.dump(out, open(out_path, "w", encoding="utf-8"), ensure_ascii=False, indent=1)

    print("lives %d entity-steps %d" % (len(rows), tot["ent_steps"]))
    print("  in depleted but true>0 : %d (%.4f)" % (tot["dep_false"], tot["dep_false"] / max(1, tot["ent_steps"])))
    print("  est 0 but true>0       : %d (%.4f)" % (tot["est_zero_false"], tot["est_zero_false"] / max(1, tot["ent_steps"])))
    print("  lives with any         : %d/%d" % (lives_any, len(rows)))
    print("  charge missed (sum)    : %.1f | worst single %.1f"
          % (tot["missed_charge"], out["worst_single_charge"]))
    print("seconds", out["seconds"])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
