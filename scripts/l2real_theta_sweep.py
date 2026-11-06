"""docs/171 pre-registered forage_est sweep (1.0-2.0) with a behavioural diagnostic."""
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
BASE = {"sweep_cutoff": 0.95, "top_k_frontier": 12,
        "field_ratio_cap": 5.0, "cal_prior_w": 30.0, "forage_est": 0.6}
FAMILIES = ["sparse_short6", "sparse_mid6", "sense_long", "sparse_short"]
BANDS = {"P1A": 931_100, "P1B": 931_600, "P2A": 932_100, "P2B": 932_600}
N = 400
ARMS = {"dflt": 0.6, "fe1.0": 1.0, "fe1.25": 1.25, "fe1.5": 1.5, "fe2.0": 2.0}


def build(cfg, arm):
    theta = dict(BASE)
    theta["forage_est"] = ARMS[arm]
    return CuriosityAgent(cfg, plan=True, theta=theta, sense_prior=4.0,
                          mark_mode="lo", plan_min_lo=True)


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
    return {"steps": steps, "discovered": int(agent.discovered),
            "cells": int(len(agent.obs_cells))}


def main():
    workers = int(os.environ.get("RADIUS_WORKERS", "6"))
    out = {"horizon": HORIZON, "bands": BANDS, "n": N, "arms": ARMS, "families": {}}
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
        blk.update({"alive": float(np.mean([s >= HORIZON for s in steps])),
                    "mean_steps": float(np.mean(steps)),
                    "mean_discovered": float(np.mean([r["discovered"] for r in rows])),
                    "mean_cells": float(np.mean([r["cells"] for r in rows])),
                    "discovered_per_step": float(np.sum([r["discovered"] for r in rows])
                                                 / max(1.0, np.sum(steps))),
                    "cells_per_step": float(np.sum([r["cells"] for r in rows])
                                            / max(1.0, np.sum(steps)))})

    def alive(kind, band, arm):
        return out["families"][kind][band][arm]["alive"]

    rows = []
    for arm in ARMS:
        if arm == "dflt":
            continue
        c1 = min((alive(kind, b, arm) - alive(kind, b, "dflt")) * 100
                 for kind in ("sparse_short6", "sparse_mid6") for b in BANDS)
        c2 = min((alive("sense_long", b, arm) - alive("sense_long", b, "dflt")) * 100
                 for b in BANDS)
        c3 = min((alive("sparse_short", b, arm) - alive("sparse_short", b, "dflt")) * 100
                 for b in BANDS)
        rows.append({"arm": arm, "forage_est": ARMS[arm],
                     "C1_worst_pp": c1, "C2_worst_band_pp": c2, "C3_pp": c3,
                     "C1": bool(c1 >= -3.0), "C2": bool(c2 >= 3.0), "C3": bool(c3 >= -3.0),
                     "holds": bool(c1 >= -3.0 and c2 >= 3.0 and c3 >= -3.0)})

    best = max(rows, key=lambda r: r["C2_worst_band_pp"])
    out["rows"] = rows
    out["verdict"] = {"peak_arm": best["arm"], "peak_C2": best["C2_worst_band_pp"],
                      "peak_at_boundary": bool(best["arm"] == "fe2.0"),
                      "n_holds": sum(1 for r in rows if r["holds"])}

    for r in rows:
        print("%-8s fe=%.2f  C1 %+.2f  C2 %+.2f  C3 %+.2f  %s"
              % (r["arm"], r["forage_est"], r["C1_worst_pp"], r["C2_worst_band_pp"],
                 r["C3_pp"], "holds" if r["holds"] else ""), flush=True)
    print("\nDIAG (dense, mean over 4 bands): arm  steps  discovered/step  cells/step")
    for arm in ARMS:
        ms = np.mean([out["families"]["sense_long"][b][arm]["mean_steps"] for b in BANDS])
        dv = np.mean([out["families"]["sense_long"][b][arm]["discovered_per_step"] for b in BANDS])
        cv = np.mean([out["families"]["sense_long"][b][arm]["cells_per_step"] for b in BANDS])
        print("  %-8s %.1f  %.4f  %.3f" % (arm, ms, dv, cv), flush=True)
    print("VERDICT", json.dumps(out["verdict"], ensure_ascii=False), flush=True)

    with open("results/l2real_theta_sweep.json", "w", encoding="utf-8") as fh:
        json.dump(out, fh, indent=1)
    print("wrote results/l2real_theta_sweep.json")


if __name__ == "__main__":
    main()
