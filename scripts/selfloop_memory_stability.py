"""docs/623: is there a cross-band arm ordering worth remembering at all?

Six families, eight frozen-grammar arms, three independent bands, twelve blocks each.
For every family the arms are ranked by survival on each band and the rankings are
compared (Kendall tau, top-three overlap, identical head).  Block-bootstrap gives the
interval; no cross-family pooling.

output: results/selfloop_memory_stability_20261118.json  (refuses to overwrite)
"""
from __future__ import annotations

import json
import os
import random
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

BANDS = [1240400, 1241600, 1339600]
BLOCKS, SEEDS = 12, 8
FAMILIES = ["sparse_short6", "sparse_mid6", "sparse_8", "sparse_short",
            "sparse_mid", "sense_long"]
ARMS = {"value": ("value", 0.0), "cells": ("cells", 0.0),
        "nearest:0.1": ("nearest", 0.10), "nearest:0.25": ("nearest", 0.25),
        "farthest:0.1": ("farthest", 0.10), "safe": ("safe", 0.0),
        "rate": ("rate", 0.0), "rate_rt": ("rate_rt", 0.0)}
BOOT = 1000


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
    steps = meals = 0
    while steps < HORIZON and obs.alive:
        a = agent.act(obs)
        r = env.step(a)
        agent.learn_step(a, r.info, r.observation)
        obs = r.observation
        steps += 1
        if float(r.info.get("energy_gained", 0.0) or 0.0) > 0:
            meals += 1
    return int(steps >= HORIZON), meals, steps


def cell(args):
    family, band, b, s = args
    out = {}
    for name, (pick, margin) in ARMS.items():
        out[name] = run(family, band + 100 * b + s, pick, margin)
    return {"family": family, "band": band, "block": b, "seed": s, "arms": out}


def tau(order_a, order_b):
    """Kendall tau between two rankings of the same arm set (no ties in practice)."""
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
    n = con + dis
    return 0.0 if not n else (con - dis) / n


def arm_means(rows, band, key):
    per_block = {}
    for r in rows:
        if r["band"] != band:
            continue
        for arm, (alive, meals, steps) in r["arms"].items():
            v = alive if key == "alive" else (100.0 * meals / max(1, steps))
            per_block.setdefault(arm, {}).setdefault(r["block"], []).append(float(v))
    return {a: [sum(v) / len(v) for _, v in sorted(bs.items())] for a, bs in per_block.items()}


def rank_of(means):
    return sorted(means, key=lambda a: -sum(means[a]) / len(means[a]))


def main() -> int:
    out_path = os.path.join(ROOT, "results", "selfloop_memory_stability_20261118.json")
    if os.path.exists(out_path):
        print("REFUSING to overwrite", out_path)
        return 2
    tasks = [(f, band, b, s) for f in FAMILIES for band in BANDS
             for b in range(BLOCKS) for s in range(SEEDS)]
    t0 = time.time()
    with Pool(int(os.environ.get("AXIS_WORKERS", "6"))) as pool:
        rows = pool.map(cell, tasks, chunksize=4)

    rng = random.Random(623)
    out = {"registry": "docs/623", "bands": BANDS, "blocks": BLOCKS, "seeds": SEEDS,
           "arms": list(ARMS), "lives": len(rows) * len(ARMS),
           "seconds": None, "families": {}}
    for fam in FAMILIES:
        frows = [r for r in rows if r["family"] == fam]
        entry = {"by_band": {}, "pairs": [], "tau_mean": None,
                 "top3_mean": None, "head_same": 0, "verdict": None}
        orders = {}
        for key in ("alive", "meals"):
            means = {b: arm_means(frows, b, key) for b in BANDS}
            orders[key] = {b: rank_of(means[b]) for b in BANDS}
        entry["order_survival"] = {str(b): orders["alive"][b] for b in BANDS}
        entry["order_meals"] = {str(b): orders["meals"][b] for b in BANDS}
        for key in ("alive", "meals"):
            means = {b: arm_means(frows, b, key) for b in BANDS}
            entry["by_band"][key] = {
                str(b): {a: round(sum(means[b][a]) / len(means[b][a]), 4) for a in ARMS}
                for b in BANDS}
        taus, tops, heads = [], [], []
        for i in range(len(BANDS)):
            for j in range(i + 1, len(BANDS)):
                a, b = BANDS[i], BANDS[j]
                t = tau(orders["alive"][a], orders["alive"][b])
                top = len(set(orders["alive"][a][:3]) & set(orders["alive"][b][:3]))
                head = orders["alive"][a][0] == orders["alive"][b][0]
                taus.append(t)
                tops.append(top)
                heads.append(head)
                entry["pairs"].append({"bands": [a, b], "tau": round(t, 3),
                                       "top3_overlap": top, "same_head": head,
                                       "tau_meals": round(tau(orders["meals"][a],
                                                              orders["meals"][b]), 3)})
        entry["tau_mean"] = round(sum(taus) / len(taus), 4)
        entry["top3_mean"] = round(sum(tops) / len(tops), 4)
        entry["head_same"] = int(sum(heads))
        # block bootstrap on the mean tau (bands share the block index 0..11)
        boots = []
        means = {b: arm_means(frows, b, "alive") for b in BANDS}
        for _ in range(BOOT):
            idx = [rng.randrange(BLOCKS) for _ in range(BLOCKS)]
            ords = {}
            for b in BANDS:
                ords[b] = sorted(ARMS, key=lambda a: -sum(means[b][a][k] for k in idx) / BLOCKS)
            boots.append(sum(tau(ords[BANDS[i]], ords[BANDS[j]])
                             for i in range(len(BANDS)) for j in range(i + 1, len(BANDS))) / 3)
        boots.sort()
        entry["tau_ci95"] = [round(boots[int(0.025 * BOOT)], 3), round(boots[int(0.975 * BOOT)], 3)]
        entry["verdict"] = bool(entry["tau_mean"] >= 0.5 and entry["top3_mean"] >= 2.0)
        out["families"][fam] = entry

    passed = [f for f, e in out["families"].items() if e["verdict"]]
    out["passed_families"] = passed
    out["decision"] = "memory_viable" if len(passed) >= 4 else "refuted"
    out["rule"] = ">=4/6 families with mean tau >= 0.5 and mean top-3 overlap >= 2.0"
    out["seed_rows"] = [{"family": r["family"], "band": r["band"], "block": r["block"],
                         "seed": r["seed"],
                         **{"alive_" + a: r["arms"][a][0] for a in ARMS},
                         **{"meals_" + a: r["arms"][a][1] for a in ARMS},
                         **{"steps_" + a: r["arms"][a][2] for a in ARMS}} for r in rows]
    out["seconds"] = round(time.time() - t0, 1)
    json.dump(out, open(out_path, "w", encoding="utf-8"), ensure_ascii=False, indent=1)

    for fam, e in out["families"].items():
        print("%-13s tau=%+.3f %s top3=%.1f head_same=%d -> %s"
              % (fam, e["tau_mean"], e["tau_ci95"], e["top3_mean"], e["head_same"],
                 "stable" if e["verdict"] else "no"))
        for p in e["pairs"]:
            print("     %s tau=%+.2f top3=%d" % (p["bands"], p["tau"], p["top3_overlap"]))
    print("decision:", out["decision"], "| passed", len(passed), passed)
    print("lives", out["lives"], "seconds", out["seconds"])
    print("written", out_path)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
