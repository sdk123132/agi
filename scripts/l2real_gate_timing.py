"""docs/148 pre-registered measurement: WHEN does the density gate open?

Records every gate decision (t, r_lo, rho_gate, expect, open) per world and
aggregates to per-world scalars so the JSON stays small.
"""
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
BANDS = {"A": 902_100, "B": 902_600}
N = 400
ARMS = {"gate4": (4.0, "cells"), "gate4f": (4.0, "free"),
        "gate8": (8.0, "cells"), "gate8f": (8.0, "free")}


def build(cfg, arm):
    k, rho = ARMS[arm]
    return CuriosityAgent(cfg, plan=True, theta=dict(THETA), sense_prior=4.0,
                          mark_mode="lo", plan_min_lo=True,
                          mark_density_gate=k, mark_gate_rho=rho,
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
    opens = [row for row in tr if row[4] == 1]
    return {
        "steps": steps,
        "n_log": len(tr),
        "n_open": len(opens),
        "first_open": opens[0][0] if opens else None,
        "expect_first": opens[0][3] if opens else None,
        "rho_first": opens[0][2] if opens else None,
        "r_lo_first": opens[0][1] if opens else None,
        "open_frac": (len(opens) / len(tr)) if tr else 0.0,
    }


def med(xs):
    return float(st.median(xs)) if xs else None


def main():
    workers = int(os.environ.get("RADIUS_WORKERS", "6"))
    tasks, index = [], []
    for band, base in BANDS.items():
        for kind in FAMILIES:
            for arm in ARMS:
                start = len(tasks)
                tasks += [(arm, kind, base + i) for i in range(N)]
                index.append((band, kind, arm, start))
    with Pool(workers) as pool:
        res = pool.map(run_episode, tasks, chunksize=16)

    out = {"horizon": HORIZON, "bands": BANDS, "n": N, "arms": {k: list(v) for k, v in ARMS.items()},
           "families": {}}
    for band, kind, arm, start in index:
        rows = res[start:start + N]
        openers = [r for r in rows if r["first_open"] is not None]
        blk = out["families"].setdefault(kind, {}).setdefault(band, {}).setdefault(arm, {})
        blk.update({
            "alive": float(np.mean([r["steps"] >= HORIZON for r in rows])),
            "mean_steps": float(np.mean([r["steps"] for r in rows])),
            "log_rows_mean": float(np.mean([r["n_log"] for r in rows])),
            "open_worlds_frac": len(openers) / len(rows),
            "first_open_median": med([r["first_open"] for r in openers]),
            "first_open_q25": float(np.quantile([r["first_open"] for r in openers], 0.25)) if openers else None,
            "first_open_q75": float(np.quantile([r["first_open"] for r in openers], 0.75)) if openers else None,
            "expect_first_mean": float(np.mean([r["expect_first"] for r in openers])) if openers else None,
            "rho_first_mean": float(np.mean([r["rho_first"] for r in openers])) if openers else None,
            "r_lo_first_mean": float(np.mean([r["r_lo_first"] for r in openers])) if openers else None,
            "open_frac_median": med([r["open_frac"] for r in rows]),
            "open_steps_median": med([r["n_open"] for r in rows]),
            "per_world": [{k: r[k] for k in ("steps", "n_open", "first_open", "open_frac")} for r in rows],
        })

    print("== per family/band: open_worlds_frac / median first_open / median open_frac / alive")
    for kind in FAMILIES:
        for band in BANDS:
            b = out["families"][kind][band]
            print(" ", kind, band, " ".join(
                "%s:%.2f/%s/%.2f/%.2f" % (a, b[a]["open_worlds_frac"],
                                          ("%.0f" % b[a]["first_open_median"]) if b[a]["first_open_median"] is not None else "-",
                                          b[a]["open_frac_median"], b[a]["alive"])
                for a in ARMS), flush=True)

    checks = {}
    # Q1: legacy opens later than free, in sparse_short6 / sparse_mid6, both bands
    q1 = {}
    for kind in ("sparse_short6", "sparse_mid6"):
        for band in BANDS:
            b = out["families"][kind][band]
            g8, g8f = b["gate8"], b["gate8f"]
            ok = (g8["first_open_median"] is not None and g8f["first_open_median"] is not None
                  and g8["first_open_median"] > g8f["first_open_median"])
            q1[f"{kind}|{band}"] = {"gate8_median": g8["first_open_median"],
                                    "gate8f_median": g8f["first_open_median"],
                                    "gate8_open_frac_worlds": g8["open_worlds_frac"],
                                    "gate8f_open_frac_worlds": g8f["open_worlds_frac"],
                                    "pass": bool(ok)}
    checks["Q1"] = q1

    # Q2: free's expect at first open is higher than legacy's
    q2 = {}
    for kind in ("sparse_short6", "sparse_mid6"):
        for band in BANDS:
            b = out["families"][kind][band]
            e8, e8f = b["gate8"]["expect_first_mean"], b["gate8f"]["expect_first_mean"]
            q2[f"{kind}|{band}"] = {"gate8": e8, "gate8f": e8f,
                                    "pass": bool(e8 is not None and e8f is not None and e8f > e8)}
    checks["Q2"] = q2

    # Q3: dense family opens early and stays open
    q3 = {}
    for band in BANDS:
        b = out["families"]["sense_long"][band]
        cell = {}
        for arm in ("gate4", "gate4f"):
            m, f = b[arm]["first_open_median"], b[arm]["open_frac_median"]
            cell[arm] = {"first_open_median": m, "open_frac_median": f,
                         "pass": bool(m is not None and m < 100 and f > 0.5)}
        cell["pass"] = all(cell[a]["pass"] for a in ("gate4", "gate4f"))
        q3[band] = cell
    checks["Q3"] = q3

    # Q4: truth-2.5 family must never open
    q4 = {}
    for band in BANDS:
        b = out["families"]["sparse_short"][band]
        q4[band] = {a: {"open_worlds_frac": b[a]["open_worlds_frac"],
                        "n_open_total": int(sum(w["n_open"] for w in b[a]["per_world"]))}
                    for a in ARMS}
        q4[band]["pass"] = all(q4[band][a]["n_open_total"] == 0 for a in ARMS)
    checks["Q4"] = q4

    checks["verdict"] = {
        "Q1": all(v["pass"] for v in q1.values()),
        "Q2": all(v["pass"] for v in q2.values()),
        "Q3": all(v["pass"] for v in q3.values()),
        "Q4": all(v["pass"] for v in q4.values()),
    }
    checks["verdict"]["all_pass"] = all(checks["verdict"][k] for k in ("Q1", "Q2", "Q3", "Q4"))
    out["checks"] = checks
    print("VERDICT", json.dumps(checks["verdict"], ensure_ascii=False), flush=True)
    for k in ("Q1", "Q2", "Q3", "Q4"):
        print(k, json.dumps(checks[k], ensure_ascii=False)[:900], flush=True)

    with open("results/l2real_gate_timing.json", "w", encoding="utf-8") as fh:
        json.dump(out, fh, indent=1)
    print("wrote results/l2real_gate_timing.json")


if __name__ == "__main__":
    main()
