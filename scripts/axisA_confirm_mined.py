"""docs/682: one candidate, one fresh band, twenty-four blocks.

The mining round produced a single borderline hit out of eighty tries.  This is the
single-test confirmation that decides whether it was a find or the expected false positive,
so no multiplicity correction is needed here - only a cleaner ruler.

output: results/axisA_confirm_mined_20261119.json  (refuses to overwrite)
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

FAMILY, BAND, BLOCKS, SEEDS = "sparse_8", 1528600, 24, 8
ARMS = {"cells": dict(frontier_pick="cells"),
        "cand": dict(frontier_pick="nearest", pick_margin=0.20, frontier_horizon_mult=1.5)}
T23 = 2.069


def play(seed, kw_extra):
    cfg = transfer_world(FAMILY, seed)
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
    b, s = args
    return {"block": b, "seed": s,
            "arms": {k: play(BAND + 100 * b + s, v) for k, v in ARMS.items()}}


def main() -> int:
    out_path = os.path.join(ROOT, "results", "axisA_confirm_mined_20261119.json")
    if os.path.exists(out_path):
        print("REFUSING to overwrite", out_path)
        return 2
    t0 = time.time()
    with Pool(int(os.environ.get("AXIS_WORKERS", "6"))) as pool:
        rows = pool.map(cell, [(b, s) for b in range(BLOCKS) for s in range(SEEDS)],
                        chunksize=4)
    blocks = sorted({r["block"] for r in rows})

    def bm(arm):
        per = {}
        for r in rows:
            per.setdefault(r["block"], []).append(float(r["arms"][arm]))
        return [sum(per[b]) / len(per[b]) for b in blocks]

    d = [x - y for x, y in zip(bm("cand"), bm("cells"))]
    n = len(d)
    m = sum(d) / n
    sd = (sum((x - m) ** 2 for x in d) / (n - 1)) ** 0.5
    se = sd / n ** 0.5
    st = {"n": n, "mean": round(m, 4), "sd": round(sd, 4),
          "ci95": [round(m - T23 * se, 4), round(m + T23 * se, 4)],
          "mde": round(T23 * se, 4),
          "positive": sum(1 for x in d if x > 0),
          "negative": sum(1 for x in d if x < 0)}
    ok = bool(st["ci95"][0] > 0 and st["mean"] >= st["mde"])
    out = {"registry": "docs/682", "family": FAMILY, "band": BAND, "blocks": BLOCKS,
           "seeds": SEEDS, "arms": list(ARMS), "survival": {a: round(sum(bm(a)) / n, 4)
                                                            for a in ARMS},
           "delta": st, "decision": "confirmed" if ok else "refuted",
           "lives": len(rows) * len(ARMS), "seconds": round(time.time() - t0, 1),
           "seed_rows": [{"block": r["block"], "seed": r["seed"],
                          **{"alive_" + a: r["arms"][a] for a in ARMS}} for r in rows]}
    json.dump(out, open(out_path, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print("survival", out["survival"])
    print("cand - cells %+.3f [%+.3f,%+.3f] mde %.3f pos %d/%d -> %s"
          % (st["mean"], st["ci95"][0], st["ci95"][1], st["mde"], st["positive"], n,
             out["decision"]))
    print(out["seconds"], "s |", out_path)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
