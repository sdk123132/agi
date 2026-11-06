"""docs/150 pre-registered test: is N_min a fraction of HORIZON or an absolute cell count?"""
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

THETA = {"sweep_cutoff": 0.95, "top_k_frontier": 12,
         "field_ratio_cap": 5.0, "cal_prior_w": 30.0, "forage_est": 0.6}
FAMILIES = ["sparse_short6", "sparse_mid6", "sense_long"]
BANDS = {"A": 904_100, "B": 904_600}
N = 300
HORIZONS = [300, 450]
FRACTIONS = {"N0": 0.0, "N1_6": 1.0 / 6, "N1_3": 1.0 / 3, "N2_3": 2.0 / 3}


def min_cells(frac, horizon):
    return int(round(frac * horizon))


def build(cfg, arm, horizon):
    if arm == "dflt":
        return CuriosityAgent(cfg, plan=True, theta=dict(THETA), sense_prior=4.0)
    if arm == "cap":
        return CuriosityAgent(cfg, plan=True, theta=dict(THETA), sense_prior=4.0,
                              mark_mode="lo", plan_min_lo=True, mark_cap_prior=True)
    if arm == "Nabs100":
        nm = 100
    elif arm == "gate4":
        return CuriosityAgent(cfg, plan=True, theta=dict(THETA), sense_prior=4.0,
                              mark_mode="lo", plan_min_lo=True,
                              mark_density_gate=4.0, mark_gate_rho="cells")
    else:
        nm = min_cells(FRACTIONS[arm], horizon)
    return CuriosityAgent(cfg, plan=True, theta=dict(THETA), sense_prior=4.0,
                          mark_mode="lo", plan_min_lo=True,
                          mark_density_gate=4.0, mark_gate_rho="cells",
                          mark_gate_min_cells=nm, gate_trace=True)


def run_episode(task):
    arm, kind, seed, horizon = task
    cfg = transfer_world(kind, seed)
    env = ViabilityEnv(cfg)
    agent = build(cfg, arm, horizon)
    agent.reset()
    obs = env.reset()
    steps = 0
    for _ in range(horizon):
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
            "n_open": len(opens),
            "first_open": opens[0][0] if opens else None,
            "open_frac": (len(opens) / len(tr)) if tr else 0.0,
            "cells_added_open_mean": (float(np.mean([row[5] for row in opens]))
                                      if opens else None)}


def paired(a, b, horizon):
    d = np.asarray(a, dtype=float) - np.asarray(b, dtype=float)
    rng = np.random.default_rng(20261105)
    idx = rng.integers(0, len(d), size=(20000, len(d)))
    means = d[idx].mean(axis=1)
    return {"delta_alive": float((np.asarray(a) >= horizon).mean()
                                 - (np.asarray(b) >= horizon).mean()),
            "mean": float(d.mean()),
            "ci": [float(np.quantile(means, 0.025)), float(np.quantile(means, 0.975))]}


def structural_check(workers):
    rows = []
    for kind in ("sparse_short6", "sense_long"):
        for i in range(20):
            rows.append(("N0", kind, 899_000 + i, 300))
            rows.append(("gate4", kind, 899_000 + i, 300))
    with Pool(workers) as pool:
        res = pool.map(run_episode, rows)
    diffs = [res[k]["steps"] - res[k + 1]["steps"] for k in range(0, len(rows), 2)]
    return {"worlds": len(diffs), "identical": bool(all(d == 0 for d in diffs)),
            "max_abs_step_diff": int(max(abs(d) for d in diffs))}


