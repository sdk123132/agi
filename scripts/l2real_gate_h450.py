"""docs/158 pre-registered test: the s=0.04 family at HORIZON=450."""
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

HORIZON = 450
THETA = {"sweep_cutoff": 0.95, "top_k_frontier": 12,
         "field_ratio_cap": 5.0, "cal_prior_w": 30.0, "forage_est": 0.6}
FAMILIES = ["sparse_short6", "sparse_mid6", "sense_long", "sparse_short"]
BANDS = {"A": 913_100, "B": 913_600}
N = 400
NMIN = 50
CANDIDATES = {
    "s0.04_kd1.00_ks1.5_n50": (0.04, 1.00, 1.5),
    "s0.04_kd1.00_ks2.0_n50": (0.04, 1.00, 2.0),
    "s0.04_kd1.25_ks1.5_n50": (0.04, 1.25, 1.5),
    "s0.04_kd1.25_ks2.0_n50": (0.04, 1.25, 2.0),
}
BASELINES = ["dflt", "cap", "N0"]


def build(cfg, arm):
    if arm == "dflt":
        return CuriosityAgent(cfg, plan=True, theta=dict(THETA), sense_prior=4.0)
    if arm == "cap":
        return CuriosityAgent(cfg, plan=True, theta=dict(THETA), sense_prior=4.0,
                              mark_mode="lo", plan_min_lo=True, mark_cap_prior=True)
    if arm == "N0":
        return CuriosityAgent(cfg, plan=True, theta=dict(THETA), sense_prior=4.0,
                              mark_mode="lo", plan_min_lo=True, gate_trace=True)
    s, kd, ks = CANDIDATES[arm]
    return CuriosityAgent(cfg, plan=True, theta=dict(THETA), sense_prior=4.0,
                          mark_mode="lo", plan_min_lo=True,
                          mark_density_gate=4.0, mark_gate_rho="cells",
                          mark_gate_min_cells=NMIN, mark_ratio_dense=kd,
                          mark_ratio_sparse=ks, mark_ratio_split=s,
                          gate_trace=True)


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
    arms = BASELINES + sorted(CANDIDATES)
    out = {"horizon": HORIZON, "bands": BANDS, "n": N, "candidates": sorted(CANDIDATES),
           "families": {}}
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

    checks = {}
    for cand in sorted(CANDIDATES):
        c1 = []
        for band in BANDS:
            for kind in ("sparse_short6", "sparse_mid6"):
                best = max(alive(kind, band, "dflt"), alive(kind, band, "cap"))
                c1.append((alive(kind, band, cand) - best) * 100)
        dense_cap = [(alive("sense_long", b, cand) - alive("sense_long", b, "cap")) * 100
                     for b in BANDS]
        dense_dflt = [(alive("sense_long", b, cand) - alive("sense_long", b, "dflt")) * 100
                      for b in BANDS]
        c3 = all(all(x == y for x, y in zip(out["families"]["sparse_short"][b][cand]["steps"],
                                           out["families"]["sparse_short"][b]["cap"]["steps"]))
                 for b in BANDS)
        ok1 = all(v >= -3.0 for v in c1)
        ok2 = all(d >= 3.0 for d in dense_cap) and all(d >= 0.0 for d in dense_dflt)
        checks[cand] = {"C1_worst_pp": min(c1), "C1_cells_pp": c1,
                        "dense_cap_pp": dense_cap, "dense_dflt_pp": dense_dflt,
                        "C1": bool(ok1), "C2": bool(ok2), "C3": bool(c3),
                        "holds": bool(ok1 and ok2 and c3)}
    out["checks"] = checks
    out["summary"] = {"n_candidates": len(CANDIDATES),
                      "holds": [c for c in checks if checks[c]["holds"]],
                      "n_holds": sum(1 for c in checks if checks[c]["holds"])}

    print("\n| 候选 | C1 worst | 密集A vs cap | 密集B vs cap | C1 | C2 | C3 | 成立 |")
    print("|---|---:|---:|---:|:-:|:-:|:-:|:-:|")
    for c in sorted(checks):
        v = checks[c]
        print("| %s | %+.2f | %+.2f | %+.2f | %s | %s | %s | %s |"
              % (c, v["C1_worst_pp"], v["dense_cap_pp"][0], v["dense_cap_pp"][1],
                 "Y" if v["C1"] else "n", "Y" if v["C2"] else "n",
                 "Y" if v["C3"] else "n", "**成立**" if v["holds"] else ""), flush=True)
    for kind in FAMILIES:
        for band in BANDS:
            b = out["families"][kind][band]
            print("BASE %-13s %s dflt %.3f cap %.3f N0 %.3f"
                  % (kind, band, b["dflt"]["alive"], b["cap"]["alive"], b["N0"]["alive"]),
                  flush=True)
    print("\nSUMMARY", json.dumps(out["summary"], ensure_ascii=False), flush=True)

    with open("results/l2real_gate_h450.json", "w", encoding="utf-8") as fh:
        json.dump(out, fh, indent=1)
    print("wrote results/l2real_gate_h450.json")


if __name__ == "__main__":
    main()
