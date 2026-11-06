"""docs/159 pre-registered test: k_sparse=2.0 candidates at HORIZON 300 and 450 on a new pair."""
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
FAMILIES = ["sparse_short6", "sparse_mid6", "sense_long", "sparse_short"]
BANDS = {"A": 914_100, "B": 914_600}
HORIZONS = [300, 450]
N = 400
NMIN = 50
CANDIDATES = {"c_kd1.00": (1.00, 2.0), "c_kd1.25": (1.25, 2.0)}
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
    kd, ks = CANDIDATES[arm]
    return CuriosityAgent(cfg, plan=True, theta=dict(THETA), sense_prior=4.0,
                          mark_mode="lo", plan_min_lo=True,
                          mark_density_gate=4.0, mark_gate_rho="cells",
                          mark_gate_min_cells=NMIN, mark_ratio_dense=kd,
                          mark_ratio_sparse=ks, mark_ratio_split=0.04,
                          gate_trace=True)


def run_episode(task):
    arm, kind, seed, horizon = task
    cfg = transfer_world(kind, seed)
    env = ViabilityEnv(cfg)
    agent = build(cfg, arm)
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
    opens = sum(1 for row in tr if row[4] == 1)
    return {"steps": steps, "n_open": opens,
            "open_frac": (opens / len(tr)) if tr else 0.0}


def main():
    workers = int(os.environ.get("RADIUS_WORKERS", "6"))
    arms = BASELINES + sorted(CANDIDATES)
    out = {"bands": BANDS, "horizons": HORIZONS, "n": N,
           "candidates": sorted(CANDIDATES), "families": {}}
    tasks, index = [], []
    for horizon in HORIZONS:
        for band, base in BANDS.items():
            for kind in FAMILIES:
                for arm in arms:
                    start = len(tasks)
                    tasks += [(arm, kind, base + i, horizon) for i in range(N)]
                    index.append((horizon, band, kind, arm, start))
    print("arms", len(arms), "episodes", len(tasks), flush=True)
    with Pool(workers) as pool:
        res = pool.map(run_episode, tasks, chunksize=32)

    for horizon, band, kind, arm, start in index:
        rows = res[start:start + N]
        steps = [r["steps"] for r in rows]
        blk = (out["families"].setdefault(kind, {}).setdefault(str(horizon), {})
               .setdefault(band, {}).setdefault(arm, {}))
        blk.update({
            "alive": float(np.mean([s >= horizon for s in steps])),
            "mean_steps": float(np.mean(steps)),
            "open_worlds_frac": (None if arm == "N0"
                                 else float(np.mean([r["n_open"] > 0 for r in rows]))),
            "open_frac_median": (None if arm == "N0"
                                 else float(st.median([r["open_frac"] for r in rows]))),
            "steps": steps})

    def alive(kind, horizon, band, arm):
        return out["families"][kind][str(horizon)][band][arm]["alive"]

    def evaluate(cand, horizon):
        c1 = []
        detail = {}
        for band in BANDS:
            for kind in ("sparse_short6", "sparse_mid6"):
                best = max(alive(kind, horizon, band, "dflt"), alive(kind, horizon, band, "cap"))
                v = (alive(kind, horizon, band, cand) - best) * 100
                c1.append(v)
                detail[f"{kind}|{band}"] = v
        dense_cap = {b: (alive("sense_long", horizon, b, cand)
                         - alive("sense_long", horizon, b, "cap")) * 100 for b in BANDS}
        dense_dflt = {b: (alive("sense_long", horizon, b, cand)
                          - alive("sense_long", horizon, b, "dflt")) * 100 for b in BANDS}
        c3 = all(all(x == y for x, y in zip(
            out["families"]["sparse_short"][str(horizon)][b][cand]["steps"],
            out["families"]["sparse_short"][str(horizon)][b]["cap"]["steps"])) for b in BANDS)
        ok1 = all(v >= -3.0 for v in c1)
        ok2 = all(dense_cap[b] >= 3.0 and dense_dflt[b] >= 0.0 for b in BANDS)
        return {"C1_cells_pp": detail, "C1_worst_pp": min(c1),
                "dense_cap_pp": dense_cap, "dense_dflt_pp": dense_dflt,
                "C1": bool(ok1), "C2": bool(ok2), "C3": bool(c3),
                "holds": bool(ok1 and ok2 and c3)}

    checks = {}
    for cand in sorted(CANDIDATES):
        checks[cand] = {"H450": evaluate(cand, 450), "H300": evaluate(cand, 300)}

    q1 = all(checks[c]["H450"]["holds"] for c in CANDIDATES)
    q2 = all(checks[c]["H300"]["holds"] for c in CANDIDATES)
    q3 = {}
    for cand in sorted(CANDIDATES):
        row = {}
        for b in BANDS:
            d450 = checks[cand]["H450"]["dense_cap_pp"][b]
            d300 = checks[cand]["H300"]["dense_cap_pp"][b]
            row[b] = {"H450": d450, "H300": d300, "ratio": (d450 / d300) if d300 else None,
                      "pass": bool(d300 is not None and d300 > 0 and d450 >= 1.5 * d300)}
        q3[cand] = row
    checks["Q1"] = bool(q1)
    checks["Q2"] = bool(q2)
    checks["Q3"] = q3
    checks["verdict"] = {"Q1": bool(q1), "Q2": bool(q2),
                         "Q3": all(v["pass"] for row in q3.values() for v in row.values())}
    checks["verdict"]["all_pass"] = all(checks["verdict"].values())
    out["checks"] = checks

    for horizon in HORIZONS:
        print("== H", horizon, flush=True)
        for kind in FAMILIES:
            for band in BANDS:
                b = out["families"][kind][str(horizon)][band]
                print("  %-13s %s dflt %.3f cap %.3f N0 %.3f | %s"
                      % (kind, band, b["dflt"]["alive"], b["cap"]["alive"], b["N0"]["alive"],
                         " ".join("%s %.3f" % (c, b[c]["alive"]) for c in sorted(CANDIDATES))),
                      flush=True)
    for cand in sorted(CANDIDATES):
        for h in ("H450", "H300"):
            v = checks[cand][h]
            print(cand, h, "C1worst %+.2f" % v["C1_worst_pp"],
                  "denseA %+.2f denseB %+.2f" % (v["dense_cap_pp"]["A"], v["dense_cap_pp"]["B"]),
                  "holds", v["holds"], flush=True)
    print("VERDICT", json.dumps(checks["verdict"], ensure_ascii=False), flush=True)

    with open("results/l2real_gate_h2.json", "w", encoding="utf-8") as fh:
        json.dump(out, fh, indent=1)
    print("wrote results/l2real_gate_h2.json")


if __name__ == "__main__":
    main()
