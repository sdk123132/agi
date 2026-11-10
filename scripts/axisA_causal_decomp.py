"""docs/696: split the sparse_8 gain into which knob carries it, and how the margin dose looks.

Factorial 2x2 (pick x horizon) on 48 blocks gives main effects and an interaction from one
band; a margin sweep at horizon 1.5 gives the dose shape; per-life mediators are recorded
descriptively and are NOT treated as an identified causal path.

output: results/axisA_causal_decomp_20261119.json  (refuses to overwrite)
"""
from __future__ import annotations

import json
import math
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

FAMILY, BAND, BLOCKS, SEEDS = "sparse_8", 1585000, 48, 8
NEAREST = dict(frontier_pick="nearest", pick_margin=0.20)
ARMS = {
    "base": dict(frontier_pick="cells"),
    "pick": dict(NEAREST, frontier_horizon_mult=1.0),
    "hor": dict(frontier_pick="cells", frontier_horizon_mult=1.5),
    "both": dict(NEAREST, frontier_horizon_mult=1.5),
}
DOSE = [0.10, 0.15, 0.20, 0.25, 0.30]
T23 = 2.069


def play(seed, kw_extra):
    cfg = transfer_world(FAMILY, seed)
    kw = dict(theta=dict(THETA), sense_prior=4.0, mark_mode="lo",
              plan=True, plan_min_lo=True)
    kw.update(kw_extra)
    agent = CuriosityAgent(cfg, **kw)
    agent.reset()
    env = ViabilityEnv(cfg)
    obs = env.reset()
    pos, steps, meals, dist = obs.position, 0, 0, 0.0
    e_min = obs.energy
    while steps < HORIZON and obs.alive:
        a = agent.act(obs)
        r = env.step(a)
        agent.learn_step(a, r.info, r.observation)
        npos = r.observation.position
        dist += math.hypot(npos[0] - pos[0], npos[1] - pos[1])
        pos = npos
        obs = r.observation
        steps += 1
        e_min = min(e_min, obs.energy)
        if float(r.info.get("energy_gained", 0.0) or 0.0) > 0:
            meals += 1
    return {"alive": int(steps >= HORIZON), "coverage": len(agent.obs_cells),
            "dist": round(dist, 2), "min_energy": round(e_min, 2), "meals": meals}


def all_arms():
    d = dict(ARMS)
    for m in DOSE:
        d["m%.2f" % m] = dict(frontier_pick="nearest", pick_margin=m,
                              frontier_horizon_mult=1.5)
    return d


def cell(args):
    b, s = args
    return {"block": b, "seed": s,
            "arms": {k: play(BAND + 100 * b + s, v) for k, v in all_arms().items()}}


def stat(d):
    n = len(d)
    m = sum(d) / n
    sd = (sum((x - m) ** 2 for x in d) / (n - 1)) ** 0.5
    se = sd / n ** 0.5
    return {"n": n, "mean": round(m, 4), "sd": round(sd, 4),
            "ci95": [round(m - T23 * se, 4), round(m + T23 * se, 4)],
            "mde": round(T23 * se, 4),
            "positive": sum(1 for x in d if x > 0),
            "negative": sum(1 for x in d if x < 0)}


