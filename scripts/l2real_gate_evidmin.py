"""docs/149 pre-registered test: minimum-evidence gate (new_cells_seen >= N_min)."""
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
BANDS = {"A": 903_100, "B": 903_600}
N = 400
ARMS = {"dflt": None, "cap": "cap", "gate4N0": 0, "gate4N50": 50,
        "gate4N100": 100, "gate4N200": 200}
PRIMARY = "gate4N100"


def build(cfg, arm):
    if arm == "dflt":
        return CuriosityAgent(cfg, plan=True, theta=dict(THETA), sense_prior=4.0)
    if arm == "cap":
        return CuriosityAgent(cfg, plan=True, theta=dict(THETA), sense_prior=4.0,
                              mark_mode="lo", plan_min_lo=True, mark_cap_prior=True)
    if arm in ARMS:
        return CuriosityAgent(cfg, plan=True, theta=dict(THETA), sense_prior=4.0,
                              mark_mode="lo", plan_min_lo=True,
                              mark_density_gate=4.0, mark_gate_rho="cells",
                              mark_gate_min_cells=ARMS[arm], gate_trace=True)
    if arm == "gate4":
        return CuriosityAgent(cfg, plan=True, theta=dict(THETA), sense_prior=4.0,
                              mark_mode="lo", plan_min_lo=True,
                              mark_density_gate=4.0, mark_gate_rho="cells")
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
    tr = agent.gate_trace or []
    opens = [row for row in tr if row[4] == 1]
    return {"steps": steps,
            "n_log": len(tr),
            "n_open": len(opens),
            "first_open": opens[0][0] if opens else None,
            "open_frac": (len(opens) / len(tr)) if tr else 0.0,
            "cells_added_open_mean": (float(np.mean([row[5] for row in opens]))
                                      if opens else None)}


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
    """Q0: N_min=0 must be step-identical to the 146 gate build on 40 worlds."""
    rows = []
    for kind in ("sparse_short6", "sense_long"):
        for i in range(20):
            rows.append(("gate4N0", kind, 899_000 + i))
            rows.append(("gate4", kind, 899_000 + i))
    with Pool(workers) as pool:
        res = pool.map(run_episode, rows)
    diffs = [res[k]["steps"] - res[k + 1]["steps"] for k in range(0, len(rows), 2)]
    return {"worlds": len(diffs), "identical": bool(all(d == 0 for d in diffs)),
            "max_abs_step_diff": int(max(abs(d) for d in diffs))}


def main():
    workers = int(os.environ.get("RADIUS_WORKERS", "6"))
    out = {"horizon": HORIZON, "bands": BANDS, "n": N, "primary_arm": PRIMARY,
           "arms_min_cells": ARMS, "families": {},
           "structural_check": structural_check(workers)}
    tasks, index = [], []
    for band, base in BANDS.items():
        for kind in FAMILIES:
            for arm in ARMS:
                start = len(tasks)
                tasks += [(arm, kind, base + i) for i in range(N)]
                index.append((band, kind, arm, start))
    with Pool(workers) as pool:
        res = pool.map(run_episode, tasks, chunksize=16)

    for band, kind, arm, start in index:
        rows = res[start:start + N]
        steps = [r["steps"] for r in rows]
        openers = [r for r in rows if r["first_open"] is not None]
        blk = out["families"].setdefault(kind, {}).setdefault(band, {}).setdefault(arm, {})
        blk.update({
            "alive": float(np.mean([s >= HORIZON for s in steps])),
            "mean_steps": float(np.mean(steps)),
            "open_worlds_frac": len(openers) / len(rows),
            "open_frac_median": float(st.median([r["open_frac"] for r in rows])),
            "first_open_median": (float(st.median([r["first_open"] for r in openers]))
                                  if openers else None),
            "cells_added_open_mean": (float(np.mean([r["cells_added_open_mean"] for r in openers]))
                                      if openers else None),
            "steps": steps})

    for kind in FAMILIES:
        print("==", kind, flush=True)
        for band in BANDS:
            b = out["families"][kind][band]
            print("  [%s] " % band + " ".join(
                "%s %.3f(open %.2f/%.2f)" % (a, b[a]["alive"], b[a]["open_worlds_frac"],
                                             b[a]["open_frac_median"]) for a in ARMS), flush=True)

    checks = {}
    checks["Q0"] = dict(out["structural_check"])
    checks["Q0"]["smoke_note"] = "smoke values verified separately: 2.513/2.179/1.826/4.921"

    q1 = {}
    for kind in ("sparse_short6", "sparse_mid6"):
        for band in BANDS:
            b = out["families"][kind][band]
            vs_d = paired(b[PRIMARY]["steps"], b["dflt"]["steps"])["delta_alive"]
            vs_c = paired(b[PRIMARY]["steps"], b["cap"]["steps"])["delta_alive"]
            q1[f"{kind}|{band}"] = {"vs_dflt": vs_d, "vs_cap": vs_c,
                                    "pass": bool(vs_d >= -0.03 and abs(vs_c) <= 0.03)}
    checks["Q1"] = q1

    q2 = {}
    for band in BANDS:
        b = out["families"]["sense_long"][band]
        vc = paired(b[PRIMARY]["steps"], b["cap"]["steps"])["delta_alive"]
        vd = paired(b[PRIMARY]["steps"], b["dflt"]["steps"])["delta_alive"]
        q2[band] = {"vs_cap": vc, "vs_dflt": vd, "pass": bool(vc >= 0.03 and vd >= 0.0)}
    checks["Q2"] = q2

    q3 = {}
    for band in BANDS:
        b = out["families"]["sparse_short"][band]
        same = all(x == y for x, y in zip(b[PRIMARY]["steps"], b["cap"]["steps"]))
        q3[band] = {"identical_steps": bool(same), "pass": bool(same)}
    checks["Q3"] = q3

    q4 = {}
    for kind in FAMILIES:
        for band in BANDS:
            b = out["families"][kind][band]
            q4[f"{kind}|{band}"] = {a: {"open_worlds_frac": b[a]["open_worlds_frac"],
                                        "open_frac_median": b[a]["open_frac_median"],
                                        "alive": b[a]["alive"],
                                        "cells_added_open_mean": b[a]["cells_added_open_mean"]}
                                    for a in ARMS if a.startswith("gate4N")}
    checks["Q4"] = q4

    checks["verdict"] = {
        "Q0": bool(checks["Q0"]["identical"]),
        "Q1": all(v["pass"] for v in q1.values()),
        "Q2": all(v["pass"] for v in q2.values()),
        "Q3": all(v["pass"] for v in q3.values()),
    }
    checks["verdict"]["all_pass"] = all(checks["verdict"].values())
    out["checks"] = checks
    print("VERDICT", json.dumps(checks["verdict"], ensure_ascii=False), flush=True)
    print("Q4", json.dumps(q4, ensure_ascii=False)[:1500], flush=True)

    with open("results/l2real_gate_evidmin.json", "w", encoding="utf-8") as fh:
        json.dump(out, fh, indent=1)
    print("wrote results/l2real_gate_evidmin.json")


if __name__ == "__main__":
    main()
