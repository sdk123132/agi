"""docs/640: are the four "values" actually four different things?

Four families, eight arms, one band.  Every life records survival, minimum energy,
minimum integrity and observed cells at the end.  Each dimension ranks the eight arms;
Kendall tau between the rankings says whether multi-value carries information or just
repeats the same ordering four times.

output: results/selfloop_multivalue_20261118.json  (refuses to overwrite)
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

BAND, BLOCKS, SEEDS = 1241700, 12, 8
FAMILIES = ["sparse_mid6", "sparse_8", "sparse_mid", "sense_long"]
ARMS = {"value": ("value", 0.0), "cells": ("cells", 0.0),
        "nearest:0.1": ("nearest", 0.10), "nearest:0.25": ("nearest", 0.25),
        "farthest:0.1": ("farthest", 0.10), "safe": ("safe", 0.0),
        "rate": ("rate", 0.0), "rate_rt": ("rate_rt", 0.0)}
DIMS = ["survival", "min_energy", "min_integrity", "coverage"]
T11 = 2.201


def run(family, seed, pick, margin):
    cfg = transfer_world(family, seed)
    kw = dict(theta=dict(THETA), sense_prior=4.0, mark_mode="lo",
              plan=True, plan_min_lo=True)
    if pick != "value":
        kw.update(frontier_pick=pick, pick_margin=margin)
    agent = CuriosityAgent(cfg, **kw)
    agent.reset()
    env = ViabilityEnv(cfg)
    obs = env.reset()
    e_min, i_min = obs.energy, obs.integrity
    steps = 0
    while steps < HORIZON and obs.alive:
        a = agent.act(obs)
        r = env.step(a)
        agent.learn_step(a, r.info, r.observation)
        obs = r.observation
        steps += 1
        e_min = min(e_min, obs.energy)
        i_min = min(i_min, obs.integrity)
    return {"survival": int(steps >= HORIZON), "min_energy": round(e_min, 2),
            "min_integrity": round(i_min, 2), "coverage": len(agent.obs_cells)}


def cell(args):
    family, b, s = args
    return {"family": family, "block": b, "seed": s,
            "arms": {k: run(family, BAND + 100 * b + s, p, m)
                     for k, (p, m) in ARMS.items()}}


def tau(order_a, order_b):
    rank_b = {k: i for i, k in enumerate(order_b)}
    con = dis = 0
    items = list(order_a)
    for i in range(len(items)):
        for j in range(i + 1, len(items)):
            d = rank_b[items[i]] - rank_b[items[j]]
            if d < 0:
                con += 1
            elif d > 0:
                dis += 1
    return 0.0 if con + dis == 0 else (con - dis) / (con + dis)


def main() -> int:
    out_path = os.path.join(ROOT, "results", "selfloop_multivalue_20261118.json")
    if os.path.exists(out_path):
        print("REFUSING to overwrite", out_path)
        return 2
    t0 = time.time()
    with Pool(int(os.environ.get("AXIS_WORKERS", "6"))) as pool:
        rows = pool.map(cell, [(f, b, s) for f in FAMILIES
                              for b in range(BLOCKS) for s in range(SEEDS)],
                        chunksize=4)
    out = {"registry": "docs/640", "band": BAND, "blocks": BLOCKS, "seeds": SEEDS,
           "families": {}, "lives": len(rows) * len(ARMS), "seconds": None}
    hits = 0
    for fam in FAMILIES:
        frows = [r for r in rows if r["family"] == fam]
        blocks = sorted({r["block"] for r in frows})
        means, spreads, mdes = {}, {}, {}
        for dim in DIMS:
            per = {a: {} for a in ARMS}
            for r in frows:
                for a in ARMS:
                    per[a].setdefault(r["block"], []).append(float(r["arms"][a][dim]))
            means[dim] = {a: sum(sum(v) / len(v) for v in per[a].values()) / len(blocks)
                          for a in ARMS}
            vals = [x for a in ARMS for x in (sum(v) / len(v) for v in per[a].values())]
            spreads[dim] = round(max(means[dim].values()) - min(means[dim].values()), 3)
            sd = (sum((x - sum(vals) / len(vals)) ** 2 for x in vals) / (len(vals) - 1)) ** 0.5
            mdes[dim] = round(T11 * sd / len(blocks) ** 0.5, 3)
        usable = [d for d in DIMS if spreads[d] > mdes[d]]
        orders = {d: sorted(ARMS, key=lambda a: -means[d][a]) for d in usable}
        pairs = []
        for i in range(len(usable)):
            for j in range(i + 1, len(usable)):
                d1, d2 = usable[i], usable[j]
                pairs.append({"dims": [d1, d2], "tau": round(tau(orders[d1], orders[d2]), 3)})
        low = [p for p in pairs if p["tau"] <= 0.5]
        entry = {"means": {d: {a: round(v, 3) for a, v in means[d].items()} for d in DIMS},
                 "spread": spreads, "mde": mdes, "usable_dims": usable,
                 "tops": {d: orders[d][0] for d in usable},
                 "pairs": pairs, "pairs_below_0.5": len(low),
                 "same_head": len({orders[d][0] for d in usable}) == 1 if usable else None}
        entry["has_content"] = bool(len(low) >= 1)
        hits += int(entry["has_content"])
        out["families"][fam] = entry
    out["families_with_content"] = hits
    out["decision"] = "multivalue_has_content" if hits >= 3 else "redundant"
    out["rule"] = ">=3 of 4 families with at least one usable dimension pair at tau <= 0.5"
    out["seconds"] = round(time.time() - t0, 1)
    out["seed_rows"] = [{"family": r["family"], "block": r["block"], "seed": r["seed"],
                         **{"surv_" + a: r["arms"][a]["survival"] for a in ARMS},
                         **{"emin_" + a: r["arms"][a]["min_energy"] for a in ARMS},
                         **{"cov_" + a: r["arms"][a]["coverage"] for a in ARMS}}
                        for r in rows]
    json.dump(out, open(out_path, "w", encoding="utf-8"), ensure_ascii=False, indent=1)

    for fam, e in out["families"].items():
        print("%-13s usable=%s tops=%s" % (fam, e["usable_dims"], e["tops"]))
        print("   spread", e["spread"], "mde", e["mde"])
        print("   tau", {tuple(p["dims"]): p["tau"] for p in e["pairs"]},
              "-> content" if e["has_content"] else "-> redundant")
    print("families with content %d/4 -> %s | %s s"
          % (hits, out["decision"], out["seconds"]))
    print("written", out_path)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
