"""docs/161 pre-registered test: move the uncapping from recording to planning."""
from __future__ import annotations

import json
import os
import statistics as st
import sys
from multiprocessing import Pool

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "src"))

from scripts.curiosity_exploration import CuriosityAgent
from viability_agi.environment import ViabilityEnv
from viability_agi.perturbations import transfer_world

HORIZON = 300
THETA = {"sweep_cutoff": 0.95, "top_k_frontier": 12,
         "field_ratio_cap": 5.0, "cal_prior_w": 30.0, "forage_est": 0.6}
FAMILIES = ["sparse_short6", "sparse_mid6", "sense_long", "sparse_short"]
BANDS = {"A": 916_100, "B": 916_600}
N = 400
ARMS = ["dflt", "cap", "cap_planlo", "mark_lo", "gate4"]
PRIMARY = "cap_planlo"


def build(cfg, arm):
    if arm == "dflt":
        return CuriosityAgent(cfg, plan=True, theta=dict(THETA), sense_prior=4.0)
    if arm == "cap":
        return CuriosityAgent(cfg, plan=True, theta=dict(THETA), sense_prior=4.0,
                              mark_mode="lo", plan_min_lo=True, mark_cap_prior=True)
    if arm == "cap_planlo":
        return CuriosityAgent(cfg, plan=True, theta=dict(THETA), sense_prior=4.0,
                              mark_mode="lo", mark_cap_prior=True, plan_full_lo=True)
    if arm == "mark_lo":
        return CuriosityAgent(cfg, plan=True, theta=dict(THETA), sense_prior=4.0,
                              mark_mode="lo", plan_min_lo=True)
    if arm == "gate4":
        return CuriosityAgent(cfg, plan=True, theta=dict(THETA), sense_prior=4.0,
                              mark_mode="lo", plan_min_lo=True, mark_density_gate=4.0)
    raise ValueError(arm)


def run_episode(task):
    arm, kind, seed = task
    cfg = transfer_world(kind, seed)
    env = ViabilityEnv(cfg)
    agent = build(cfg, arm)
    agent.reset()
    obs = env.reset()
    steps = 0
    for _ in range(HORIZON):
        if not obs.alive:
            break
        a = agent.act(obs)
        r = env.step(a)
        agent.learn_step(a, r.info, r.observation)
        obs = r.observation
        steps += 1
    return {"steps": steps, "cells": len(agent.obs_cells),
            "sensor_r": float(agent.sensor_r)}


def main():
    workers = int(os.environ.get("RADIUS_WORKERS", "6"))
    out = {"horizon": HORIZON, "bands": BANDS, "n": N, "families": {}}
    tasks, index = [], []
    for band, base in BANDS.items():
        for kind in FAMILIES:
            for arm in ARMS:
                start = len(tasks)
                tasks += [(arm, kind, base + i) for i in range(N)]
                index.append((band, kind, arm, start))
    print("arms", len(ARMS), "episodes", len(tasks), flush=True)
    with Pool(workers) as pool:
        res = pool.map(run_episode, tasks, chunksize=32)

    for band, kind, arm, start in index:
        rows = res[start:start + N]
        steps = [r["steps"] for r in rows]
        blk = out["families"].setdefault(kind, {}).setdefault(band, {}).setdefault(arm, {})
        blk.update({
            "alive": float(np.mean([s >= HORIZON for s in steps])),
            "mean_steps": float(np.mean(steps)),
            "cells_marked_mean": float(np.mean([r["cells"] for r in rows])),
            "sensor_r_mean": float(np.mean([r["sensor_r"] for r in rows])),
            "steps": steps})

    for kind in FAMILIES:
        for band in BANDS:
            b = out["families"][kind][band]
            print("  %-13s %s " % (kind, band) + " ".join(
                "%s %.3f(r%.2f)" % (a, b[a]["alive"], b[a]["sensor_r_mean"]) for a in ARMS),
                flush=True)

    def alive(kind, band, arm):
        return out["families"][kind][band][arm]["alive"]

    checks = {}
    q1 = {}
    for band in BANDS:
        vc = (alive("sense_long", band, PRIMARY) - alive("sense_long", band, "cap")) * 100
        vd = (alive("sense_long", band, PRIMARY) - alive("sense_long", band, "dflt")) * 100
        q1[band] = {"vs_cap_pp": vc, "vs_dflt_pp": vd, "pass": bool(vc >= 3.0 and vd >= 0.0)}
    checks["Q1"] = q1

    q2 = {}
    for band in BANDS:
        cell = {}
        for kind in ("sparse_short6", "sparse_mid6"):
            best = max(alive(kind, band, "dflt"), alive(kind, band, "cap"))
            v = (alive(kind, band, PRIMARY) - best) * 100
            cell[kind] = {"vs_best_pp": v, "pass": bool(v >= -3.0)}
        cell["pass"] = all(cell[k]["pass"] for k in ("sparse_short6", "sparse_mid6"))
        q2[band] = cell
    checks["Q2"] = q2

    q3 = {}
    for band in BANDS:
        num = alive("sense_long", band, PRIMARY) - alive("sense_long", band, "cap")
        den = alive("sense_long", band, "mark_lo") - alive("sense_long", band, "cap")
        q3[band] = {"numerator_pp": num * 100, "denominator_pp": den * 100,
                    "capture": (num / den) if den else None,
                    "pass": bool(den and num / den >= 0.5)}
    checks["Q3"] = q3

    q4 = {}
    for band in BANDS:
        same = all(x == y for x, y in zip(out["families"]["sparse_short"][band][PRIMARY]["steps"],
                                          out["families"]["sparse_short"][band]["cap"]["steps"]))
        q4[band] = {"identical_steps": bool(same), "pass": bool(same)}
    checks["Q4"] = q4

    checks["verdict"] = {"Q1": all(v["pass"] for v in q1.values()),
                         "Q2": all(v["pass"] for v in q2.values()),
                         "Q3": all(v["pass"] for v in q3.values()),
                         "Q4": all(v["pass"] for v in q4.values())}
    checks["verdict"]["all_pass"] = all(checks["verdict"].values())
    out["checks"] = checks
    for k in ("Q1", "Q2", "Q3", "Q4"):
        print(k, json.dumps(checks[k], ensure_ascii=False)[:500], flush=True)
    print("VERDICT", json.dumps(checks["verdict"], ensure_ascii=False), flush=True)

    with open("results/l2real_gate_plan.json", "w", encoding="utf-8") as fh:
        json.dump(out, fh, indent=1)
    print("wrote results/l2real_gate_plan.json")


if __name__ == "__main__":
    main()
