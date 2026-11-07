"""docs/286: detector ablation - same sampling, threshold disabled.

selector vs sampling_only (identical agent with _ch = 1e9) vs rls_nocap on the one
bifurcation family where docs/258 saw a gain. The life loop copies
al50_agent.run_life_custom verbatim.

output: results/detector_ablation_20261108.json
"""
from __future__ import annotations

import json
import math
import sys
from dataclasses import replace
from multiprocessing import Pool
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
for p in ("", "src", "scripts"):
    sys.path.insert(0, str(ROOT / p) if p else str(ROOT))

FAM = "G1_step_down_big"
BANDS = (973_520, 973_600)
N = 32


def run(arm, band, seed):
    from viability_agi.al48sel import al50_agent as P
    from viability_agi.al48sel import harness_al32 as H
    from viability_agi.al48sel.al42_agent import make_agent42
    from viability_agi.environment import ViabilityEnv
    from viability_agi.perturbations import transfer_world

    traj, chg = P.truth_of(FAM, band, seed)
    cfg = transfer_world("same_density", int(seed))
    env = ViabilityEnv(cfg)
    if arm == "selector" or arm == "sampling_only":
        agent = make_agent42("selector", cfg, traj)
        if arm == "sampling_only":
            agent._ch = 1e9            # never triggers; sampling untouched
    else:
        agent = H.make_agent(arm, cfg, traj)
    agent.reset()
    obs = env.reset()
    steps = 0
    for t in range(H.HORIZON):
        if not obs.alive:
            break
        env.config = replace(env.config, max_move_distance=float(traj[t]))
        a = agent.act(obs)
        r = env.step(a)
        agent.learn_step(a, r.info, r.observation)
        obs = r.observation
        steps += 1
    plan = list(getattr(agent, "traj_plan", []))
    n = min(len(plan), len(traj))
    t1 = int(chg.get("t1") or 40)
    rmse = None
    if n > t1:
        seg = [(float(plan[i]) - float(traj[i])) ** 2 for i in range(t1, n)]
        rmse = math.sqrt(sum(seg) / len(seg))
    det = list(getattr(agent, "det_log", []))
    trig = sum(1 for d in det if isinstance(d, dict) and d.get("trigger"))
    return {"arm": arm, "band": band, "seed": seed, "rmse": rmse,
            "steps": steps, "triggers": trig, "restarts": int(getattr(agent, "n_restarts", 0))}


def boot(a):
    d = np.asarray(a, float)
    rng = np.random.RandomState(20261107)
    idx = rng.randint(0, len(d), size=(20000, len(d)))
    m = d[idx].mean(axis=1)
    return {"delta": float(d.mean()),
            "ci": [float(np.percentile(m, 2.5)), float(np.percentile(m, 97.5))]}


def _task(t):
    return run(*t)


def main() -> int:
    tasks = [(arm, band, band + i) for band in BANDS for i in range(N)
             for arm in ("selector", "sampling_only", "rls_nocap")]
    with Pool(6) as pool:
        rows = pool.map(_task, tasks, chunksize=4)

    cells = {}
    for band in BANDS:
        get = lambda arm: {r["seed"]: r["rmse"] for r in rows
                           if r["band"] == band and r["arm"] == arm}
        sel, smo, noc = get("selector"), get("sampling_only"), get("rls_nocap")
        seeds = sorted(s for s in sel if sel[s] is not None and smo.get(s) is not None
                       and noc.get(s) is not None)
        a1 = boot([noc[s] - smo[s] for s in seeds])
        a2 = boot([smo[s] - sel[s] for s in seeds])
        cells[str(band)] = {
            "n": len(seeds),
            "A1_sampling_vs_nocap": a1,
            "A2_detector_vs_sampling": a2,
            "A1_pass": a1["ci"][0] > 0,
            "A2_verdict": ("detector contributes" if a2["ci"][0] > 0 else
                           "detector hurts" if a2["ci"][1] < 0 else
                           "detector contribution unmeasurable"),
            "restarts_selector": sum(r["restarts"] for r in rows
                                     if r["band"] == band and r["arm"] == "selector"),
        }
    payload = {"registry": "docs/286", "family": FAM, "bands": list(BANDS),
               "seeds": N, "lives": len(tasks), "cells": cells}
    out = ROOT / "results" / "detector_ablation_20261108.json"
    if out.exists():
        print("REFUSING to overwrite", out, file=sys.stderr)
        return 2
    out.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    for b, c in cells.items():
        print(f"band {b}: n={c['n']} restarts={c['restarts_selector']} "
              f"A1 {c['A1_sampling_vs_nocap']['delta']:+.4f} "
              f"CI{c['A1_sampling_vs_nocap']['ci']} | "
              f"A2 {c['A2_detector_vs_sampling']['delta']:+.4f} "
              f"CI{c['A2_detector_vs_sampling']['ci']} -> {c['A2_verdict']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
