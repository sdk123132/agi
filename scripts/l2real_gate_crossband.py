"""docs/157 pre-registered cross-band replication of the 8 candidates from docs/156."""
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
PAIRS = {"P1": {"A": 911_100, "B": 911_600}, "P2": {"A": 912_100, "B": 912_600}}
N = 400
NMIN = 50
CANDIDATES = {
    "s0.04_kd1.00_ks1.5_n50": (0.04, 1.00, 1.5),
    "s0.04_kd1.00_ks2.0_n50": (0.04, 1.00, 2.0),
    "s0.04_kd1.25_ks1.5_n50": (0.04, 1.25, 1.5),
    "s0.04_kd1.25_ks2.0_n50": (0.04, 1.25, 2.0),
    "s0.05_kd1.00_ks1.5_n50": (0.05, 1.00, 1.5),
    "s0.05_kd1.00_ks2.0_n50": (0.05, 1.00, 2.0),
    "s0.05_kd1.25_ks1.5_n50": (0.05, 1.25, 1.5),
    "s0.05_kd1.25_ks2.0_n50": (0.05, 1.25, 2.0),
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
    bands = {f"{p}{k}": v for p in PAIRS for k, v in PAIRS[p].items()}
    out = {"horizon": HORIZON, "n": N, "pairs": PAIRS, "candidates": sorted(CANDIDATES),
           "families": {}}

    tasks, index = [], []
    for band, base in bands.items():
        for kind in FAMILIES:
            for arm in arms:
                start = len(tasks)
                tasks += [(arm, kind, base + i) for i in range(N)]
                index.append((band, kind, arm, start))
    print("arms", len(arms), "bands", len(bands), "episodes", len(tasks), flush=True)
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
        per_pair = {}
        for pname, pb in PAIRS.items():
            b1, b2 = f"{pname}A", f"{pname}B"
            c1 = []
            for band in (b1, b2):
                for kind in ("sparse_short6", "sparse_mid6"):
                    best = max(alive(kind, band, "dflt"), alive(kind, band, "cap"))
                    c1.append((alive(kind, band, cand) - best) * 100)
            dense_cap = [(alive("sense_long", band, cand) - alive("sense_long", band, "cap")) * 100
                         for band in (b1, b2)]
            dense_dflt = [(alive("sense_long", band, cand) - alive("sense_long", band, "dflt")) * 100
                          for band in (b1, b2)]
            c3 = all(all(x == y for x, y in zip(out["families"]["sparse_short"][band][cand]["steps"],
                                               out["families"]["sparse_short"][band]["cap"]["steps"]))
                     for band in (b1, b2))
            ok1 = all(v >= -3.0 for v in c1)
            ok2 = all(d >= 3.0 for d in dense_cap) and all(d >= 0.0 for d in dense_dflt)
            per_pair[pname] = {"C1_worst_pp": min(c1), "dense_cap_pp": dense_cap,
                               "dense_dflt_pp": dense_dflt, "C1": bool(ok1), "C2": bool(ok2),
                               "C3": bool(c3), "holds": bool(ok1 and ok2 and c3)}
        checks[cand] = {"P1": per_pair["P1"], "P2": per_pair["P2"],
                        "cross_band": bool(per_pair["P1"]["holds"] and per_pair["P2"]["holds"])}

    out["checks"] = checks
    out["summary"] = {
        "n_candidates": len(CANDIDATES),
        "holds_P1": [c for c in checks if checks[c]["P1"]["holds"]],
        "holds_P2": [c for c in checks if checks[c]["P2"]["holds"]],
        "cross_band": [c for c in checks if checks[c]["cross_band"]],
        "dense_spread_P1_pp": (max(v["P1"]["dense_cap_pp"][1] for v in checks.values())
                               - min(v["P1"]["dense_cap_pp"][1] for v in checks.values())),
    }

    print("\n| 候选 | P1 C1worst | P1 密集A | P1 密集B | P1 | P2 C1worst | P2 密集A | P2 密集B | P2 | 跨带 |")
    print("|---|---:|---:|---:|:-:|---:|---:|---:|:-:|:-:|")
    for c in sorted(checks):
        a, b = checks[c]["P1"], checks[c]["P2"]
        print("| %s | %+.2f | %+.2f | %+.2f | %s | %+.2f | %+.2f | %+.2f | %s | %s |"
              % (c, a["C1_worst_pp"], a["dense_cap_pp"][0], a["dense_cap_pp"][1], "Y" if a["holds"] else "n",
                 b["C1_worst_pp"], b["dense_cap_pp"][0], b["dense_cap_pp"][1], "Y" if b["holds"] else "n",
                 "**YES**" if checks[c]["cross_band"] else ""), flush=True)
    print("\nSUMMARY", json.dumps(out["summary"], ensure_ascii=False), flush=True)

    with open("results/l2real_gate_crossband.json", "w", encoding="utf-8") as fh:
        json.dump(out, fh, indent=1)
    print("wrote results/l2real_gate_crossband.json")


if __name__ == "__main__":
    main()
