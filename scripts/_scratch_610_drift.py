"""docs/610 zero-drift: the added `rate` / `rate_rt` pick modes must not move any
existing behaviour.  Forty lives are replayed against the pinned pre-610 module:
20 with the adopted cells table on sparse_mid6, 20 with the default value policy on
sparse_short6.  The new branches are reachable only when frontier_pick is
"rate"/"rate_rt", so the expectation is 0/40 mismatches.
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

PINNED = os.path.join(ROOT, "algo_lab", "pinned", "curiosity_exploration_pre610.py")


def load_pinned():
    spec = importlib.util.spec_from_file_location("curiosity_pre610", PINNED)
    mod = importlib.util.module_from_spec(spec)
    sys.modules["curiosity_pre610"] = mod
    spec.loader.exec_module(mod)
    return mod


def run(mod, family, seed, pick):
    cfg = transfer_world(family, seed)
    kw = dict(theta=dict(THETA), sense_prior=4.0, mark_mode="lo",
              plan=True, plan_min_lo=True)
    if pick != "value":
        kw.update(frontier_pick=pick, pick_margin=0.10)
    agent = mod.CuriosityAgent(cfg, **kw)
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
    dig.update(repr((steps, int(obs.alive), agent.census.get("forage", 0))).encode())
    return dig.hexdigest()[:16], steps


def main() -> int:
    out_path = os.path.join(ROOT, "results", "pick_drift_20261117_b.json")
    if os.path.exists(out_path):
        print("REFUSING to overwrite", out_path)
        return 2
    old = load_pinned()
    rows, bad = [], 0
    for i in range(20):
        for family, pick in (("sparse_mid6", "cells"), ("sparse_short6", "value")):
            seed = 1024000 + i
            a, sa = run(old, family, seed, pick)
            b, sb = run(new_mod, family, seed, pick)
            same = a == b and sa == sb
            bad += 0 if same else 1
            rows.append({"seed": seed, "family": family, "pick": pick,
                         "same": same, "steps": sa})
    json.dump({"registry": "docs/610", "lives": len(rows), "mismatch": bad, "rows": rows},
              open(out_path, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print("zero drift: %d/%d mismatched" % (bad, len(rows)))
    return 0 if bad == 0 else 1


if __name__ == "__main__":
    raise SystemExit(main())
