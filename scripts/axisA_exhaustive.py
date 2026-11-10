"""docs/680: open the whole grammar and mine it, then confirm out of sample.

Eighty variants over the engine's existing knobs, one family, one band.  The top three go
to a second band where they meet `cells` under the frozen gate.  If nothing survives the
second band, the grammar is mined out and the next move is a different world.

output: results/axisA_exhaustive_20261119.json  (refuses to overwrite)
"""
from __future__ import annotations

import itertools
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

FAMILY = "sparse_8"
BAND_A, BAND_B = 1525200, 1526200
BLOCKS, SEEDS = 12, 8
T11 = 2.201
PICKS = [("cells", None), ("nearest", 0.05), ("nearest", 0.10), ("nearest", 0.20),
         ("farthest", 0.05), ("farthest", 0.10), ("farthest", 0.20),
         ("safe", None), ("rate", None), ("rate_rt", None)]
HORIZONS = [1.0, 1.5]
RESTS = [False, True]
COMMITS = [0, 2]


def variants():
    out = []
    for (pick, margin), h, r, c in itertools.product(PICKS, HORIZONS, RESTS, COMMITS):
        out.append({"pick": pick, "margin": 0.0 if margin is None else margin,
                    "horizon": h, "rest": r, "commit": c})
    return out


def label(v):
    m = "" if v["margin"] == 0.0 else ":%g" % v["margin"]
    return "%s%s|h%g|r%d|c%d" % (v["pick"], m, v["horizon"], int(v["rest"]), v["commit"])


def play(family, seed, v):
    cfg = transfer_world(family, seed)
    kw = dict(theta=dict(THETA), sense_prior=4.0, mark_mode="lo",
              plan=True, plan_min_lo=True, frontier_pick=v["pick"],
              frontier_horizon_mult=v["horizon"], rest_floor=v["rest"],
              commit_steps=v["commit"])
    if v["pick"] in ("nearest", "farthest"):
        kw["pick_margin"] = v["margin"]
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
    fam, band, b, s, v = args
    return {"family": fam, "band": band, "block": b, "seed": s, "label": label(v),
            "alive": play(fam, band + 100 * b + s, v)}


def stat(d):
    n = len(d)
    m = sum(d) / n
    sd = (sum((x - m) ** 2 for x in d) / (n - 1)) ** 0.5
    se = sd / n ** 0.5
    return {"n": n, "mean": round(m, 4), "sd": round(sd, 4),
            "ci95": [round(m - T11 * se, 4), round(m + T11 * se, 4)],
            "mde": round(T11 * se, 4),
            "positive": sum(1 for x in d if x > 0)}


def block_means(rows):
    per = {}
    for r in rows:
        per.setdefault((r["band"], r["label"]), {}).setdefault(r["block"], []).append(r["alive"])
    return {k: {b: sum(v) / len(v) for b, v in bs.items()} for k, bs in per.items()}


def main() -> int:
    out_path = os.path.join(ROOT, "results", "axisA_exhaustive_20261119.json")
    if os.path.exists(out_path):
        print("REFUSING to overwrite", out_path)
        return 2
    t0 = time.time()
    vs = variants()
    print("grammar size", len(vs))

    tasks_a = [(FAMILY, BAND_A, b, s, v) for v in vs
               for b in range(BLOCKS) for s in range(SEEDS)]
    with Pool(int(os.environ.get("AXIS_WORKERS", "6"))) as pool:
        rows_a = pool.map(cell, tasks_a, chunksize=8)
    bm_a = block_means(rows_a)
    score = {lab_: sum(bs.values()) / len(bs) for (band, lab_), bs in bm_a.items()}
    ranked = sorted(score, key=lambda k: -score[k])
    top = ranked[:3]
    cells_score = score.get("cells|h1|r0|c0", 0.0)
    out = {"registry": "docs/680", "family": FAMILY, "band_a": BAND_A, "band_b": BAND_B,
           "blocks": BLOCKS, "seeds": SEEDS, "grammar": len(vs),
           "lives_a": len(tasks_a), "top3": top, "score_top": {k: round(score[k], 4) for k in top},
           "cells_score": round(cells_score, 4), "stage2": None, "seconds": None}

    if score.get(top[0], 0.0) <= cells_score:
        out["decision"] = "mined_out_before_stage2"
        out["stage2"] = {"skipped": "top1 does not beat cells on band A"}
    else:
        stage = [(FAMILY, BAND_B, b, s, v) for v in vs if label(v) in top
                 for b in range(BLOCKS) for s in range(SEEDS)]
        cells_v = [v for v in vs if label(v) == "cells|h1|r0|c0"][0]
        stage += [(FAMILY, BAND_B, b, s, cells_v) for b in range(BLOCKS) for s in range(SEEDS)]
        with Pool(int(os.environ.get("AXIS_WORKERS", "6"))) as pool:
            rows_b = pool.map(cell, stage, chunksize=8)
        bm_b = block_means(rows_b)
        blocks = sorted(range(BLOCKS))
        base = bm_b[(BAND_B, "cells|h1|r0|c0")]
        res = {}
        for lab_ in top:
            d = [bm_b[(BAND_B, lab_)][b] - base[b] for b in blocks]
            st = stat(d)
            res[lab_] = {"delta": st, "pass": bool(st["ci95"][0] > 0 and st["mean"] >= st["mde"])}
        out["stage2"] = res
        out["decision"] = ("mined_something" if any(v["pass"] for v in res.values())
                           else "mined_out")
    out["seconds"] = round(time.time() - t0, 1)
    json.dump(out, open(out_path, "w", encoding="utf-8"), ensure_ascii=False, indent=1)

    print("stage 1 top3:", {k: round(score[k], 3) for k in top}, "| cells", round(cells_score, 3))
    if out["stage2"] and "skipped" not in out["stage2"]:
        for k, v in out["stage2"].items():
            print("  %-22s %+.3f [%+.3f,%+.3f] mde %.3f %s"
                  % (k, v["delta"]["mean"], v["delta"]["ci95"][0], v["delta"]["ci95"][1],
                     v["delta"]["mde"], "PASS" if v["pass"] else "no"))
    print("decision", out["decision"], "|", out["seconds"], "s")
    print("json", out_path)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
