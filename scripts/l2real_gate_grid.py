"""docs/151 pre-registered test: HORIZON x N_min grid (is the gate ever the source of the gain?)."""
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
FAMILIES = ["sparse_short6", "sparse_mid6", "sense_long"]
BANDS = {"A": 905_100, "B": 905_600}
N = 300
HORIZONS = [300, 450]
ARMS = ["dflt", "cap", "N0", "N50", "N100", "N150", "N200", "N300"]
GATED = ["N50", "N100", "N150", "N200", "N300"]


def build(cfg, arm):
    if arm == "dflt":
        return CuriosityAgent(cfg, plan=True, theta=dict(THETA), sense_prior=4.0)
    if arm == "cap":
        return CuriosityAgent(cfg, plan=True, theta=dict(THETA), sense_prior=4.0,
                              mark_mode="lo", plan_min_lo=True, mark_cap_prior=True)
    if arm == "gate4":
        return CuriosityAgent(cfg, plan=True, theta=dict(THETA), sense_prior=4.0,
                              mark_mode="lo", plan_min_lo=True,
                              mark_density_gate=4.0, mark_gate_rho="cells")
    nm = int(arm[1:])
    return CuriosityAgent(cfg, plan=True, theta=dict(THETA), sense_prior=4.0,
                          mark_mode="lo", plan_min_lo=True,
                          mark_density_gate=4.0, mark_gate_rho="cells",
                          mark_gate_min_cells=nm, gate_trace=True)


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
    opens = [row for row in tr if row[4] == 1]
    return {"steps": steps,
            "n_open": len(opens),
            "open_frac": (len(opens) / len(tr)) if tr else 0.0}


def paired(a, b, horizon):
    d = np.asarray(a, dtype=float) - np.asarray(b, dtype=float)
    rng = np.random.default_rng(20261105)
    idx = rng.integers(0, len(d), size=(20000, len(d)))
    means = d[idx].mean(axis=1)
    return {"delta_alive": float((np.asarray(a) >= horizon).mean()
                                 - (np.asarray(b) >= horizon).mean()),
            "mean": float(d.mean()),
            "ci": [float(np.quantile(means, 0.025)), float(np.quantile(means, 0.975))]}


def structural_check(workers):
    rows = []
    for kind in ("sparse_short6", "sense_long"):
        for i in range(20):
            rows.append(("N0", kind, 899_000 + i, 300))
            rows.append(("gate4", kind, 899_000 + i, 300))
    with Pool(workers) as pool:
        res = pool.map(run_episode, rows)
    diffs = [res[k]["steps"] - res[k + 1]["steps"] for k in range(0, len(rows), 2)]
    return {"worlds": len(diffs), "identical": bool(all(d == 0 for d in diffs)),
            "max_abs_step_diff": int(max(abs(d) for d in diffs))}


