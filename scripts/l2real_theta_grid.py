"""docs/169 pre-registered theta grid: forage_est x top_k_frontier (valuation only)."""
from __future__ import annotations

import itertools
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
BASE_THETA = {"sweep_cutoff": 0.95, "top_k_frontier": 12,
              "field_ratio_cap": 5.0, "cal_prior_w": 30.0, "forage_est": 0.6}
FE = [0.4, 0.6, 0.8]
TK = [6, 12, 18]
FAMILIES = ["sparse_short6", "sparse_mid6", "sense_long", "sparse_short"]
BANDS = {"P1A": 927_100, "P1B": 927_600, "P2A": 928_100, "P2B": 928_600}
N = 300


def arm_name(fe, tk):
    return "fe%.1f_tk%d" % (fe, tk)


GRID = {arm_name(*p): p for p in itertools.product(FE, TK)}
ARMS = ["dflt"] + sorted(GRID)


def build(cfg, arm):
    theta = dict(BASE_THETA)
    if arm != "dflt":
        fe, tk = GRID[arm]
        theta["forage_est"] = fe
        theta["top_k_frontier"] = tk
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
    return {"steps": steps}


def main():
    workers = int(os.environ.get("RADIUS_WORKERS", "6"))
    out = {"horizon": HORIZON, "bands": BANDS, "n": N, "base_theta": BASE_THETA,
           "grid": {k: {"forage_est": v[0], "top_k_frontier": v[1]} for k, v in GRID.items()},
           "families": {}}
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
        out["families"].setdefault(kind, {}).setdefault(band, {}).setdefault(arm, {}).update(
            {"alive": float(np.mean([s >= HORIZON for s in steps])),
             "mean_steps": float(np.mean(steps))})

    def alive(kind, band, arm):
        return out["families"][kind][band][arm]["alive"]

    rows = []
    for arm in sorted(GRID):
        c1 = min((alive(kind, b, arm) - alive(kind, b, "dflt")) * 100
                 for kind in ("sparse_short6", "sparse_mid6") for b in BANDS)
        c2 = min((alive("sense_long", b, arm) - alive("sense_long", b, "dflt")) * 100
                 for b in BANDS)
        c3 = min((alive("sparse_short", b, arm) - alive("sparse_short", b, "dflt")) * 100
                 for b in BANDS)
        ok1 = c1 >= -3.0
        ok3 = c3 >= -3.0
        rows.append({"arm": arm, "C1_worst_pp": c1, "C2_worst_band_pp": c2,
                     "C3_pp": c3, "C1": bool(ok1), "C3": bool(ok3),
                     "eligible": bool(ok1 and ok3)})

    elig = sorted([r for r in rows if r["eligible"]], key=lambda r: -r["C2_worst_band_pp"])
    best = elig[0] if elig else None
    out["rows"] = rows
    out["ranking"] = [(r["arm"], round(r["C2_worst_band_pp"], 2)) for r in elig]
    out["verdict"] = {"n_eligible": len(elig),
                      "found_gain": bool(best and best["C2_worst_band_pp"] >= 3.0),
                      "best_arm": best["arm"] if best else None,
                      "best_C1": best["C1_worst_pp"] if best else None,
                      "best_C2": best["C2_worst_band_pp"] if best else None}

    for r in sorted(rows, key=lambda r: -r["C2_worst_band_pp"]):
        print("%-12s C1 %+.2f  C2 %+.2f  C3 %+.2f  %s"
              % (r["arm"], r["C1_worst_pp"], r["C2_worst_band_pp"], r["C3_pp"],
                 "eligible" if r["eligible"] else ""), flush=True)
    print("VERDICT", json.dumps(out["verdict"], ensure_ascii=False), flush=True)

    with open("results/l2real_theta_grid.json", "w", encoding="utf-8") as fh:
        json.dump(out, fh, indent=1)
    print("wrote results/l2real_theta_grid.json")


if __name__ == "__main__":
    main()
