"""docs/728: estimate the pose x world interaction directly instead of comparing cells.

Two poses against cells in two families, block-paired.  The interaction is the difference of
the two poses' differences between families, with independent-sample standard errors, so a
sign layout built from two intervals that both straddle zero cannot pass itself off as an
interaction.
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

BLOCKS, SEEDS = 48, 8
WORLDS = [("sparse_8", 1835000), ("sparse_mid4", 1845000)]
ARMS = {"cells": dict(frontier_pick="cells"),
        "aggr": dict(frontier_pick="nearest", pick_margin=0.20, frontier_horizon_mult=1.5),
        "mild": dict(frontier_pick="nearest", pick_margin=0.10, frontier_horizon_mult=1.0)}
T47 = 2.011


def play(family, seed, kw_extra):
    cfg = transfer_world(family, seed)
    kw = dict(theta=dict(THETA), sense_prior=4.0, mark_mode="lo",
              plan=True, plan_min_lo=True)
    kw.update(kw_extra)
    agent = CuriosityAgent(cfg, **kw)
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
    return int(steps >= HORIZON and obs.alive)


def cell(args):
    family, band, b, s = args
    return {"family": family, "block": b, "seed": s,
            "arms": {k: play(family, band + 100 * b + s, v) for k, v in ARMS.items()}}


def summarize(d):
    n = len(d)
    m = sum(d) / n
    sd = (sum((x - m) ** 2 for x in d) / (n - 1)) ** 0.5
    se = sd / n ** 0.5
    nz = [x for x in d if x != 0]
    p = 1.0
    if nz:
        k = sum(1 for x in nz if x > 0)
        nn = len(nz)
        tail = sum(math.comb(nn, i) for i in range(0, min(k, nn - k) + 1)) / 2 ** nn
        p = min(1.0, 2 * tail)
    return {"n": n, "mean": round(m, 4), "sd": round(sd, 4), "se": round(se, 4),
            "positive": sum(1 for x in d if x > 0),
            "negative": sum(1 for x in d if x < 0), "sign_p": round(p, 4)}


def main() -> int:
    out_path = os.path.join(ROOT, "results", "axisA_interaction_20261119.json")
    if os.path.exists(out_path):
        print("REFUSING to overwrite", out_path)
        return 2
    t0 = time.time()
    jobs = [(f, band, b, s) for (f, band) in WORLDS
            for b in range(BLOCKS) for s in range(SEEDS)]
    with Pool(int(os.environ.get("AXIS_WORKERS", "6"))) as pool:
        rows = pool.map(cell, jobs, chunksize=2)

    out = {"registry": "docs/728", "blocks": BLOCKS, "seeds": SEEDS,
           "lives": len(rows) * len(ARMS), "families": {}, "seconds": None}
    per_family = {}
    for fam, band in WORLDS:
        rs = [r for r in rows if r["family"] == fam]
        blocks = sorted({r["block"] for r in rs})

        def bm(arm):
            per = {}
            for r in rs:
                per.setdefault(r["block"], []).append(float(r["arms"][arm]))
            return {b: sum(v) / len(v) for b, v in per.items()}

        cells_, aggr, mild = bm("cells"), bm("aggr"), bm("mild")
        d_aggr = [aggr[b] - cells_[b] for b in blocks]
        d_mild = [mild[b] - cells_[b] for b in blocks]
        contrast = [a - m for a, m in zip(d_aggr, d_mild)]
        s_c = summarize(contrast)
        per_family[fam] = {"band": band, "survival": {
            "cells": round(sum(cells_.values()) / len(blocks), 4),
            "aggr": round(sum(aggr.values()) / len(blocks), 4),
            "mild": round(sum(mild.values()) / len(blocks), 4)},
            "d_aggr": summarize(d_aggr), "d_mild": summarize(d_mild),
            "pose_contrast": s_c}
        out["families"][fam] = per_family[fam]

    a, b = per_family["sparse_8"], per_family["sparse_mid4"]
    inter = a["pose_contrast"]["mean"] - b["pose_contrast"]["mean"]
    se_i = (a["pose_contrast"]["se"] ** 2 + b["pose_contrast"]["se"] ** 2) ** 0.5
    ci = [round(inter - T47 * se_i, 4), round(inter + T47 * se_i, 4)]
    decidable = bool(ci[0] > 0 or ci[1] < 0)
    out["interaction"] = {"estimate": round(inter, 4), "se": round(se_i, 4),
                          "ci95": ci, "mde": round(T47 * se_i, 4),
                          "decidable": decidable}
    out["verdict"] = ("interaction_decidable" if decidable
                      else "interaction_undecidable")
    out["seconds"] = round(time.time() - t0, 1)
    out["seed_rows"] = [{"family": r["family"], "block": r["block"], "seed": r["seed"],
                         **{a2: r["arms"][a2] for a2 in ARMS}} for r in rows]
    json.dump(out, open(out_path, "w", encoding="utf-8"), ensure_ascii=False, indent=1)

    for fam, e in out["families"].items():
        print("%-13s cells %.4f aggr %.4f mild %.4f | aggr-cell %+0.4f | mild-cell %+0.4f "
              "| pose contrast %+0.4f"
              % (fam, e["survival"]["cells"], e["survival"]["aggr"], e["survival"]["mild"],
                 e["d_aggr"]["mean"], e["d_mild"]["mean"], e["pose_contrast"]["mean"]))
    print("interaction %+0.4f [%+0.4f, %+0.4f] mde %.4f -> %s"
          % (out["interaction"]["estimate"], ci[0], ci[1], out["interaction"]["mde"],
             out["verdict"]))
    print("%s s | json %s" % (out["seconds"], out_path))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
