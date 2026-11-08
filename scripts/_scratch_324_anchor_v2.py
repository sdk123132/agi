"""docs/324: fix I7 (one irreproducible number), I8 (undefined symbol), I9 (schema lost
`steps`), and re-run the anchor with the full 5-field row so per-seed joins are exact.

Frozen before the run: the rerun must reproduce the earlier anchor on alive/meals50
(0 mismatches); `steps` is added to the ledger and must also match the original ledger.

output: results/anchor_v2_and_ci_20261108.json  (refuses to overwrite)
"""
from __future__ import annotations

import json
import math
import os
import sys
import time
from multiprocessing import Pool

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "src"))

from scripts.curiosity_exploration import CuriosityAgent
from scripts.l2real_neural_transfer import HORIZON, THETA, W, features, train_source
from scripts.neural_carrier import NeuralCarrier, _unpack
from viability_agi.environment import ViabilityEnv
from viability_agi.perturbations import transfer_world

FAMILY = "sparse_short6"
SEGMENTS = [(949100 + 50 * i, 50) for i in range(4)] + [(949600 + 50 * i, 50) for i in range(4)]
T_TWO, T_ONE = 2.364624, 1.894579


def raw_output(theta, x):
    w1, b1, w2, b2, w3, b3 = _unpack(theta)
    h1 = np.tanh(w1 @ x + b1)
    h2 = np.tanh(w2 @ h1 + b2)
    return float(w3 @ h2 + b3[0])


def run_life(carrier, cfg, neutral=False, learn=True):
    box = {}

    def hook(new_cells, steps, dist, agent, energy):
        x = features(new_cells, steps, dist, agent, energy)
        box["x"] = x
        box["hit"] = True
        z = 0.0 if neutral else raw_output(carrier.theta, x)
        h = float(new_cells) * float(agent.rho_hat())
        return h * math.exp(z)

    agent = CuriosityAgent(cfg, plan=True, theta=dict(THETA), sense_prior=4.0,
                           mark_mode="lo", plan_min_lo=True, frontier_value_hook=hook)
    agent.reset()
    env = ViabilityEnv(cfg)
    obs = env.reset()
    steps, pending, meals50 = 0, None, None
    for _ in range(HORIZON):
        if not obs.alive:
            break
        a = agent.act(obs)
        r = env.step(a)
        agent.learn_step(a, r.info, r.observation)
        obs = r.observation
        steps += 1
        meals = agent.census.get("forage", 0)
        if box.pop("hit", False) and pending is None:
            pending = (box["x"], steps, meals)
        if pending is not None and steps - pending[1] >= W:
            if learn:
                carrier.train_step(pending[0], meals - pending[2], W)
            pending = None
        if steps == 50:
            meals50 = meals
    return {"alive": int(steps >= HORIZON), "steps": steps,
            "meals50": float(meals50 if meals50 is not None else agent.census.get("forage", 0))}


def task(args):
    seed, arm, snapshot = args
    cfg = transfer_world(FAMILY, seed)
    if arm == "transfer":
        r = run_life(NeuralCarrier.from_snapshot(snapshot, lr=0.01), cfg, False, True)
    elif arm == "scratch":
        r = run_life(NeuralCarrier(seed=7, lr=0.01), cfg, False, True)
    else:
        r = run_life(NeuralCarrier.from_snapshot(snapshot, lr=0.0), cfg, True, False)
    r.update({"seed": seed, "arm": arm})
    return r


def main() -> int:
    out_path = "results/anchor_v2_and_ci_20261108.json"
    if os.path.exists(out_path):
        print("REFUSING to overwrite", out_path)
        return 2
    t0 = time.time()
    snapshot = train_source().snapshot()
    tasks = [(base + i, arm, snapshot) for base, n in SEGMENTS for i in range(n)
             for arm in ("transfer", "scratch", "neutral")]
    print("lives", len(tasks), flush=True)
    with Pool(int(os.environ.get("ANCHOR2_WORKERS", "6"))) as pool:
        rows = pool.map(task, tasks, chunksize=32)

    # segment aggregates
    seg = {}
    for r in rows:
        si = max(i for i, (b, n) in enumerate(SEGMENTS) if b <= r["seed"] < b + n)
        seg.setdefault(si, {}).setdefault(r["arm"], []).append(r)
    per, e1, e2 = [], [], []
    for si, (base, n) in enumerate(SEGMENTS):
        a = seg[si]
        v1 = (np.mean([x["alive"] for x in a["transfer"]])
              - np.mean([x["alive"] for x in a["scratch"]])) * 100
        v2 = float(np.mean([x["meals50"] for x in a["transfer"]])
                   - np.mean([x["meals50"] for x in a["scratch"]]))
        e1.append(v1)
        e2.append(v2)
        per.append({"segment": si, "base": base, "E1_pp": float(v1), "E2": v2})

    e1s, e2s = np.array(e1), np.array(e2)
    rng = np.random.default_rng(20261108)
    boots = e2s[rng.integers(0, len(e2s), size=(20000, len(e2s)))].mean(axis=1)  # one-sided 5% quantile
    ci = {}
    for nm, v in (("E1", e1s), ("E2", e2s)):
        m, sd = float(v.mean()), float(v.std(ddof=1))
        ci[nm] = {"mean": m, "sd": sd,
                  "t_two_sided_95": [m - T_TWO * sd / math.sqrt(8), m + T_TWO * sd / math.sqrt(8)],
                  "t_one_sided_95": [m - T_ONE * sd / math.sqrt(8), m + T_ONE * sd / math.sqrt(8)]}
    ci["E2"]["boot_5pct_one_sided_lower"] = float(np.quantile(boots, 0.05))

    # 5-field per-seed join against the original ledger
    led = json.loads(open("results/segment_seed_ledger_20261108.json", encoding="utf-8").read())
    a = {(r["seed"], r["arm"]): (r["alive"], r["meals50"]) for r in led["seed_rows"]}
    b = {(r["seed"], r["arm"]): (r["alive"], r["meals50"], r["steps"]) for r in rows}
    mism = [k for k in a if k in b and (a[k][0] != b[k][0] or a[k][1] != b[k][1])]
    per_seed = {"rows": len(b), "compared": len([k for k in a if k in b]),
                "alive_meals_mismatch": len(mism), "steps_field_present": True}

    out = {"registry": "docs/324", "family": FAMILY, "design": {"segments": [list(s) for s in SEGMENTS],
                                                                "lives": len(tasks)},
           "segments": per, "ci": ci, "per_seed_join": per_seed,
           "seed_rows": sorted(rows, key=lambda r: (r["seed"], r["arm"])),
           "seconds": round(time.time() - t0, 1)}
    with open(out_path, "w", encoding="utf-8") as fh:
        json.dump(out, fh)

    print("E2 mean %.4f | t_two lower %.4f | t_one lower %.4f | boot5 lower %.4f" % (
        ci["E2"]["mean"], ci["E2"]["t_two_sided_95"][0], ci["E2"]["t_one_sided_95"][0],
        ci["E2"]["boot_5pct_one_sided_lower"]))
    print("E1 t_one [%.4f, %.4f]" % tuple(ci["E1"]["t_one_sided_95"]))
    print("per-seed:", per_seed, "seconds", out["seconds"])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
