"""docs/393 probe (exploratory, no effect estimate): what is missing when the
agent takes the fallback rest branch — `nothing positive anywhere`?

For every fallback-rest step we look at the agent's own state one step later
(counters only changed) and ask four questions:

  Q1 known food      : are there KNOWN resources with rem > 0 at all?
  Q2 mispriced trip  : a trip that is rejected when travel is priced at
                       step_cost (2.5/step) but pays when priced at the
                       INCREMENTAL cost of moving instead of resting (1.5/step)
  Q3 frontier        : is there still unpriced frontier (sweep disabled or
                       frontier value <= 0)?
  Q4 belief          : what is rho_hat, how many resources discovered

Rates only; no arm, no comparison, no verdict. Output:
results/stuck_probe_20261110.json
"""
from __future__ import annotations

import dataclasses
import json
import math
import os
import sys
import time
from multiprocessing import Pool

import numpy as np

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
N = 32
SCALES = [0.6, 0.8, 1.0, 1.2]


def probe(args):
    tag, seed, scale = args
    cfg = transfer_world(FAMILY, seed)
    cfg = dataclasses.replace(cfg, initial_energy=cfg.initial_energy * scale)
    agent = CuriosityAgent(cfg, theta=dict(THETA), sense_prior=4.0, mark_mode="lo",
                           plan=True, plan_min_lo=True)
    agent.reset()
    env = ViabilityEnv(cfg)
    obs = env.reset()
    steps = 0
    n_rest = 0
    known_alive = 0          # steps with any KNOWN resource rem > 0
    mispriced = 0            # inc>0 but full<=0  (rejected only by the baseline error)
    inc_positive = 0         # inc>0 at all
    no_food_known = 0
    sweep_off = 0
    frontier_nonempty = 0
    rho_zero = 0
    energy_sum = 0.0
    best_inc_sum = 0.0
    for _ in range(HORIZON):
        if not obs.alive:
            break
        before = agent.census.get("rest", 0)
        a = agent.act(obs)
        r = env.step(a)
        agent.learn_step(a, r.info, r.observation)
        obs = r.observation
        steps += 1
        if agent.census.get("rest", 0) == before:
            continue
        n_rest += 1
        energy = obs.energy
        pos = obs.position
        cap = cfg.max_energy - energy
        alive_e = [(eid, m) for eid, m in agent.ents.items()
                   if eid not in agent.depleted and m["rem"] > 0]
        if alive_e:
            known_alive += 1
            inc_best, full_best = -1e9, -1e9
            for eid, m in alive_e:
                d = math.hypot(pos[0] - m["x"], pos[1] - m["y"])
                st = math.ceil(d / agent.stride_plan)
                gain = min(agent._rem_of(m), agent.meal, cap) * agent._trust(eid)
                inc_best = max(inc_best, gain - st * (agent.step_cost - cfg.passive_energy_cost))
                full_best = max(full_best, gain - st * agent.step_cost)
            best_inc_sum += max(0.0, inc_best)
            if inc_best > 0:
                inc_positive += 1
                if full_best <= 0:
                    mispriced += 1
        else:
            no_food_known += 1
        if len(agent.frontier) > 0:
            frontier_nonempty += 1
        if agent.rho_hat() <= 0:
            rho_zero += 1
        if agent.discovered / max(1, agent.n_resources) >= agent.sweep_cutoff:
            sweep_off += 1
        energy_sum += energy
    return {"block": tag, "seed": seed, "scale": scale, "steps": steps,
            "alive": int(steps >= HORIZON), "rest": n_rest,
            "known_alive": known_alive, "inc_positive": inc_positive,
            "mispriced": mispriced, "no_food_known": no_food_known,
            "frontier_nonempty": frontier_nonempty, "sweep_off": sweep_off,
            "rho_zero": rho_zero, "energy_sum": energy_sum,
            "best_inc_sum": best_inc_sum}


def main() -> int:
    out_path = os.path.join(ROOT, "results", "stuck_probe_20261110.json")
    if os.path.exists(out_path):
        print("REFUSING to overwrite", out_path)
        return 2
    t0 = time.time()
    tasks = [(tag, base + i, sc) for tag, base in BLOCKS.items()
             for i in range(N) for sc in SCALES]
    with Pool(int(os.environ.get("AXIS_WORKERS", "6"))) as pool:
        rows = pool.map(probe, tasks, chunksize=8)
    tot = {k: sum(r[k] for r in rows) for k in
           ("rest", "known_alive", "inc_positive", "mispriced", "no_food_known",
            "frontier_nonempty", "sweep_off", "rho_zero", "energy_sum", "best_inc_sum")}
    rest = max(1, tot["rest"])
    out = {"registry": "docs/393", "family": FAMILY, "lives": len(rows),
           "seconds": round(time.time() - t0, 1), "rows": rows,
           "totals": tot,
           "shares": {"known_alive": tot["known_alive"] / rest,
                      "inc_positive": tot["inc_positive"] / rest,
                      "mispriced": tot["mispriced"] / rest,
                      "no_food_known": tot["no_food_known"] / rest,
                      "frontier_nonempty": tot["frontier_nonempty"] / rest,
                      "sweep_off": tot["sweep_off"] / rest,
                      "rho_zero": tot["rho_zero"] / rest},
           "mean_energy_at_fallback": tot["energy_sum"] / rest,
           "mean_best_inc": tot["best_inc_sum"] / rest,
           "note": "condition for every share: fallback-rest steps only (denominator = those steps)"}
    json.dump(out, open(out_path, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print("lives %d fallback-rest steps %d (%.1f%% of lives' steps)"
          % (len(rows), tot["rest"], 100.0 * tot["rest"] / sum(r["steps"] for r in rows)))
    for k, v in out["shares"].items():
        print("  %-16s %.3f" % (k, v))
    print("mean energy at fallback %.1f | mean best incremental value %.1f"
          % (out["mean_energy_at_fallback"], out["mean_best_inc"]))
    print("seconds", out["seconds"])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
