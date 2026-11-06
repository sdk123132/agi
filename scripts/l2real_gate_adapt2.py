"""docs/155 pre-registered test: corrected safety window (>= max(dflt, cap) - 3pp), replication on 909 bands."""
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
BANDS = {"A": 909_100, "B": 909_600}
N = 400
ARMS = ["dflt", "cap", "N0", "k1.25_50", "k1.5_50", "adapt"]
PRIMARY = "adapt"
SPLIT = 0.04


def build(cfg, arm):
    if arm == "dflt":
        return CuriosityAgent(cfg, plan=True, theta=dict(THETA), sense_prior=4.0)
    if arm == "cap":
        return CuriosityAgent(cfg, plan=True, theta=dict(THETA), sense_prior=4.0,
                              mark_mode="lo", plan_min_lo=True, mark_cap_prior=True)
    if arm == "N0":
        return CuriosityAgent(cfg, plan=True, theta=dict(THETA), sense_prior=4.0,
                              mark_mode="lo", plan_min_lo=True, gate_trace=True)
    base = dict(plan=True, theta=dict(THETA), sense_prior=4.0,
                mark_mode="lo", plan_min_lo=True, mark_density_gate=4.0,
                mark_gate_rho="cells", mark_gate_min_cells=50, gate_trace=True)
    if arm == "k1.25_50":
        return CuriosityAgent(cfg, mark_ratio=1.25, **base)
    if arm == "k1.5_50":
        return CuriosityAgent(cfg, mark_ratio=1.5, **base)
    if arm == "adapt":
        return CuriosityAgent(cfg, mark_ratio_dense=1.25, mark_ratio_sparse=1.5,
                              mark_ratio_split=SPLIT, **base)
    if arm == "adapt_dense":
        return CuriosityAgent(cfg, mark_ratio_dense=1.25, mark_ratio_sparse=1.5,
                              mark_ratio_split=0.0, **base)
    if arm == "adapt_sparse":
        return CuriosityAgent(cfg, mark_ratio_dense=1.25, mark_ratio_sparse=1.5,
                              mark_ratio_split=1.0, **base)
    if arm == "ref1.25":
        return CuriosityAgent(cfg, mark_ratio=1.25, plan=True, theta=dict(THETA),
                              sense_prior=4.0, mark_mode="lo", plan_min_lo=True,
                              mark_density_gate=4.0, mark_gate_rho="cells",
                              mark_gate_min_cells=50)
    if arm == "ref1.5":
        return CuriosityAgent(cfg, mark_ratio=1.5, plan=True, theta=dict(THETA),
                              sense_prior=4.0, mark_mode="lo", plan_min_lo=True,
                              mark_density_gate=4.0, mark_gate_rho="cells",
                              mark_gate_min_cells=50)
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
    opens = [row for row in tr if row[4] == 1]
    return {"steps": steps, "n_open": len(opens),
            "open_frac": (len(opens) / len(tr)) if tr else 0.0}


def paired(a, b):
    d = np.asarray(a, dtype=float) - np.asarray(b, dtype=float)
    rng = np.random.default_rng(20261105)
    idx = rng.integers(0, len(d), size=(20000, len(d)))
    means = d[idx].mean(axis=1)
    return {"delta_alive": float((np.asarray(a) >= HORIZON).mean()
                                 - (np.asarray(b) >= HORIZON).mean()),
            "mean": float(d.mean()),
            "ci": [float(np.quantile(means, 0.025)), float(np.quantile(means, 0.975))]}


def structural_check(workers):
    rows = []
    for kind in ("sparse_short6", "sense_long"):
        for i in range(20):
            rows.append(("adapt_dense", kind, 899_000 + i))
            rows.append(("ref1.25", kind, 899_000 + i))
            rows.append(("adapt_sparse", kind, 899_000 + i))
            rows.append(("ref1.5", kind, 899_000 + i))
    with Pool(workers) as pool:
        res = pool.map(run_episode, rows)
    d1 = [res[k]["steps"] - res[k + 1]["steps"] for k in range(0, len(rows), 4)]
    d2 = [res[k + 2]["steps"] - res[k + 3]["steps"] for k in range(0, len(rows), 4)]
    return {"split0_vs_k1.25": {"identical": bool(all(d == 0 for d in d1)),
                                "max_abs": int(max(abs(d) for d in d1))},
            "split1_vs_k1.5": {"identical": bool(all(d == 0 for d in d2)),
                               "max_abs": int(max(abs(d) for d in d2))}}


