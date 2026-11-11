"""docs/744: SCM v2 run - weighted fit, last-observed anchor, interactions, same transport test."""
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
from viability_agi.causal.gates import cluster_robust_mean
from viability_agi.causal.scm_v2 import WeightedSCM
from viability_agi.environment import ViabilityEnv
from viability_agi.perturbations import transfer_world

BLOCKS, SEEDS = 24, 8
FIT = [2090000, 2095000, 2100000, 2105000, 2110000, 2115000]
TEST = [2120000, 2125000, 2130000, 2135000, 2140000, 2145000]
ANCHORS = (5, 10, 20)
FAMILY = "sparse_8"
ARMS = {"cells": 0.0, "cand": 1.0}
ARM_KW = {"cells": dict(frontier_pick="cells"),
          "cand": dict(frontier_pick="nearest", pick_margin=0.20, frontier_horizon_mult=1.5)}
P6 = 0.0248


def run_life(seed, kw_extra):
    cfg = transfer_world(FAMILY, seed)
    kw = dict(theta=dict(THETA), sense_prior=4.0, mark_mode="lo",
              plan=True, plan_min_lo=True)
    kw.update(kw_extra)
    agent = CuriosityAgent(cfg, **kw)
    agent.reset()
    env = ViabilityEnv(cfg)
    obs = env.reset()
    spawn = min(math.hypot(r.x - obs.position[0], r.y - obs.position[1]) for r in cfg.resources)
    pos, steps, meals = obs.position, 0, 0
    last = None
    while steps < HORIZON and obs.alive:
        a = agent.act(obs)
        r = env.step(a)
        agent.learn_step(a, r.info, r.observation)
        pos = r.observation.position
        obs = r.observation
        steps += 1
        if float(r.info.get("energy_gained", 0.0) or 0.0) > 0:
            meals += 1
        if steps in ANCHORS:
            last = {"anchor": steps, "E20": obs.energy, "M20": float(meals),
                    "C20": float(len(agent.obs_cells))}
    alive = int(steps >= HORIZON and obs.alive)
    # docs/850: steps was always computed and then dropped at the return.  Keeping it, plus the
    # death step it implies, makes early mortality measurable without touching any statistic.
    return {"alive": alive, "spawn": spawn, "last": last, "steps": steps,
            "death_step": None if alive else steps}


def cell(args):
    band, b, s = args
    return {"band": band, "block": b, "seed": s,
            "arms": {k: run_life(band + 100 * b + s, ARM_KW[k]) for k in ARMS}}


def arrays(rows, bands=None, arm=None):
    out = {"A": [], "S": [], "E20": [], "M20": [], "C20": [], "Y": [], "anchor": []}
    for r in rows:
        if bands is not None and r["band"] not in bands:
            continue
        for name, code in ARMS.items():
            if arm is not None and name != arm:
                continue
            v = r["arms"][name]
            if not v["last"]:
                continue
            out["A"].append(code)
            out["S"].append(v["spawn"])
            out["E20"].append(v["last"]["E20"])
            out["M20"].append(v["last"]["M20"])
            out["C20"].append(v["last"]["C20"])
            out["Y"].append(float(v["alive"]))
            out["anchor"].append(v["last"]["anchor"])
    return {k: np.array(v, dtype=float) for k, v in out.items()}


def weights_for(d):
    w = np.ones_like(d["A"])
    for code in (0.0, 1.0):
        for a in ANCHORS:
            mask = (d["A"] == code) & (d["anchor"] == a)
            n_arm = int((d["A"] == code).sum())
            if n_arm == 0:
                continue
            p = mask.sum() / n_arm
            if p > 0:
                w[mask] = min(5.0, 1.0 / p)
    return w


