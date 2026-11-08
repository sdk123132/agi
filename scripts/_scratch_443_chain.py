"""docs/443: three-arm chained-memory experiment (chain of 5 lives per task).

arms
  N : no carry (default)
  T : chained export_transfer()  - family priors only
  C : chained export_carry()     - family priors PLUS discovered/new_cells_seen

design: 9 blocks, 128 chains per block (32 seeds x 4 scales), 5 lives per chain.
chain world seeds: base + 5*c + j   (same family, different worlds)

output: results/chain_rows_20261112.json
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
BLOCKS = [964100, 965100, 966100, 967100, 968100, 969100, 970100, 971100, 972100]
N_SEEDS, SCALES, CHAIN = 32, [0.6, 0.8, 1.0, 1.2], 5


def run_life(seed: int, scale: float, carry: dict | None, export: str) -> tuple[dict, dict]:
    cfg = transfer_world(FAMILY, seed)
    cfg = dataclasses.replace(cfg, initial_energy=cfg.initial_energy * scale)
    agent = CuriosityAgent(cfg, carry=carry, theta=dict(THETA), sense_prior=4.0,
                           mark_mode="lo", plan=True, plan_min_lo=True)
    sweep_ok = (agent.discovered / max(1, agent.n_resources)) < agent.sweep_cutoff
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
    row = {"steps": steps, "alive": int(steps >= HORIZON), "sweep_ok": int(sweep_ok),
           "start_discovered": agent.discovered}
    out_carry = None
    if export == "T":
        out_carry = agent.export_transfer()
    elif export == "C":
        out_carry = agent.export_carry()
    return row, out_carry


def chain(task) -> dict:
    blk, c, arm = task
    base_seed = blk + 5 * c
    scale = SCALES[c % len(SCALES)]
    carry = None
    out = []
    for j in range(CHAIN):
        seed = base_seed + j
        row, carry = run_life(seed, scale, carry, arm)
        row.update({"block": blk, "chain": c, "j": j, "arm": arm, "seed": seed})
        out.append(row)
    return {"rows": out}


def main() -> int:
    out_path = os.path.join(ROOT, "results", "chain_rows_20261112.json")
    if os.path.exists(out_path):
        print("REFUSING to overwrite", out_path)
        return 2
    t0 = time.time()
    tasks = [(blk, c, arm) for blk in BLOCKS
             for c in range(N_SEEDS * len(SCALES)) for arm in ("N", "T", "C")]
    with Pool(int(os.environ.get("AXIS_WORKERS", "6"))) as pool:
        results = pool.map(chain, tasks, chunksize=4)
    rows = [r for res in results for r in res["rows"]]
    out = {"registry": "docs/443", "family": FAMILY, "blocks": BLOCKS,
           "chain": CHAIN, "lives": len(rows),
           "seconds": round(time.time() - t0, 1), "rows": rows}
    json.dump(out, open(out_path, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    for arm in ("N", "T", "C"):
        g = [r for r in rows if r["arm"] == arm]
        print("%s lives %d alive %.3f sweep_ok %.3f"
              % (arm, len(g), sum(r["alive"] for r in g) / len(g),
                 sum(r["sweep_ok"] for r in g) / len(g)))
    print("seconds", out["seconds"])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