def main():
    workers = int(os.environ.get("RADIUS_WORKERS", "6"))
    out = {"bands": BANDS, "n": N, "horizons": HORIZONS, "arms": ARMS,
           "families": {}, "structural_check": structural_check(workers)}

    tasks, index = [], []
    for horizon in HORIZONS:
        for band, base in BANDS.items():
            for kind in FAMILIES:
                for arm in ARMS:
                    start = len(tasks)
                    tasks += [(arm, kind, base + i, horizon) for i in range(N)]
                    index.append((horizon, band, kind, arm, start))
    with Pool(workers) as pool:
        res = pool.map(run_episode, tasks, chunksize=16)

    for horizon, band, kind, arm, start in index:
        rows = res[start:start + N]
        steps = [r["steps"] for r in rows]
        blk = (out["families"].setdefault(kind, {})
               .setdefault(str(horizon), {})
               .setdefault(band, {}).setdefault(arm, {}))
        blk.update({
            "alive": float(np.mean([s >= horizon for s in steps])),
            "mean_steps": float(np.mean(steps)),
            "open_worlds_frac": float(np.mean([r["n_open"] > 0 for r in rows])),
            "open_frac_median": float(st.median([r["open_frac"] for r in rows])),
            "steps": steps})

    for horizon in HORIZONS:
        print("== HORIZON", horizon, flush=True)
        for kind in FAMILIES:
            for band in BANDS:
                b = out["families"][kind][str(horizon)][band]
                print("  %-13s %s " % (kind, band) + " ".join(
                    "%s %.3f(%.2f/%.2f)" % (a, b[a]["alive"], b[a]["open_worlds_frac"],
                                            b[a]["open_frac_median"]) for a in ARMS), flush=True)

    checks = {}
    checks["Q0"] = dict(out["structural_check"])
    checks["Q0"]["pass"] = bool(checks["Q0"]["identical"])

    def alive(horizon, kind, band, arm):
        return out["families"][kind][str(horizon)][band][arm]["alive"]

    # Q1: at H=450 dense, every gated arm is at least 3pp below N0
    q1 = {}
    for band in BANDS:
        base = alive(450, "sense_long", band, "N0")
        deltas = {a: (alive(450, "sense_long", band, a) - base) * 100 for a in GATED}
        q1[band] = {"N0": base, "deltas_pp": deltas,
                    "max_delta": max(deltas.values()),
                    "pass": bool(max(deltas.values()) <= -3.0)}
    checks["Q1"] = q1

    # Q2: at H=300 dense, N0 - cap >= +5pp and no gated arm beats N0 by >3pp
    q2 = {}
    for band in BANDS:
        base = alive(300, "sense_long", band, "N0")
        cap = alive(300, "sense_long", band, "cap")
        deltas = {a: (alive(300, "sense_long", band, a) - base) * 100 for a in GATED}
        q2[band] = {"N0": base, "cap": cap, "n0_minus_cap_pp": (base - cap) * 100,
                    "deltas_pp": deltas, "max_delta": max(deltas.values()),
                    "pass": bool((base - cap) * 100 >= 5.0 and max(deltas.values()) <= 3.0)}
    checks["Q2"] = q2

    # Q3: at H=450 short6, gated arms stay within [-3, +inf) vs dflt
    q3 = {}
    for band in BANDS:
        d = alive(450, "sparse_short6", band, "dflt")
        deltas = {a: (alive(450, "sparse_short6", band, a) - d) * 100 for a in GATED}
        q3[band] = {"deltas_pp": deltas, "max": max(deltas.values()), "min": min(deltas.values()),
                    "pass": bool(max(deltas.values()) >= 0.0 and min(deltas.values()) >= -3.0)}
    checks["Q3"] = q3

    # Q4: 149 replication on 905 (H=300, N100)
    q4 = {}
    for band in BANDS:
        cell = {}
        for kind in ("sparse_short6", "sparse_mid6"):
            cell[kind] = {"vs_dflt_pp": (alive(300, kind, band, "N100")
                                         - alive(300, kind, band, "dflt")) * 100}
            cell[kind]["pass"] = bool(cell[kind]["vs_dflt_pp"] >= -3.0)
        cell["sense_long"] = {"vs_cap_pp": (alive(300, "sense_long", band, "N100")
                                            - alive(300, "sense_long", band, "cap")) * 100}
        cell["sense_long"]["pass"] = bool(cell["sense_long"]["vs_cap_pp"] >= 3.0)
        cell["pass"] = all(cell[k]["pass"] for k in ("sparse_short6", "sparse_mid6", "sense_long"))
        q4[band] = cell
    checks["Q4"] = q4

    checks["verdict"] = {
        "Q0": checks["Q0"]["pass"],
        "Q1": all(v["pass"] for v in q1.values()),
        "Q2": all(v["pass"] for v in q2.values()),
        "Q3": all(v["pass"] for v in q3.values()),
        "Q4": all(v["pass"] for v in q4.values()),
    }
    checks["verdict"]["all_pass"] = all(checks["verdict"].values())
    out["checks"] = checks
    print("VERDICT", json.dumps(checks["verdict"], ensure_ascii=False), flush=True)
    for k in ("Q1", "Q2", "Q3", "Q4"):
        print(k, json.dumps(checks[k], ensure_ascii=False)[:700], flush=True)

    with open("results/l2real_gate_grid.json", "w", encoding="utf-8") as fh:
        json.dump(out, fh, indent=1)
    print("wrote results/l2real_gate_grid.json")


if __name__ == "__main__":
    main()
