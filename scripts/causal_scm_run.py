"""docs/738: fit the structural causal model and let it predict an arm that was never run.

Six bands to fit, six untouched bands to judge.  The model is linear and additive, which is
stated as a limitation rather than hidden: the transport test says whether its counterfactual
machinery reproduces the other arm's average, not whether the equations are true.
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
from viability_agi.causal import LinearGaussianSCM
from viability_agi.causal.gates import cluster_robust_mean
from viability_agi.environment import ViabilityEnv
from viability_agi.perturbations import transfer_world

BLOCKS, SEEDS = 24, 8
FIT_BANDS = [2025000, 2030000, 2035000, 2040000, 2045000, 2050000]
TEST_BANDS = [2055000, 2060000, 2065000, 2070000, 2075000, 2080000]
FAMILY = "sparse_8"
ARMS = {"cells": 0.0, "cand": 1.0}
ARM_KW = {"cells": dict(frontier_pick="cells"),
          "cand": dict(frontier_pick="nearest", pick_margin=0.20,
                       frontier_horizon_mult=1.5)}
ANCHOR = 20


def run_life(seed, kw_extra):
    cfg = transfer_world(FAMILY, seed)
    kw = dict(theta=dict(THETA), sense_prior=4.0, mark_mode="lo",
              plan=True, plan_min_lo=True)
    kw.update(kw_extra)
    agent = CuriosityAgent(cfg, **kw)
    agent.reset()
    env = ViabilityEnv(cfg)
    obs = env.reset()
    spawn_d = min(math.hypot(r.x - obs.position[0], r.y - obs.position[1])
                  for r in cfg.resources)
    pos, steps, meals, dist = obs.position, 0, 0, 0.0
    state = None
    while steps < HORIZON and obs.alive:
        a = agent.act(obs)
        r = env.step(a)
        agent.learn_step(a, r.info, r.observation)
        npos = r.observation.position
        dist += math.hypot(npos[0] - pos[0], npos[1] - pos[1])
        pos = npos
        obs = r.observation
        steps += 1
        if float(r.info.get("energy_gained", 0.0) or 0.0) > 0:
            meals += 1
        if steps == ANCHOR:
            state = {"E20": round(obs.energy, 4), "M20": float(meals),
                     "C20": float(len(agent.obs_cells))}
    alive = int(steps >= HORIZON and obs.alive)
    return {"alive": alive, "spawn_d": round(spawn_d, 4), "state": state}


def cell(args):
    band, b, s = args
    return {"band": band, "block": b, "seed": s,
            "arms": {k: run_life(band + 100 * b + s, ARM_KW[k]) for k in ARMS}}


def to_arrays(rows, arm_filter=None, band_filter=None):
    A, S, E, M, C, Y = [], [], [], [], [], []
    for r in rows:
        if band_filter is not None and r["band"] not in band_filter:
            continue
        for arm, code in ARMS.items():
            if arm_filter is not None and arm != arm_filter:
                continue
            v = r["arms"][arm]
            if not v["state"]:
                continue
            A.append(code)
            S.append(v["spawn_d"])
            E.append(v["state"]["E20"])
            M.append(v["state"]["M20"])
            C.append(v["state"]["C20"])
            Y.append(float(v["alive"]))
    return {"A": np.array(A), "S": np.array(S), "E20": np.array(E),
            "M20": np.array(M), "C20": np.array(C), "Y": np.array(Y)}


def main() -> int:
    out_path = os.path.join(ROOT, "results", "causal_scm_20261120.json")
    if os.path.exists(out_path):
        print("REFUSING to overwrite", out_path)
        return 2
    t0 = time.time()
    jobs = [(band, b, s) for band in FIT_BANDS + TEST_BANDS
            for b in range(BLOCKS) for s in range(SEEDS)]
    with Pool(int(os.environ.get("AXIS_WORKERS", "6"))) as pool:
        rows = pool.map(cell, jobs, chunksize=2)

    fit = to_arrays(rows, band_filter=set(FIT_BANDS))
    scm = LinearGaussianSCM().fit(fit)
    decomp = scm.path_decomposition()
    ate_model = scm.average_treatment_effect(fit)

    result = {"registry": "docs/738", "family": FAMILY, "anchor": ANCHOR,
              "fit_bands": FIT_BANDS, "test_bands": TEST_BANDS,
              "lives_fit": int(len(fit["A"])), "coef": {
                  k: [round(float(x), 6) for x in v] for k, v in scm.coef.items()},
              "path_decomposition": {k: round(v, 6) for k, v in decomp.items()},
              "ate_model_fit_bands": round(ate_model, 4), "transports": {}}

    # T1: base-arm lives of test bands, do(A=1) vs observed cand mean
    for name, src_arm, target_arm, target_code in (
            ("T1_base_to_cand", "cells", "cand", 1.0),
            ("T2_cand_to_base", "cand", "cells", 0.0)):
        sub = to_arrays(rows, arm_filter=src_arm, band_filter=set(TEST_BANDS))
        cf = scm.counterfactual(sub, target_code)["Y"]
        # per band: predicted mean vs observed mean of the target arm
        diffs = []
        per_band = {}
        for band in TEST_BANDS:
            mask, obs_vals = [], []
            idx = 0
            for r in rows:
                if r["band"] != band:
                    continue
                v = r["arms"][src_arm]
                if not v["state"]:
                    continue
                obs_vals.append(float(r["arms"][target_arm]["alive"]))
                idx += 1
            # slice the counterfactual predictions belonging to this band
            counts = []
            for r in rows:
                if r["band"] == band:
                    for arm in (src_arm,):
                        if r["arms"][arm]["state"]:
                            counts.append(1)
            per_band[band] = {"n": len(counts)}
        # rebuild per-band predicted means deterministically
        pos = 0
        pred_by_band = {}
        for band in TEST_BANDS:
            n = 0
            for r in rows:
                if r["band"] == band and r["arms"][src_arm]["state"]:
                    n += 1
            pred_by_band[band] = float(np.mean(cf[pos:pos + n])) if n else float("nan")
            pos += n
        for band in TEST_BANDS:
            obs = [float(r["arms"][target_arm]["alive"]) for r in rows
                   if r["band"] == band]
            diffs.append(pred_by_band[band] - float(np.mean(obs)))
        cr = cluster_robust_mean({b: [d] for b, d in zip(TEST_BANDS, diffs)})
        result["transports"][name] = {
            "per_band_predicted": {str(b): round(v, 4) for b, v in pred_by_band.items()},
            "per_band_diff": {str(b): round(d, 4) for b, d in zip(TEST_BANDS, diffs)},
            "mean_diff": cr["mean"], "ci95": cr["ci95"], "mde": cr["mde"],
            "pass": bool(cr["ci95"][0] is not None and
                         cr["ci95"][0] <= 0 <= cr["ci95"][1])}

    # T3: identity check
    ident = []
    for arm, code in ARMS.items():
        sub = to_arrays(rows, arm_filter=arm)
        cf = scm.counterfactual(sub, code)["Y"]
        ident.append(float(np.max(np.abs(cf - sub["Y"]))))
    result["T3_identity_max_abs_err"] = max(ident)
    result["T3_pass"] = bool(max(ident) < 1e-6)

    # observed ATE on test bands for comparison
    test = to_arrays(rows, band_filter=set(TEST_BANDS))
    obs_ate = float(test["Y"][test["A"] == 1].mean() - test["Y"][test["A"] == 0].mean())
    result["ate_observed_test_bands"] = round(obs_ate, 4)

    if not result["T3_pass"]:
        verdict = "identity_failed"
    elif result["transports"]["T1_base_to_cand"]["pass"] and \
            result["transports"]["T2_cand_to_base"]["pass"]:
        verdict = "transport_valid"
    else:
        verdict = "transport_failed"
    result["verdict"] = verdict
    result["seconds"] = round(time.time() - t0, 1)
    result["seed_rows"] = [{"band": r["band"], "block": r["block"], "seed": r["seed"],
                            **{f"{arm}_{k}": r["arms"][arm][k] for arm in ARMS
                               for k in ("alive", "spawn_d")}} for r in rows]
    json.dump(result, open(out_path, "w", encoding="utf-8"), ensure_ascii=False, indent=1)

    print("fit lives", result["lives_fit"], "| ATE(model, fit)", round(ate_model, 4),
          "| ATE(observed, test)", result["ate_observed_test_bands"])
    print("paths:", result["path_decomposition"])
    for k, v in result["transports"].items():
        print("%-16s mean diff %+.4f [%+.4f,%+.4f] -> %s"
              % (k, v["mean_diff"], v["ci95"][0], v["ci95"][1],
                 "pass" if v["pass"] else "FAIL"))
    print("T3 identity max err %.2e -> %s" % (result["T3_identity_max_abs_err"],
                                              "pass" if result["T3_pass"] else "FAIL"))
    print("verdict", verdict, "|", result["seconds"], "s")
    print("json", out_path)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
