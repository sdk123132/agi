"""docs/694: is the mined combination a sparse-tier property or a sparse_8 accident?

Five registered sparse families that have no config entry get the same two arms - cells
against cells plus the combination - on one fresh band.  Three passing means the class
carries it, one or none means the family does.

output: results/axisA_neighbors_20261119.json  (refuses to overwrite)
"""
from __future__ import annotations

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

BAND, BLOCKS, SEEDS = 1580000, 24, 8
FAMILIES = ["sparse_mid4", "sparse_mid6", "sparse_short4", "sparse_short5", "sparse_short6"]
ARMS = {"base": dict(frontier_pick="cells"),
        "cand": dict(frontier_pick="nearest", pick_margin=0.20, frontier_horizon_mult=1.5)}
T23 = 2.069


def play(family, seed, kw_extra):
    cfg = transfer_world(family, seed)
    kw = dict(theta=dict(THETA), sense_prior=4.0, mark_mode="lo",
              plan=True, plan_min_lo=True)
    kw.update(kw_extra)
    agent = CuriosityAgent(cfg, **kw)
    agent.reset()
    env = ViabilityEnv(cfg)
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
    fam, b, s = args
    return {"family": fam, "block": b, "seed": s,
            "arms": {k: play(fam, BAND + 100 * b + s, v) for k, v in ARMS.items()}}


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
    out_path = os.path.join(ROOT, "results", "axisA_neighbors_20261119.json")
    if os.path.exists(out_path):
        print("REFUSING to overwrite", out_path)
        return 2
    t0 = time.time()
    with Pool(int(os.environ.get("AXIS_WORKERS", "6"))) as pool:
        rows = pool.map(cell, [(f, b, s) for f in FAMILIES
                               for b in range(BLOCKS) for s in range(SEEDS)], chunksize=4)
    out = {"registry": "docs/694", "band": BAND, "blocks": BLOCKS, "seeds": SEEDS,
           "families": {}, "lives": len(rows) * 2, "seconds": None}
    passed = []
    for fam in FAMILIES:
        fr = [r for r in rows if r["family"] == fam]
        bl = sorted({r["block"] for r in fr})

        def bm(arm):
            per = {}
            for r in fr:
                per.setdefault(r["block"], []).append(float(r["arms"][arm]))
            return [sum(per[b]) / len(per[b]) for b in bl]

        st = stat([x - y for x, y in zip(bm("cand"), bm("base"))])
        ok = bool(st["ci95"][0] > 0 and st["mean"] >= st["mde"])
        if ok:
            passed.append(fam)
        out["families"][fam] = {"survival": {a: round(sum(bm(a)) / len(bl), 4)
                                             for a in ARMS},
                                "delta": st, "pass": ok}
    out["passed"] = passed
    out["decision"] = ("tier_property" if len(passed) >= 3 else
                       "sparse8_specific" if len(passed) <= 1 else "partial")
    out["seconds"] = round(time.time() - t0, 1)
    out["seed_rows"] = [{"family": r["family"], "block": r["block"], "seed": r["seed"],
                         **{"alive_" + a: r["arms"][a] for a in r["arms"]}} for r in rows]
    json.dump(out, open(out_path, "w", encoding="utf-8"), ensure_ascii=False, indent=1)

    for fam, e in out["families"].items():
        d = e["delta"]
        print("%-15s cells %.3f cand %.3f | d %+.3f [%+.3f,%+.3f] mde %.3f pos %d/%d -> %s"
              % (fam, e["survival"]["base"], e["survival"]["cand"], d["mean"],
                 d["ci95"][0], d["ci95"][1], d["mde"], d["positive"], BLOCKS,
                 "PASS" if e["pass"] else "no"))
    print("passed", len(passed), "/", len(FAMILIES), "->", out["decision"],
          "|", out["seconds"], "s")
    print("json", out_path)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
