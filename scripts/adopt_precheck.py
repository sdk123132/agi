"""docs/672: the adoption pre-check, and a first use of it on a new dial.

Any candidate key must be measured against the family's *adopted* rule, never against the
value baseline, before it may enter configs/.  This script does exactly that for a
multiplicative dial on the agent's believed meal value:

    b    adopted pick, meal x1.0
    cand adopted pick, meal x<value>

usage:
  python scripts/adopt_precheck.py --band 1520400 --key meal_scale --values 1.5 0.67 \
      --out axisA_meal_scale_20261119.json
"""
from __future__ import annotations

import argparse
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

PICKS = {"sparse_mid6": ("cells", 0.0), "sparse_short6": ("cells", 0.0),
         "sparse_8": ("cells", 0.0), "sparse_short": ("cells", 0.0),
         "sparse_mid": ("nearest", 0.10)}
BLOCKS, SEEDS = 24, 8
T23 = 2.069


def play(family, seed, pick, margin, meal_scale):
    cfg_true = transfer_world(family, seed)
    kw = dict(theta=dict(THETA), sense_prior=4.0, mark_mode="lo",
              plan=True, plan_min_lo=True)
    if pick != "value":
        kw.update(frontier_pick=pick, pick_margin=margin)
    agent = CuriosityAgent(cfg_true, **kw)
    agent.reset()
    if meal_scale != 1.0:
        agent.meal = agent.meal * meal_scale
    env = ViabilityEnv(cfg_true)
    obs = env.reset()
    steps = 0
    while steps < HORIZON and obs.alive:
        a = agent.act(obs)
        r = env.step(a)
        agent.learn_step(a, r.info, r.observation)
        obs = r.observation
        steps += 1
    return int(steps >= HORIZON)


def cell(args):
    fam, band, b, s, scales = args
    pick, margin = PICKS[fam]
    return {"family": fam, "block": b, "seed": s,
            "arms": {k: play(fam, band + 100 * b + s, pick, margin, v)
                     for k, v in scales.items()}}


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
    ap = argparse.ArgumentParser()
    ap.add_argument("--band", type=int, required=True)
    ap.add_argument("--key", required=True, help="name of the dial under test")
    ap.add_argument("--values", nargs="+", type=float, required=True)
    ap.add_argument("--families", default=",".join(PICKS))
    ap.add_argument("--out", required=True)
    args = ap.parse_args()
    fams = [f for f in args.families.split(",") if f]
    out_path = os.path.join(ROOT, "results", args.out)
    if os.path.exists(out_path):
        print("REFUSING to overwrite", out_path)
        return 2
    t0 = time.time()
    scales = {"b": 1.0}
    for v in args.values:
        scales["%g" % v] = v
    with Pool(int(os.environ.get("AXIS_WORKERS", "6"))) as pool:
        rows = pool.map(cell, [(f, args.band, b, s, scales) for f in fams
                               for b in range(BLOCKS) for s in range(SEEDS)], chunksize=4)
    out = {"registry": "docs/672", "band": args.band, "blocks": BLOCKS, "seeds": SEEDS,
           "key": args.key, "values": args.values, "families": {}, "lives": len(rows) * len(scales),
           "seconds": None}
    for fam in fams:
        frows = [r for r in rows if r["family"] == fam]
        blocks = sorted({r["block"] for r in frows})

        def bm(arm):
            per = {}
            for r in frows:
                per.setdefault(r["block"], []).append(float(r["arms"][arm]))
            return [sum(per[b]) / len(per[b]) for b in blocks]

        e = {"survival": {a: round(sum(bm(a)) / len(blocks), 4) for a in scales}, "deltas": {}}
        for v in args.values:
            st = stat([x - y for x, y in zip(bm("%g" % v), bm("b"))])
            ok = bool(st["ci95"][0] > 0 and st["mean"] >= st["mde"])
            e["deltas"]["%g" % v] = {"stat": st, "pass": ok}
        out["families"][fam] = e
    for v in args.values:
        passed = [f for f in fams if out["families"][f]["deltas"]["%g" % v]["pass"]]
        out["passed_%g" % v] = passed
    out["decision"] = "adopt" if any(out.get("passed_%g" % v) and len(out["passed_%g" % v]) >= 4
                                     for v in args.values) else "no_adopt"
    out["seconds"] = round(time.time() - t0, 1)
    out["seed_rows"] = [{"family": r["family"], "block": r["block"], "seed": r["seed"],
                         **{"alive_" + a: r["arms"][a] for a in scales}} for r in rows]
    json.dump(out, open(out_path, "w", encoding="utf-8"), ensure_ascii=False, indent=1)

    for fam, e in out["families"].items():
        parts = []
        for v in args.values:
            d = e["deltas"]["%g" % v]["stat"]
            parts.append("%g: %+.3f [%+.3f,%+.3f] %s"
                         % (v, d["mean"], d["ci95"][0], d["ci95"][1],
                            "PASS" if e["deltas"]["%g" % v]["pass"] else "no"))
        print("%-14s b %.3f | %s" % (fam, e["survival"]["b"], " | ".join(parts)))
    print("decision", out["decision"], "|", out["seconds"], "s")
    print("json", out_path)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
