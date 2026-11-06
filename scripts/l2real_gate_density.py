"""docs/146 pre-registered test: upward recording permission gated by rho*pi*r^2."""
from __future__ import annotations

import json
import os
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
FAMILIES = [("sparse_short6", 6.0), ("sparse_mid6", 6.0),
            ("sense_long", 6.0), ("sparse_short", 2.5)]
BANDS = {"A": 891_100, "B": 891_600}
N = 400
ARMS = ("dflt", "lo_ref", "cap", "gate2", "gate4", "gate8")
GATES = {"gate2": 2.0, "gate4": 4.0, "gate8": 8.0}


def build(cfg, arm):
    truth = float(cfg.sensor_radius)
    if arm == "dflt":
        return CuriosityAgent(cfg, plan=True, theta=dict(THETA), sense_prior=4.0)
    if arm == "lo_ref":
        return CuriosityAgent(cfg, plan=True, theta=dict(THETA), sense_prior=4.0,
                              mark_mode="lo", plan_min_lo=True)
    if arm == "cap":
        return CuriosityAgent(cfg, plan=True, theta=dict(THETA), sense_prior=4.0,
                              mark_mode="lo", plan_min_lo=True, mark_cap_prior=True)
    if arm in GATES:
        return CuriosityAgent(cfg, plan=True, theta=dict(THETA), sense_prior=4.0,
                              mark_mode="lo", plan_min_lo=True,
                              mark_density_gate=GATES[arm])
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
    return steps, float(agent.sense_lo), len(agent.obs_cells)


def paired(a, b):
    d = np.asarray(a, dtype=float) - np.asarray(b, dtype=float)
    rng = np.random.default_rng(20261105)
    idx = rng.integers(0, len(d), size=(20000, len(d)))
    means = d[idx].mean(axis=1)
    return {"delta_alive": float((np.asarray(a) >= HORIZON).mean()
                                 - (np.asarray(b) >= HORIZON).mean()),
            "mean": float(d.mean()),
            "ci": [float(np.quantile(means, 0.025)), float(np.quantile(means, 0.975))]}


def structural_check():
    """Q0: K=8 must coincide with the global cap on a small paired sample."""
    task_rows = []
    for kind, _ in FAMILIES:
        for i in range(20):
            for arm in ("cap", "gate8"):
                task_rows.append((arm, kind, 899_000 + i))
    with Pool(int(os.environ.get("RADIUS_WORKERS", "6"))) as pool:
        res = pool.map(run_episode, task_rows)
    diffs = []
    for k in range(0, len(task_rows), 2):
        if task_rows[k][0] != "cap":
            raise RuntimeError("task order broken")
        diffs.append(res[k][0] - res[k + 1][0])
    return {"worlds": len(diffs), "identical": bool(all(d == 0 for d in diffs)),
            "max_abs_step_diff": int(max(abs(d) for d in diffs))}


def main():
    # docs/146 note: the reported run used 12 local workers (a deviation from
    # the <=6 concurrency guardrail); each world is seeded independently, so
    # the worker count cannot change any number below. Default is now 6.
    workers = int(os.environ.get("RADIUS_WORKERS", "6"))
    out = {"horizon": HORIZON, "bands": BANDS, "n": N, "gates": GATES,
           "families": {}, "structural_check": structural_check()}
    tasks, index = [], []
    for band, base in BANDS.items():
        for kind, _ in FAMILIES:
            for arm in ARMS:
                start = len(tasks)
                tasks += [(arm, kind, base + i) for i in range(N)]
                index.append((band, kind, arm, start))
    with Pool(workers) as pool:
        res = pool.map(run_episode, tasks, chunksize=16)

    for band, kind, arm, start in index:
        rows = res[start:start + N]
        steps = [r[0] for r in rows]
        blk = out["families"].setdefault(kind, {}).setdefault(band, {}).setdefault(arm, {})
        blk.update({"alive": float(np.mean([s >= HORIZON for s in steps])),
                    "mean_steps": float(np.mean(steps)),
                    "sense_lo_mean": float(np.mean([r[1] for r in rows])),
                    "cells_marked_mean": float(np.mean([r[2] for r in rows])),
                    "steps": steps})

    for kind, truth in FAMILIES:
        print("==", kind, "truth", truth, flush=True)
        for band in BANDS:
            b = out["families"][kind][band]
            for arm in ("gate4", "gate2", "gate8"):
                b[arm]["vs_dflt"] = paired(b[arm]["steps"], b["dflt"]["steps"])
                b[arm]["vs_cap"] = paired(b[arm]["steps"], b["cap"]["steps"])
                b[arm]["vs_lo_ref"] = paired(b[arm]["steps"], b["lo_ref"]["steps"])
            b["lo_ref"]["vs_dflt"] = paired(b["lo_ref"]["steps"], b["dflt"]["steps"])
            b["cap"]["vs_dflt"] = paired(b["cap"]["steps"], b["dflt"]["steps"])
            print("  [%s] dflt %.3f lo_ref %.3f cap %.3f | g2 %.3f g4 %.3f g8 %.3f"
                  % (band, b["dflt"]["alive"], b["lo_ref"]["alive"], b["cap"]["alive"],
                     b["gate2"]["alive"], b["gate4"]["alive"], b["gate8"]["alive"]), flush=True)
            for arm in ("gate2", "gate4", "gate8"):
                dd, dc = b[arm]["vs_dflt"], b[arm]["vs_cap"]
                print("      %s-D %+.3f(%+.1f[%+.1f,%+.1f]) %s-C %+.3f(%+.1f[%+.1f,%+.1f])"
                      % (arm, dd["delta_alive"], dd["mean"], dd["ci"][0], dd["ci"][1],
                         arm, dc["delta_alive"], dc["mean"], dc["ci"][0], dc["ci"][1]),
                      flush=True)

    with open("results/l2real_gate_density.json", "w", encoding="utf-8") as fh:
        json.dump(out, fh, indent=1)
    print("wrote results/l2real_gate_density.json")


if __name__ == "__main__":
    main()
