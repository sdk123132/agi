"""docs/555 runner: frequency of entering the 10% near-tie band.

Single arm (tie_mode=coverage). Counts triggers and rewrites; no effect test.

output: results/tiebreak_trigger_20261116.json
"""
from __future__ import annotations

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

BANDS = {"sparse_short6": 1119400, "sparse_mid6": 1120600, "sense_long": 1121800}
BLOCKS, SEEDS = 12, 8


def life(args):
    family, blk, seed = args
    cfg = transfer_world(family, seed)
    agent = CuriosityAgent(cfg, theta=dict(THETA), sense_prior=4.0, mark_mode="lo",
                           plan=True, plan_min_lo=True, tie_mode="coverage")
    agent.reset()
    env = ViabilityEnv(cfg)
    obs = env.reset()
    steps = 0
    while steps < HORIZON and obs.alive:
        a = agent.act(obs)
        r = env.step(a)
        agent.learn_step(a, r.info, r.observation)
        obs = r.observation
        steps += 1
    return {"family": family, "block": blk, "seed": seed, "steps": steps,
            "trigger": int(agent.census.get("tiebreak_trigger", 0)),
            "fired": int(agent.census.get("tiebreak_fired", 0)),
            "alive": int(steps >= HORIZON)}


def main() -> int:
    out_path = os.path.join(ROOT, "results", "tiebreak_trigger_20261116.json")
    if os.path.exists(out_path):
        print("REFUSING to overwrite", out_path)
        return 2
    tasks = [(fam, BANDS[fam] + 100 * b, BANDS[fam] + 100 * b + s)
             for fam in BANDS for b in range(BLOCKS) for s in range(SEEDS)]
    t0 = time.time()
    with Pool(int(os.environ.get("AXIS_WORKERS", "6"))) as pool:
        rows = pool.map(life, tasks, chunksize=4)
    out = {"registry": "docs/555", "bands": BANDS, "seconds": round(time.time() - t0, 1),
           "lives": len(rows), "families": {}, "seed_rows": rows}
    for fam in BANDS:
        sub = [r for r in rows if r["family"] == fam]
        dec = sum(r["steps"] for r in sub)
        trig = sum(r["trigger"] for r in sub)
        fired = sum(r["fired"] for r in sub)
        out["families"][fam] = {
            "lives": len(sub), "decisions": dec,
            "trigger": trig, "fired": fired,
            "trigger_rate": round(trig / max(1, dec), 5),
            "rewrite_rate": round(fired / max(1, dec), 5),
            "share_fired_of_trigger": round(fired / max(1, trig), 5),
            "survival": round(sum(r["alive"] for r in sub) / len(sub), 4),
        }
    json.dump(out, open(out_path, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    for fam, v in out["families"].items():
        print("%-14s dec %6d trig %4d (%.4f/dec) fired %4d (%.4f/trig) surv %.3f"
              % (fam, v["decisions"], v["trigger"], v["trigger_rate"],
                 v["fired"], v["share_fired_of_trigger"], v["survival"]))
    print("seconds", out["seconds"])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
