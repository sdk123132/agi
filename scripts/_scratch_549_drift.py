"""docs/549 zero-drift: commit_steps=0 must match the pinned pre-549 module.

40 lives, base policy, digest of (kind, dx, dy).  New module vs pinned copy.

output: results/commit_drift_20261116.json
"""
from __future__ import annotations

import hashlib
import importlib.util
import json
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, "scripts"))
sys.path.insert(0, os.path.join(ROOT, "src"))

import scripts.curiosity_exploration as new_mod                       # noqa: E402
from scripts.l2real_neural_transfer import HORIZON, THETA            # noqa: E402
from viability_agi.environment import ViabilityEnv                   # noqa: E402
from viability_agi.perturbations import transfer_world               # noqa: E402

PINNED = os.path.join(ROOT, "algo_lab", "pinned", "curiosity_exploration_pre549.py")


def load_pinned():
    spec = importlib.util.spec_from_file_location("curiosity_pre549", PINNED)
    mod = importlib.util.module_from_spec(spec)
    sys.modules["curiosity_pre549"] = mod
    spec.loader.exec_module(mod)
    return mod


def run(mod, seed):
    cfg = transfer_world("sparse_short6", seed)
    agent = mod.CuriosityAgent(cfg, theta=dict(THETA), sense_prior=4.0, mark_mode="lo",
                               plan=True, plan_min_lo=True)
    agent.reset()
    env = ViabilityEnv(cfg)
    obs = env.reset()
    dig = hashlib.sha256()
    steps = 0
    while steps < HORIZON and obs.alive:
        a = agent.act(obs)
        dig.update(repr((a.kind.value, round(a.dx, 6), round(a.dy, 6))).encode())
        r = env.step(a)
        agent.learn_step(a, r.info, r.observation)
        obs = r.observation
        steps += 1
    return dig.hexdigest()[:16], steps


def main() -> int:
    out_path = os.path.join(ROOT, "results", "commit_drift_20261116.json")
    if os.path.exists(out_path):
        print("REFUSING to overwrite", out_path)
        return 2
    old = load_pinned()
    bad, rows = 0, []
    for i in range(40):
        seed = 1024000 + i
        a, sa = run(old, seed)
        b, sb = run(new_mod, seed)
        same = a == b and sa == sb
        bad += 0 if same else 1
        rows.append({"seed": seed, "same": same, "steps": sa})
    out = {"registry": "docs/549", "lives": 40, "mismatch": bad, "rows": rows}
    json.dump(out, open(out_path, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print("zero drift: %d/40 mismatched" % bad)
    return 0 if bad == 0 else 1


if __name__ == "__main__":
    raise SystemExit(main())
