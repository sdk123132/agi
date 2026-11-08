"""docs/432: can belief and oracle ever diverge in this engine?

AL138/F216: the oracle twin in docs/430 was guaranteed to pass, because
  (a) estimated remaining == true remaining in a single-consumer world, and
  (b) trust = 0.5**misses, and entities with misses tend to be cooled/depleted,
      so they barely appear in an option scan at all.

This probe measures the two channels directly, over the same 384 lives:
  trust_below_one_with_charge : entity-steps where trust < 1 AND rem > 0
  rem_mismatch                : entity-steps where _rem_of(m) != env.resource_remaining(id)

If both counts are zero the channels are identical BY CONSTRUCTION and the 0.000
in docs/430 carries no evidential weight - it is a property of the engine, not a
measurement of the agent.

output: results/channel_divergence_20261112.json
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
    ent_steps = 0
    trust_lt1 = 0
    trust_lt1_with_charge = 0
    rem_mismatch = 0
    steps = 0
    for _ in range(HORIZON):
        if not obs.alive:
            break
        for eid, m in agent.ents.items():
            ent_steps += 1
            tr = agent._trust(eid)
            if tr < 1.0:
                trust_lt1 += 1
                if m["rem"] > 0:
                    trust_lt1_with_charge += 1
            try:
                true_rem = env.resource_remaining(eid)
            except Exception:
                true_rem = m["rem"]
            if abs(agent._rem_of(m) - true_rem) > 1e-9:
                rem_mismatch += 1
        a = agent.act(obs)
        r = env.step(a)
        agent.learn_step(a, r.info, r.observation)
        obs = r.observation
        steps += 1
    return {"block": tag, "seed": seed, "scale": scale, "steps": steps,
            "alive": int(steps >= HORIZON), "ent_steps": ent_steps,
            "trust_lt1": trust_lt1, "trust_lt1_with_charge": trust_lt1_with_charge,
            "rem_mismatch": rem_mismatch}


def main() -> int:
    out_path = os.path.join(ROOT, "results", "channel_divergence_20261112.json")
    if os.path.exists(out_path):
        print("REFUSING to overwrite", out_path)
        return 2
    t0 = time.time()
    tasks = [(tag, base + i, sc) for tag, base in BLOCKS.items()
             for i in range(N) for sc in SCALES]
    with Pool(int(os.environ.get("AXIS_WORKERS", "6"))) as pool:
        rows = pool.map(life, tasks, chunksize=8)
    tot = {k: sum(r[k] for r in rows) for k in
           ("ent_steps", "trust_lt1", "trust_lt1_with_charge", "rem_mismatch")}
    out = {"registry": "docs/432", "family": FAMILY, "lives": len(rows),
           "seconds": round(time.time() - t0, 1), "totals": tot,
           "channels_can_diverge": tot["trust_lt1_with_charge"] > 0 or tot["rem_mismatch"] > 0,
           "rows": rows,
           "note": "if channels_can_diverge is false, the 0.000 in docs/430 is a "
                   "construction result with zero power"}
    json.dump(out, open(out_path, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print("lives %d | entity-steps %d" % (len(rows), tot["ent_steps"]))
    print("  trust<1 entity-steps      : %d" % tot["trust_lt1"])
    print("  trust<1 AND rem>0         : %d   <- the only channel that could diverge"
          % tot["trust_lt1_with_charge"])
    print("  _rem_of != true_rem       : %d" % tot["rem_mismatch"])
    print("  can diverge: %s" % out["channels_can_diverge"])
    print("seconds", out["seconds"])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
