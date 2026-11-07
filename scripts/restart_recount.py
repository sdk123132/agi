"""docs/288: recount restarts with agent.n_restarts (the field that exists).

Five families (alternating period 20/80/160, plus up-first and down-first at period
40), two bands, 16 seeds, selector vs rls_nocap.

output: results/restart_recount_20261108.json
"""
from __future__ import annotations

import json
import math
import sys
from dataclasses import replace
from multiprocessing import Pool
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
for p in ("", "src", "scripts"):
    sys.path.insert(0, str(ROOT / p) if p else str(ROOT))

FAMS = {"M1_p20": (20, 1.0), "M1_p80": (80, 1.0), "M1_p160": (160, 1.0),
        "U_first": (40, 1.0), "D_first": (40, 1.6)}
BANDS = (973_680, 973_760)
N = 16
OTHER = {1.0: 1.6, 1.6: 1.0}


def traj_for(period, start, horizon=300):
    traj, changes, level = [], {}, start
    while len(traj) < horizon:
        traj.extend([level] * period)
        changes[f"t{len(changes) + 1}"] = len(traj) - 1
        level = OTHER[level]
    return traj[:horizon], changes


def run(task):
    fam, band, seed, arm = task
    from viability_agi.al48sel import al50_agent as P
    from viability_agi.al48sel import harness_al32 as H
    from viability_agi.al48sel.al42_agent import make_agent42
    from viability_agi.environment import ViabilityEnv
    from viability_agi.perturbations import transfer_world

    period, start = FAMS[fam]
    traj, chg = traj_for(period, start)
    cfg = transfer_world("same_density", int(seed))
    env = ViabilityEnv(cfg)
    agent = (make_agent42("selector", cfg, traj) if arm == "selector"
             else H.make_agent(arm, cfg, traj))
    agent.reset()
    obs = env.reset()
    steps = 0
    for t in range(H.HORIZON):
        if not obs.alive:
            break
        env.config = replace(env.config, max_move_distance=float(traj[t]))
        a = agent.act(obs)
        r = env.step(a)
        agent.learn_step(a, r.info, r.observation)
        obs = r.observation
        steps += 1
    plan = list(getattr(agent, "traj_plan", []))
    n = min(len(plan), len(traj))
    t1 = int(chg.get("t1") or period - 1)
    rmse = None
    if n > t1:
        seg = [(float(plan[i]) - float(traj[i])) ** 2 for i in range(t1, n)]
        rmse = math.sqrt(sum(seg) / len(seg))
    return {"fam": fam, "band": band, "seed": seed, "arm": arm, "rmse": rmse,
            "restarts": int(getattr(agent, "n_restarts", -1)),
            "armed_triggers": len(getattr(agent, "armed_triggers", []) or [])}


def main() -> int:
    tasks = [(fam, band, band + i, arm) for fam in FAMS for band in BANDS
             for i in range(N) for arm in ("selector", "rls_nocap")]
    with Pool(6) as pool:
        rows = pool.map(run, tasks, chunksize=4)

    cells = {}
    for fam in FAMS:
        for band in BANDS:
            sel = sorted([r for r in rows if r["fam"] == fam and r["band"] == band
                          and r["arm"] == "selector"], key=lambda x: x["seed"])
            noc = sorted([r for r in rows if r["fam"] == fam and r["band"] == band
                          and r["arm"] == "rls_nocap"], key=lambda x: x["seed"])
            rest = [r["restarts"] for r in sel]
            pairs = [(a, b) for a, b in zip(sel, noc)
                     if a["rmse"] is not None and b["rmse"] is not None]
            d = np.array([b["rmse"] - a["rmse"] for a, b in pairs], float) if pairs else np.array([])
            cell = {"lives": len(sel), "restarts_total": sum(rest),
                    "restarts_mean": (sum(rest) / len(rest)) if rest else None,
                    "lives_with_restart": sum(1 for x in rest if x > 0),
                    "improvement_vs_nocap": (float(d.mean()) if d.size else None)}
            if d.size:
                rng = np.random.RandomState(20261107)
                idx = rng.randint(0, d.size, size=(20000, d.size))
                m = d[idx].mean(axis=1)
                cell["ci"] = [float(np.percentile(m, 2.5)), float(np.percentile(m, 97.5))]
            cells[f"{fam}|{band}"] = cell

    payload = {"registry": "docs/288", "families": FAMS, "bands": list(BANDS),
               "seeds": N, "lives": len(tasks), "cells": cells}
    out = ROOT / "results" / "restart_recount_20261108.json"
    if out.exists():
        print("REFUSING to overwrite", out, file=sys.stderr)
        return 2
    out.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    for k, c in cells.items():
        imp = c["improvement_vs_nocap"]
        print(f"{k:18s} restarts={c['restarts_total']:3d} mean={c['restarts_mean']:.2f} "
              f"firing={c['lives_with_restart']}/{c['lives']} imp={imp if imp is None else round(imp,4)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