def main() -> int:
    out_path = os.path.join(ROOT, "results", "causal_scm_v2_20261120.json")
    if os.path.exists(out_path):
        print("REFUSING to overwrite", out_path)
        return 2
    t0 = time.time()
    jobs = [(band, b, s) for band in FIT + TEST for b in range(BLOCKS) for s in range(SEEDS)]
    with Pool(int(os.environ.get("AXIS_WORKERS", "6"))) as pool:
        rows = pool.map(cell, jobs, chunksize=2)

    fit = arrays(rows, bands=set(FIT))
    w = weights_for(fit)
    scm = WeightedSCM().fit(fit, w)

    res = {"registry": "docs/744", "fit_bands": FIT, "test_bands": TEST,
           "anchors": list(ANCHORS), "lives_fit": int(len(fit["A"])),
           "anchor_counts": {str(a): int((fit["anchor"] == a).sum()) for a in ANCHORS},
           "coef": {k: [round(float(x), 6) for x in v] for k, v in scm.coef.items()},
           "ate_model_fit": round(scm.ate(fit), 4), "transports": {}}

    for name, src, tgt, code in (("T1_base_to_cand", "cells", "cand", 1.0),
                                 ("T2_cand_to_base", "cand", "cells", 0.0)):
        sub = arrays(rows, bands=set(TEST), arm=src)
        cf = scm.counterfactual(sub, code)["Y"]
        preds, obs = [], []
        pos = 0
        for band in TEST:
            mask = sub["A"] == 0  # placeholder guard; ordering below is by band
            n = 0
            band_obs = []
            for r in rows:
                if r["band"] != band:
                    continue
                v = r["arms"][src]
                if v["last"]:
                    n += 1
                band_obs.append(float(r["arms"][tgt]["alive"]))
            preds.append(float(np.mean(cf[pos:pos + n])) if n else float("nan"))
            obs.append(float(np.mean(band_obs)))
            pos += n
        diffs = [p - o for p, o in zip(preds, obs)]
        cr = cluster_robust_mean({b: [dv] for b, dv in zip(TEST, diffs)})
        ok = bool(cr["ci95"][0] is not None and cr["ci95"][0] <= 0 <= cr["ci95"][1]
                  and abs(cr["mean"]) <= P6)
        res["transports"][name] = {"mean_diff": cr["mean"], "ci95": cr["ci95"],
                                   "abs": round(abs(cr["mean"]), 4), "pass": ok}

    ident = []
    for name, code in ARMS.items():
        sub = arrays(rows, bands=set(TEST), arm=name)
        cf = scm.counterfactual(sub, code)["Y"]
        ident.append(float(np.max(np.abs(cf - sub["Y"]))))
    res["T3_identity_max_abs_err"] = max(ident)
    res["T3_pass"] = bool(max(ident) < 1e-6)

    test = arrays(rows, bands=set(TEST))
    res["ate_observed_test"] = round(float(test["Y"][test["A"] == 1].mean()
                                           - test["Y"][test["A"] == 0].mean()), 4)
    res["p6_target"] = P6
    res["v1_miss"] = 0.0495
    t1 = res["transports"]["T1_base_to_cand"]["pass"]
    t2 = res["transports"]["T2_cand_to_base"]["pass"]
    res["verdict"] = ("p6_confirmed" if t1 and t2 else
                      "p6_partial" if t1 or t2 else "p6_refuted")
    res["seconds"] = round(time.time() - t0, 1)
    json.dump(res, open(out_path, "w", encoding="utf-8"), ensure_ascii=False, indent=1)

    print("fit lives", res["lives_fit"], "anchors", res["anchor_counts"])
    print("ATE model %.4f | observed(test) %.4f" % (res["ate_model_fit"],
                                                    res["ate_observed_test"]))
    for k, v in res["transports"].items():
        print("%-16s diff %+.4f [%+.4f,%+.4f] |abs| %.4f (target %.4f) -> %s"
              % (k, v["mean_diff"], v["ci95"][0], v["ci95"][1], v["abs"], P6,
                 "pass" if v["pass"] else "FAIL"))
    print("T3 %.2e -> %s" % (res["T3_identity_max_abs_err"],
                             "pass" if res["T3_pass"] else "FAIL"))
    print("verdict", res["verdict"], "|", res["seconds"], "s")
    print("json", out_path)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