def main():
    workers = int(os.environ.get("RADIUS_WORKERS", "6"))
    arms_by_h = {300: ["dflt", "cap", "N0", "N1_6", "N1_3", "N2_3"],
                 450: ["dflt", "cap", "N0", "N1_6", "N1_3", "N2_3", "Nabs100"]}
    out = {"bands": BANDS, "n": N, "horizons": HORIZONS,
           "fractions": FRACTIONS, "families": {},
           "structural_check": structural_check(workers)}

    tasks, index = [], []
    for horizon in HORIZONS:
        for band, base in BANDS.items():
            for kind in FAMILIES:
                for arm in arms_by_h[horizon]:
                    start = len(tasks)
                    tasks += [(arm, kind, base + i, horizon) for i in range(N)]
                    index.append((horizon, band, kind, arm, start))
    with Pool(workers) as pool:
        res = pool.map(run_episode, tasks, chunksize=16)

    for horizon, band, kind, arm, start in index:
        rows = res[start:start + N]
        steps = [r["steps"] for r in rows]
        openers = [r for r in rows if r["first_open"] is not None]
        blk = (out["families"].setdefault(kind, {})
               .setdefault(str(horizon), {})
               .setdefault(band, {}).setdefault(arm, {}))
        blk.update({
            "min_cells": (100 if arm == "Nabs100" else
                          (None if arm in ("dflt", "cap") else min_cells(FRACTIONS[arm], horizon))),
            "alive": float(np.mean([s >= horizon for s in steps])),
            "mean_steps": float(np.mean(steps)),
            "open_worlds_frac": len(openers) / len(rows),
            "open_frac_median": float(st.median([r["open_frac"] for r in rows])),
            "first_open_median": (float(st.median([r["first_open"] for r in openers]))
                                  if openers else None),
            "cells_added_open_mean": (float(np.mean([r["cells_added_open_mean"] for r in openers]))
                                      if openers else None),
            "steps": steps})

    for horizon in HORIZONS:
        print("== HORIZON", horizon, flush=True)
        for kind in FAMILIES:
            for band in BANDS:
                b = out["families"][kind][str(horizon)][band]
                print("  %-13s %s " % (kind, band) + " ".join(
                    "%s %.3f(%.2f/%.2f)" % (a, b[a]["alive"], b[a]["open_worlds_frac"],
                                            b[a]["open_frac_median"]) for a in arms_by_h[horizon]),
                    flush=True)

    checks = {}
    checks["Q0"] = dict(out["structural_check"])
    checks["Q0"]["pass"] = bool(checks["Q0"]["identical"])

    def delta(horizon, kind, band, a, b):
        hb = out["families"][kind][str(horizon)][band]
        return paired(hb[a]["steps"], hb[b]["steps"], horizon)["delta_alive"]

    q1 = {}
    for band in BANDS:
        cell = {}
        for kind in ("sparse_short6", "sparse_mid6"):
            vd = delta(450, kind, band, "N1_3", "dflt")
            vc = delta(450, kind, band, "N1_3", "cap")
            cell[kind] = {"vs_dflt": vd, "vs_cap": vc,
                          "pass": bool(vd >= -0.03 and abs(vc) <= 0.03)}
        vc = delta(450, "sense_long", band, "N1_3", "cap")
        cell["sense_long"] = {"vs_cap": vc, "pass": bool(vc >= 0.03)}
        cell["pass"] = all(cell[k]["pass"] for k in ("sparse_short6", "sparse_mid6", "sense_long"))
        q1[band] = cell
    checks["Q1"] = q1

    q2 = {}
    for band in BANDS:
        hb = out["families"]["sparse_short6"]["450"][band]
        q2[band] = {"open_frac_Nabs100": hb["Nabs100"]["open_frac_median"],
                    "open_frac_N150": hb["N1_3"]["open_frac_median"],
                    "open_worlds_Nabs100": hb["Nabs100"]["open_worlds_frac"],
                    "open_worlds_N150": hb["N1_3"]["open_worlds_frac"],
                    "pass": bool(hb["Nabs100"]["open_frac_median"]
                                 > hb["N1_3"]["open_frac_median"])}
    checks["Q2"] = q2

    q3 = {}
    for band in BANDS:
        cell = {}
        for kind in ("sparse_short6", "sparse_mid6"):
            vd = delta(300, kind, band, "N1_3", "dflt")
            cell[kind] = {"vs_dflt": vd, "pass": bool(vd >= -0.03)}
        vc = delta(300, "sense_long", band, "N1_3", "cap")
        cell["sense_long"] = {"vs_cap": vc, "pass": bool(vc >= 0.03)}
        cell["pass"] = all(cell[k]["pass"] for k in ("sparse_short6", "sparse_mid6", "sense_long"))
        q3[band] = cell
    checks["Q3"] = q3

    q4 = {}
    for horizon in HORIZONS:
        for kind in FAMILIES:
            for band in BANDS:
                b = out["families"][kind][str(horizon)][band]
                q4[f"{kind}|{band}|H{horizon}"] = {
                    a: {"min_cells": b[a]["min_cells"],
                        "open_worlds_frac": b[a]["open_worlds_frac"],
                        "open_frac_median": b[a]["open_frac_median"],
                        "alive": b[a]["alive"]}
                    for a in ("N0", "N1_6", "N1_3", "N2_3")}
    checks["Q4"] = q4

    checks["verdict"] = {
        "Q0": checks["Q0"]["pass"],
        "Q1": all(v["pass"] for v in q1.values()),
        "Q2": all(v["pass"] for v in q2.values()),
        "Q3": all(v["pass"] for v in q3.values()),
    }
    checks["verdict"]["all_pass"] = all(checks["verdict"].values())
    out["checks"] = checks
    print("VERDICT", json.dumps(checks["verdict"], ensure_ascii=False), flush=True)
    print("Q1", json.dumps(q1, ensure_ascii=False)[:800], flush=True)
    print("Q2", json.dumps(q2, ensure_ascii=False), flush=True)

    with open("results/l2real_gate_horizon.json", "w", encoding="utf-8") as fh:
        json.dump(out, fh, indent=1)
    print("wrote results/l2real_gate_horizon.json")


if __name__ == "__main__":
    main()
