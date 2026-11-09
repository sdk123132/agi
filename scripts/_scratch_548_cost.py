"""docs/548 P3: what would a 2-ply decision cost?

Measures, on one life per family, the per-decision cost of
  - the current single-ply act,
  - a deepcopy of (agent, env) plus one simulated action and one re-act
    (the unit a 2-ply evaluation would pay per candidate).
No engine edit; nothing is scored.

output: results/twoply_cost_20261116.json
"""
from __future__ import annotations

import copy
import json
import os
import sys
import time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, "scripts"))
sys.path.insert(0, os.path.join(ROOT, "src"))

from scripts.curiosity_exploration import CuriosityAgent
from scripts.l2real_neural_transfer import HORIZON, THETA
from viability_agi.environment import ViabilityEnv
from viability_agi.perturbations import transfer_world

SEEDS = {"sparse_short6": 1105300, "sparse_mid6": 1106500, "sense_long": 1107700}


def one(family, seed):
    cfg = transfer_world(family, seed)
    agent = CuriosityAgent(cfg, theta=dict(THETA), sense_prior=4.0, mark_mode="lo",
                           plan=True, plan_min_lo=True)
    agent.reset()
    env = ViabilityEnv(cfg)
    obs = env.reset()
    n_act = n_sim = 0
    t_act = t_sim = 0.0
    steps = 0
    while steps < HORIZON and obs.alive:
        t0 = time.perf_counter()
        a = agent.act(obs)
        t_act += time.perf_counter() - t0
        n_act += 1

        t0 = time.perf_counter()
        ag2, ev2 = copy.deepcopy(agent), copy.deepcopy(env)
        tgt = (obs.position[0] + a.dx * 3, obs.position[1] + a.dy * 3)
        first = ag2._move_toward(obs.position, tgt[0], tgt[1])
        r2 = ev2.step(first)
        ag2.learn_step(first, r2.info, r2.observation)
        if r2.observation.alive:
            ag2.act(r2.observation)
        t_sim += time.perf_counter() - t0
        n_sim += 1

        r = env.step(a)
        agent.learn_step(a, r.info, r.observation)
        obs = r.observation
        steps += 1
    return {"family": family, "steps": steps,
            "act_ms": round(1000 * t_act / max(1, n_act), 3),
            "sim_ms": round(1000 * t_sim / max(1, n_sim), 3)}


def main() -> int:
    out_path = os.path.join(ROOT, "results", "twoply_cost_20261116.json")
    if os.path.exists(out_path):
        print("REFUSING to overwrite", out_path)
        return 2
    rows = [one(f, s) for f, s in SEEDS.items()]
    for r in rows:
        r["ratio_sim_over_act"] = round(r["sim_ms"] / r["act_ms"], 2) if r["act_ms"] else None
    # projected wall time for the 549 design: 3 families x 12 blocks x 8 seeds x 200 steps
    steps = 3 * 12 * 8 * 200
    act_s = sum(r["act_ms"] for r in rows) / len(rows) / 1000
    sim_s = sum(r["sim_ms"] for r in rows) / len(rows) / 1000
    for k in (1, 3, 5):
        proj = steps * (act_s + k * sim_s) / 6
        rows.append({"candidates_k": k, "projected_min_6workers": round(proj / 60, 2)})
    out = {"registry": "docs/548", "seeds": SEEDS, "rows": rows,
           "policy_steps_assumed": steps}
    json.dump(out, open(out_path, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print(json.dumps(out, ensure_ascii=False, indent=1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
