"""docs/445 probe: with estimate_costs on, does export_transfer start carrying anything?

docs/444: T == N in 5758/5760 lives because cal / passive_est / move_est are never
updated under the default switches, so export_transfer ships constants.

Here both arms run with estimate_costs=True (the body-cost estimator updates within
a life). Question, descriptive only: does the carried payload now move, and does T
differ from N?

output: results/carry_probe2_20261112.json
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
BLOCKS = [973100, 974100, 975100]
CHAIN = 5
N_CHAINS = 32


def run_life(seed, scale, carry):
    cfg = transfer_world(FAMILY, seed)
    cfg = dataclasses.replace(cfg, initial_energy=cfg.initial_energy * scale)
    agent = CuriosityAgent(cfg, carry=carry, theta=dict(THETA), sense_prior=4.0,
                           mark_mode="lo", plan=True, plan_min_lo=True,
                           estimate_costs=True)
    env = ViabilityEnv(cfg)
    obs = env.reset()
    steps = 0
    for _ in range(HORIZON):
        if not obs.alive:
            break
        a = agent.act(obs)
        r = env.step(a)
        agent.learn_step(a, r.info, r.observation)
        obs = r.observation
        steps += 1
    return steps, agent.export_transfer()


def chain(task):
    blk, c, arm = task
    scale = [0.6, 0.8, 1.0, 1.2][c % 4]
    carry = None
    rows = []
    for j in range(CHAIN):
        seed = blk + CHAIN * c + j
        steps, payload = run_life(seed, scale, carry if arm == "T" else None)
        rows.append({"block": blk, "chain": c, "j": j, "arm": arm,
                     "steps": steps, "alive": int(steps >= HORIZON),
                     "move_est": payload["move_est"],
                     "passive_est": payload["passive_est"]})
        carry = payload
    return rows


def main() -> int:
    out_path = os.path.join(ROOT, "results", "carry_probe2_20261112.json")
    if os.path.exists(out_path):
        print("REFUSING to overwrite", out_path)
        return 2
    t0 = time.time()
    tasks = [(b, c, arm) for b in BLOCKS for c in range(N_CHAINS) for arm in ("N", "T")]
    with Pool(int(os.environ.get("AXIS_WORKERS", "6"))) as pool:
        results = pool.map(chain, tasks, chunksize=4)
    rows = [r for res in results for r in res]

    key = lambda r: (r["block"], r["chain"], r["j"])
    N = {key(r): r for r in rows if r["arm"] == "N"}
    T = {key(r): r for r in rows if r["arm"] == "T"}
    same = sum(1 for k in N if N[k]["steps"] == T[k]["steps"])
    drift = sorted({round(T[k]["move_est"], 3) for k in T})

    out = {"registry": "docs/445", "family": FAMILY, "lives": len(rows),
           "seconds": round(time.time() - t0, 1), "estimate_costs": True,
           "T_identical_to_N": same, "n_pairs": len(N),
           "move_est_values_in_T": drift[:20], "n_distinct_move_est": len(drift),
           "rows": rows,
           "note": "probe: does the payload move once the estimator is on?"}
    json.dump(out, open(out_path, "w", encoding="utf-8"), ensure_ascii=False, indent=1)

    print("lives %d | T identical to N: %d/%d | distinct move_est in T: %d"
          % (len(rows), same, len(N), len(drift)))
    print("  move_est samples:", drift[:8])
    print("seconds", out["seconds"])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
