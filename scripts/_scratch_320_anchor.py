"""docs/320: (a) re-run the already-judged family as an anchor and check bit-exact
reproduction of docs/313; (b) compute the design's minimum detectable non-inferiority
margin for E1, and the cluster count needed to resolve 2 pp.

Frozen: sparse_short6, W3, 8 segments x 50 seeds x 3 arms = 1200 lives; anchor passes
only if all 8 segment E1/E2 match the stored values within 1e-9.

output: results/anchor_and_resolution_20261108.json  (refuses to overwrite)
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
from scripts.seg_stats import segment_stats
from viability_agi.environment import ViabilityEnv
from viability_agi.perturbations import transfer_world

FAMILY = "sparse_short6"
SEGMENTS = [(949100 + 50 * i, 50) for i in range(4)] + [(949600 + 50 * i, 50) for i in range(4)]
T975_7 = 2.364624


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
    return {"seed": None, "alive": int(steps >= HORIZON),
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
    r["seed"] = seed
    r["arm"] = arm
    return r


def main() -> int:
    out_path = "results/anchor_and_resolution_20261108.json"
    if os.path.exists(out_path):
        print("REFUSING to overwrite", out_path)
        return 2
    t0 = time.time()
    snapshot = train_source().snapshot()
    tasks = [(base + i, arm, snapshot) for base, n in SEGMENTS for i in range(n)
             for arm in ("transfer", "scratch", "neutral")]
    print("lives", len(tasks), flush=True)
    with Pool(int(os.environ.get("ANCHOR_WORKERS", "6"))) as pool:
        rows = pool.map(task, tasks, chunksize=32)

    stats = segment_stats(rows, SEGMENTS)
    ref = json.loads(open("results/segment_stats_20261108.json", encoding="utf-8").read())
    mism = []
    for got, want in zip(stats["segments"], ref["segments"]):
        for f in ("E1_pp", "E2"):
            if abs(got[f] - want[f]) > 1e-9:
                mism.append({"segment": got["segment"], "field": f,
                             "anchor": got[f], "stored": want[f]})

    e1_sd = {"sparse_short6": stats["summary"]["E1_sd_pp"]}
    res = {}
    for family in ("sparse_short6", "sense_long"):
        path = ("results/segment_stats_20261108.json" if family == "sparse_short6"
                else "results/seg_stats_senselong_20261108.json")
        d = json.loads(open(path, encoding="utf-8").read())
        sd = d["summary"]["E1_sd_pp"]
        mdni = T975_7 * sd / math.sqrt(8)
        kstar = math.ceil((T975_7 * sd / 2.0) ** 2)
        res[family] = {"E1_sd_pp": sd, "MDNI_95_pp": mdni, "clusters_for_2pp": kstar,
                       "E1_t7_ci": d["summary"]["E1_t7_ci"]}

    out = {"registry": "docs/320", "anchor_family": FAMILY,
           "design": {"segments": [list(s) for s in SEGMENTS], "lives": len(tasks)},
           "anchor": {"mismatches": mism, "exact": not mism,
                      "segment_stats": stats["segments"]},
           "resolution": res,
           "verdict": {"A1_anchor_exact": not mism,
                       "M1_mdni_gt_2": all(v["MDNI_95_pp"] > 2.0 for v in res.values())},
           "seed_rows": sorted(rows, key=lambda r: (r["seed"], r["arm"])),
           "seconds": round(time.time() - t0, 1)}
    with open(out_path, "w", encoding="utf-8") as fh:
        json.dump(out, fh)

    print("anchor mismatches", len(mism), "exact", not mism)
    for fam, v in res.items():
        print(fam, "SD %.3f MDNI %.3f clusters for 2pp %d" % (
            v["E1_sd_pp"], v["MDNI_95_pp"], v["clusters_for_2pp"]))
    print("seconds", out["seconds"])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
