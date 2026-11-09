"""docs/535a: fit the frontier-value weights on the docs/534 blocks and freeze them.

Same collection as docs/534 (features at each chosen frontier decision, target = realised
intake over the next 60 steps), fitted per family by OLS on all 12 blocks. The weights are
written to JSON and then deployed UNCHANGED to fresh blocks: the agent never sees the test
worlds, so this is a cross-world deployment, not an in-sample fit.

output: results/learned_value_weights_20261115.json  (refuses to overwrite)
"""
from __future__ import annotations

import dataclasses
import json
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

FAMILIES = {"sparse_short6": 1078800, "sparse_mid6": 1080000,
            "sense_long": 1081200, "sparse_mid": 1082400}
N, SCALES, BLOCKS, K = 16, [0.6, 0.8, 1.0, 1.2], 12, 60


def life(args):
    family, blk, seed, scale = args
    cfg = transfer_world(family, seed)
    cfg = dataclasses.replace(cfg, initial_energy=cfg.initial_energy * scale)
    passive = cfg.passive_energy_cost
    cand = []

    def hook(new_cells, steps, d, agent, energy):
        v = new_cells * agent.rho_hat()
        rems = sorted(m["rem"] for eid, m in agent.ents.items()
                      if eid not in agent.depleted and m["rem"] > 0)
        cand.append((v * agent.meal - steps * agent.step_cost, new_cells, steps,
                     agent.rho_hat(), len(rems),
                     rems[len(rems) // 2] if rems else 0.0, energy / cfg.max_energy))
        return v

    agent = CuriosityAgent(cfg, theta=dict(THETA), sense_prior=4.0, mark_mode="lo",
                           plan=True, plan_min_lo=True, plan_full_lo=True,
                           frontier_value_hook=hook)
    agent.reset()
    env = ViabilityEnv(cfg)
    obs = env.reset()
    steps, prev_front, events = 0, 0, []
    for _ in range(HORIZON):
        if not obs.alive:
            break
        before_e = obs.energy
        cand.clear()
        a = agent.act(obs)
        kind = a.kind.value
        r = env.step(a)
        agent.learn_step(a, r.info, r.observation)
        gained = max(0.0, r.observation.energy - before_e + (passive if kind == "forage" else 0.0))
        obs = r.observation
        steps += 1
        cur = agent.census.get("plan_frontier", 0)
        if cur > prev_front:
            best = max(cand) if cand else None
            for _ in range(cur - prev_front):
                events.append({"t": steps, "best": best, "real": 0.0})
            prev_front = cur
        if gained > 0:
            for e in events:
                if steps - e["t"] <= K:
                    e["real"] += gained
    out = []
    for e in events:
        if e["best"] is None:
            continue
        val, cells, st, rho, known, med, efrac = e["best"]
        out.append({"block": blk, "value": val, "real": e["real"],
                    "x": [cells, 1.0 / max(1, st), rho, known, med, efrac]})
    return out


def main() -> int:
    out_path = os.path.join(ROOT, "results", "learned_value_weights_20261115.json")
    if os.path.exists(out_path):
        print("REFUSING to overwrite", out_path)
        return 2
    tasks = [(fam, base + 100 * b, base + 100 * b + i, sc)
             for fam, base in FAMILIES.items()
             for b in range(BLOCKS) for i in range(N) for sc in SCALES]
    t0 = time.time()
    with Pool(int(os.environ.get("AXIS_WORKERS", "6"))) as pool:
        chunks = pool.map(life, tasks, chunksize=8)
    rows = [r for c in chunks for r in c]
    out = {"registry": "docs/535", "features": ["cells", "inv_steps", "rho", "known",
                                                "med_rem", "e_frac", "bias"],
           "train_blocks": BLOCKS, "events": len(rows),
           "seconds": round(time.time() - t0, 1), "families": {}}
    for fam, base in FAMILIES.items():
        sub = [r for r in rows if base <= r["block"] < base + 100 * BLOCKS]
        X = np.array([r["x"] + [1.0] for r in sub])
        y = np.array([r["real"] for r in sub])
        w, *_ = np.linalg.lstsq(X, y, rcond=None)
        pred = X @ w
        ss = float(((y - pred) ** 2).sum())
        st = float(((y - y.mean()) ** 2).sum())
        out["families"][fam] = {"n": len(sub), "weights": [round(float(v), 6) for v in w],
                                "r2_in_sample": round(1 - ss / st, 4),
                                "y_mean": round(float(y.mean()), 3)}
    json.dump(out, open(out_path, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    for fam, d in out["families"].items():
        print("%-14s n=%6d R2(in) %.3f | w = %s" % (fam, d["n"], d["r2_in_sample"],
                                                    d["weights"]))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
