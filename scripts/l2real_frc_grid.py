"""docs/179 pre-registered field_ratio_cap grid on top of forage_est=1.05."""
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
BANDS = {"P1A": 946_100, "P1B": 946_600, "P2A": 947_100,
         "P2B": 947_600, "P3A": 948_100, "P3B": 948_600}
N = 300
ARMS = {"dflt": (0.6, 5.0), "ref": (1.05, 5.0), "frc3": (1.05, 3.0), "frc8": (1.05, 8.0)}


def build(cfg, arm):
    fe, frc = ARMS[arm]
    theta = dict(BASE)
    theta["forage_est"] = fe
    theta["field_ratio_cap"] = frc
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
        if arm == "ref":
            continue
        vs_ref_dense = min((alive("sense_long", b, arm) - alive("sense_long", b, "ref")) * 100
                           for b in BANDS)
        vs_ref_sparse = min((alive(kind, b, arm) - alive(kind, b, "ref")) * 100
                            for kind in ("sparse_short6", "sparse_mid6") for b in BANDS)
        vs_dflt_dense = min((alive("sense_long", b, arm) - alive("sense_long", b, "dflt")) * 100
                            for b in BANDS)
        rows.append({"arm": arm, "vs_ref_dense_pp": vs_ref_dense,
                     "vs_ref_sparse_pp": vs_ref_sparse,
                     "vs_dflt_dense_pp": vs_dflt_dense,
                     "D": bool(vs_ref_dense >= 3.0), "S": bool(vs_ref_sparse >= -3.0),
                     "absolute_ok": bool(vs_dflt_dense >= 10.0)})

    cand = [r for r in rows if r["arm"].startswith("frc")]
    improving = [r["arm"] for r in cand if r["D"] and r["S"]]
    binds = [r["arm"] for r in cand if abs(r["vs_ref_dense_pp"]) >= 3.0]
    best = max(cand, key=lambda r: r["vs_ref_dense_pp"]) if cand else None
    out["rows"] = rows
    out["verdict"] = {"improving_arms": improving, "arms_that_bind": binds,
                      "best_arm": best["arm"] if best else None,
                      "best_vs_ref_dense": best["vs_ref_dense_pp"] if best else None,
                      "all_absolute_ok": all(r["absolute_ok"] for r in rows if r["arm"] != "dflt")}

    for r in rows:
        print("%-6s vs_ref(dense) %+.2f  vs_ref(sparse) %+.2f  vs_dflt(dense) %+.2f  D=%s S=%s abs=%s"
              % (r["arm"], r["vs_ref_dense_pp"], r["vs_ref_sparse_pp"], r["vs_dflt_dense_pp"],
                 r["D"], r["S"], r["absolute_ok"]), flush=True)
    print("VERDICT", json.dumps(out["verdict"], ensure_ascii=False), flush=True)

    with open("results/l2real_frc_grid.json", "w", encoding="utf-8") as fh:
        json.dump(out, fh, indent=1)
    print("wrote results/l2real_frc_grid.json")


if __name__ == "__main__":
    main()
