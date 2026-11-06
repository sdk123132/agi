"""docs/147 pre-registered test: gate reads a density whose numerator and denominator share the r_lo disc."""
from __future__ import annotations

import json
import os
import sys
from multiprocessing import Pool

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "src"))

from scripts.curiosity_exploration import CuriosityAgent, N_CELLS
from viability_agi.environment import ViabilityEnv
from viability_agi.perturbations import transfer_world

HORIZON = 300
THETA = {"sweep_cutoff": 0.95, "top_k_frontier": 12,
         "field_ratio_cap": 5.0, "cal_prior_w": 30.0, "forage_est": 0.6}
FAMILIES = [("sparse_short6", 6.0), ("sparse_mid6", 6.0),
            ("sense_long", 6.0), ("sparse_short", 2.5)]
BANDS = {"A": 892_100, "B": 892_600}
N = 400
ARMS = ("dflt", "cap", "gate4", "gate2f", "gate4f", "gate8f")
GATES = {"gate8": 8.0, "gate2f": 2.0, "gate4f": 4.0, "gate8f": 8.0}


def build(cfg, arm):
    if arm == "dflt":
        return CuriosityAgent(cfg, plan=True, theta=dict(THETA), sense_prior=4.0)
    if arm == "cap":
        return CuriosityAgent(cfg, plan=True, theta=dict(THETA), sense_prior=4.0,
                              mark_mode="lo", plan_min_lo=True, mark_cap_prior=True)
    if arm == "gate4":
        return CuriosityAgent(cfg, plan=True, theta=dict(THETA), sense_prior=4.0,
                              mark_mode="lo", plan_min_lo=True, mark_density_gate=4.0)
    if arm in GATES:
        return CuriosityAgent(cfg, plan=True, theta=dict(THETA), sense_prior=4.0,
                              mark_mode="lo", plan_min_lo=True,
                              mark_density_gate=GATES[arm],
                              mark_gate_rho="cells" if arm == "gate8" else "free")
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
    return steps, float(agent.sense_lo), len(agent.obs_cells), \
        float(agent.rho_hat()), float(agent.rho_gate())


def paired(a, b):
    d = np.asarray(a, dtype=float) - np.asarray(b, dtype=float)
    rng = np.random.default_rng(20261105)
    idx = rng.integers(0, len(d), size=(20000, len(d)))
    means = d[idx].mean(axis=1)
    return {"delta_alive": float((np.asarray(a) >= HORIZON).mean()
                                 - (np.asarray(b) >= HORIZON).mean()),
            "mean": float(d.mean()),
            "ci": [float(np.quantile(means, 0.025)), float(np.quantile(means, 0.975))]}


def structural_check(workers):
    """S0/S1: legacy gate8 must differ from cap (146 finding), corrected gate8f must coincide."""
    task_rows = []
    for kind, _ in FAMILIES:
        for i in range(20):
            for arm in ("cap", "gate8", "gate8f"):
                task_rows.append((arm, kind, 899_000 + i))
    with Pool(workers) as pool:
        res = pool.map(run_episode, task_rows)
    out = {}
    for which, idx in (("gate8", 1), ("gate8f", 2)):
        diffs, cells = [], []
        for k in range(0, len(task_rows), 3):
            if task_rows[k][0] != "cap":
                raise RuntimeError("task order broken")
            diffs.append(res[k][0] - res[k + idx][0])
            cells.append(res[k][2] - res[k + idx][2])
        out[which] = {"worlds": len(diffs),
                      "identical_steps": bool(all(d == 0 for d in diffs)),
                      "identical_cells": bool(all(d == 0 for d in cells)),
                      "max_abs_step_diff": int(max(abs(d) for d in diffs))}
    return out


