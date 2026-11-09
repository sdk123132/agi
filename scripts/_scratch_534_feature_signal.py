"""docs/534 probe A: do the agent's own features carry "what is this patch worth"?

The frontier value is hand-written and barely discriminates (docs/491/492: +0.04 within-life).
Before writing a learned replacement, check the cheaper question: with the features the
agent ALREADY has, can a linear model predict the realised 60-step intake better than the
hand-written value does?

Per frontier decision we record the chosen candidate's features and the realised intake over
60 steps, then fit OLS with block-wise cross-validation (5 folds, split by block so a fold
never shares a world).

Features: new_cells, 1/steps, rho_hat, known stocked count, median known rem, energy/max.
Baseline: the hand-written value itself, as a single predictor.

output: results/feature_signal_20261115.json  (refuses to overwrite)
"""
from __future__ import annotations

import dataclasses
import json
import math
import os
import sys
import time
from multiprocessing import Pool

import numpy as np

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, "scripts"))
sys.path.insert(0, os.path.join(ROOT, "src"))

from scripts.curiosity_exploration import CuriosityAgent
from scripts.l2real_neural_transfer import HORIZON, THETA
from viability_agi.environment import ViabilityEnv
from viability_agi.perturbations import transfer_world

FAMILIES = {"sparse_short6": 1078800, "sparse_mid6": 1080000,
            "sense_long": 1081200, "sparse_mid": 1082400}
N, SCALES, BLOCKS, K = 16, [0.6, 0.8, 1.0, 1.2], 12, 60


def life(args):
    family, blk, seed, scale = args
    cfg = transfer_world(family, seed)
    cfg = dataclasses.replace(cfg, initial_energy=cfg.initial_energy * scale)
    passive = cfg.passive_energy_cost
    cand = []

    def hook(new_cells, steps, d, agent, energy):
        v = new_cells * agent.rho_hat()
        rems = sorted(m["rem"] for eid, m in agent.ents.items()
                      if eid not in agent.depleted and m["rem"] > 0)
        known = len(rems)
        med = rems[len(rems) // 2] if rems else 0.0
        val = v * agent.meal - steps * agent.step_cost
        cand.append((val, new_cells, steps, agent.rho_hat(), known, med,
                     energy / cfg.max_energy))
        return v

    agent = CuriosityAgent(cfg, theta=dict(THETA), sense_prior=4.0, mark_mode="lo",
                           plan=True, plan_min_lo=True, plan_full_lo=True,
                           frontier_value_hook=hook)
    agent.reset()
    env = ViabilityEnv(cfg)
    obs = env.reset()
    steps = 0
    prev_front = 0
    events = []
    for _ in range(HORIZON):
        if not obs.alive:
            break
        before_e = obs.energy
        cand.clear()
        a = agent.act(obs)
        kind = a.kind.value
        r = env.step(a)
        agent.learn_step(a, r.info, r.observation)
        gained = max(0.0, r.observation.energy - before_e + (passive if kind == "forage" else 0.0))
        obs = r.observation
        steps += 1
        cur = agent.census.get("plan_frontier", 0)
        if cur > prev_front:
            best = max(cand) if cand else None
            for _ in range(cur - prev_front):
                events.append({"t": steps, "best": best, "real": 0.0})
            prev_front = cur
        if gained > 0:
            for e in events:
                if steps - e["t"] <= K:
                    e["real"] += gained
    rows = []
    for e in events:
        if e["best"] is None:
            continue
        val, cells, st, rho, known, med, efrac = e["best"]
        rows.append({"family": family, "block": blk, "value": val, "cells": cells,
                     "inv_steps": 1.0 / max(1, st), "rho": rho, "known": known,
                     "med_rem": med, "e_frac": efrac, "real": e["real"]})
    return rows


def r2(y_true, y_pred):
    ss_res = float(np.sum((y_true - y_pred) ** 2))
    ss_tot = float(np.sum((y_true - y_true.mean()) ** 2))
    return 1.0 - ss_res / ss_tot if ss_tot > 0 else float("nan")


def main() -> int:
    out_path = os.path.join(ROOT, "results", "feature_signal_20261115.json")
    if os.path.exists(out_path):
        print("REFUSING to overwrite", out_path)
        return 2
    tasks = [(fam, base + 100 * b, base + 100 * b + i, sc)
             for fam, base in FAMILIES.items()
             for b in range(BLOCKS) for i in range(N) for sc in SCALES]
    t0 = time.time()
    with Pool(int(os.environ.get("AXIS_WORKERS", "6"))) as pool:
        chunks = pool.map(life, tasks, chunksize=8)
    rows = [r for c in chunks for r in c]
    out = {"registry": "docs/534", "events": len(rows), "lives": len(tasks),
           "seconds": round(time.time() - t0, 1), "families": {}}
    feats = ["cells", "inv_steps", "rho", "known", "med_rem", "e_frac"]

    for fam in FAMILIES:
        sub = [r for r in rows if r["family"] == fam]
        blocks = sorted({r["block"] for r in sub})
        y_all, p_ols, p_val = [], [], []
        per_fold = []
        for blk in blocks:
            tr = [r for r in sub if r["block"] != blk]
            te = [r for r in sub if r["block"] == blk]
            if not tr or not te:
                continue
            X = np.array([[r[f] for f in feats] + [1.0] for r in tr])
            y = np.array([r["real"] for r in tr])
            beta, *_ = np.linalg.lstsq(X, y, rcond=None)
            Xe = np.array([[r[f] for f in feats] + [1.0] for r in te])
            ye = np.array([r["real"] for r in te])
            pe = Xe @ beta
            per_fold.append({"block": blk, "n": len(te), "r2": round(r2(ye, pe), 4)})
            y_all.append(ye)
            p_ols.append(pe)
            p_val.append(np.array([r["value"] for r in te]))
        if not y_all:
            continue
        Y = np.concatenate(y_all)
        P = np.concatenate(p_ols)
        V = np.concatenate(p_val)
        # single-predictor baselines (rescaled by least squares on the same test points)
        def single(x):
            a = float(np.dot(x, Y) / max(1e-9, np.dot(x, x)))
            return r2(Y, a * x)
        out["families"][fam] = {
            "events": len(sub), "blocks": len(blocks),
            "r2_ols_cv": round(r2(Y, P), 4),
            "r2_handwritten_value": round(single(V), 4),
            "r2_cells_only": round(single(np.array([r["cells"] for r in sub], dtype=float)), 4),
            "corr_ols": round(float(np.corrcoef(Y, P)[0, 1]), 4) if len(Y) > 2 else None,
            "per_fold": per_fold}
    json.dump(out, open(out_path, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print("lives %d events %d seconds %.1f" % (len(tasks), len(rows), out["seconds"]))
    for fam, v in out["families"].items():
        print("%-14s n=%6d | R2 CV %.3f | handwritten %.3f | cells-only %.3f"
              % (fam, v["events"], v["r2_ols_cv"], v["r2_handwritten_value"], v["r2_cells_only"]))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
