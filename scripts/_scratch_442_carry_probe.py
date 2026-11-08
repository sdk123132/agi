"""docs/442 probe: what does chaining `export_carry` across lives actually do?

The engine has two exports:
  export_transfer()  family-level only (rho prior, sigma, cal, body costs)
  export_carry()     the same PLUS discovered / new_cells_seen

and the docstring of export_transfer says carrying discovered disables exploration
("the sweep cutoff fires immediately"). This probe checks whether that is what
happens when a life is chained to the previous one, and how the priors drift -
descriptive only, no arm, no verdict.

conditions (20 sequential lives each, same family, different worlds):
  chained : life k starts from export_carry() of life k-1
  fresh   : every life starts from zeros (the default)

output: results/carry_probe_20261112.json
"""
from __future__ import annotations

import dataclasses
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

FAMILY = os.environ.get("ES_FAMILY", "sparse_short6")
BASE = 949_220
N = 20


def run_life(seed: int, carry: dict | None) -> tuple[dict, dict]:
    cfg = transfer_world(FAMILY, seed)
    agent = CuriosityAgent(cfg, carry=carry, theta=dict(THETA), sense_prior=4.0,
                           mark_mode="lo", plan=True, plan_min_lo=True)
    start_discovered = agent.discovered
    env = ViabilityEnv(cfg)
    obs = env.reset()
    steps = 0
    swept = 0
    for _ in range(HORIZON):
        if not obs.alive:
            break
        a = agent.act(obs)
        if a.kind.value == "move" and agent.census.get("target_frontier", 0) > swept:
            swept = agent.census["target_frontier"]
        r = env.step(a)
        agent.learn_step(a, r.info, r.observation)
        obs = r.observation
        steps += 1
    row = {"seed": seed, "steps": steps, "alive": int(steps >= HORIZON),
           "start_discovered": start_discovered,
           "sweep_ok_at_start": (agent.discovered / max(1, agent.n_resources)) < agent.sweep_cutoff,
           "frontier_steps": agent.census.get("target_frontier", 0),
           "rho_prior": agent.rho_prior_counts, "sigma": round(agent.sigma, 4),
           "move_est": round(agent.move_est, 3), "passive_est": round(agent.passive_est, 3)}
    return row, agent.export_carry()


def main() -> int:
    out_path = os.path.join(ROOT, "results", "carry_probe_20261112.json")
    if os.path.exists(out_path):
        print("REFUSING to overwrite", out_path)
        return 2
    t0 = time.time()
    chained, carry = [], None
    for k in range(N):
        row, carry = run_life(BASE + k, carry)
        row["life"] = k
        chained.append(row)
    fresh = []
    for k in range(N):
        row, _ = run_life(BASE + k, None)
        row["life"] = k
        fresh.append(row)

    def prof(g):
        return {"n": len(g), "alive": sum(r["alive"] for r in g) / len(g),
                "median_steps": sorted(r["steps"] for r in g)[len(g) // 2],
                "frontier_steps": sum(r["frontier_steps"] for r in g),
                "sweep_ok_at_start": sum(1 for r in g if r["sweep_ok_at_start"]) / len(g),
                "first_start_discovered": g[0]["start_discovered"],
                "last_start_discovered": g[-1]["start_discovered"]}

    out = {"registry": "docs/442", "family": FAMILY, "lives_per_arm": N,
           "seconds": round(time.time() - t0, 1),
           "chained": prof(chained), "fresh": prof(fresh),
           "chained_rows": chained, "fresh_rows": fresh,
           "note": "probe only: 20 lives chained through export_carry vs 20 independent"}
    json.dump(out, open(out_path, "w", encoding="utf-8"), ensure_ascii=False, indent=1)

    for name in ("chained", "fresh"):
        p = out[name]
        print("%-8s alive %.2f | median steps %d | frontier steps %d | sweep_ok_at_start %.2f | discovered %d->%d"
              % (name, p["alive"], p["median_steps"], p["frontier_steps"],
                 p["sweep_ok_at_start"], p["first_start_discovered"], p["last_start_discovered"]))
    print("seconds", out["seconds"])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
