"""docs/542 probe: can a world's early observations predict its outcome?

Runs the base policy, records seven observables at step 20, and reports the
block-level Spearman correlation with survival (primary: rho_hat), with a
10,000-draw two-sided permutation test.  No engine edit.

output: results/world_key_probe_20261116.json
"""
from __future__ import annotations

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

BANDS = {"sparse_short6": 1094500, "sparse_mid6": 1095700, "sense_long": 1096900}
BLOCKS, SEEDS, T_EARLY = 12, 8, 20
FEATURES = ["rho", "disc_frac", "known", "med_rem", "e_frac", "meals", "mean_dist"]


def life(args):
    family, blk, seed = args
    cfg = transfer_world(family, seed)
    agent = CuriosityAgent(cfg, theta=dict(THETA), sense_prior=4.0, mark_mode="lo",
                           plan=True, plan_min_lo=True)
    agent.reset()
    env = ViabilityEnv(cfg)
    obs = env.reset()
    early = None
    steps = 0
    while steps < HORIZON and obs.alive:
        a = agent.act(obs)
        r = env.step(a)
        agent.learn_step(a, r.info, r.observation)
        obs = r.observation
        steps += 1
        if steps == T_EARLY:
            ents = [m for eid, m in agent.ents.items()
                    if eid not in agent.depleted and m["rem"] > 0]
            rems = sorted(m["rem"] for m in ents)
            dists = [math.hypot(obs.position[0] - m["x"], obs.position[1] - m["y"])
                     for m in ents]
            early = {
                "rho": agent.rho_hat(),
                "disc_frac": len(agent.obs_cells) / 400.0,
                "known": float(len(ents)),
                "med_rem": rems[len(rems) // 2] if rems else 0.0,
                "e_frac": obs.energy / cfg.max_energy,
                "meals": float(agent.census.get("forage", 0)),
                "mean_dist": sum(dists) / len(dists) if dists else 0.0,
            }
    return {"family": family, "block": blk, "seed": seed, "alive": int(steps >= HORIZON),
            "steps": steps, "early": early}


def spearman(a, b):
    ra = np.argsort(np.argsort(a))
    rb = np.argsort(np.argsort(b))
    ra = ra - ra.mean()
    rb = rb - rb.mean()
    den = (ra @ ra * (rb @ rb)) ** 0.5
    return float(ra @ rb / den) if den else 0.0


def perm_p(x, y, rng, n=10000):
    obs = abs(spearman(x, y))
    c = 0
    for _ in range(n):
        if abs(spearman(x, rng.permutation(y))) >= obs:
            c += 1
    return (c + 1) / (n + 1)


def main() -> int:
    out_path = os.path.join(ROOT, "results", "world_key_probe_20261116.json")
    if os.path.exists(out_path):
        print("REFUSING to overwrite", out_path)
        return 2
    tasks = [(fam, BANDS[fam] + 100 * b, BANDS[fam] + 100 * b + s)
             for fam in BANDS for b in range(BLOCKS) for s in range(SEEDS)]
    t0 = time.time()
    with Pool(int(os.environ.get("AXIS_WORKERS", "6"))) as pool:
        rows = pool.map(life, tasks, chunksize=4)
    rng = np.random.default_rng(20261116)
    summary = {"registry": "docs/542", "bands": BANDS, "blocks": BLOCKS, "seeds": SEEDS,
               "t_early": T_EARLY, "seconds": round(time.time() - t0, 1),
               "lives": len(rows), "families": {}}
    for fam in BANDS:
        sub = [r for r in rows if r["family"] == fam]
        blocks = sorted({r["block"] for r in sub})
        bsurv = [np.mean([r["alive"] for r in sub if r["block"] == b]) for b in blocks]
        res = {"n_lives": len(sub), "n_blocks": len(blocks),
               "block_survival": [round(float(x), 4) for x in bsurv],
               "sd_block_survival": round(float(np.std(bsurv, ddof=1)), 4),
               "survival": round(float(np.mean([r["alive"] for r in sub])), 4)}
        for f in FEATURES:
            x = [np.mean([r["early"][f] for r in sub if r["block"] == b]) for b in blocks]
            rho = spearman(np.array(x), np.array(bsurv))
            res[f] = {"rho": round(rho, 4), "p_perm": round(perm_p(np.array(x), np.array(bsurv), rng), 4),
                      "primary": f == "rho"}
        # ICC on life-level survival
        grand = np.mean([r["alive"] for r in sub])
        between = sum(len([r for r in sub if r["block"] == b]) *
                      (np.mean([r["alive"] for r in sub if r["block"] == b]) - grand) ** 2
                      for b in blocks)
        within = sum((r["alive"] - np.mean([q["alive"] for q in sub if q["block"] == r["block"]])) ** 2
                     for r in sub)
        res["icc"] = round(float(between / (between + within)), 4) if (between + within) else None
        summary["families"][fam] = res
    json.dump({"summary": summary, "rows": rows},
              open(out_path, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print(json.dumps(summary, ensure_ascii=False, indent=1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