def main() -> int:
    out_path = os.path.join(ROOT, "results", "axisA_causal_decomp_20261119.json")
    if os.path.exists(out_path):
        print("REFUSING to overwrite", out_path)
        return 2
    arms = all_arms()
    t0 = time.time()
    with Pool(int(os.environ.get("AXIS_WORKERS", "6"))) as pool:
        rows = pool.map(cell, [(b, s) for b in range(BLOCKS) for s in range(SEEDS)],
                        chunksize=4)
    blocks = sorted({r["block"] for r in rows})

    def bm(arm, key="alive"):
        per = {}
        for r in rows:
            per.setdefault(r["block"], []).append(float(r["arms"][arm][key]))
        return [sum(per[b]) / len(per[b]) for b in blocks]

    A = {a: bm(a) for a in ARMS}
    pick_eff = [(A["pick"][i] + A["both"][i]) / 2 - (A["base"][i] + A["hor"][i]) / 2
                for i in range(len(blocks))]
    hor_eff = [(A["hor"][i] + A["both"][i]) / 2 - (A["base"][i] + A["pick"][i]) / 2
               for i in range(len(blocks))]
    inter = [(A["both"][i] - A["pick"][i]) - (A["hor"][i] - A["base"][i])
             for i in range(len(blocks))]
    cells_ = {
        "pick_main": stat(pick_eff),
        "horizon_main": stat(hor_eff),
        "interaction": stat(inter),
        "arms": {a: {"survival": round(sum(v) / len(v), 4),
                     "vs_base": stat([x - y for x, y in zip(v, A["base"])])}
                 for a, v in A.items()},
    }

    def sig(s):
        return bool(s["ci95"][0] > 0 or s["ci95"][1] < 0)

    dose = {}
    for m in DOSE:
        key = "m%.2f" % m
        dose[key] = stat([x - y for x, y in zip(bm(key), A["base"])])
    best = max(dose, key=lambda k: dose[k]["mean"])
    best_m = float(best[1:])

    # verdict, in the order written in docs/696
    if sig(cells_["interaction"]) and cells_["interaction"]["mean"] > 0 \
            and not sig(cells_["pick_main"]) and not sig(cells_["horizon_main"]):
        verdict = "pair_only"
    elif sig(cells_["pick_main"]) or sig(cells_["horizon_main"]):
        parts = [n for n, k in (("pick", "pick_main"), ("horizon", "horizon_main"))
                 if sig(cells_[k]) and cells_[k]["mean"] > 0]
        verdict = "carried_by_" + "+".join(parts) if parts else "kno_negative"
    else:
        verdict = "components_indistinguishable"

    shape = ("interior_peak" if best_m in (0.15, 0.20, 0.25) and
             sig(dose[best]) else
             "monotone_or_edge" if sig(dose[best]) else "margin_irrelevant")

    med = {}
    for key in ("coverage", "dist", "meals", "min_energy"):
        med[key] = {"both_vs_base": stat([x - y for x, y in
                                          zip(bm("both", key), bm("base", key))]),
                    "means": {"base": round(sum(bm("base", key)) / len(blocks), 2),
                              "both": round(sum(bm("both", key)) / len(blocks), 2)},
                    "role": "descriptive (post-treatment, no causal share claimed)"}

    out = {"registry": "docs/696", "family": FAMILY, "band": BAND, "blocks": BLOCKS,
           "seeds": SEEDS, "lives": len(rows) * len(arms),
           "cells": cells_, "dose": dose, "dose_best": best, "dose_best_margin": best_m,
           "verdict": verdict, "dose_shape": shape, "mediators": med,
           "seconds": None}
    out["seconds"] = round(time.time() - t0, 1)
    out["seed_rows"] = [{"block": r["block"], "seed": r["seed"],
                         **{k + "_" + a: r["arms"][a][k] for a in arms
                            for k in ("alive", "coverage", "dist", "meals", "min_energy")}}
                        for r in rows]
    json.dump(out, open(out_path, "w", encoding="utf-8"), ensure_ascii=False, indent=1)

    print("survival: " + "  ".join("%s %.3f" % (a, cells_["arms"][a]["survival"])
                                   for a in ARMS))
    for k in ("pick_main", "horizon_main", "interaction"):
        s = cells_[k]
        print("%-13s %+.4f [%+.4f,%+.4f] mde %.4f" % (k, s["mean"], s["ci95"][0],
                                                      s["ci95"][1], s["mde"]))
    for a in ("pick", "hor", "both"):
        s = cells_["arms"][a]["vs_base"]
        print("  %-5s vs base %+.4f [%+.4f,%+.4f] pos %d/%d"
              % (a, s["mean"], s["ci95"][0], s["ci95"][1], s["positive"], s["n"]))
    for k, s in dose.items():
        print("dose %s %+.4f [%+.4f,%+.4f] %s" % (k, s["mean"], s["ci95"][0],
                                                  s["ci95"][1], "sig" if sig(s) else ""))
    print("verdict", verdict, "| dose", shape, "at", best)
    for k, e in med.items():
        s = e["both_vs_base"]
        print("  %-10s %+8.2f [%+8.2f,%+8.2f]  base %.2f both %.2f"
              % (k, s["mean"], s["ci95"][0], s["ci95"][1],
                 e["means"]["base"], e["means"]["both"]))
    print("%s | json %s" % (out["seconds"], out_path))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
