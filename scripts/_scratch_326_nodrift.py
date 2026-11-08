"""docs/326: no-drift receipt for the plan-slot change.

Runs a fixed small harness (2 families x 20 seeds, legacy path: plan_hook=None) and
prints a digest of the action sequences. Run once BEFORE the engine edit and once
AFTER; the two digests must be identical.

usage: python scripts/_scratch_326_nodrift.py [tag]
"""
from __future__ import annotations

import hashlib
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
SEEDS = range(949_100, 949_120)


def life(family: str, seed: int) -> list:
    cfg = transfer_world(family, seed)
    agent = CuriosityAgent(cfg, plan=True, theta=dict(THETA), sense_prior=4.0,
                           mark_mode="lo", plan_min_lo=True)
    agent.reset()
    env = ViabilityEnv(cfg)
    obs = env.reset()
    out = []
    for _ in range(HORIZON):
        if not obs.alive:
            break
        a = agent.act(obs)
        out.append((a.kind.value, round(a.dx, 6), round(a.dy, 6)))
        r = env.step(a)
        agent.learn_step(a, r.info, r.observation)
        obs = r.observation
    return out


def main() -> int:
    tag = sys.argv[1] if len(sys.argv) > 1 else "run"
    h = hashlib.sha256()
    n = 0
    for family in FAMILIES:
        for seed in SEEDS:
            acts = life(family, seed)
            n += len(acts)
            h.update(json.dumps(acts).encode())
    digest = h.hexdigest()
    print(json.dumps({"tag": tag, "lives": len(FAMILIES) * len(list(SEEDS)),
                      "actions": n, "digest": digest}))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
