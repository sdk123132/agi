"""docs/160 pre-registered test: time-scheduled gate (open only after f * horizon), two horizons."""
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
BANDS = {"A": 915_100, "B": 915_600}
HORIZONS = [300, 450]
N = 400
FRACS = {"t0.25": 0.25, "t0.50": 0.50, "t0.75": 0.75}
BASELINES = ["dflt", "cap", "N0"]
PRIMARY = "t0.50"


def build(cfg, arm, horizon):
    if arm == "dflt":
        return CuriosityAgent(cfg, plan=True, theta=dict(THETA), sense_prior=4.0)
    if arm == "cap":
        return CuriosityAgent(cfg, plan=True, theta=dict(THETA), sense_prior=4.0,
                              mark_mode="lo", plan_min_lo=True, mark_cap_prior=True)
    if arm == "N0":
        return CuriosityAgent(cfg, plan=True, theta=dict(THETA), sense_prior=4.0,
                              mark_mode="lo", plan_min_lo=True, gate_trace=True)
    if arm in FRACS:
        return CuriosityAgent(cfg, plan=True, theta=dict(THETA), sense_prior=4.0,
                              mark_mode="lo", plan_min_lo=True,
                              mark_density_gate=4.0, mark_gate_rho="cells",
                              gate_after_frac=FRACS[arm], life_horizon=horizon,
                              gate_trace=True)
    raise ValueError(arm)


def run_episode(task):
    arm, kind, seed, horizon = task
    cfg = transfer_world(kind, seed)
    env = ViabilityEnv(cfg)
    agent = build(cfg, arm, horizon)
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
    arms = BASELINES + sorted(FRACS)
    out = {"bands": BANDS, "horizons": HORIZONS, "n": N, "fracs": FRACS,
           "primary_arm": PRIMARY, "families": {}}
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

    def evaluate(arm, horizon):
        c1 = {}
        for band in BANDS:
            for kind in ("sparse_short6", "sparse_mid6"):
                best = max(alive(kind, horizon, band, "dflt"), alive(kind, horizon, band, "cap"))
                c1[f"{kind}|{band}"] = (alive(kind, horizon, band, arm) - best) * 100
        dense_cap = {b: (alive("sense_long", horizon, b, arm)
                         - alive("sense_long", horizon, b, "cap")) * 100 for b in BANDS}
        dense_dflt = {b: (alive("sense_long", horizon, b, arm)
                          - alive("sense_long", horizon, b, "dflt")) * 100 for b in BANDS}
        c3 = all(all(x == y for x, y in zip(
            out["families"]["sparse_short"][str(horizon)][b][arm]["steps"],
            out["families"]["sparse_short"][str(horizon)][b]["cap"]["steps"])) for b in BANDS)
        ok1 = all(v >= -3.0 for v in c1.values())
        ok2 = all(dense_cap[b] >= 3.0 and dense_dflt[b] >= 0.0 for b in BANDS)
        return {"C1_cells_pp": c1, "C1_worst_pp": min(c1.values()),
                "dense_cap_pp": dense_cap, "dense_dflt_pp": dense_dflt,
                "C1": bool(ok1), "C2": bool(ok2), "C3": bool(c3),
                "holds": bool(ok1 and ok2 and c3)}

    checks = {}
    for arm in sorted(FRACS):
        checks[arm] = {"H300": evaluate(arm, 300), "H450": evaluate(arm, 450),
                       "cross": bool(evaluate(arm, 300)["holds"]
                                     and evaluate(arm, 450)["holds"])}
    checks["verdict"] = {
        "primary_cross": checks[PRIMARY]["cross"],
        "cross_arms": [a for a in sorted(FRACS) if checks[a]["cross"]],
    }
    checks["verdict"]["all_pass"] = bool(checks[PRIMARY]["cross"])
    out["checks"] = checks

    for horizon in HORIZONS:
        print("== H", horizon, flush=True)
        for kind in FAMILIES:
            for band in BANDS:
                b = out["families"][kind][str(horizon)][band]
                print("  %-13s %s dflt %.3f cap %.3f N0 %.3f | %s"
                      % (kind, band, b["dflt"]["alive"], b["cap"]["alive"], b["N0"]["alive"],
                         " ".join("%s %.3f(open %.2f)" % (a, b[a]["alive"], b[a]["open_frac_median"])
                                  for a in sorted(FRACS))), flush=True)
    for a in sorted(FRACS):
        for h in ("H300", "H450"):
            v = checks[a][h]
            print("%s %s C1worst %+.2f denseA %+.2f denseB %+.2f holds %s"
                  % (a, h, v["C1_worst_pp"], v["dense_cap_pp"]["A"],
                     v["dense_cap_pp"]["B"], v["holds"]), flush=True)
    print("VERDICT", json.dumps(checks["verdict"], ensure_ascii=False), flush=True)

    with open("results/l2real_gate_time.json", "w", encoding="utf-8") as fh:
        json.dump(out, fh, indent=1)
    print("wrote results/l2real_gate_time.json")


if __name__ == "__main__":
    main()
