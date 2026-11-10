"""docs/702: inside the same value band, take the shortest trip or the longest?

nearest and farthest share the floor `vmax - 0.20|vmax|` and differ only in which end of the
band they take, so the contrast prices the "shortness" part of the satisficing rule.  A
fourth arm (farthest with margin 1.20) is deliberately absent: it would test whether the
floor alone suffices, which docs/702 says this round cannot decide with three arms.

output: results/axisA_farthest_band_20261119.json  (refuses to overwrite)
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

FAMILY, BAND, BLOCKS, SEEDS = "sparse_8", 1615000, 48, 8
ARMS = {
    "base": dict(frontier_pick="cells"),
    "near": dict(frontier_pick="nearest", pick_margin=0.20, frontier_horizon_mult=1.5),
    "far": dict(frontier_pick="farthest", pick_margin=0.20, frontier_horizon_mult=1.5),
}
T23 = 2.011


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
    return int(steps >= HORIZON and obs.alive)


def cell(args):
    b, s = args
    return {"block": b, "seed": s,
            "arms": {k: play(BAND + 100 * b + s, v) for k, v in ARMS.items()}}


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
    out_path = os.path.join(ROOT, "results", "axisA_farthest_band_20261119.json")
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

    A = {a: bm(a) for a in ARMS}
    surv = {a: round(sum(v) / len(v), 4) for a, v in A.items()}
    d_near_far = stat([x - y for x, y in zip(A["near"], A["far"])])
    d_near_base = stat([x - y for x, y in zip(A["near"], A["base"])])
    d_far_base = stat([x - y for x, y in zip(A["far"], A["base"])])

    if d_near_far["ci95"][0] > 0:
        verdict = "floor_and_shortness"
    elif d_near_far["ci95"][1] < 0:
        verdict = "shortness_harmful"
    else:
        verdict = "floor_alone"

    out = {"registry": "docs/702", "family": FAMILY, "band": BAND, "blocks": BLOCKS,
           "seeds": SEEDS, "lives": len(rows) * len(ARMS), "survival": surv,
           "near_minus_far": d_near_far, "near_minus_base": d_near_base,
           "far_minus_base": d_far_base, "verdict": verdict,
           "seconds": round(time.time() - t0, 1)}
    out["seed_rows"] = [{"block": r["block"], "seed": r["seed"],
                         **{a: r["arms"][a] for a in ARMS}} for r in rows]
    json.dump(out, open(out_path, "w", encoding="utf-8"), ensure_ascii=False, indent=1)

    print("survival", surv)
    for name, s in (("near - far", d_near_far), ("near - base", d_near_base),
                    ("far - base", d_far_base)):
        print("%-12s %+.4f [%+.4f,%+.4f] mde %.4f pos %d/%d"
              % (name, s["mean"], s["ci95"][0], s["ci95"][1], s["mde"],
                 s["positive"], s["n"]))
    print("verdict", verdict, "|", out["seconds"], "s")
    print("json", out_path)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
