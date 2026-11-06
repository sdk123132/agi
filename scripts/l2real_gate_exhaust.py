"""docs/156 pre-registered exhaustive grid: split x (k_dense, k_sparse) x N_min."""
from __future__ import annotations

import itertools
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
BANDS = {"A": 910_100, "B": 910_600}
N = 300
SPLITS = [0.03, 0.04, 0.05, 0.06]
KD = [1.0, 1.25]
KS = [1.5, 2.0]
NMINS = [50, 100]
BASELINES = ["dflt", "cap", "N0"]


def combo_name(s, kd, ks, nmin):
    return "s%.2f_kd%.2f_ks%.1f_n%d" % (s, kd, ks, nmin)


COMBOS = {(s, kd, ks, nmin): combo_name(s, kd, ks, nmin)
          for s, kd, ks, nmin in itertools.product(SPLITS, KD, KS, NMINS)}


def build(cfg, arm):
    if arm == "dflt":
        return CuriosityAgent(cfg, plan=True, theta=dict(THETA), sense_prior=4.0)
    if arm == "cap":
        return CuriosityAgent(cfg, plan=True, theta=dict(THETA), sense_prior=4.0,
                              mark_mode="lo", plan_min_lo=True, mark_cap_prior=True)
    if arm == "N0":
        return CuriosityAgent(cfg, plan=True, theta=dict(THETA), sense_prior=4.0,
                              mark_mode="lo", plan_min_lo=True, gate_trace=True)
    for (s, kd, ks, nmin), name in COMBOS.items():
        if name == arm:
            return CuriosityAgent(cfg, plan=True, theta=dict(THETA), sense_prior=4.0,
                                  mark_mode="lo", plan_min_lo=True,
                                  mark_density_gate=4.0, mark_gate_rho="cells",
                                  mark_gate_min_cells=nmin,
                                  mark_ratio_dense=kd, mark_ratio_sparse=ks,
                                  mark_ratio_split=s, gate_trace=True)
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
    opens = sum(1 for row in tr if row[4] == 1)
    return {"steps": steps, "n_open": opens,
            "open_frac": (opens / len(tr)) if tr else 0.0}


def main():
    workers = int(os.environ.get("RADIUS_WORKERS", "6"))
    arms = BASELINES + sorted(COMBOS.values())
    out = {"horizon": HORIZON, "bands": BANDS, "n": N, "splits": SPLITS,
           "kd": KD, "ks": KS, "nmins": NMINS, "families": {},
           "grid": {combo_name(*k): {"split": k[0], "k_dense": k[1],
                                     "k_sparse": k[2], "n_min": k[3]}
                    for k in COMBOS}}

    tasks, index = [], []
    for band, base in BANDS.items():
        for kind in FAMILIES:
            for arm in arms:
                start = len(tasks)
                tasks += [(arm, kind, base + i) for i in range(N)]
                index.append((band, kind, arm, start))
    print("arms", len(arms), "episodes", len(tasks), flush=True)
    with Pool(workers) as pool:
        res = pool.map(run_episode, tasks, chunksize=32)

    for band, kind, arm, start in index:
        rows = res[start:start + N]
        steps = [r["steps"] for r in rows]
        blk = out["families"].setdefault(kind, {}).setdefault(band, {}).setdefault(arm, {})
        blk.update({
            "alive": float(np.mean([s >= HORIZON for s in steps])),
            "mean_steps": float(np.mean(steps)),
            "open_worlds_frac": (None if arm == "N0"
                                 else float(np.mean([r["n_open"] > 0 for r in rows]))),
            "open_frac_median": (None if arm == "N0"
                                 else float(st.median([r["open_frac"] for r in rows]))),
            "steps": steps})

    def alive(kind, band, arm):
        return out["families"][kind][band][arm]["alive"]

    rows_out = []
    for name in sorted(COMBOS.values()):
        c1_cells = {}
        for band in BANDS:
            for kind in ("sparse_short6", "sparse_mid6"):
                best = max(alive(kind, band, "dflt"), alive(kind, band, "cap"))
                c1_cells[f"{kind}|{band}"] = (alive(kind, band, name) - best) * 100
        c2 = {band: (alive("sense_long", band, name) - alive("sense_long", band, "cap")) * 100
              for band in BANDS}
        c2d = {band: (alive("sense_long", band, name) - alive("sense_long", band, "dflt")) * 100
               for band in BANDS}
        c3 = {band: all(x == y for x, y in zip(out["families"]["sparse_short"][band][name]["steps"],
                                              out["families"]["sparse_short"][band]["cap"]["steps"]))
              for band in BANDS}
        c1_ok = all(v >= -3.0 for v in c1_cells.values())
        c2_ok = all(c2[b] >= 3.0 and c2d[b] >= 0.0 for b in BANDS)
        c3_ok = all(c3.values())
        rows_out.append({
            "combo": name, "c1_worst_pp": min(c1_cells.values()), "c1_cells": c1_cells,
            "c2_cap_pp": c2, "c2_dflt_pp": c2d, "c3": c3,
            "C1": bool(c1_ok), "C2": bool(c2_ok), "C3": bool(c3_ok),
            "admissible": bool(c1_ok and c2_ok and c3_ok)})

    out["combos"] = rows_out
    adm = [r for r in rows_out if r["admissible"]]
    out["summary"] = {"n_combos": len(rows_out), "n_admissible": len(adm),
                      "admissible": [r["combo"] for r in adm],
                      "best_dense_min_pp": (max(min(r["c2_cap_pp"].values()) for r in rows_out)
                                            if rows_out else None)}
    print("\n| combo | C1 worst | dense A vs cap | dense B vs cap | C1 | C2 | C3 | OK |")
    print("|---|---:|---:|---:|:-:|:-:|:-:|:-:|")
    for r in rows_out:
        print("| %s | %+.2f | %+.2f | %+.2f | %s | %s | %s | %s |"
              % (r["combo"], r["c1_worst_pp"], r["c2_cap_pp"]["A"], r["c2_cap_pp"]["B"],
                 "Y" if r["C1"] else "n", "Y" if r["C2"] else "n",
                 "Y" if r["C3"] else "n", "**YES**" if r["admissible"] else ""), flush=True)
    print("\nADMISSIBLE", json.dumps(out["summary"], ensure_ascii=False), flush=True)

    with open("results/l2real_gate_exhaust.json", "w", encoding="utf-8") as fh:
        json.dump(out, fh, indent=1)
    print("wrote results/l2real_gate_exhaust.json")


if __name__ == "__main__":
    main()
