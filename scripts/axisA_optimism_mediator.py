"""docs/658: which path does the optimism bonus travel?

Three biases (0.5, 0.75, 1.0 of the true step cost), three families, one band, and four
recorded quantities per life: survival, meals, distance, observed cells.  Block-level
mediation: regress the per-block survival gap on the per-block gap of each mediator and
read the intercept as the direct effect.

output: results/axisA_optimism_mediator_20261118.json  (refuses to overwrite)
"""
from __future__ import annotations

import dataclasses
import json
import math
import os
import sys
import time
from multiprocessing import Pool

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, "scripts"))
sys.path.insert(0, os.path.join(ROOT, "src"))

from scripts.curiosity_exploration import CuriosityAgent
from scripts.l2real_neural_transfer import HORIZON, THETA
from viability_agi.environment import ViabilityEnv
from viability_agi.perturbations import transfer_world

BAND, BLOCKS, SEEDS = 1503600, 24, 8
FAMILIES = ["sparse_mid6", "sparse_8", "sparse_mid"]
BIASES = [0.5, 0.75, 1.0]
T23 = 2.069


def play(family, seed, bias):
    cfg_true = transfer_world(family, seed)
    cfg_agent = dataclasses.replace(cfg_true,
                                    passive_energy_cost=cfg_true.passive_energy_cost * bias,
                                    move_energy_cost=cfg_true.move_energy_cost * bias)
    agent = CuriosityAgent(cfg_agent, theta=dict(THETA), sense_prior=4.0, mark_mode="lo",
                           plan=True, plan_min_lo=True)
    agent.reset()
    env = ViabilityEnv(cfg_true)
    obs = env.reset()
    pos = obs.position
    steps = meals = 0
    dist = 0.0
    while steps < HORIZON and obs.alive:
        a = agent.act(obs)
        r = env.step(a)
        agent.learn_step(a, r.info, r.observation)
        newpos = r.observation.position
        dist += math.hypot(newpos[0] - pos[0], newpos[1] - pos[1])
        pos = newpos
        obs = r.observation
        steps += 1
        if float(r.info.get("energy_gained", 0.0) or 0.0) > 0:
            meals += 1
    return {"alive": int(steps >= HORIZON), "meals": meals, "dist": round(dist, 2),
            "coverage": len(agent.obs_cells)}


def cell(args):
    fam, b, s = args
    return {"family": fam, "block": b, "seed": s,
            "arms": {("%.2f" % x): play(fam, BAND + 100 * b + s, x) for x in BIASES}}


def stat(d):
    n = len(d)
    m = sum(d) / n
    sd = (sum((x - m) ** 2 for x in d) / (n - 1)) ** 0.5
    se = sd / n ** 0.5
    return {"n": n, "mean": round(m, 4), "sd": round(sd, 4),
            "ci95": [round(m - T23 * se, 4), round(m + T23 * se, 4)],
            "mde": round(T23 * se, 4),
            "positive": sum(1 for x in d if x > 0),
            "negative": sum(1 for x in d if x < 0)}


def ols(xs, ys):
    n = len(xs)
    mx, my = sum(xs) / n, sum(ys) / n
    sxx = sum((x - mx) ** 2 for x in xs)
    if sxx <= 0:
        return my, 0.0
    k = sum((x - mx) * (y - my) for x, y in zip(xs, ys)) / sxx
    return my - k * mx, k


def main() -> int:
    out_path = os.path.join(ROOT, "results", "axisA_optimism_mediator_20261118.json")
    if os.path.exists(out_path):
        print("REFUSING to overwrite", out_path)
        return 2
    t0 = time.time()
    with Pool(int(os.environ.get("AXIS_WORKERS", "6"))) as pool:
        rows = pool.map(cell, [(f, b, s) for f in FAMILIES
                               for b in range(BLOCKS) for s in range(SEEDS)], chunksize=4)
    out = {"registry": "docs/658", "band": BAND, "blocks": BLOCKS, "seeds": SEEDS,
           "biases": BIASES, "families": {}, "lives": len(rows) * len(BIASES), "seconds": None}
    passing = 0
    for fam in FAMILIES:
        frows = [r for r in rows if r["family"] == fam]
        blocks = sorted({r["block"] for r in frows})

        def bm(bias, key):
            per = {}
            for r in frows:
                per.setdefault(r["block"], []).append(float(r["arms"][bias][key]))
            return [sum(per[b]) / len(per[b]) for b in blocks]

        entry = {"means": {}, "deltas": {}, "mediation": {}}
        for key in ("alive", "meals", "dist", "coverage"):
            entry["means"][key] = {("%.2f" % x): round(sum(bm("%.2f" % x, key)) / len(blocks), 2)
                                   for x in BIASES}
        d_surv = [x - y for x, y in zip(bm("0.50", "alive"), bm("1.00", "alive"))]
        T = sum(d_surv) / len(d_surv)
        entry["total_effect"] = round(T, 4)
        for key in ("dist", "coverage", "meals"):
            dm = [x - y for x, y in zip(bm("0.50", key), bm("1.00", key))]
            st = stat(dm)
            entry["deltas"][key] = st
            a, k = ols(dm, d_surv)
            entry["mediation"][key] = {"intercept": round(a, 4), "slope": round(k, 6),
                                       "share": (round(1 - a / T, 3) if abs(T) > 1e-9 else None)}
        best = None
        for key in ("dist", "coverage", "meals"):
            sh = entry["mediation"][key]["share"]
            up = entry["deltas"][key]["ci95"][0] > 0
            if up and sh is not None and sh >= 0.5 and (best is None or sh > best[1]):
                best = (key, sh)
        entry["passing_mediator"] = best[0] if best else None
        entry["ok"] = bool(best)
        passing += int(bool(best))
        out["families"][fam] = entry
    out["passed"] = passing
    out["decision"] = "mediation" if passing >= 2 else "refuted"
    out["rule"] = "some mediator rises with optimism (CI lower > 0) and its share >= 0.5, "
    out["rule"] = (out["rule"] + "in >=2 of 3 families")
    out["seconds"] = round(time.time() - t0, 1)
    out["seed_rows"] = [{"family": r["family"], "block": r["block"], "seed": r["seed"],
                         **{"alive_%s" % k: r["arms"][k]["alive"] for k in r["arms"]},
                         **{"dist_%s" % k: r["arms"][k]["dist"] for k in r["arms"]},
                         **{"cov_%s" % k: r["arms"][k]["coverage"] for k in r["arms"]}}
                        for r in rows]
    json.dump(out, open(out_path, "w", encoding="utf-8"), ensure_ascii=False, indent=1)

    for fam, e in out["families"].items():
        print("%-13s T=%+.3f" % (fam, e["total_effect"]),
              "| dist %+.1f [%+.1f,%+.1f] share %s"
              % (e["deltas"]["dist"]["mean"], e["deltas"]["dist"]["ci95"][0],
                 e["deltas"]["dist"]["ci95"][1], e["mediation"]["dist"]["share"]),
              "| cov %+.1f share %s"
              % (e["deltas"]["coverage"]["mean"], e["mediation"]["coverage"]["share"]),
              "->", e["passing_mediator"] or "none")
    print("passed %d/3 -> %s | %s s" % (passing, out["decision"], out["seconds"]))
    print("written", out_path)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