def main():
    workers = int(os.environ.get("RADIUS_WORKERS", "6"))
    out = {"horizon": HORIZON, "bands": BANDS, "n": N, "split": SPLIT,
           "primary_arm": PRIMARY, "families": {},
           "structural_check": structural_check(workers)}
    tasks, index = [], []
    for band, base in BANDS.items():
        for kind in FAMILIES:
            for arm in ARMS:
                start = len(tasks)
                tasks += [(arm, kind, base + i) for i in range(N)]
                index.append((band, kind, arm, start))
    with Pool(workers) as pool:
        res = pool.map(run_episode, tasks, chunksize=16)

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

    for kind in FAMILIES:
        for band in BANDS:
            b = out["families"][kind][band]
            print("  %-13s %s " % (kind, band) + " ".join(
                "%s %.3f" % (a, b[a]["alive"]) for a in ARMS), flush=True)

    checks = {"Q0": dict(out["structural_check"])}
    checks["Q0"]["pass"] = bool(checks["Q0"]["split0_vs_k1.25"]["identical"]
                                and checks["Q0"]["split1_vs_k1.5"]["identical"])

    def alive(kind, band, arm):
        return out["families"][kind][band][arm]["alive"]

    q1, q1o = {}, {}
    for band in BANDS:
        cell, old = {}, {}
        for kind in ("sparse_short6", "sparse_mid6"):
            best = max(alive(kind, band, "dflt"), alive(kind, band, "cap"))
            d_best = (alive(kind, band, PRIMARY) - best) * 100
            d_cap = (alive(kind, band, PRIMARY) - alive(kind, band, "cap")) * 100
            cell[kind] = {"vs_best_baseline_pp": d_best, "pass": bool(d_best >= -3.0)}
            old[kind] = {"vs_cap_pp": d_cap, "pass_old_window": bool(abs(d_cap) <= 3.0)}
        cell["pass"] = all(cell[k]["pass"] for k in ("sparse_short6", "sparse_mid6"))
        q1[band] = cell
        q1o[band] = old
    checks["Q1"] = q1
    checks["Q1_old_window"] = q1o

    q2 = {}
    for band in BANDS:
        vc = (alive("sense_long", band, PRIMARY) - alive("sense_long", band, "cap")) * 100
        vd = (alive("sense_long", band, PRIMARY) - alive("sense_long", band, "dflt")) * 100
        q2[band] = {"vs_cap_pp": vc, "vs_dflt_pp": vd, "pass": bool(vc >= 3.0 and vd >= 0.0)}
    checks["Q2"] = q2

    q3 = {}
    for band in BANDS:
        b = out["families"]["sparse_short"][band]
        same = all(x == y for x, y in zip(b[PRIMARY]["steps"], b["cap"]["steps"]))
        q3[band] = {"identical_steps": bool(same), "pass": bool(same)}
    checks["Q3"] = q3

    q4 = {}
    for kind in FAMILIES:
        for band in BANDS:
            b = out["families"][kind][band]
            q4[f"{kind}|{band}"] = {a: {"alive": b[a]["alive"],
                                        "open_worlds_frac": b[a]["open_worlds_frac"],
                                        "open_frac_median": b[a]["open_frac_median"]}
                                    for a in ARMS}
    checks["Q4"] = q4

    checks["verdict"] = {"Q0": checks["Q0"]["pass"],
                         "Q1": all(v["pass"] for v in q1.values()),
                         "Q2": all(v["pass"] for v in q2.values()),
                         "Q3": all(v["pass"] for v in q3.values())}
    checks["verdict"]["all_pass"] = all(checks["verdict"].values())
    checks["verdict"]["Q1_old_window"] = all(
        v["pass_old_window"] for band in q1o.values() for v in band.values())
    out["checks"] = checks
    print("VERDICT", json.dumps(checks["verdict"], ensure_ascii=False), flush=True)
    for k in ("Q1", "Q1_old_window", "Q2", "Q3"):
        print(k, json.dumps(checks[k], ensure_ascii=False)[:650], flush=True)

    with open("results/l2real_gate_adapt2.json", "w", encoding="utf-8") as fh:
        json.dump(out, fh, indent=1)
    print("wrote results/l2real_gate_adapt2.json")


if __name__ == "__main__":
    main()