def main():
    workers = int(os.environ.get("RADIUS_WORKERS", "6"))
    out = {"horizon": HORIZON, "bands": BANDS, "n": N, "gates": GATES,
           "families": {}, "structural_check": structural_check(workers)}
    tasks, index = [], []
    for band, base in BANDS.items():
        for kind, _ in FAMILIES:
            for arm in ARMS:
                start = len(tasks)
                tasks += [(arm, kind, base + i) for i in range(N)]
                index.append((band, kind, arm, start))
    with Pool(workers) as pool:
        res = pool.map(run_episode, tasks, chunksize=16)

    rho_true = {}
    for kind, _ in FAMILIES:
        cfg = transfer_world(kind, 891_100)
        rho_true[kind] = float(len(cfg.resources) / N_CELLS)
    out["rho_true"] = rho_true

    for band, kind, arm, start in index:
        rows = res[start:start + N]
        steps = [r[0] for r in rows]
        blk = out["families"].setdefault(kind, {}).setdefault(band, {}).setdefault(arm, {})
        blk.update({"alive": float(np.mean([s >= HORIZON for s in steps])),
                    "mean_steps": float(np.mean(steps)),
                    "sense_lo_mean": float(np.mean([r[1] for r in rows])),
                    "cells_marked_mean": float(np.mean([r[2] for r in rows])),
                    "rho_hat_end_mean": float(np.mean([r[3] for r in rows])),
                    "rho_gate_end_mean": float(np.mean([r[4] for r in rows])),
                    "steps": steps})

    checks = {}

    def diff(fam, band, a, b):
        return paired(out["families"][fam][band][a]["steps"],
                      out["families"][fam][band][b]["steps"])

    for kind, _ in FAMILIES:
        print("==", kind, "rho_true %.4f" % rho_true[kind], flush=True)
        for band in BANDS:
            b = out["families"][kind][band]
            for arm in ARMS:
                if arm == "dflt":
                    continue
                b[arm]["vs_dflt"] = diff(kind, band, arm, "dflt")
                b[arm]["vs_cap"] = diff(kind, band, arm, "cap")
                b[arm]["vs_gate4"] = diff(kind, band, arm, "gate4")
            print("  [%s] " % band + " ".join(
                "%s %.3f" % (a, b[a]["alive"]) for a in ARMS), flush=True)
            for arm in ("gate4", "gate2f", "gate4f", "gate8f"):
                dd = b[arm]["vs_dflt"]
                print("      %-7s dflt %+.3f(%+.1f[%+.1f,%+.1f]) cap %+.3f gate4 %+.3f"
                      % (arm, dd["delta_alive"], dd["mean"], dd["ci"][0], dd["ci"][1],
                         b[arm]["vs_cap"]["delta_alive"], b[arm]["vs_gate4"]["delta_alive"]),
                      flush=True)

    # ---- pre-registered criteria, computed here, never by hand ----
    q1 = {}
    for kind in ("sparse_short6", "sparse_mid6"):
        q1[kind] = {}
        for band in BANDS:
            b = out["families"][kind][band]
            rt = rho_true[kind]
            leg = b["gate4"]["rho_hat_end_mean"] / rt
            fre = b["gate4f"]["rho_gate_end_mean"] / rt
            q1[kind][band] = {"legacy_ratio": leg, "free_ratio": fre,
                              "legacy_err": abs(leg - 1.0), "free_err": abs(fre - 1.0),
                              "pass": bool(abs(fre - 1.0) < abs(leg - 1.0))}
    checks["Q1"] = q1

    q2 = {}
    for kind in ("sparse_short6", "sparse_mid6"):
        q2[kind] = {}
        for band in BANDS:
            d = out["families"][kind][band]["gate4f"]
            q2[kind][band] = {"vs_dflt": d["vs_dflt"]["delta_alive"],
                              "vs_gate4": d["vs_gate4"]["delta_alive"],
                              "pass": bool(d["vs_dflt"]["delta_alive"] >= -0.03
                                           and d["vs_gate4"]["delta_alive"] >= -0.02)}
    checks["Q2"] = q2

    q3 = {}
    for band in BANDS:
        d = out["families"]["sense_long"][band]["gate4f"]
        q3[band] = {"vs_cap": d["vs_cap"]["delta_alive"],
                    "vs_dflt": d["vs_dflt"]["delta_alive"],
                    "pass": bool(d["vs_cap"]["delta_alive"] >= 0.03
                                 and d["vs_dflt"]["delta_alive"] >= 0.0)}
    checks["Q3"] = q3

    q4 = {}
    for band in BANDS:
        st_cap = out["families"]["sparse_short"][band]["cap"]["steps"]
        st_g4f = out["families"]["sparse_short"][band]["gate4f"]["steps"]
        q4[band] = {"identical_steps": bool(all(x == y for x, y in zip(st_cap, st_g4f))),
                    "pass": bool(all(x == y for x, y in zip(st_cap, st_g4f)))}
    checks["Q4"] = q4

    sc = out["structural_check"]
    checks["Q0"] = {"S0_gate8_differs_from_cap": bool(not sc["gate8"]["identical_steps"]),
                    "S1_gate8f_identical_to_cap": bool(sc["gate8f"]["identical_steps"]),
                    "pass": bool(not sc["gate8"]["identical_steps"]
                                 and sc["gate8f"]["identical_steps"])}

    flat = checks["Q1"].values()
    q1_all = all(v["pass"] for d in flat for v in d.values())
    checks["verdict"] = {
        "Q0": checks["Q0"]["pass"], "Q1": q1_all,
        "Q2": all(v["pass"] for d in checks["Q2"].values() for v in d.values()),
        "Q3": all(v["pass"] for v in checks["Q3"].values()),
        "Q4": all(v["pass"] for v in checks["Q4"].values()),
    }
    checks["verdict"]["all_pass"] = all(checks["verdict"][k] for k in ("Q0", "Q1", "Q2", "Q3", "Q4"))
    out["checks"] = checks
    print("VERDICT", json.dumps(checks["verdict"], ensure_ascii=False), flush=True)

    with open("results/l2real_gate_sat.json", "w", encoding="utf-8") as fh:
        json.dump(out, fh, indent=1)
    print("wrote results/l2real_gate_sat.json")


if __name__ == "__main__":
    main()
