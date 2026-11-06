"""docs/166 pre-registered replication of docs/165's top-3 at n=400 on two fresh pairs."""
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
FAMILIES = ["sparse_short6", "sparse_mid6", "sense_long", "sparse_short"]
BANDS = {"P1A": 925_100, "P1B": 925_600, "P2A": 926_100, "P2B": 926_600}
N = 400
CANDIDATES = {"K6_N0_k1.25": (6.0, 0, 1.25),
              "K6_N0_k0.00": (6.0, 0, 0.0),
              "K4_N0_k0.00": (4.0, 0, 0.0)}
ARMS = ["dflt", "cap"] + sorted(CANDIDATES)


def build(cfg, arm):
    if arm == "dflt":
        return CuriosityAgent(cfg, plan=True, theta=dict(THETA), sense_prior=4.0)
    if arm == "cap":
        return CuriosityAgent(cfg, plan=True, theta=dict(THETA), sense_prior=4.0,
                              mark_mode="lo", plan_min_lo=True, mark_cap_prior=True)
    k, nmin, ratio = CANDIDATES[arm]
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
    out = {"horizon": HORIZON, "bands": BANDS, "n": N, "families": {}}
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

    steps_by = {}
    for band, kind, arm, start in index:
        rows = res[start:start + N]
        steps = [r["steps"] for r in rows]
        steps_by[(band, kind, arm)] = steps
        out["families"].setdefault(kind, {}).setdefault(band, {}).setdefault(arm, {}).update(
            {"alive": float(np.mean([s >= HORIZON for s in steps]))})

    def alive(kind, band, arm):
        return out["families"][kind][band][arm]["alive"]

    rows = []
    for cand in sorted(CANDIDATES):
        c1 = {f"{kind}|{b}": (alive(kind, b, cand) - alive(kind, b, "dflt")) * 100
              for kind in ("sparse_short6", "sparse_mid6") for b in BANDS}
        c2 = {b: (alive("sense_long", b, cand) - alive("sense_long", b, "dflt")) * 100
              for b in BANDS}
        c2c = {b: (alive("sense_long", b, cand) - alive("sense_long", b, "cap")) * 100
               for b in BANDS}
        c3 = all(steps_by[(b, "sparse_short", cand)] == steps_by[(b, "sparse_short", "cap")]
                 for b in BANDS)
        ok1 = all(v >= -3.0 for v in c1.values())
        ok2 = all(v >= 3.0 for v in c2.values())
        rows.append({"arm": cand, "C1_cells_pp": c1, "C1_worst_pp": min(c1.values()),
                     "C2_bands_pp": c2, "C2_worst_pp": min(c2.values()),
                     "C2_vs_cap_pp": c2c, "C3": bool(c3),
                     "Q1": bool(ok1), "Q2": bool(ok2), "replicates": bool(ok1 and ok2 and c3)})

    # cap reference numbers (for the record)
    cap_c1 = min((alive(kind, b, "cap") - alive(kind, b, "dflt")) * 100
                 for kind in ("sparse_short6", "sparse_mid6") for b in BANDS)
    cap_c2 = min((alive("sense_long", b, "cap") - alive("sense_long", b, "dflt")) * 100
                 for b in BANDS)
    out["rows"] = rows
    out["cap_ref"] = {"C1_worst_pp": cap_c1, "C2_worst_pp": cap_c2}
    out["verdict"] = {"n_replicate": sum(1 for r in rows if r["replicates"]),
                      "replicated": [r["arm"] for r in rows if r["replicates"]]}

    for r in rows:
        print("%-14s C1 %+.2f  C2 %+.2f  (C2 vs cap %+.2f)  C3 %s  => %s"
              % (r["arm"], r["C1_worst_pp"], r["C2_worst_pp"],
                 min(r["C2_vs_cap_pp"].values()), r["C3"],
                 "REPLICATES" if r["replicates"] else "no"), flush=True)
    print("cap ref C1 %+.2f C2 %+.2f" % (cap_c1, cap_c2), flush=True)
    print("VERDICT", json.dumps(out["verdict"], ensure_ascii=False), flush=True)

    with open("results/l2real_gate_replicate.json", "w", encoding="utf-8") as fh:
        json.dump(out, fh, indent=1)
    print("wrote results/l2real_gate_replicate.json")


if __name__ == "__main__":
    main()
