"""docs/172 pre-registered fine grid around forage_est=1.0 (spike vs narrow plateau)."""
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
BANDS = {"P1A": 933_100, "P1B": 933_600, "P2A": 934_100, "P2B": 934_600}
N = 400
ARMS = {"dflt": 0.6, "fe0.90": 0.90, "fe0.95": 0.95, "fe1.00": 1.00,
        "fe1.05": 1.05, "fe1.10": 1.10}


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
    return {"steps": steps}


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
        out["families"].setdefault(kind, {}).setdefault(band, {}).setdefault(arm, {}).update(
            {"alive": float(np.mean([s >= HORIZON for s in steps])),
             "mean_steps": float(np.mean(steps))})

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
        rows.append({"arm": arm, "fe": ARMS[arm], "C1_worst_pp": c1,
                     "C2_worst_band_pp": c2, "C3_pp": c3,
                     "C1": bool(c1 >= -3.0), "C2": bool(c2 >= 3.0), "C3": bool(c3 >= -3.0),
                     "holds": bool(c1 >= -3.0 and c2 >= 3.0 and c3 >= -3.0)})

    by = {r["arm"]: r for r in rows}
    plateau = all(by[a]["holds"] and by[a]["C2_worst_band_pp"] >= 10.0
                  for a in ("fe0.95", "fe1.00", "fe1.05"))
    only_core = by["fe1.00"]["holds"] and sum(
        1 for a in ("fe0.90", "fe0.95", "fe1.05", "fe1.10") if by[a]["holds"]) <= 2
    if plateau:
        shape = "narrow_plateau"
    elif by["fe1.00"]["holds"] and only_core:
        shape = "spike"
    elif not by["fe1.00"]["holds"]:
        shape = "unusable"
    else:
        shape = "other"
    out["rows"] = rows
    out["verdict"] = {"shape": shape,
                      "plateau_0.95_1.00_1.05": bool(plateau),
                      "core_holds": by["fe1.00"]["holds"],
                      "n_holds": sum(1 for r in rows if r["holds"])}

    for r in rows:
        print("%-8s fe=%.2f  C1 %+.2f  C2 %+.2f  C3 %+.2f  %s"
              % (r["arm"], r["fe"], r["C1_worst_pp"], r["C2_worst_band_pp"], r["C3_pp"],
                 "holds" if r["holds"] else ""), flush=True)
    print("VERDICT", json.dumps(out["verdict"], ensure_ascii=False), flush=True)

    with open("results/l2real_theta_fine.json", "w", encoding="utf-8") as fh:
        json.dump(out, fh, indent=1)
    print("wrote results/l2real_theta_fine.json")


if __name__ == "__main__":
    main()
