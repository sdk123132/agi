"""docs/165 pre-registered re-ranking with dflt as the deployment baseline (fresh bands)."""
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
THETA = {"sweep_cutoff": 0.95, "top_k_frontier": 12,
         "field_ratio_cap": 5.0, "cal_prior_w": 30.0, "forage_est": 0.6}
KS = [2.0, 3.0, 4.0, 6.0, 8.0]
NMINS = [0, 50, 100]
RATIOS = [0.0, 1.25, 1.5]
FAMS = ["sparse_short6", "sparse_mid6", "sense_long"]
BANDS = {"P1A": 923_100, "P1B": 923_600, "P2A": 924_100, "P2B": 924_600}
N = 150
N_LOW = 40


def arm_name(k, nmin, ratio):
    return "K%g_N%d_k%.2f" % (k, nmin, ratio)


GRID = {arm_name(*p): p for p in itertools.product(KS, NMINS, RATIOS)}
ARMS = ["dflt", "cap"] + sorted(GRID)


def build(cfg, arm):
    if arm == "dflt":
        return CuriosityAgent(cfg, plan=True, theta=dict(THETA), sense_prior=4.0)
    if arm == "cap":
        return CuriosityAgent(cfg, plan=True, theta=dict(THETA), sense_prior=4.0,
                              mark_mode="lo", plan_min_lo=True, mark_cap_prior=True)
    k, nmin, ratio = GRID[arm]
    return CuriosityAgent(cfg, plan=True, theta=dict(THETA), sense_prior=4.0,
                          mark_mode="lo", plan_min_lo=True,
                          mark_density_gate=k, mark_gate_rho="cells",
                          mark_gate_min_cells=nmin, mark_ratio=ratio)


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
    out = {"horizon": HORIZON, "bands": BANDS, "n": N, "n_low": N_LOW,
           "grid": {k: {"K": v[0], "n_min": v[1], "k_ratio": v[2]} for k, v in GRID.items()},
           "alive": {}}
    tasks, index = [], []
    for band, base in BANDS.items():
        for kind in FAMS:
            for arm in ARMS:
                start = len(tasks)
                tasks += [(arm, kind, base + i) for i in range(N)]
                index.append((band, kind, arm, start, N))
        for arm in ARMS:
            start = len(tasks)
            tasks += [(arm, "sparse_short", base + i) for i in range(N_LOW)]
            index.append((band, "sparse_short", arm, start, N_LOW))
    print("arms", len(ARMS), "episodes", len(tasks), flush=True)
    with Pool(workers) as pool:
        res = pool.map(run_episode, tasks, chunksize=32)

    steps_by = {}
    for band, kind, arm, start, n in index:
        rows = res[start:start + n]
        steps = [r["steps"] for r in rows]
        steps_by[(band, kind, arm)] = steps
        out["alive"].setdefault(arm, {}).setdefault(kind, {}).setdefault(band, {}) \
            .update({"alive": float(np.mean([s >= HORIZON for s in steps]))})

    def alive(arm, kind, band):
        return out["alive"][arm][kind][band]["alive"]

    rows = []
    for arm in ARMS:
        c1 = min((alive(arm, kind, b) - alive("dflt", kind, b)) * 100
                 for kind in ("sparse_short6", "sparse_mid6") for b in BANDS)
        c2 = min((alive(arm, "sense_long", b) - alive("dflt", "sense_long", b)) * 100
                 for b in BANDS)
        c1c = min((alive(arm, kind, b) - alive("cap", kind, b)) * 100
                  for kind in ("sparse_short6", "sparse_mid6") for b in BANDS)
        c2c = min((alive(arm, "sense_long", b) - alive("cap", "sense_long", b)) * 100
                  for b in BANDS)
        c3 = all(steps_by[(b, "sparse_short", arm)] == steps_by[(b, "sparse_short", "cap")]
                 for b in BANDS)
        rows.append({"arm": arm, "C1p_worst_pp": c1, "C2p_worst_band_pp": c2,
                     "C1c_pp": c1c, "C2c_pp": c2c, "C3": bool(c3),
                     "eligible": bool(c1 >= -3.0 and c3)})

    elig = sorted([r for r in rows if r["eligible"]], key=lambda r: -r["C2p_worst_band_pp"])
    out["rows"] = rows
    out["eligible"] = [r["arm"] for r in elig]
    out["ranking"] = [(r["arm"], round(r["C2p_worst_band_pp"], 2)) for r in elig]
    best = elig[0] if elig else None
    out["best"] = best
    out["verdict"] = {"n_eligible": len(elig),
                      "found_C2p_ge_3": bool(best and best["C2p_worst_band_pp"] >= 3.0),
                      "best_arm": best["arm"] if best else None,
                      "best_C1p": best["C1p_worst_pp"] if best else None,
                      "best_C2p": best["C2p_worst_band_pp"] if best else None,
                      "cap_eligible": next(r["eligible"] for r in rows if r["arm"] == "cap")}

    print("eligible", len(elig), "best", out["verdict"]["best_arm"],
          "C1p", round(out["verdict"]["best_C1p"], 2) if best else None,
          "C2p", round(out["verdict"]["best_C2p"], 2) if best else None, flush=True)
    print("TOP10:")
    for r in elig[:10]:
        print("  %-18s C1p %+.2f  C2p %+.2f  (C1c %+.2f C2c %+.2f)"
              % (r["arm"], r["C1p_worst_pp"], r["C2p_worst_band_pp"], r["C1c_pp"], r["C2c_pp"]),
              flush=True)
    print("VERDICT", json.dumps(out["verdict"], ensure_ascii=False), flush=True)

    with open("results/l2real_gate_rank.json", "w", encoding="utf-8") as fh:
        json.dump(out, fh, indent=1)
    print("wrote results/l2real_gate_rank.json")


if __name__ == "__main__":
    main()
