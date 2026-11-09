"""docs/534 (v3): per-fold paired comparison - OLS vs the hand-written value.

v1 scored the hand-written baseline on the pooled test set, so the comparison had no paired
structure. This re-collects the same design and, for each held-out block, fits BOTH models on
the training blocks (the hand-written value gets one rescaling coefficient, exactly one degree
of freedom) and scores both on the test block. The output carries the per-fold difference, its
mean/range and a t-based interval over the five folds.

output: results/feature_signal_v3_20261115.json  (refuses to overwrite)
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
FEATS = ["cells", "inv_steps", "rho", "known", "med_rem", "e_frac"]
T_CRIT_4 = 2.776          # t(4), 95% two-sided, five folds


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
        cand.append((v * agent.meal - steps * agent.step_cost, new_cells, steps,
                     agent.rho_hat(), len(rems),
                     rems[len(rems) // 2] if rems else 0.0, energy / cfg.max_energy))
        return v

    agent = CuriosityAgent(cfg, theta=dict(THETA), sense_prior=4.0, mark_mode="lo",
                           plan=True, plan_min_lo=True, plan_full_lo=True,
                           frontier_value_hook=hook)
    agent.reset()
    env = ViabilityEnv(cfg)
    obs = env.reset()
    steps, prev_front, events = 0, 0, []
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
    out = []
    for e in events:
        if e["best"] is None:
            continue
        val, cells, st, rho, known, med, efrac = e["best"]
        out.append({"block": blk, "value": val, "real": e["real"],
                    "x": [cells, 1.0 / max(1, st), rho, known, med, efrac]})
    return out


def r2(y, p):
    ss = float(((y - p) ** 2).sum())
    st = float(((y - y.mean()) ** 2).sum())
    return 1.0 - ss / st if st > 0 else float("nan")


def main() -> int:
    out_path = os.path.join(ROOT, "results", "feature_signal_v3_20261115.json")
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
    out = {"registry": "docs/534", "events": len(rows), "folds": BLOCKS,
           "seconds": round(time.time() - t0, 1), "families": {}}
    for fam, base in FAMILIES.items():
        sub = [r for r in rows if r["block"] >= base and r["block"] < base + 100 * BLOCKS]
        blocks = sorted({r["block"] for r in sub})
        per = []
        for blk in blocks:
            tr = [r for r in sub if r["block"] != blk]
            te = [r for r in sub if r["block"] == blk]
            if not tr or not te:
                continue
            X = np.array([r["x"] + [1.0] for r in tr])
            y = np.array([r["real"] for r in tr])
            beta, *_ = np.linalg.lstsq(X, y, rcond=None)
            Xe = np.array([r["x"] + [1.0] for r in te])
            ye = np.array([r["real"] for r in te])
            v_tr = np.array([r["value"] for r in tr])
            v_te = np.array([r["value"] for r in te])
            a_hat = float(np.dot(v_tr, y) / max(1e-9, np.dot(v_tr, v_tr)))
            per.append({"block": blk, "n": len(te),
                        "r2_ols": round(r2(ye, Xe @ beta), 4),
                        "r2_value": round(r2(ye, a_hat * v_te), 4)})
        if not per:
            continue
        d = [p["r2_ols"] - p["r2_value"] for p in per]
        n = len(d)
        mean = sum(d) / n
        sd = math.sqrt(sum((x - mean) ** 2 for x in d) / (n - 1)) if n > 1 else 0.0
        se = sd / math.sqrt(n) if n else 0.0
        out["families"][fam] = {
            "events": len(sub), "folds": n,
            "r2_ols_mean": round(sum(p["r2_ols"] for p in per) / n, 4),
            "r2_value_mean": round(sum(p["r2_value"] for p in per) / n, 4),
            "diff_mean": round(mean, 4), "diff_min": round(min(d), 4),
            "diff_max": round(max(d), 4),
            "diff_ci": [round(mean - T_CRIT_4 * se, 4), round(mean + T_CRIT_4 * se, 4)]
            if n > 1 else None,
            "folds_positive": sum(1 for x in d if x > 0),
            "per_fold": per}
    json.dump(out, open(out_path, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print("events %d seconds %.1f" % (len(rows), out["seconds"]))
    for fam, v in out["families"].items():
        print("%-14s OLS %.3f vs value %.3f | diff %+.3f [%.3f,%.3f] | %d/%d folds>0"
              % (fam, v["r2_ols_mean"], v["r2_value_mean"], v["diff_mean"],
                 v["diff_ci"][0] if v["diff_ci"] else 0,
                 v["diff_ci"][1] if v["diff_ci"] else 0,
                 v["folds_positive"], v["folds"]))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
