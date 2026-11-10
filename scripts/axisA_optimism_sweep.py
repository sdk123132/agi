"""docs/656: sweep how optimistic the cost prior is.

The environment always charges the true step cost; the agent believes a fraction of it.
Five fractions, three families, one band, all paired by block.  The question is whether
survival peaks somewhere inside the range (a tunable parameter) or just rises as the
belief gets cheaper (a property of the world).

output: results/axisA_optimism_sweep_20261118.json  (refuses to overwrite)
"""
from __future__ import annotations

import dataclasses
import json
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

BAND, BLOCKS, SEEDS = 1501100, 24, 8
FAMILIES = ["sparse_mid6", "sparse_8", "sparse_mid"]
BIASES = [0.4, 0.5, 0.6, 0.75, 1.0]
T23 = 2.069


def play(family, seed, bias):
    cfg_true = transfer_world(family, seed)
    base = cfg_true.passive_energy_cost + cfg_true.move_energy_cost
    s = bias
    cfg_agent = dataclasses.replace(
        cfg_true,
        passive_energy_cost=cfg_true.passive_energy_cost * s,
        move_energy_cost=cfg_true.move_energy_cost * s)
    agent = CuriosityAgent(cfg_agent, theta=dict(THETA), sense_prior=4.0, mark_mode="lo",
                           plan=True, plan_min_lo=True)
    agent.reset()
    env = ViabilityEnv(cfg_true)
    obs = env.reset()
    steps = meals = 0
    while steps < HORIZON and obs.alive:
        a = agent.act(obs)
        r = env.step(a)
        agent.learn_step(a, r.info, r.observation)
        obs = r.observation
        steps += 1
        if float(r.info.get("energy_gained", 0.0) or 0.0) > 0:
            meals += 1
    return int(steps >= HORIZON), meals


def cell(args):
    fam, b, s = args
    return {"family": fam, "block": b, "seed": s,
            "arms": {"%.2f" % x: play(fam, BAND + 100 * b + s, x) for x in BIASES}}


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


def main() -> int:
    out_path = os.path.join(ROOT, "results", "axisA_optimism_sweep_20261118.json")
    if os.path.exists(out_path):
        print("REFUSING to overwrite", out_path)
        return 2
    t0 = time.time()
    with Pool(int(os.environ.get("AXIS_WORKERS", "6"))) as pool:
        rows = pool.map(cell, [(f, b, s) for f in FAMILIES
                               for b in range(BLOCKS) for s in range(SEEDS)], chunksize=4)
    out = {"registry": "docs/656", "band": BAND, "blocks": BLOCKS, "seeds": SEEDS,
           "biases": BIASES, "lives": len(rows) * len(BIASES), "families": {}, "seconds": None}
    peaks, monotone = 0, 0
    for fam in FAMILIES:
        frows = [r for r in rows if r["family"] == fam]
        blocks = sorted({r["block"] for r in frows})

        def bm(key):
            per = {}
            for r in frows:
                per.setdefault(r["block"], []).append(float(r["arms"][key][0]))
            return [sum(per[b]) / len(per[b]) for b in blocks]

        means = {("%.2f" % x): sum(bm("%.2f" % x)) / len(blocks) for x in BIASES}
        top = max(means, key=lambda k: means[k])
        top_b = float(top)
        d_top_1 = stat([x - y for x, y in zip(bm(top), bm("1.00"))])
        interior = bool(0.4 < top_b < 1.0 and d_top_1["ci95"][0] > 0)
        edge_low = bool(abs(top_b - 0.4) < 1e-9 and d_top_1["ci95"][0] > 0)
        peaks += int(interior)
        monotone += int(edge_low)
        out["families"][fam] = {"means": {k: round(v, 4) for k, v in means.items()},
                                "top": top, "top_minus_1.0": d_top_1,
                                "interior_peak": interior, "edge_low": edge_low}
    out["interior_peaks"] = peaks
    out["edge_low_count"] = monotone
    out["decision"] = ("interior_peak" if peaks >= 2 else
                       "monotone_optimism" if monotone >= 2 else "no_effect")
    out["rule"] = ("interior peak: best strictly inside (0.4,1.0) with ci lower > 0 vs 1.0, "
                  "in >=2 of 3 families; edge_low: best = 0.4 likewise")
    out["seconds"] = round(time.time() - t0, 1)
    out["seed_rows"] = [{"family": r["family"], "block": r["block"], "seed": r["seed"],
                         **{"alive_%s" % k: r["arms"][k][0] for k in r["arms"]},
                         **{"meals_%s" % k: r["arms"][k][1] for k in r["arms"]}} for r in rows]
    json.dump(out, open(out_path, "w", encoding="utf-8"), ensure_ascii=False, indent=1)

    for fam, e in out["families"].items():
        print("%-13s" % fam, {k: round(v, 3) for k, v in e["means"].items()},
              "top", e["top"], "Δ vs 1.0 %+.3f [%+.3f,%+.3f]"
              % (e["top_minus_1.0"]["mean"], e["top_minus_1.0"]["ci95"][0],
                 e["top_minus_1.0"]["ci95"][1]),
              "->", "interior" if e["interior_peak"] else ("edge" if e["edge_low"] else "none"))
    print("decision", out["decision"], "| peaks", peaks, "| edge", monotone,
          "|", out["seconds"], "s")
    print("written", out_path)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
